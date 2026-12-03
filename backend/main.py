import asyncio
import logging
import os
import re
import threading
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from typing import Literal

import pymysql
from fastapi import FastAPI, HTTPException, Depends, Header, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from dotenv import load_dotenv

import auth
import db
import gorka
import store
import ytm

load_dotenv()
logger = logging.getLogger("radio_gorka")

# Bez domyślnej playlisty: kopia .env.example nie może po cichu wskazywać na playlistę radia.
# Puste playlist_id wyłącza tylko akcje na playliście (patrz _playlist_id()).
PLAYLIST_ID = os.getenv("playlist_id", "").strip()
# Puste site_url: ekran /ekran pokazuje w kodzie QR adres, pod którym sam jest otwarty.
SITE_URL = os.getenv("site_url", "").strip()
HISTORY_SYNC_INTERVAL_S = int(os.getenv("history_sync_interval", 60))

_allowed = os.getenv("allowed_origins", "")
ALLOWED_ORIGINS = [o.strip() for o in _allowed.split(",") if o.strip()] or [
    "http://localhost:5173",
]


@asynccontextmanager
async def lifespan(app):
    db.init_db()
    if not PLAYLIST_ID:
        logger.warning("playlist_id nie jest ustawione: zatwierdzanie próśb nie zadziała (patrz .env.example)")
    task = asyncio.create_task(_history_sync_loop())
    try:
        yield
    finally:
        task.cancel()


# Interaktywna dokumentacja (/docs, /redoc, /openapi.json) tylko gdy enable_docs=1, np. lokalnie.
# Na produkcji to gotowa konsola do skryptowego spamowania logowania i głosów.
_DOCS_ON = os.getenv("enable_docs", "0") == "1"
app = FastAPI(
    lifespan=lifespan,
    docs_url="/docs" if _DOCS_ON else None,
    redoc_url="/redoc" if _DOCS_ON else None,
    openapi_url="/openapi.json" if _DOCS_ON else None,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

VIDEO_ID_PATTERN = r"^[A-Za-z0-9_-]{5,32}$"
Status = Literal["pending", "approved", "played", "rejected"]


class LoginData(BaseModel):
    username: str
    password: str


class SuggestionIn(BaseModel):
    videoId: str = Field(pattern=VIDEO_ID_PATTERN)


class RejectIn(BaseModel):
    reason: str | None = Field(default=None, max_length=120)
    block: bool = False


class SettingsIn(BaseModel):
    requests_open: bool | None = None
    daily_goal: int | None = None
    max_per_day_anon: int | None = None
    max_per_day_account: int | None = None
    max_per_day_station: int | None = None
    max_duration_s: int | None = None
    replay_cooldown_days: int | None = None
    remove_when_played: bool | None = None
    auto_mark_played: bool | None = None


class BlockIn(BaseModel):
    kind: Literal["video", "artist"]
    value: str = Field(min_length=1, max_length=255)
    label: str | None = Field(default=None, max_length=255)


class StationIn(BaseModel):
    voter_token: str
    is_station: bool


class GorkaLoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=200)


# --- autoryzacja ---

def require_auth(authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Brak tokenu autoryzacji")
    token = authorization.split(" ", 1)[1]
    user = auth.auth(token)
    if not user:
        raise HTTPException(status_code=401, detail="Klucz JWT niepoprawny")
    return user


def _voter_from_token(token):
    voter_id = auth.decode_voter_token(token) if token else None
    return store.get_voter(voter_id) if voter_id else None


def optional_voter(x_voter_token: str = Header(None)):
    voter = _voter_from_token(x_voter_token)
    return voter if voter and not voter["banned"] else None


def require_voter(x_voter_token: str = Header(None)):
    voter = _voter_from_token(x_voter_token)
    if not voter:
        raise HTTPException(status_code=401, detail="Brak sesji, odśwież stronę")
    if voter["banned"]:
        raise HTTPException(status_code=403, detail="Ta przeglądarka została zablokowana przez administratorów")
    return voter


# --- limity zapytań ---

_RATE_LIMIT = int(os.getenv("rate_limit", 30))
# Cała szkoła wychodzi zwykle z jednego IP, więc limit per IP jest dużo wyższy niż per przeglądarka.
_RATE_LIMIT_IP = int(os.getenv("rate_limit_ip", 300))
# Głosy i propozycje z jednego IP łącznie. Sesje są darmowe, więc bez tego N tokenów = N x rate_limit.
_RATE_LIMIT_IP_ACTIONS = int(os.getenv("rate_limit_ip_actions", 600))
_RATE_WINDOW = 60
# Okno dla nieudanych logowań: dłuższe niż minuta, żeby zgadywanie haseł było naprawdę wolne.
_FAIL_WINDOW = 15 * 60
_LOGIN_RATE_LIMIT_IP = int(os.getenv("login_rate_limit_ip", 200))
_LOGIN_FAIL_LIMIT = int(os.getenv("login_fail_limit", 10))
_LOGIN_FAIL_LIMIT_USER = int(os.getenv("login_fail_limit_user", 100))
_GORKA_RATE_LIMIT_IP = int(os.getenv("gorka_rate_limit_ip", 30))
_GORKA_FAIL_LIMIT = int(os.getenv("gorka_fail_limit", 5))
_GORKA_FAIL_LIMIT_USER = int(os.getenv("gorka_fail_limit_user", 20))
# Jak działa limiter:
# - _rate_state trzyma dla każdej pary (bucket, klucz) kolejkę znaczników czasu ostatnich zapytań
#   (okno przesuwne). bucket to rodzaj akcji ("search", "vote", "login_fail"...), klucz to
#   "voter:<id>" albo "ip:<adres>", więc limity różnych akcji się nie sumują.
# - rate_limit(): z sesją ucznia liczymy per przeglądarka (_RATE_LIMIT), bez niej per IP
#   (_RATE_LIMIT_IP, wyższy, bo cała szkoła ma zwykle jedno IP). rate_limit_ip() dokłada limit
#   per IP niezależny od tokenu, bo nowy token ucznia może założyć każdy.
# - Wszystko jest w pamięci jednego procesu: restart zeruje liczniki, a przy N workerach uvicorna
#   każdy ma własne, więc realny limit rośnie N razy. Pętla synchronizacji historii też startuje
#   w każdym workerze osobno, dlatego na produkcji uruchamiamy jeden worker.
# - Za reverse proxy request.client.host to adres proxy, chyba że uvicorn działa z
#   --proxy-headers i --forwarded-allow-ips (patrz README). Inaczej wszyscy dzielą jeden licznik.
_rate_state = defaultdict(deque)
# Endpointy synchroniczne działają w puli wątków, a sprzątanie iteruje po słowniku.
_rate_lock = threading.Lock()
_SWEEP_EVERY_S = 60
_last_sweep = 0.0


def _too_many():
    return HTTPException(status_code=429, detail="Zbyt wiele żądań, spróbuj ponownie później")


def _client_ip(request: Request):
    # Za reverse proxy to jest IP proxy, chyba że uvicorn działa z --proxy-headers (patrz README).
    return request.client.host if request.client else "unknown"


def _sweep(now):
    """Usuwa wygasłe klucze, żeby tysiące jednorazowych tokenów nie zapychały pamięci."""
    global _last_sweep
    if now - _last_sweep < _SWEEP_EVERY_S:
        return
    _last_sweep = now
    cutoff = now - _FAIL_WINDOW
    for key in [k for k, hits in _rate_state.items() if not hits or hits[-1] < cutoff]:
        del _rate_state[key]


def _check(bucket, key, limit, window=_RATE_WINDOW, record=True):
    now = time.time()
    with _rate_lock:
        _sweep(now)
        hits = _rate_state[(bucket, key)]
        cutoff = now - window
        while hits and hits[0] < cutoff:
            hits.popleft()
        if len(hits) >= limit:
            raise _too_many()
        if record:
            hits.append(now)


def rate_limit(request: Request, bucket: str, voter=None, limit=None):
    if voter:
        _check(bucket, f"voter:{voter['id']}", limit or _RATE_LIMIT)
    else:
        _check(bucket, f"ip:{_client_ip(request)}", limit or _RATE_LIMIT_IP)


def rate_limit_ip(request: Request, bucket: str, limit=None):
    """Limit per IP niezależny od tokenu głosującego (tokeny może mieć każdy, ile chce)."""
    _check(f"{bucket}:ip", f"ip:{_client_ip(request)}", limit or _RATE_LIMIT_IP)


class FailureGuard:
    """Limit nieudanych logowań na login, a nie na IP ani token.

    Liczy tylko porażki: udane logowanie nic nie kosztuje, a zgadywanie hasła jednego konta
    jest wolne bez względu na liczbę tokenów czy adresów. Klucz (IP, login) blokuje atakującego,
    nie całą szkołę; łączny limit na login zatrzymuje atak z wielu adresów naraz.
    """

    def __init__(self, request: Request, prefix: str, username: str, per_ip_user: int, per_user: int):
        user = username.strip().lower()[:200]
        self.keys = (
            (f"{prefix}_fail", f"{_client_ip(request)}|{user}", per_ip_user),
            (f"{prefix}_fail_user", user, per_user),
        )

    def check(self):
        for bucket, key, limit in self.keys:
            _check(bucket, key, limit, window=_FAIL_WINDOW, record=False)

    def record_failure(self):
        now = time.time()
        with _rate_lock:
            for bucket, key, _ in self.keys:
                _rate_state[(bucket, key)].append(now)


# --- reguły propozycji ---

_ARTIST_SPLIT = re.compile(r"\s*(?:,|&|\bfeat\.?|\bft\.?)\s*", re.IGNORECASE)


def _artist_blocked(artist, blocked):
    """Czy wykonawca (albo któryś ze współwykonawców) jest na blockliście.

    Pole artist z YouTube bywa listą: "A, B & C feat. D". Dzielimy je po przecinku, "&",
    "feat." i "ft." i porównujemy każde imię dokładnie (małe litery, bez spacji na brzegach)
    z wpisami blocklisty. To NIE jest dopasowanie podciągu: wpis "Ed" nie blokuje "Ed Sheeran".
    Cały, niepodzielony napis też jest sprawdzany, na wypadek nazw zawierających "&".
    """
    if not artist or not blocked:
        return False
    names = {part.strip().lower() for part in _ARTIST_SPLIT.split(artist) if part.strip()}
    return bool(names & blocked) or artist.strip().lower() in blocked


def _describe(state, artist, duration, settings, blocked_artists):
    """Co uczeń może zrobić z danym utworem w wynikach wyszukiwania.

    state pochodzi ze store.video_states(). Zwracane pole "state" to kontrakt z frontendem
    (Home.vue, STATE_LABELS i przyciski):
      new               można zaproponować,
      queued            już jest otwarta propozycja (pending/approved), przycisk głosu,
      played_recently   grane w ciągu replay_cooldown_days,
      rejected_recently odrzucone w ostatniej dobie,
      blocked           utwór albo wykonawca na blockliście,
      too_long          dłuższe niż max_duration_s.
    Kolejność warunków jest taka sama jak sprawdzeń w suggest(). Nowy stan trzeba dodać po obu stronach.
    """
    if state["blocked"] or _artist_blocked(artist, blocked_artists):
        return {"state": "blocked"}
    if state["open"]:
        o = state["open"]
        return {
            "state": "queued",
            "suggestion_id": o["id"],
            "status": o["status"],
            "votes": o["votes"],
            "voted_by_me": o["voted_by_me"],
        }
    if state["played_recently"]:
        return {"state": "played_recently"}
    if state["rejected_recently"]:
        return {"state": "rejected_recently"}
    if duration and duration > settings["max_duration_s"]:
        return {"state": "too_long"}
    return {"state": "new"}


def _daily_limit(voter, settings):
    if voter["is_station"]:
        return settings["max_per_day_station"]
    if voter["gorka_id"]:
        return settings["max_per_day_account"]
    return settings["max_per_day_anon"]


def _public(suggestion, voter):
    suggestion = dict(suggestion)
    suggestion["mine"] = suggestion.pop("submitted_by") == voter["id"]
    return suggestion


def _vote_on(suggestion_id, voter):
    if not store.add_vote(suggestion_id, voter["id"]):
        raise HTTPException(status_code=404, detail="Tej propozycji nie ma już w kolejce")
    return {"action": "voted", "suggestion": _public(store.get_suggestion(suggestion_id, voter["id"]), voter)}


def _fetch_song(video_id):
    try:
        song = ytm.public_client().get_song(video_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Nieprawidłowe ID utworu")
    details = (song or {}).get("videoDetails")
    if not details:
        raise HTTPException(status_code=404, detail="Nie znaleziono piosenki o podanym ID")
    artist = details.get("author")
    if artist and artist.endswith(" - Topic"):
        artist = artist[: -len(" - Topic")]
    try:
        duration = int(details.get("lengthSeconds"))
    except (TypeError, ValueError):
        duration = None
    return details.get("title") or video_id, artist, duration


def _playlist_id():
    """playlist_id z .env albo czytelny błąd 503, gdy go nie ustawiono."""
    if not PLAYLIST_ID:
        raise HTTPException(
            status_code=503,
            detail="Brak playlist_id w konfiguracji backendu (backend/.env), akcje na playliście są wyłączone",
        )
    return PLAYLIST_ID


def _try_remove_from_playlist(video_id):
    if not PLAYLIST_ID:
        return False
    try:
        ytm.remove_from_playlist(PLAYLIST_ID, video_id)
        return True
    except Exception:
        logger.exception("Nie udało się usunąć %s z playlisty", video_id)
        return False


# --- uczniowie ---

@app.post("/api/session")
def create_session(request: Request):
    rate_limit(request, "session", limit=int(os.getenv("session_rate_limit", 120)))
    voter_id = store.create_voter()
    return {"token": auth.create_voter_token(voter_id)}


@app.get("/api/me")
def me(voter=Depends(require_voter)):
    settings = store.get_settings()
    limit = _daily_limit(voter, settings)
    used = store.count_submitted_today(voter["id"])
    return {
        "account": {"name": voter["display_name"]} if voter["gorka_id"] else None,
        "is_station": voter["is_station"],
        "gorka_enabled": gorka.enabled(),
        "requests_open": settings["requests_open"],
        "daily_limit": limit,
        "remaining_today": max(0, limit - used),
        "suggestions": store.list_mine(voter["id"]),
    }


@app.get("/api/search")
def search(query: str, request: Request, voter=Depends(optional_voter)):
    rate_limit(request, "search", voter)
    query = query.strip()
    if not query:
        return {"results": []}
    if len(query) > 200:
        raise HTTPException(status_code=400, detail="Za długie zapytanie")
    try:
        search_results = ytm.public_client().search(query)
    except Exception:
        raise HTTPException(status_code=502, detail="Błąd wyszukiwania w YouTube Music")

    results, seen = [], set()
    for r in search_results:
        video_id = r.get("videoId")
        if not video_id or video_id in seen:
            continue
        seen.add(video_id)
        results.append({
            "videoId": video_id,
            "title": r.get("title") or r.get("artist"),
            "artist": r["artists"][0]["name"] if r.get("artists") else None,
            "duration_seconds": r.get("duration_seconds"),
        })

    settings = store.get_settings()
    states = store.video_states(
        [r["videoId"] for r in results], voter["id"] if voter else None, settings["replay_cooldown_days"]
    )
    blocked = store.blocked_artists()
    for r in results:
        r.update(_describe(states[r["videoId"]], r["artist"], r["duration_seconds"], settings, blocked))
    return {"results": results}


@app.post("/api/suggestions")
def suggest(data: SuggestionIn, request: Request, voter=Depends(require_voter)):
    """Nowa propozycja albo głos, jeśli utwór już czeka w kolejce.

    Kolejność sprawdzeń: zamknięte prośby, utwór na blockliście, już otwarty (wtedy głos zamiast
    duplikatu), grany niedawno, odrzucony niedawno, dzienny limit. Dopiero potem pytamy YouTube
    o tytuł i długość (najwolniejszy krok, więc na końcu), sprawdzamy długość i wykonawcę z
    blocklisty, a na koniec wstawiamy wiersz. Dzienny limit jest sprawdzany jeszcze raz w
    transakcji insert_suggestion(), bo równoległe zapytania mogły przejść pierwsze sprawdzenie.
    """
    rate_limit(request, "suggest", voter)
    rate_limit_ip(request, "actions", _RATE_LIMIT_IP_ACTIONS)
    settings = store.get_settings()
    if not settings["requests_open"]:
        raise HTTPException(status_code=403, detail="Propozycje są teraz zamknięte")

    video_id = data.videoId
    state = store.video_states([video_id], voter["id"], settings["replay_cooldown_days"])[video_id]
    if state["blocked"]:
        raise HTTPException(status_code=403, detail="Ten utwór jest zablokowany przez administratorów")
    if state["open"]:
        return _vote_on(state["open"]["id"], voter)
    if state["played_recently"]:
        raise HTTPException(
            status_code=409,
            detail=f"Ten utwór był grany w ciągu ostatnich {settings['replay_cooldown_days']} dni",
        )
    if state["rejected_recently"]:
        raise HTTPException(status_code=409, detail="Ten utwór został niedawno odrzucony")

    limit = _daily_limit(voter, settings)
    if store.count_submitted_today(voter["id"]) >= limit:
        raise HTTPException(
            status_code=429,
            detail=f"Wykorzystano dzienny limit propozycji ({limit}). Nadal możesz głosować na kolejkę.",
        )

    title, artist, duration = _fetch_song(video_id)
    if duration and duration > settings["max_duration_s"]:
        raise HTTPException(
            status_code=400, detail=f"Utwór jest za długi (max {settings['max_duration_s'] // 60} min)"
        )
    if _artist_blocked(artist, store.blocked_artists()):
        raise HTTPException(status_code=403, detail="Ten wykonawca jest zablokowany przez administratorów")

    try:
        suggestion_id = store.insert_suggestion(video_id, title, artist, duration, voter["id"], daily_limit=limit)
    except store.DailyLimitReached:
        raise HTTPException(
            status_code=429,
            detail=f"Wykorzystano dzienny limit propozycji ({limit}). Nadal możesz głosować na kolejkę.",
        )
    except pymysql.IntegrityError:
        # Ktoś dodał ten sam utwór w tej samej chwili: między video_states() a INSERT druga
        # propozycja zajęła unikalny indeks open_video_id (schema.sql). Zamiast błędu liczymy
        # to jako głos na tamtą propozycję.
        state = store.video_states([video_id], voter["id"], settings["replay_cooldown_days"])[video_id]
        if state["open"]:
            return _vote_on(state["open"]["id"], voter)
        raise HTTPException(status_code=409, detail="Spróbuj ponownie")
    return {"action": "created", "suggestion": _public(store.get_suggestion(suggestion_id, voter["id"]), voter)}


@app.post("/api/suggestions/{suggestion_id}/vote")
def vote(suggestion_id: int, request: Request, voter=Depends(require_voter)):
    rate_limit(request, "vote", voter)
    rate_limit_ip(request, "actions", _RATE_LIMIT_IP_ACTIONS)
    return _vote_on(suggestion_id, voter)


@app.delete("/api/suggestions/{suggestion_id}/vote")
def unvote(suggestion_id: int, request: Request, voter=Depends(require_voter)):
    rate_limit(request, "vote", voter)
    rate_limit_ip(request, "actions", _RATE_LIMIT_IP_ACTIONS)
    store.remove_vote(suggestion_id, voter["id"])
    suggestion = store.get_suggestion(suggestion_id, voter["id"])
    if not suggestion:
        raise HTTPException(status_code=404, detail="Nie znaleziono propozycji")
    return {"suggestion": _public(suggestion, voter)}


@app.get("/api/queue")
def queue(voter=Depends(optional_voter)):
    return {"queue": store.list_queue(voter["id"] if voter else None)}


@app.get("/api/board")
def board():
    settings = store.get_settings()
    played_count, played = store.played_today()
    return {
        "requests_open": settings["requests_open"],
        "site_url": SITE_URL,
        "goal": {"played_today": played_count, "daily_goal": settings["daily_goal"]},
        # Publiczny ekran pokazuje tylko utwory zatwierdzone przez DJ-a. Tytuł i wykonawca
        # pochodzą od autora filmu na YouTube, więc niesprawdzona propozycja mogłaby wyświetlić
        # na telewizorze w szkole dowolny tekst (np. obelgę albo dane ucznia).
        "queue": store.list_queue(None, limit=8, statuses=("approved",)),
        "played": played,
    }


@app.post("/api/gorka/login")
def gorka_login(data: GorkaLoginIn, request: Request, voter=Depends(require_voter)):
    rate_limit(request, "gorka", voter, limit=10)
    if not gorka.enabled():
        raise HTTPException(status_code=404, detail="Logowanie przez Górkę jest wyłączone")
    # Tokeny głosujących są darmowe, więc limit per token nie chroni haseł uczniów:
    # dokładamy limit per IP i limit porażek per login Górki.
    rate_limit_ip(request, "gorka", _GORKA_RATE_LIMIT_IP)
    failures = FailureGuard(request, "gorka", data.username, _GORKA_FAIL_LIMIT, _GORKA_FAIL_LIMIT_USER)
    failures.check()
    try:
        user = gorka.verify(data.username, data.password)
    except gorka.GorkaUnavailable as e:
        raise HTTPException(status_code=502, detail=str(e))
    if user is None:
        failures.record_failure()
        # 400 a nie 401: 401 frontend traktuje jako wygasłą sesję przeglądarki.
        raise HTTPException(status_code=400, detail="Błędny login lub hasło Górki")
    name = f"{user.name} ({user.school_class})" if user.school_class else user.name
    account_id = store.link_gorka(voter, user.id, name[:100])
    return {"token": auth.create_voter_token(account_id), "account": {"name": name}}


# --- administratorzy ---

@app.post("/api/login")
def login(data: LoginData, request: Request):
    # Hojny limit per IP (cała szkoła ma jedno IP, więc niski limit pozwalał jednemu uczniowi
    # zablokować logowanie wszystkim DJ-om) plus właściwa ochrona: limit porażek per login.
    rate_limit(request, "login", limit=_LOGIN_RATE_LIMIT_IP)
    failures = FailureGuard(request, "login", data.username, _LOGIN_FAIL_LIMIT, _LOGIN_FAIL_LIMIT_USER)
    failures.check()
    token = auth.login(data.username, data.password)
    if token is False:
        failures.record_failure()
        raise HTTPException(status_code=401, detail="Błędny login lub hasło")
    return {"token": token}


def _get_or_404(suggestion_id):
    suggestion = store.get_suggestion(suggestion_id)
    if not suggestion:
        raise HTTPException(status_code=404, detail="Nie znaleziono propozycji")
    return suggestion


@app.get("/api/admin/summary")
def admin_summary(user: str = Depends(require_auth)):
    settings = store.get_settings()
    played_count, _ = store.played_today(limit=0)
    return {
        "counts": store.status_counts(),
        "played_today": played_count,
        "daily_goal": settings["daily_goal"],
        "requests_open": settings["requests_open"],
    }


@app.get("/api/admin/suggestions")
def admin_suggestions(status: Status = "pending", user: str = Depends(require_auth)):
    return {"suggestions": store.list_by_status(status)}


@app.post("/api/admin/suggestions/{suggestion_id}/approve")
def approve(suggestion_id: int, user: str = Depends(require_auth)):
    suggestion = _get_or_404(suggestion_id)
    playlist_id = _playlist_id()
    # Najpierw atomowa zmiana statusu, dopiero potem YouTube: przy dwóch równoczesnych
    # kliknięciach tylko jedno przejdzie, więc utwór nie trafi na playlistę dwa razy.
    if not store.transition(suggestion_id, ("pending",), "approved", user=user):
        raise HTTPException(status_code=409, detail="Ta propozycja nie czeka już na decyzję")
    try:
        ytm.client().add_playlist_items(playlist_id, [suggestion["video_id"]])
    except Exception:
        logger.exception("Nie udało się dodać %s do playlisty", suggestion["video_id"])
        store.transition(suggestion_id, ("approved",), "pending")
        raise HTTPException(status_code=502, detail="Nie udało się dodać utworu do playlisty YouTube")
    return {"success": True}


@app.post("/api/admin/suggestions/{suggestion_id}/reject")
def reject(suggestion_id: int, data: RejectIn, user: str = Depends(require_auth)):
    suggestion = _get_or_404(suggestion_id)
    reason = (data.reason or "").strip() or None
    if not store.transition(suggestion_id, ("pending", "approved"), "rejected", user=user, reason=reason):
        raise HTTPException(status_code=409, detail="Tej propozycji nie można już odrzucić")
    if suggestion["status"] == "approved":
        _try_remove_from_playlist(suggestion["video_id"])
    if data.block:
        label = " - ".join(p for p in (suggestion["artist"], suggestion["title"]) if p)
        store.add_block("video", suggestion["video_id"], label, user)
    return {"success": True}


@app.post("/api/admin/suggestions/{suggestion_id}/played")
def mark_played(suggestion_id: int, user: str = Depends(require_auth)):
    suggestion = _get_or_404(suggestion_id)
    if not store.transition(suggestion_id, ("pending", "approved"), "played", user=user):
        raise HTTPException(status_code=409, detail="Tej propozycji nie można oznaczyć jako zagranej")
    warning = None
    if suggestion["status"] == "approved" and store.get_settings()["remove_when_played"]:
        if not _try_remove_from_playlist(suggestion["video_id"]):
            warning = "Oznaczono jako zagrane, ale nie udało się usunąć utworu z playlisty YouTube"
    return {"success": True, "warning": warning}


@app.post("/api/admin/suggestions/{suggestion_id}/requeue")
def requeue(suggestion_id: int, user: str = Depends(require_auth)):
    _get_or_404(suggestion_id)
    try:
        changed = store.transition(suggestion_id, ("rejected", "played"), "pending")
    except pymysql.IntegrityError:
        raise HTTPException(status_code=409, detail="Ten utwór już jest w kolejce")
    if not changed:
        raise HTTPException(status_code=409, detail="Tę propozycję można przywrócić tylko z historii")
    return {"success": True}


@app.post("/api/admin/suggestions/{suggestion_id}/ban-submitter")
def ban_submitter(suggestion_id: int, user: str = Depends(require_auth)):
    suggestion = _get_or_404(suggestion_id)
    voter = store.get_voter(suggestion["submitted_by"])
    if voter["is_station"]:
        raise HTTPException(status_code=400, detail="Nie można zablokować stanowiska w pokoju radia")
    rejected = store.ban_voter(voter["id"], user)
    return {"success": True, "rejected": rejected}


@app.get("/api/admin/settings")
def admin_get_settings(user: str = Depends(require_auth)):
    return store.get_settings()


@app.put("/api/admin/settings")
def admin_put_settings(data: SettingsIn, user: str = Depends(require_auth)):
    changes = data.model_dump(exclude_none=True)
    for key, value in changes.items():
        if key in store.SETTING_LIMITS:
            low, high = store.SETTING_LIMITS[key]
            if not low <= value <= high:
                raise HTTPException(status_code=400, detail=f"{key}: dozwolony zakres {low} do {high}")
    store.update_settings(changes)
    return store.get_settings()


@app.get("/api/admin/blocklist")
def admin_blocklist(user: str = Depends(require_auth)):
    return {"items": store.list_blocklist()}


@app.post("/api/admin/blocklist")
def admin_add_block(data: BlockIn, user: str = Depends(require_auth)):
    value = data.value.strip()
    if data.kind == "video" and not re.match(VIDEO_ID_PATTERN, value):
        raise HTTPException(status_code=400, detail="Nieprawidłowe ID utworu")
    store.add_block(data.kind, value, data.label, user)
    return {"items": store.list_blocklist()}


@app.delete("/api/admin/blocklist/{block_id}")
def admin_remove_block(block_id: int, user: str = Depends(require_auth)):
    if not store.remove_block(block_id):
        raise HTTPException(status_code=404, detail="Nie znaleziono wpisu")
    return {"items": store.list_blocklist()}


@app.post("/api/admin/station")
def admin_set_station(data: StationIn, user: str = Depends(require_auth)):
    voter = _voter_from_token(data.voter_token)
    if not voter:
        raise HTTPException(status_code=400, detail="Nieprawidłowa sesja przeglądarki")
    store.set_station(voter["id"], data.is_station)
    return {"is_station": data.is_station}


@app.get("/api/admin/stats")
def admin_stats(user: str = Depends(require_auth)):
    return {**store.stats(), "daily_goal": store.get_settings()["daily_goal"]}


def sync_history():
    """Oznacza zatwierdzone utwory jako zagrane, jeśli są w dzisiejszej historii konta YT z browser.json."""
    approved = store.approved_video_ids()
    if not approved:
        return 0
    history = ytm.client().get_history()
    # get_history() grupuje wpisy po dniu w polu "played" jako tekst ("Today", "Yesterday"...).
    # Język tych etykiet wybiera ytmusicapi (YTMusic(language=...), domyślnie "en"), a nie język
    # konta Google. Jeśli ktoś zmieni język w ytm.client(), trzeba zmienić też ten napis,
    # inaczej synchronizacja po cichu nic nie oznaczy.
    played_today = {h.get("videoId") for h in history if h.get("played") == "Today"}
    remove = store.get_settings()["remove_when_played"]
    marked = 0
    for row in approved:
        if row["video_id"] in played_today and store.transition(row["id"], ("approved",), "played", user="auto"):
            marked += 1
            if remove:
                _try_remove_from_playlist(row["video_id"])
    return marked


async def _history_sync_loop():
    while True:
        await asyncio.sleep(HISTORY_SYNC_INTERVAL_S)
        try:
            settings = await run_in_threadpool(store.get_settings)
            if settings["auto_mark_played"]:
                await run_in_threadpool(sync_history)
        except Exception:
            logger.exception("Synchronizacja historii YouTube nie powiodła się")


@app.post("/api/admin/sync-history")
def sync_history_now(user: str = Depends(require_auth)):
    try:
        marked = sync_history()
    except Exception:
        logger.exception("Synchronizacja historii YouTube nie powiodła się")
        raise HTTPException(status_code=502, detail="Nie udało się pobrać historii YouTube")
    return {"marked": marked}


@app.delete("/api/clear-playlist")
def clear_playlist(user: str = Depends(require_auth)):
    playlist_id = _playlist_id()
    try:
        playlist = ytm.client().get_playlist(playlist_id, limit=None)
        tracks = playlist.get("tracks", [])

        if not tracks:
            return {"message": "Playlista jest już pusta.", "removed": 0}

        ytm.client().remove_playlist_items(playlist_id, tracks)

        return {
            "message": "Playlista została wyczyszczona.",
            "removed": len(tracks)
        }
    except Exception:
        raise HTTPException(status_code=502, detail="Błąd czyszczenia playlisty")
