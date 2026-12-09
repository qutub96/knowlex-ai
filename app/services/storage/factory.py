
from functools import lru_cache

from app.core.config import settings
from app.services.storage import LocalStorageBackend, StorageBackend


@lru_cache(maxsize=1)
def get_storage_backend() -> StorageBackend:
    """
    Return the configured storage backend.

    The backend is initialized once and reused.
    """

    backend = settings.STORAGE_BACKEND.lower().strip()

    if backend == "local":
        return LocalStorageBackend(
            base_path=settings.LOCAL_STORAGE_PATH
        )

    raise ValueError(
        f"Unsupported storage backend: {backend}"
    )
