
import pytest

from app.core.config import settings
from app.services.storage.factory import get_storage_backend
from app.services.storage.local import LocalStorageBackend


@pytest.fixture(autouse=True)
def clear_storage_factory_cache():
    """Prevent cached backends from affecting tests."""
    get_storage_backend.cache_clear()

    yield

    get_storage_backend.cache_clear()


def test_factory_returns_local_backend(monkeypatch, tmp_path):
    storage_path = tmp_path / "documents"

    monkeypatch.setattr(settings, "STORAGE_BACKEND", "local")
    monkeypatch.setattr(
        settings,
        "LOCAL_STORAGE_PATH",
        str(storage_path),
    )

    backend = get_storage_backend()

    assert isinstance(backend, LocalStorageBackend)
    assert backend.base_path == storage_path.resolve()
    assert storage_path.exists()


def test_factory_rejects_unsupported_backend(monkeypatch):
    monkeypatch.setattr(
        settings,
        "STORAGE_BACKEND",
        "unsupported",
    )

    with pytest.raises(ValueError, match="Unsupported storage backend"):
        get_storage_backend()


def test_factory_reuses_backend_instance(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "STORAGE_BACKEND", "local")
    monkeypatch.setattr(
        settings,
        "LOCAL_STORAGE_PATH",
        str(tmp_path / "documents"),
    )

    first_backend = get_storage_backend()
    second_backend = get_storage_backend()

    assert first_backend is second_backend
