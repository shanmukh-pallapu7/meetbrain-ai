from app.config import settings
from app.services.auth import AuthService
from app.services.storage import MeetingStorage, Storage


def _require_sqlite_backend(backend: str | None = None) -> None:
    selected_backend = (backend or settings.db_backend).lower()
    if selected_backend != "sqlite":
        raise ValueError(
            f"Unsupported database backend: {selected_backend}. "
            "Only SQLite is currently implemented."
        )


def create_storage(
    backend: str | None = None, path: str | None = None
) -> MeetingStorage:
    _require_sqlite_backend(backend)
    return Storage(path or settings.db_path)


def create_auth_service(
    backend: str | None = None, path: str | None = None
) -> AuthService:
    _require_sqlite_backend(backend)
    return AuthService(path or settings.db_path)
