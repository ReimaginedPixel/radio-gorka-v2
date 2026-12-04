<p align="center">
  <img src="docs/images/logo.png" width="140" alt="Logo Radia Górka: neonowa płyta winylowa nad napisem RADIOGORKA">
</p>

<h1 align="center">Radio Górka</h1>

<p align="center">
  Uczniowie proponują utwory z YouTube Music i głosują na kolejkę, a DJ-e szkolnego radia decydują, co zagrać.<br>
  <sub>A song request and voting system for a school radio station (Vue 3 + FastAPI).</sub>
</p>

<p align="center">
  <a href="https://radiogorka.pl"><img src="https://img.shields.io/website?url=https%3A%2F%2Fradiogorka.pl&style=flat-square&label=radiogorka.pl" alt="Status strony radiogorka.pl"></a>
  <a href="frontend/package.json"><img src="https://img.shields.io/badge/Vue_3-4FC08D?style=flat-square&logo=vuedotjs&logoColor=white" alt="Vue 3"></a>
  <a href="backend/requirements.txt"><img src="https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI"></a>
  <a href="backend/schema.sql"><img src="https://img.shields.io/badge/MariaDB_/_MySQL-003545?style=flat-square&logo=mariadb&logoColor=white" alt="MariaDB / MySQL"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/ReimaginedPixel/radio-gorka-v2?style=flat-square" alt="Licencja MIT"></a>
  <a href="../../commits"><img src="https://img.shields.io/github/last-commit/ReimaginedPixel/radio-gorka-v2?style=flat-square" alt="Ostatni commit"></a>
</p>

<p align="center">
  <a href="https://radiogorka.pl"><b>Otwórz radiogorka.pl</b></a> ·
  <a href="#uruchom-lokalnie"><b>Uruchom lokalnie</b></a> ·
  <a href="CONTRIBUTING.md"><b>Dołącz do projektu</b></a>
</p>

<p align="center">
  <img src="docs/images/ekran.webp" width="800" alt="Ekran w pokoju radia: kod QR do strony, lista Top prośby z głosami, pasek Dziś zagrane prośby 2 / 3 i utwory zagrane dziś na prośbę">
</p>

## Jak to działa

1. Uczeń otwiera stronę na telefonie (albo skanuje kod QR z ekranu w pokoju radia), wyszukuje utwór i klika **Zaproponuj**. Jeśli ktoś już go zaproponował, kliknięcie dodaje głos zamiast duplikatu.
2. Wszyscy widzą **Kolejkę** posortowaną według głosów. Jedna przeglądarka (albo jedno konto) to jeden głos na utwór.
3. W zakładce **Moje prośby** uczeń widzi status: Czeka na DJ-a, Zatwierdzone, Zagrane albo Odrzucone (z powodem).
4. DJ w panelu `/admin-panel` ma **Inbox** posortowany według głosów. **Zatwierdź** dodaje utwór na playlistę YouTube, z której gra radio. **Odrzuć** ma gotowe powody, które widzi uczeń.
5. Ekran w pokoju (`/ekran`) pokazuje kod QR, utwory zatwierdzone przez DJ-a i licznik **Dziś zagrane prośby**.

Nic nie trafia na playlistę bez zgody DJ-a.

## Zrzuty ekranu

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/images/home-wyszukiwanie.webp" width="390" alt="Strona ucznia: licznik propozycji 2 / 3, wyniki wyszukiwania z przyciskami Zaproponuj i głosowaniem na utwór, który już jest w kolejce">
      <br><sub>Wyszukiwanie: nowy utwór można zaproponować, a na ten z kolejki tylko zagłosować</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/images/home-telefon.webp" width="250" alt="Kolejka na telefonie: sekcja Zatwierdzone, lecą wkrótce i ponumerowana lista Czekają na DJ-a z przyciskami głosowania">
      <br><sub>Kolejka na telefonie</sub>
    </td>
  </tr>
  <tr>
    <td align="center" colspan="2">
      <img src="docs/images/panel-inbox.webp" width="800" alt="Panel DJ-a, zakładka Inbox: prośby posortowane według głosów, przyciski Zatwierdź i Odrzuć, szybkie powody odrzucenia i zaznaczanie wielu próśb naraz">
      <br><sub>Panel DJ-a: Inbox z otwartym odrzucaniem (szybkie powody, własny powód, blokada utworu)</sub>
    </td>
  </tr>
</table>

Zrzuty pochodzą z prawdziwego frontendu z atrapą API. Dane (głosy, inicjały, godziny) są zmyślone.

## Funkcje

- Wyszukiwanie na YouTube Music i kolejka próśb z głosowaniem, bez duplikatów tego samego utworu.
- Dzienne limity propozycji osobno dla przeglądarki bez konta (domyślnie 3), konta (6) i komputera w pokoju radia (30). DJ zmienia je w zakładce **Ustawienia**.
- Blokada utworów dłuższych niż 8 minut i granych w ostatnich 7 dniach (obie wartości do zmiany w panelu).
- Panel DJ-a z zakładkami **Inbox**, **Do zagrania**, **Historia**, **Statystyki** i **Ustawienia**.
- Blocklista: utwór blokujesz przy odrzucaniu, wykonawcę w **Ustawienia**. Na spam jest przycisk **Zablokuj autora**.
- Przycisk **Prośby otwarte / zamknięte** na lekcje albo eventy.
- Ekran kioskowy `/ekran` z kodem QR, odświeżany co 10 sekund.
- Opcjonalnie: automatyczne oznaczanie zagranych na podstawie historii konta YouTube.
- Eksperymentalnie, domyślnie wyłączone: logowanie uczniów kontem Górka (patrz [niżej](#logowanie-przez-górkę-eksperymentalne)).

## Uruchom lokalnie

Potrzebujesz:

- Node.js 20.19+ albo 22.12+ (tego wymaga Vite 8, Node 18 nie zadziała),
- Python 3.11+ (tego wymaga FastAPI 0.165),
- MariaDB albo MySQL. Sprawdzone tylko na MariaDB 10.11. Schemat używa kolumny generowanej `STORED` z indeksem `UNIQUE`, które według dokumentacji obsługują MySQL 5.7+ i MariaDB 10.2+, ale na tych wersjach nikt tego nie testował.

Do pracy lokalnej nie potrzebujesz konta Google: wyszukiwanie, głosowanie i panel działają bez `browser.json`. Plik jest potrzebny dopiero do zatwierdzania (dodawanie na playlistę).

### 1. Baza danych

```bash
sudo mariadb
```
```sql
CREATE DATABASE radio_gorka CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'radio'@'localhost' IDENTIFIED BY 'wymysl_haslo';
GRANT ALL PRIVILEGES ON radio_gorka.* TO 'radio'@'localhost';
```

Tabele backend tworzy sam przy starcie (`backend/schema.sql`).

### 2. Backend

```bash
cd backend
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # Windows: copy .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

W `backend/.env` wpisz dane bazy (`username=radio`, `password=...`) i wklej wygenerowany ciąg jako `jwt_secret`. Potem:

```bash
python create_admin.py dj       # pyta o hasło
uvicorn main:app --port 8000 --reload
```

### 3. Frontend

W drugim terminalu:

```bash
cd frontend
npm ci
cp .env.example .env            # VITE_API_URL=http://localhost:8000/api
npm run dev
```

Otwórz http://localhost:5173 (strona ucznia), http://localhost:5173/admin-panel (zaloguj się jako `dj`) i http://localhost:5173/ekran.

Lokalny frontend zawsze ma rozmawiać z lokalnym backendem. Nie ustawiaj `VITE_API_URL` na serwer szkoły.

### Testy

Testy backendu potrzebują pustej bazy testowej (YouTube jest zastąpione atrapą). Bez `TEST_DB_NAME` są pomijane.

```bash
cd backend
pip install -r requirements-dev.txt
TEST_DB_NAME=radio_gorka_test TEST_DB_USER=radio TEST_DB_PASSWORD=wymysl_haslo pytest tests
```

Host i port bazy ustawisz przez `TEST_DB_HOST` i `TEST_DB_PORT`. Frontend nie ma testów: sprawdź go przez `npm run build`.

## Konfiguracja

Wszystkie zmienne backendu są w [`backend/.env.example`](backend/.env.example), z komentarzami. Najważniejsze:

| Zmienna | Do czego | Domyślnie |
|---------|----------|-----------|
| `domain`, `port`, `username`, `password`, `database` | Połączenie z MariaDB/MySQL | `localhost`, `3306` |
| `jwt_secret` | Podpis tokenów. Wymagany, min. 32 znaki, inaczej backend nie wystartuje | brak |
| `jwt_ttl_hours`, `voter_token_ttl_days` | Ważność sesji DJ-a i tokenu przeglądarki ucznia | `12`, `180` |
| `allowed_origins` | Adresy frontendu dla CORS, po przecinku | `http://localhost:5173` |
| `playlist_id` | Playlista YouTube na zatwierdzone prośby. Puste: **Zatwierdź** zwraca błąd | brak |
| `yt_auth_file` | Ścieżka do pliku poświadczeń YouTube Music | `browser.json` |
| `site_url` | Adres w kodzie QR na `/ekran`. Puste: adres, pod którym otwarto ekran | brak |
| `rate_limit`, `rate_limit_ip`, `rate_limit_ip_actions`, `session_rate_limit` | Limity zapytań na minutę | `30`, `300`, `600`, `120` |
| `login_*`, `gorka_*_limit*` | Limity prób logowania | patrz `.env.example` |
| `history_sync_interval` | Co ile sekund sprawdzać historię YouTube | `60` |
| `gorka_api_url`, `gorka_api_key`, `gorka_login_path` | Logowanie przez Górkę. Puste `gorka_api_url`: wyłączone | brak |
| `enable_docs` | `1` włącza Swagger UI pod `/docs`. Na produkcji zostaw `0` | `0` |

Frontend ma jedną zmienną: `VITE_API_URL` w `frontend/.env` ([`frontend/.env.example`](frontend/.env.example)).

### Playlista i browser.json

Zatwierdzanie dodaje utwór na playlistę przez konto Google zapisane w `browser.json`. Ten plik to nagłówki zalogowanej sesji z ciasteczkami, czyli pełny dostęp do konta, które ma playlistę.

1. Do testów załóż osobne konto Google i na nim pustą playlistę. Nigdy nie używaj playlisty ani konta radia.
2. Wygeneruj plik poleceniem `ytmusicapi browser` w katalogu `backend/` (instrukcja: [ytmusicapi, Browser authentication](https://ytmusicapi.readthedocs.io/en/stable/setup/browser.html)).
3. ID playlisty (z adresu, po `list=`) wpisz w `playlist_id`.

`browser.json` i `.env` są w `.gitignore`. Nie commituj ich, nie wysyłaj nikomu i nie wklejaj do issue. Kopie pod inną nazwą też trzymaj poza repo, a ścieżkę podaj w `yt_auth_file`.

### Logowanie przez Górkę (eksperymentalne)

Wyłączone, dopóki nie ustawisz `gorka_api_url`. To nie jest OIDC: uczeń wpisuje login i hasło Górki na stronie radia, a backend przekazuje je do `POST {gorka_api_url}{gorka_login_path}`. Format zapytania i odpowiedzi w [`backend/gorka.py`](backend/gorka.py) jest założeniem, nie był sprawdzony z prawdziwym API. Zanim to włączysz, porównaj `_request_login` i `_parse_user` z [dokumentacją Górka API](https://gorkaapi.pl/docs).

### Komputer w pokoju radia

Na komputerze w pokoju zaloguj się raz do panelu i w zakładce **Ustawienia** kliknij **Oznacz jako stanowisko w pokoju**. Ta przeglądarka dostaje wyższy limit, bo korzysta z niej wiele osób, a uczeń zalogowany tam przez Górkę jest wylogowywany po 3 minutach bezczynności. Na telewizorze otwórz `/ekran` i włącz pełny ekran (F11).

### Wdrożenie

Na produkcji uruchom backend bez `--reload`. Za reverse proxy dodaj `--proxy-headers` i adres proxy, inaczej limity zapytań widzą wszystkich jako jedno IP i jedna osoba może zablokować logowanie całej szkole:

```bash
uvicorn main:app --host 127.0.0.1 --port 8000 --proxy-headers --forwarded-allow-ips=<IP proxy>
```

Nie używaj `--forwarded-allow-ips='*'`, gdy port backendu jest dostępny z internetu. Frontend zbuduj z `VITE_API_URL` ustawionym na adres twojego API (`npm run build`, wynik w `frontend/dist/`).

## Technologie

| Warstwa | Technologie |
|---------|-------------|
| Frontend | Vue 3, Vue Router, Vite 8, Tailwind CSS 4, axios, qrcode |
| Backend | FastAPI, uvicorn, ytmusicapi, PyMySQL, httpx |
| Baza danych | MariaDB / MySQL |
| Autoryzacja | JWT (PyJWT), bcrypt dla haseł DJ-ów, anonimowy token przeglądarki ucznia |
| Testy | pytest na prawdziwej bazie testowej |

## Struktura

```
backend/
├── main.py           # Aplikacja FastAPI i wszystkie endpointy
├── store.py          # Zapytania do bazy: prośby, głosy, ustawienia, blocklista
├── db.py, schema.sql # Połączenie z bazą i schemat (tworzony przy starcie)
├── auth.py           # JWT dla DJ-ów i tokeny przeglądarki ucznia
├── ytm.py            # Klient YouTube Music
├── gorka.py          # Eksperymentalne logowanie przez Górka API
├── create_admin.py   # Dodawanie konta DJ-a
└── tests/            # pytest
frontend/src/
├── api.js            # axios, sesja przeglądarki ucznia
├── router.js         # /, /admin-panel, /ekran, 404
├── components/       # SongRow, VoteButton, StatusChip, GoalMeter, GitHubButton
└── page/             # Home.vue, AdminPanel.vue, admin/*Tab.vue, Screen.vue, 404.vue
docs/
├── images/           # Logo i zrzuty do README
└── archive/          # Stare notatki: migracja z poprzedniej wersji, dawne pomysły
```

### Statusy prośby

```mermaid
stateDiagram-v2
    [*] --> pending: uczeń proponuje
    pending --> approved: Zatwierdź (dodaje na playlistę)
    pending --> rejected: Odrzuć / Zablokuj autora
    approved --> rejected: Odrzuć (usuwa z playlisty)
    pending --> played: Zagrane
    approved --> played: Zagrane / historia YouTube
    rejected --> pending: Przywróć do kolejki
    played --> pending: Przywróć do kolejki
```

Tożsamość ucznia: przy pierwszej wizycie przeglądarka dostaje anonimowy token (`POST /api/session`) i wysyła go w nagłówku `X-Voter-Token`. Token ucznia nigdy nie działa jako token DJ-a.

### API

Endpointy `/api/admin/*` i `/api/clear-playlist` wymagają `Authorization: Bearer {jwt}`. Endpointy ucznia wymagają `X-Voter-Token`. Pełny opis dostaniesz lokalnie pod http://localhost:8000/docs po ustawieniu `enable_docs=1`.

| Metoda | Endpoint | Opis |
|--------|----------|------|
| POST | `/api/session` | Nowa anonimowa sesja przeglądarki |
| GET | `/api/me` | Moje prośby, pozostały limit, konto |
| GET | `/api/search?query=` | Wyszukaj utwory (ze stanem: nowy, w kolejce, grany niedawno...) |
| POST | `/api/suggestions` | Zaproponuj `{videoId}` albo zagłosuj, jeśli utwór już jest w kolejce |
| POST / DELETE | `/api/suggestions/{id}/vote` | Zagłosuj / cofnij głos |
| GET | `/api/queue` | Kolejka posortowana według głosów |
| GET | `/api/board` | Dane dla `/ekran` (tylko zatwierdzone prośby) |
| POST | `/api/gorka/login` | Logowanie przez Górkę (eksperymentalne) |
| POST | `/api/login` | Logowanie DJ-a |
| GET | `/api/admin/summary` | Liczniki i cel dnia |
| GET | `/api/admin/suggestions?status=` | Prośby: `pending`, `approved`, `played`, `rejected` |
| POST | `/api/admin/suggestions/{id}/approve` | Zatwierdź (dodaje na playlistę) |
| POST | `/api/admin/suggestions/{id}/reject` | Odrzuć `{reason, block}` |
| POST | `/api/admin/suggestions/{id}/played` | Oznacz jako zagrane |
| POST | `/api/admin/suggestions/{id}/requeue` | Przywróć do kolejki |
| POST | `/api/admin/suggestions/{id}/ban-submitter` | Zablokuj autora |
| GET / PUT | `/api/admin/settings` | Ustawienia: limity, cel dnia, prośby otwarte |
| GET / POST | `/api/admin/blocklist` | Blocklista: lista, dodanie |
| DELETE | `/api/admin/blocklist/{id}` | Usuń wpis z blocklisty |
| POST | `/api/admin/station` | Oznacz przeglądarkę jako stanowisko w pokoju |
| GET | `/api/admin/stats` | Statystyki |
| POST | `/api/admin/sync-history` | Oznacz zagrane na podstawie historii YouTube |
| DELETE | `/api/clear-playlist` | Wyczyść playlistę YouTube |

## Znane ograniczenia

- Tryb anonimowy nie daje twardych gwarancji. Po wyczyszczeniu danych strony przeglądarka dostaje nowy token, więc blokadę autora i zasadę „jeden głos na przeglądarkę” da się obejść. Limity per IP to utrudniają. Jeśli szkoła potrzebuje skutecznych blokad, potrzebne jest działające logowanie kontem i `max_per_day_anon` ustawione na 0.
- Limity zapytań są trzymane w pamięci procesu. Restart je zeruje, a kilka workerów uvicorna ma osobne liczniki.
- `/ekran` pokazuje tylko prośby zatwierdzone przez DJ-a, bo tytuł i wykonawcę na YouTube wpisuje autor filmu.

Błędy bezpieczeństwa zgłaszaj prywatnie, według [SECURITY.md](SECURITY.md).

## Status projektu

Aktywny (grudzień 2026) · utrzymywany przez [Górka Dev](https://github.com/Gorka-Dev-Szkola-im-ks-prof-Tischnera),
uczniów technikum w Szkole im. ks. prof. Tischnera w Rabce-Zdroju.
Autor pierwszej wersji: [ReimaginedPixel](https://github.com/ReimaginedPixel).

Projekt należy do szkoły, nie do jednej osoby. Jeśli kończysz szkołę, przekaż dostęp do serwera, bazy, konta YouTube z playlistą i sekretów następnej osobie z Górka Dev i dopisz ją niżej. Gdzie co stoi, zapisujcie w wewnętrznych notatkach organizacji, nigdy w tym repo.

Opiekunowie: [ReimaginedPixel](https://github.com/ReimaginedPixel) (od 2026)

## Kontrybucja

1. Zgłoś błąd albo pomysł w [Issues](../../issues).
2. Zrób fork, gałąź `fix/krotki-opis` albo `feat/krotki-opis`, a potem Pull Request do `master`.
3. Opisz w PR, co zmieniasz, i dodaj zrzut ekranu przy zmianach w UI.

Szczegóły (konfiguracja, styl kodu, testy) są w [CONTRIBUTING.md](CONTRIBUTING.md). Chcesz dołączyć do Górka Dev? Otwórz Issue z etykietą `dołączam`.

## Licencja

[MIT](LICENSE), ReimaginedPixel i współtwórcy 2026.
