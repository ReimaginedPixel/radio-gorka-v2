# Jak pomóc przy Radiu Górka

Projekt utrzymują uczniowie z [Górka Dev](https://github.com/Gorka-Dev-Szkola-im-ks-prof-Tischnera). Każda poprawka się przyda, także literówka w README.

## Zanim zaczniesz

- Pracuj tylko na swojej lokalnej kopii: własna baza, własne konto DJ-a, własna testowa playlista na osobnym koncie Google.
- Nigdy nie ustawiaj `VITE_API_URL` na serwer szkoły i nie używaj playlisty ani konta YouTube radia. Z tego serwera korzystają prawdziwi uczniowie.
- Nie commituj `.env`, `browser.json`, zrzutów bazy ani logów. Są w `.gitignore`, ale `git status` sprawdź i tak.
- Większą zmianę opisz najpierw w Issue, żeby nikt nie robił tego samego dwa razy.

## Uruchomienie

Pełna instrukcja jest w [README, sekcja Uruchom lokalnie](README.md#uruchom-lokalnie). W skrócie:

```bash
# backend (po założeniu bazy radio_gorka i użytkownika)
cd backend
python3 -m venv venv && source venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env              # uzupełnij bazę i jwt_secret
python create_admin.py dj
uvicorn main:app --port 8000 --reload

# frontend, w drugim terminalu
cd frontend
npm ci
cp .env.example .env              # VITE_API_URL=http://localhost:8000/api
npm run dev
```

## Gałęzie i Pull Requesty

1. Zrób fork (albo gałąź, jeśli jesteś w Górka Dev) od `master`.
2. Nazwij gałąź `fix/krotki-opis`, `feat/krotki-opis` albo `docs/krotki-opis`.
3. Jeden PR to jedna sprawa. Commity piszemy krótko, z prefiksem: `fix:`, `feat:`, `docs:`, `refactor:`, `chore:`, `security:`.
4. Przed wysłaniem uruchom testy backendu i `npm run build`.
5. W opisie PR napisz, co zmieniasz i jak to sprawdziłeś. Przy zmianach w UI dodaj zrzut ekranu.

## Styl kodu

W repo nie ma jeszcze lintera, więc trzymaj się stylu plików, które zmieniasz:

- Vue/JS: 2 spacje, apostrofy, bez średników, `<script setup>`.
- Python: 4 spacje, cudzysłowy, nazwy w `snake_case`.
- Komentarze i teksty widoczne dla użytkownika piszemy po polsku. Nazwy zmiennych i funkcji po angielsku.
- Teksty w interfejsie muszą działać na ekranie telefonu (sprawdź szerokość 390 px).

## Testy

```bash
cd backend
TEST_DB_NAME=radio_gorka_test TEST_DB_USER=radio TEST_DB_PASSWORD=haslo pytest tests
```

Baza testowa musi być osobna i pusta: testy czyszczą jej tabele. Host i port ustawisz przez `TEST_DB_HOST` i `TEST_DB_PORT`. YouTube jest w testach zastąpione atrapą, więc nie potrzebujesz `browser.json`. Nowy endpoint albo poprawka błędu w backendzie powinny mieć test w `backend/tests/`.

## Typowe zmiany

**Nowy endpoint.** Dopisz go w `backend/main.py`, zapytania SQL w `backend/store.py`. Endpoint DJ-a daj pod `/api/admin/` z `Depends(require_auth)`. Jeśli dodajesz endpoint poza `/api/admin`, który nie potrzebuje sesji ucznia, dopisz go do wyrażenia `NO_VOTER` w `frontend/src/api.js`.

**Nowe ustawienie w panelu.** Dodaj wartość domyślną do `DEFAULT_SETTINGS` (i zakres do `SETTING_LIMITS`, jeśli to liczba) w `store.py`, pole do `SettingsIn` w `main.py` i kontrolkę w `frontend/src/page/admin/SettingsTab.vue`.

**Zmiana bazy.** `backend/schema.sql` ma same `CREATE TABLE IF NOT EXISTS`, więc nowa kolumna dopisana do istniejącej tabeli nie pojawi się na działającym serwerze. W PR podaj też polecenie `ALTER TABLE` dla istniejącej bazy.

**Nowy status prośby albo przejście.** Dozwolone przejścia opisuje docstring `transition()` w `store.py` i diagram w README. Zmień oba.

**Nowa zakładka panelu.** Komponent w `frontend/src/page/admin/`, wpis w `tabs` w `AdminPanel.vue`.

## Bezpieczeństwo

Luk nie zgłaszaj w publicznym Issue. Instrukcja jest w [SECURITY.md](SECURITY.md).
