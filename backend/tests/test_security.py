"""Testy zabezpieczeń. Część z nich (gorka, sekret JWT) nie potrzebuje bazy."""
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone

import jwt
import pytest

import gorka

from test_queue import SONG, SONG_2, suggest

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# --- bez bazy ---

def _import_auth_with_secret(secret):
    env = {**os.environ, "jwt_secret": secret}
    return subprocess.run(
        [sys.executable, "-c", "import auth"], cwd=BACKEND_DIR, env=env, capture_output=True, text=True
    )


@pytest.mark.parametrize("secret", ["", "secret", "zmien_na_dlugi_losowy_ciag", "short-but-random-123"])
def test_weak_jwt_secret_refuses_to_start(secret):
    result = _import_auth_with_secret(secret)
    assert result.returncode != 0
    assert "jwt_secret" in result.stderr


def test_strong_jwt_secret_starts():
    assert _import_auth_with_secret("x" * 16 + "0123456789abcdef0123456789").returncode == 0


def test_gorka_requires_server_identity():
    with pytest.raises(ValueError):
        gorka._parse_user({"name": "Jan"}, "jan")
    with pytest.raises(ValueError):
        gorka._parse_user([], "jan")
    assert gorka._parse_user({"success": False, "id": 1}, "jan") is None
    assert gorka._parse_user({"user": {"id": 42, "name": "Jan"}}, "ktos-inny").id == "42"


# --- z bazą ---

def test_board_shows_only_approved(client, yt, new_voter, admin):
    yt.add_song(SONG, "Niesprawdzony tytuł")
    yt.add_song(SONG_2, "Zatwierdzony")
    pending_id = suggest(client, new_voter(), SONG).json()["suggestion"]["id"]
    approved_id = suggest(client, new_voter(), SONG_2).json()["suggestion"]["id"]
    client.post(f"/api/admin/suggestions/{approved_id}/approve", headers=admin)

    board = client.get("/api/board").json()["queue"]
    assert [item["id"] for item in board] == [approved_id]
    # Kolejka dla uczniów nadal pokazuje oczekujące, żeby można było na nie głosować.
    queue_ids = {q["id"] for q in client.get("/api/queue").json()["queue"]}
    assert queue_ids == {pending_id, approved_id}


def test_admin_login_failures_limited_per_username(client, main_module, admin):
    bad = {"username": "dj", "password": "zle-haslo"}
    for _ in range(main_module._LOGIN_FAIL_LIMIT):
        assert client.post("/api/login", json=bad).status_code == 401
    good = {"username": "dj", "password": "haslo123"}
    assert client.post("/api/login", json=good).status_code == 429
    # Inny login z tego samego IP nadal może się logować (atak na jedno konto nie blokuje szkoły).
    assert client.post("/api/login", json={"username": "inny", "password": "x"}).status_code == 401


def test_too_long_password_is_a_normal_failure(client, admin):
    # bcrypt 5 rzuca ValueError dla haseł > 72 bajtów; ma wyjść 401, a nie 500.
    for username in ("dj", "nie-ma-takiego"):
        res = client.post("/api/login", json={"username": username, "password": "a" * 100})
        assert res.status_code == 401


def test_successful_admin_logins_are_not_throttled_by_failures(client, admin):
    good = {"username": "dj", "password": "haslo123"}
    for _ in range(25):
        assert client.post("/api/login", json=good).status_code == 200


def test_gorka_failures_limited_per_username_across_tokens(client, main_module, new_voter, monkeypatch):
    monkeypatch.setattr(gorka, "enabled", lambda: True)
    monkeypatch.setattr(gorka, "verify", lambda u, p: None)
    attempt = {"username": "ofiara", "password": "zgaduje"}
    for _ in range(main_module._GORKA_FAIL_LIMIT):
        # Każda próba z nowym tokenem: limit per token tu nie pomaga.
        assert client.post("/api/gorka/login", json=attempt, headers=new_voter()).status_code == 400
    assert client.post("/api/gorka/login", json=attempt, headers=new_voter()).status_code == 429


def test_votes_limited_per_ip_even_with_many_tokens(client, main_module, yt, new_voter, monkeypatch):
    monkeypatch.setattr(main_module, "_RATE_LIMIT_IP_ACTIONS", 3)
    yt.add_song(SONG, "Piosenka")
    suggestion_id = suggest(client, new_voter()).json()["suggestion"]["id"]
    codes = [client.post(f"/api/suggestions/{suggestion_id}/vote", headers=new_voter()).status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def test_daily_limit_is_enforced_inside_insert(client, yt, new_voter, main_module):
    import store
    voter = store.create_voter()
    store.insert_suggestion(SONG, "A", None, 100, voter, daily_limit=1)
    with pytest.raises(store.DailyLimitReached):
        store.insert_suggestion(SONG_2, "B", None, 100, voter, daily_limit=1)


def test_double_approve_adds_to_playlist_once(client, yt, new_voter, admin):
    yt.add_song(SONG, "Piosenka")
    suggestion_id = suggest(client, new_voter()).json()["suggestion"]["id"]
    assert client.post(f"/api/admin/suggestions/{suggestion_id}/approve", headers=admin).status_code == 200
    assert client.post(f"/api/admin/suggestions/{suggestion_id}/approve", headers=admin).status_code == 409
    assert [t["videoId"] for t in yt.playlist] == [SONG]


def test_admin_token_requires_admin_type(client, admin):
    import auth
    exp = datetime.now(timezone.utc) + timedelta(hours=1)
    for claims in ({"sub": "dj", "exp": exp}, {"sub": "dj", "typ": "other", "exp": exp}):
        forged = jwt.encode(claims, auth.JWT_SECRET, algorithm="HS256")
        res = client.get("/api/admin/summary", headers={"Authorization": f"Bearer {forged}"})
        assert res.status_code == 401
    assert client.get("/api/admin/summary", headers=admin).status_code == 200


def test_docs_disabled_by_default(client):
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404


def test_rate_limiter_forgets_old_keys(client, main_module):
    old = time.time() - main_module._FAIL_WINDOW - 1
    main_module._rate_state[("vote", "voter:dawno")].append(old)
    main_module._last_sweep = 0
    main_module._check("vote", "voter:nowy", 10)
    assert ("vote", "voter:dawno") not in main_module._rate_state
