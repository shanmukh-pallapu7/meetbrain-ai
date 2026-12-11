import hashlib
import hmac
import secrets
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path


SESSION_DURATION = timedelta(days=7)
DEMO_SESSION_DURATION = timedelta(hours=12)
LAUNCH_TOKEN_DURATION = timedelta(seconds=60)
LOGIN_WINDOW = timedelta(minutes=15)
MAX_LOGIN_ATTEMPTS = 10
SCRYPT_N = 2**14
SCRYPT_R = 8
SCRYPT_P = 1
DUMMY_PASSWORD_HASH = hashlib.scrypt(
    b"not-a-real-password",
    salt=b"meetbrain-auth",
    n=SCRYPT_N,
    r=SCRYPT_R,
    p=SCRYPT_P,
).hex()


class DuplicateEmailError(Exception):
    pass


class RateLimitError(Exception):
    pass


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class AuthService:
    def __init__(self, path: str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self):
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 10000")
        return connection

    def _init_db(self):
        with self._connect() as db:
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS user_accounts (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    password_hash TEXT NOT NULL,
                    organization_id TEXT NOT NULL,
                    is_demo INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS auth_sessions (
                    token_hash TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(user_id) REFERENCES user_accounts(id) ON DELETE CASCADE
                );
                CREATE INDEX IF NOT EXISTS idx_auth_sessions_expiry
                    ON auth_sessions(expires_at);
                CREATE TABLE IF NOT EXISTS auth_attempts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    email_key TEXT NOT NULL,
                    attempted_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_auth_attempts_email_time
                    ON auth_attempts(email_key, attempted_at);
                CREATE TABLE IF NOT EXISTS auth_launch_tokens (
                    token_hash TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(user_id) REFERENCES user_accounts(id) ON DELETE CASCADE
                );
                """
            )

    @staticmethod
    def _hash_password(password: str, salt: bytes | None = None) -> str:
        salt = salt or secrets.token_bytes(16)
        digest = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=SCRYPT_N,
            r=SCRYPT_R,
            p=SCRYPT_P,
        )
        return f"{salt.hex()}:{digest.hex()}"

    @staticmethod
    def _verify_password(password: str, encoded_hash: str) -> bool:
        try:
            salt_hex, digest_hex = encoded_hash.split(":", maxsplit=1)
            salt = bytes.fromhex(salt_hex)
            expected = bytes.fromhex(digest_hex)
            actual = hashlib.scrypt(
                password.encode("utf-8"),
                salt=salt,
                n=SCRYPT_N,
                r=SCRYPT_R,
                p=SCRYPT_P,
            )
        except (ValueError, TypeError):
            return False
        return hmac.compare_digest(actual, expected)

    @staticmethod
    def _user_payload(row: sqlite3.Row) -> dict:
        return {
            "id": row["id"],
            "name": row["name"],
            "email": row["email"],
            "organization_id": row["organization_id"],
            "is_demo": bool(row["is_demo"]),
        }

    @staticmethod
    def _issue_session(db: sqlite3.Connection, user_id: str, duration: timedelta) -> tuple[str, datetime]:
        token = secrets.token_urlsafe(32)
        now = utc_now()
        expires_at = now + duration
        db.execute("DELETE FROM auth_sessions WHERE expires_at <= ?", (now.isoformat(),))
        db.execute("DELETE FROM auth_launch_tokens WHERE expires_at <= ?", (now.isoformat(),))
        db.execute(
            "INSERT INTO auth_sessions (token_hash, user_id, expires_at, created_at) "
            "VALUES (?, ?, ?, ?)",
            (
                hashlib.sha256(token.encode("ascii")).hexdigest(),
                user_id,
                expires_at.isoformat(),
                now.isoformat(),
            ),
        )
        return token, expires_at

    def create_account(self, name: str, email: str, password: str) -> dict:
        account_id = str(uuid.uuid4())
        organization_id = str(uuid.uuid4())
        now = utc_now().isoformat()
        password_hash = self._hash_password(password)
        try:
            with self._connect() as db:
                db.execute(
                    "INSERT INTO user_accounts "
                    "(id, name, email, password_hash, organization_id, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (account_id, name, email, password_hash, organization_id, now),
                )
                token, expires_at = self._issue_session(db, account_id, SESSION_DURATION)
        except sqlite3.IntegrityError as exc:
            if "user_accounts.email" in str(exc).lower() or "unique constraint" in str(exc).lower():
                raise DuplicateEmailError from exc
            raise

        return {
            "access_token": token,
            "token_type": "bearer",
            "expires_at": expires_at.isoformat(),
            "user": {
                "id": account_id,
                "name": name,
                "email": email,
                "organization_id": organization_id,
                "is_demo": False,
            },
        }

    def _check_login_rate(self, email: str) -> None:
        cutoff = (utc_now() - LOGIN_WINDOW).isoformat()
        with self._connect() as db:
            db.execute("DELETE FROM auth_attempts WHERE attempted_at < ?", ((utc_now() - timedelta(days=1)).isoformat(),))
            count = db.execute(
                "SELECT COUNT(*) FROM auth_attempts "
                "WHERE attempted_at >= ? AND email_key = ?",
                (cutoff, email),
            ).fetchone()[0]
        if count >= MAX_LOGIN_ATTEMPTS:
            raise RateLimitError

    def authenticate(self, email: str, password: str) -> dict | None:
        self._check_login_rate(email)
        with self._connect() as db:
            row = db.execute(
                "SELECT * FROM user_accounts WHERE email = ? COLLATE NOCASE",
                (email,),
            ).fetchone()
            stored_hash = row["password_hash"] if row else DUMMY_PASSWORD_HASH
            valid = self._verify_password(password, stored_hash)

            if not row or not valid or row["is_demo"]:
                db.execute(
                    "INSERT INTO auth_attempts (email_key, attempted_at) VALUES (?, ?)",
                    (email, utc_now().isoformat()),
                )
                return None

            db.execute("DELETE FROM auth_attempts WHERE email_key = ?", (email,))
            token, expires_at = self._issue_session(db, row["id"], SESSION_DURATION)
            user = self._user_payload(row)
        return {
            "access_token": token,
            "token_type": "bearer",
            "expires_at": expires_at.isoformat(),
            "user": user,
        }

    def create_demo_session(self) -> dict:
        demo_id = f"meetbrain-demo-{uuid.uuid4()}"
        organization_id = demo_id
        now = utc_now().isoformat()
        with self._connect() as db:
            db.execute(
                "INSERT INTO user_accounts "
                "(id, name, email, password_hash, organization_id, is_demo, created_at) "
                "VALUES (?, ?, ?, ?, ?, 1, ?)",
                (
                    demo_id,
                    "MeetBrain Demo",
                    f"{demo_id}@demo.meetbrain.ai",
                    f"disabled:{secrets.token_hex(32)}",
                    organization_id,
                    now,
                ),
            )
            token, expires_at = self._issue_session(db, demo_id, DEMO_SESSION_DURATION)
        return {
            "access_token": token,
            "token_type": "bearer",
            "expires_at": expires_at.isoformat(),
            "user": {
                "id": demo_id,
                "name": "MeetBrain Demo",
                "email": f"{demo_id}@demo.meetbrain.ai",
                "organization_id": organization_id,
                "is_demo": True,
            },
        }

    def get_session_user(self, token: str) -> dict | None:
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        now = utc_now().isoformat()
        with self._connect() as db:
            row = db.execute(
                "SELECT u.* FROM auth_sessions s "
                "JOIN user_accounts u ON u.id = s.user_id "
                "WHERE s.token_hash = ? AND s.expires_at > ?",
                (token_hash, now),
            ).fetchone()
        return self._user_payload(row) if row else None

    def revoke_session(self, token: str) -> None:
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        with self._connect() as db:
            db.execute("DELETE FROM auth_sessions WHERE token_hash = ?", (token_hash,))

    def create_launch_token(self, user_id: str) -> tuple[str, datetime]:
        token = secrets.token_urlsafe(32)
        now = utc_now()
        expires_at = now + LAUNCH_TOKEN_DURATION
        with self._connect() as db:
            db.execute(
                "INSERT INTO auth_launch_tokens (token_hash, user_id, expires_at, created_at) "
                "VALUES (?, ?, ?, ?)",
                (
                    hashlib.sha256(token.encode("ascii")).hexdigest(),
                    user_id,
                    expires_at.isoformat(),
                    now.isoformat(),
                ),
            )
            db.execute(
                "DELETE FROM auth_launch_tokens WHERE expires_at <= ?",
                (now.isoformat(),),
            )
        return token, expires_at

    def consume_launch_token(self, token: str) -> dict | None:
        if len(token) > 256:
            return None
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        now = utc_now().isoformat()
        with self._connect() as db:
            # Serialize redemption and session issuance in one transaction.
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT user_id FROM auth_launch_tokens WHERE token_hash = ? AND expires_at > ?",
                (token_hash, now),
            ).fetchone()
            if not row:
                return None
            db.execute("DELETE FROM auth_launch_tokens WHERE token_hash = ?", (token_hash,))
            user = db.execute(
                "SELECT * FROM user_accounts WHERE id = ?",
                (row["user_id"],),
            ).fetchone()
            if not user:
                return None
            session_token, expires_at = self._issue_session(
                db,
                user["id"],
                DEMO_SESSION_DURATION if user["is_demo"] else SESSION_DURATION,
            )
            payload = self._user_payload(user)
        return {
            "access_token": session_token,
            "token_type": "bearer",
            "expires_at": expires_at.isoformat(),
            "user": payload,
        }
