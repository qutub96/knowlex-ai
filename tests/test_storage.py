
from io import BytesIO

import pytest

from app.services.storage import LocalStorageBackend


@pytest.fixture
def storage(tmp_path):
    """Create an isolated storage backend for each test."""
    return LocalStorageBackend(tmp_path / "documents")


def test_save_and_open_file(storage):
    content = b"Knowlex AI storage test."

    storage.save("document-001.txt", BytesIO(content))

    with storage.open("document-001.txt") as stored_file:
        assert stored_file.read() == content


def test_save_creates_nested_directories(storage):
    content = b"Nested document."

    storage.save("workspace-1/document-001.txt", BytesIO(content))

    assert storage.exists("workspace-1/document-001.txt")


def test_exists_returns_false_for_missing_file(storage):
    assert storage.exists("missing.txt") is False


def test_delete_removes_file(storage):
    storage.save("document-002.txt", BytesIO(b"Delete me."))

    storage.delete("document-002.txt")

    assert storage.exists("document-002.txt") is False


def test_delete_missing_file_does_not_raise_error(storage):
    storage.delete("missing.txt")


def test_open_missing_file_raises_error(storage):
    with pytest.raises(FileNotFoundError):
        storage.open("missing.txt")


@pytest.mark.parametrize(
    "invalid_key",
    [
        "../outside.txt",
        "folder/../../outside.txt",
        r"folder\outside.txt",
        "C:/outside.txt",
        "/outside.txt",
    ],
)
def test_path_traversal_is_rejected(storage, invalid_key):
    with pytest.raises(ValueError):
        storage.save(invalid_key, BytesIO(b"Malicious content."))


def test_storage_does_not_overwrite_files_outside_its_directory(
    storage,
    tmp_path,
):
    outside_file = tmp_path / "outside.txt"
    outside_file.write_bytes(b"Original content")

    with pytest.raises(ValueError):
        storage.save("../outside.txt", BytesIO(b"Modified content"))

    assert outside_file.read_bytes() == b"Original content"

def test_save_does_not_overwrite_existing_file(storage):
    storage.save("document-003.txt", BytesIO(b"Original content"))

    with pytest.raises(FileExistsError):
        storage.save("document-003.txt", BytesIO(b"New content"))

    with storage.open("document-003.txt") as stored_file:
        assert stored_file.read() == b"Original content"
