# Bezpieczeństwo

Radio Górka działa na prawdziwym serwerze szkoły i przechowuje dane uczniów (prośby, głosy, a przy logowaniu przez Górkę imię i klasę). Dlatego luki zgłaszaj prywatnie.

## Jak zgłosić lukę

1. Wejdź w zakładkę **Security** tego repozytorium i kliknij **Report a vulnerability** (prywatne zgłoszenie przez GitHub Security Advisories).
2. Opisz, co da się zrobić, krok po kroku, i której wersji (commita) to dotyczy.

Nie zakładaj publicznego Issue ani PR z opisem luki, dopóki poprawka nie trafi na serwer. Opiekunowie z [Górka Dev](https://github.com/Gorka-Dev-Szkola-im-ks-prof-Tischnera) odpowiedzą w zgłoszeniu.

## Zasady testowania

- Testuj na własnej, lokalnej instancji (instrukcja w [README](README.md#uruchom-lokalnie)), nie na radiogorka.pl ani na API szkoły.
- Nie próbuj logować się na cudze konta, nie zalewaj serwera zapytaniami i nie pobieraj danych uczniów.
- Jeśli przypadkiem trafisz na cudze dane, nie zapisuj ich i napisz o tym w zgłoszeniu.

## Co nas interesuje

- obejście logowania DJ-a albo użycie tokenu ucznia jako tokenu DJ-a,
- dostęp do pliku `browser.json`, `.env` albo innych sekretów,
- wstrzyknięcie SQL albo HTML (np. przez tytuł utworu z YouTube),
- sposoby na ominięcie limitów, które działają mimo limitów per IP.

Znane ograniczenia trybu anonimowego (nowa sesja po wyczyszczeniu danych przeglądarki) są opisane w README w sekcji „Znane ograniczenia” i nie wymagają zgłoszenia.
