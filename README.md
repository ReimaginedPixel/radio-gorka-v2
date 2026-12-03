# Radio Górka

System próśb muzycznych dla szkolnego radia. Uczniowie proponują utwory z YouTube Music i głosują na kolejkę, a DJ-e w panelu widzą prośby posortowane według głosów i sami decydują, co zagrać.

![Vue 3 + FastAPI](https://img.shields.io/badge/stack-Vue3%20%2B%20FastAPI-blue)
![License](https://img.shields.io/badge/license-MIT-green)

## Demo

**Strona główna:** [radiogorka.pl](https://radiogorka.pl)

## Jak to działa

1. **Uczeń** (telefon albo komputer w pokoju radia) wyszukuje utwór i klika **Zaproponuj**. Jeśli ktoś już go zaproponował, kliknięcie dodaje głos zamiast duplikatu.
2. Wszyscy widzą **Kolejkę** posortowaną według głosów i mogą głosować (jeden głos na utwór na przeglądarkę albo konto).
3. W zakładce **Moje prośby** uczeń widzi status: Czeka na DJ-a, Zatwierdzone, Zagrane albo Odrzucone (z powodem).
4. **DJ** w panelu ma **Inbox** posortowany według głosów: Zatwierdź (utwór trafia na playlistę YouTube, z której gra radio), Odrzuć (szybkie powody), a potem **Zagrane**.
5. **Ekran w pokoju** (`/ekran`) pokazuje kod QR do strony, top prośby zatwierdzone przez DJ-a, co dziś zagrano na prośbę i licznik dziennego celu.

DJ-e mają pełną kontrolę: nic nie trafia na playlistę bez ich zgody. Dzienny cel („Dziś zagrane prośby: 2 / 3”) jest widoczny dla wszystkich, więc łatwo zobaczyć, że prośby naprawdę lecą.

## Funkcje

- Wyszukiwanie utworów na YouTube Music
- Kolejka próśb z głosowaniem i blokadą duplikatów
- Statusy próśb widoczne dla ucznia (z powodem odrzucenia)
- Dzienne limity propozycji: bez konta, z kontem Górka i dla komputera w pokoju
- Blokada ponownej prośby o utwór grany w ostatnich dniach
- Panel DJ-a: Inbox, Do zagrania, Historia, Statystyki, Ustawienia
- Blocklista utworów i wykonawców, blokowanie spamerów
- Ekran kioskowy z kodem QR dla komputera w pokoju radia
- Opcjonalne logowanie uczniów przez Górka API
- Opcjonalne automatyczne oznaczanie zagranych na podstawie historii YouTube
- Responsywny neonowy interfejs

## Technologie

| Warstwa | Technologie |
|---------|-------------|
| Frontend | Vue 3, Vite, Tailwind CSS, qrcode |
| Backend | FastAPI, ytmusicapi |
| Baza danych | MySQL / MariaDB |
| Autoryzacja | JWT, bcrypt |

## Wymagania

- Node.js 20.19+ albo 22.12+ (wymaga tego Vite 8)
- Python 3.10+
- MySQL 5.7+ albo MariaDB 10.2+

---

## Backend

```
backend/
├── main.py            # Aplikacja FastAPI i wszystkie endpointy
├── store.py           # Zapytania do bazy: prośby, głosy, ustawienia, blocklista
├── db.py              # Połączenie z MySQL i tworzenie tabel przy starcie
├── schema.sql         # Schemat bazy (CREATE TABLE IF NOT EXISTS)
├── auth.py            # Logowanie adminów i tokeny JWT (admin i przeglądarka ucznia)
├── ytm.py             # Klient YouTube Music (ytmusicapi)
├── gorka.py           # Opcjonalne logowanie uczniów przez Górka API
├── create_admin.py    # Dodawanie konta administratora
├── tests/             # Testy pytest (wymagają testowej bazy)
├── browser.json       # Poświadczenia YouTube Music (nie w repo)
├── requirements.txt   # Zależności aplikacji
└── requirements-dev.txt  # + pytest do testów
```

**Tożsamość ucznia.** Przy pierwszej wizycie przeglądarka dostaje anonimowy token (`POST /api/session`), wysyłany potem w nagłówku `X-Voter-Token`. Jedna przeglądarka to jeden głos na utwór. Token ucznia nigdy nie działa jako token admina.

**Komputer w pokoju.** W panelu, w zakładce Ustawienia, oznacz przeglądarkę na komputerze w pokoju jako **stanowisko**. Dostaje wyższy limit, bo korzysta z niej wiele osób, a uczeń zalogowany tam przez Górkę jest automatycznie wylogowywany po 3 minutach bezczynności.

**Logowanie przez Górkę.** Wyłączone, dopóki nie ustawisz `gorka_api_url`. Konto daje wyższy dzienny limit i te same głosy na każdym urządzeniu. Adapter w `gorka.py` zakłada `POST {gorka_api_url}/login` z `username` i `password`. Sprawdź go z [dokumentacją Górka API](https://gorkaapi.pl/docs) i popraw `_request_login` / `_parse_user`, jeśli API wygląda inaczej.

### browser.json

Plik poświadczeń do logowania w YouTube Music API (ytmusicapi). Pozyskuje się go z DevTools przeglądarki (nagłówki zapytania do music.youtube.com).

---

## Frontend

```
frontend/src/
├── main.js              # Entry point aplikacji Vue
├── App.vue              # Tylko RouterView
├── router.js            # Trasy: /, /admin-panel, /ekran, 404
├── api.js               # Axios + sesja przeglądarki ucznia
├── format.js            # Formatowanie czasu, odmiana „głos/głosy/głosów”, odświeżanie
├── style.css            # Tailwind + neonowe efekty
├── components/          # SongRow, VoteButton, StatusChip, GoalMeter, GitHubButton
└── page/
    ├── Home.vue         # Wyszukiwarka, kolejka, moje prośby, zagrane dziś
    ├── AdminPanel.vue   # Logowanie i panel DJ-a
    ├── admin/           # Zakładki panelu: Inbox, Do zagrania, Historia, Statystyki, Ustawienia
    ├── Screen.vue       # Ekran kioskowy dla pokoju radia
    └── 404.vue
```

---

## Konfiguracja

### Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate  # Linux/Mac
# lub: venv\Scripts\Activate  # Windows
pip install -r requirements.txt
```

Konfiguracja jest w `backend/.env`. Skopiuj szablon i uzupełnij go:
```bash
cp .env.example .env
```
Wszystkie zmienne są opisane w [`backend/.env.example`](backend/.env.example). Najważniejsze:

- `domain`, `username`, `password`, `database`, `port`: połączenie z MySQL/MariaDB.
- `jwt_secret`: wymagany, co najmniej 32 losowe znaki. Backend nie wystartuje z pustym ani słabym sekretem. Wygeneruj go tak:
  ```bash
  python -c "import secrets; print(secrets.token_urlsafe(48))"
  ```
- `playlist_id` i `yt_auth_file`: playlista YouTube i plik z poświadczeniami do niej (domyślnie `browser.json`). Bez `playlist_id` wyszukiwanie i głosowanie działają, ale zatwierdzanie zwraca błąd. Do testów załóż własną playlistę na osobnym koncie Google, nigdy nie używaj playlisty radia.
- `allowed_origins`, `site_url`: adresy frontendu. Puste `site_url` oznacza, że kod QR na `/ekran` wskazuje adres, pod którym otwarto ekran.
- `gorka_api_url`, `gorka_api_key`, `gorka_login_path`: logowanie przez Górkę (puste = wyłączone).
- `enable_docs=1` włącza interaktywną dokumentację API pod `/docs`. Na produkcji zostaw `0`.

Nigdy nie commituj `.env`, `browser.json` ani innych plików z hasłami. Są w `.gitignore`, ale kopie o innych nazwach też trzymaj poza repo.

Tabele tworzą się same przy starcie. Pierwsze konto administratora:
```bash
python create_admin.py dj
```

Uruchomienie lokalnie (z automatycznym przeładowaniem):
```bash
uvicorn main:app --port 8000 --reload
```

Na produkcji bez `--reload`. Jeśli backend stoi za reverse proxy (np. subdomeną wykr.es), uruchom go z `--proxy-headers` i adresem proxy w `--forwarded-allow-ips`. Bez tego limity zapytań widzą wszystkich jako jedno IP proxy, więc jedna osoba może zablokować logowanie i nowe sesje wszystkim:
```bash
uvicorn main:app --host 127.0.0.1 --port 8000 --proxy-headers --forwarded-allow-ips=<IP proxy>
```
Nie używaj `--forwarded-allow-ips='*'`, jeśli port backendu jest dostępny bezpośrednio z internetu: wtedy każdy może podać fałszywe IP w nagłówku `X-Forwarded-For`.

### Testy

Testy potrzebują pustej bazy MySQL/MariaDB (YouTube jest zastąpione atrapą):
```bash
pip install -r requirements-dev.txt
TEST_DB_NAME=radio_gorka_test TEST_DB_USER=user TEST_DB_PASSWORD=haslo pytest tests
```
Bez `TEST_DB_NAME` testy są pomijane.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Build produkcyjny:
```bash
npm run build
```

Adres API ustawiasz w `frontend/.env`:
```bash
cp .env.example .env
```
```env
VITE_API_URL=http://localhost:8000/api
```
Przy buildzie produkcyjnym ustaw `VITE_API_URL` na adres swojego backendu.

### Ekran w pokoju radia

Na komputerze albo telewizorze w pokoju otwórz `https://radiogorka.pl/ekran` i włącz pełny ekran (F11). Strona odświeża się sama co 10 sekund. Na tym samym komputerze zaloguj się raz do panelu i oznacz przeglądarkę jako stanowisko.

---

## API

Endpointy `/api/admin/*` i `/api/clear-playlist` wymagają nagłówka `Authorization: Bearer {jwt}`.
Endpointy ucznia wymagają nagłówka `X-Voter-Token: {token z /api/session}`.

| Metoda | Endpoint | Opis |
|--------|----------|------|
| POST | `/api/session` | Nowa anonimowa sesja przeglądarki |
| GET | `/api/me` | Moje prośby, pozostały limit, konto |
| GET | `/api/search?query={fraza}` | Wyszukaj utwory (ze stanem: nowy, w kolejce, grany niedawno...) |
| POST | `/api/suggestions` | Zaproponuj utwór `{videoId}` (albo zagłosuj, jeśli już jest w kolejce) |
| POST / DELETE | `/api/suggestions/{id}/vote` | Zagłosuj / cofnij głos |
| GET | `/api/queue` | Kolejka posortowana według głosów |
| GET | `/api/board` | Dane dla ekranu w pokoju |
| POST | `/api/gorka/login` | Logowanie przez Górka API |
| POST | `/api/login` | Logowanie admina |
| GET | `/api/admin/summary` | Liczniki i cel dnia |
| GET | `/api/admin/suggestions?status=` | Prośby: pending, approved, played, rejected |
| POST | `/api/admin/suggestions/{id}/approve` | Zatwierdź (dodaje do playlisty YouTube) |
| POST | `/api/admin/suggestions/{id}/reject` | Odrzuć `{reason, block}` |
| POST | `/api/admin/suggestions/{id}/played` | Oznacz jako zagrane |
| POST | `/api/admin/suggestions/{id}/requeue` | Przywróć do kolejki |
| POST | `/api/admin/suggestions/{id}/ban-submitter` | Zablokuj autora |
| GET / PUT | `/api/admin/settings` | Ustawienia (limity, cel dnia, prośby otwarte...) |
| GET / POST | `/api/admin/blocklist` | Blocklista utworów i wykonawców: lista, dodanie |
| DELETE | `/api/admin/blocklist/{id}` | Usuń wpis z blocklisty |
| POST | `/api/admin/station` | Oznacz przeglądarkę jako stanowisko w pokoju |
| GET | `/api/admin/stats` | Statystyki |
| POST | `/api/admin/sync-history` | Oznacz zagrane na podstawie historii YouTube |
| DELETE | `/api/clear-playlist` | Wyczyść playlistę YouTube |

Dokumentacja interaktywna jest pod `/docs`, gdy w `.env` ustawisz `enable_docs=1` (np. lokalnie: http://localhost:8000/docs).

---

## Bezpieczeństwo i moderacja

- **Ekran w pokoju** (`/api/board`) pokazuje tylko utwory zatwierdzone przez DJ-a. Tytuł i wykonawcę wpisuje autor filmu na YouTube, więc niesprawdzona prośba mogłaby wyświetlić na telewizorze dowolny tekst.
- **Tryb anonimowy** nie daje twardych gwarancji. Nową sesję przeglądarki może założyć każdy, więc blokada autora i „jeden głos na przeglądarkę” da się obejść, czyszcząc dane strony. Limity per IP to utrudniają, ale nie wykluczają. Jeśli szkoła potrzebuje skutecznych blokad, włącz logowanie przez Górkę i ustaw `max_per_day_anon` na 0 w panelu.
- **Logowanie DJ-ów i przez Górkę** ma limit nieudanych prób na login (domyślnie w oknie 15 minut), niezależny od tokenu przeglądarki. Udane logowania nie są liczone.
- **Limity zapytań** są trzymane w pamięci procesu. Restart je zeruje, a kilka workerów uvicorna ma osobne liczniki.

Błąd bezpieczeństwa zgłaszaj prywatnie do opiekunów repozytorium, a nie w publicznym issue.

---

## Archiwum

Stare notatki (przejście z poprzedniej wersji, dawna lista pomysłów) są w [`docs/archive/`](docs/archive/).

---

MIT License, Radio Górka 2026
