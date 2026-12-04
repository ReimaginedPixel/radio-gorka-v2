import jwt
import bcrypt
import os
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv

from db import get_connection

load_dotenv()

_GENERATE_HINT = 'python -c "import secrets; print(secrets.token_urlsafe(48))"'
# Wartości z README/przykładów i starej historii repo. Każdy, kto czyta publiczne repo,
# może nimi podpisać token admina, więc z takim sekretem backend nie wystartuje.
_KNOWN_WEAK_SECRETS = {"zmien_na_dlugi_losowy_ciag", "secret", "changeme", "zmien_mnie", "jwt_secret"}
_MIN_SECRET_LENGTH = 32

JWT_SECRET = os.getenv("jwt_secret")
if not JWT_SECRET:
    raise RuntimeError(
        f"Missing 'jwt_secret' environment variable. Generate one with: {_GENERATE_HINT}"
    )
# Tokeny głosujących dostaje każdy anonimowy gość, więc krótki sekret da się złamać offline
# (znane pary treść + podpis HS256) i podrobić token DJ-a.
if len(JWT_SECRET) < _MIN_SECRET_LENGTH or JWT_SECRET.strip().lower() in _KNOWN_WEAK_SECRETS:
    raise RuntimeError(
        f"'jwt_secret' is too weak (min {_MIN_SECRET_LENGTH} random characters). "
        f"Generate one with: {_GENERATE_HINT}"
    )

# Dwa rodzaje tokenów, oba podpisane tym samym jwt_secret i rozróżniane polem "typ":
# - typ=admin: token DJ-a z login(), krótki (jwt_ttl_hours), sub = login z tabeli users.
#   auth() przy KAŻDYM zapytaniu sprawdza, czy konto nadal istnieje, więc usunięcie DJ-a z bazy
#   odbiera mu dostęp od razu, bez czekania na wygaśnięcie tokenu.
# - typ=voter: anonimowa tożsamość przeglądarki ucznia z POST /api/session (albo konta Górki),
#   długa (voter_token_ttl_days), sub = voters.id. Dostaje ją każdy gość, więc nie może dawać
#   żadnych uprawnień poza głosowaniem i proponowaniem.
JWT_ALGORITHM = "HS256"
TOKEN_TTL_HOURS = int(os.getenv("jwt_ttl_hours", 12))
VOTER_TOKEN_TTL_DAYS = int(os.getenv("voter_token_ttl_days", 180))

# Hash porównywany, gdy loginu nie ma w bazie, żeby czas odpowiedzi nie zdradzał,
# które loginy DJ-ów istnieją (bcrypt trwa ok. 200 ms, brak konta byłby natychmiastowy).
_DUMMY_HASH = bcrypt.hashpw(b"radio-gorka-dummy-password", bcrypt.gensalt())


def login(username, password):
    password_bytes = password.encode("utf-8")
    # bcrypt 5 rzuca ValueError dla haseł dłuższych niż 72 bajty (byłby błąd 500 zamiast 401).
    # Takie hasło i tak nie mogło zostać zapisane przez create_admin.py, więc to zwykła porażka.
    if len(password_bytes) > 72:
        return False
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT password FROM users WHERE username = %s", (username,))
        user = cursor.fetchone()
        if user is None:
            bcrypt.checkpw(password_bytes, _DUMMY_HASH)
            return False
        hashed = user[0].encode("utf-8") if isinstance(user[0], str) else user[0]
        if bcrypt.checkpw(password_bytes, hashed):
            return jwt.encode(
                {
                    "sub": username,
                    "typ": "admin",
                    "exp": datetime.now(timezone.utc) + timedelta(hours=TOKEN_TTL_HOURS),
                },
                JWT_SECRET,
                algorithm=JWT_ALGORITHM,
            )
        return False
    finally:
        conn.close()


def auth(token):
    try:
        data = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except Exception:
        return None

    # Tokeny głosujących są podpisane tym samym sekretem, więc nigdy nie mogą przejść jako admin.
    # Sprawdzamy typ pozytywnie: przechodzi tylko to, co wystawił login().
    if data.get("typ") != "admin":
        return None

    username = data.get("sub")
    if not username:
        return None

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT 1 FROM users WHERE username = %s", (username,))
        if cursor.fetchone() is None:
            return None
        return username
    finally:
        conn.close()


def create_voter_token(voter_id):
    return jwt.encode(
        {
            "sub": voter_id,
            "typ": "voter",
            "exp": datetime.now(timezone.utc) + timedelta(days=VOTER_TOKEN_TTL_DAYS),
        },
        JWT_SECRET,
        algorithm=JWT_ALGORITHM,
    )


def decode_voter_token(token):
    try:
        data = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except Exception:
        return None
    if data.get("typ") != "voter":
        return None
    return data.get("sub")
