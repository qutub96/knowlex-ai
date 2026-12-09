
import shutil
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import BinaryIO

from app.services.storage.base import StorageBackend


class LocalStorageBackend(StorageBackend):
    """
    Store documents on the local filesystem.

    Files are stored using internal storage keys rather than
    their original uploaded filenames.
    """

    def __init__(self, base_path: str | Path):
        self.base_path = Path(base_path).resolve()
        self.base_path.mkdir(parents=True, exist_ok=True)

    def _get_safe_path(self, key: str) -> Path:
        """Resolve a storage key while preventing path traversal."""

        if not isinstance(key, str) or not key.strip():
            raise ValueError("Storage key cannot be empty.")

        if "\\" in key:
            raise ValueError("Invalid storage key.")

        posix_key = PurePosixPath(key)
        windows_key = PureWindowsPath(key)

        if (
            posix_key.is_absolute()
            or windows_key.is_absolute()
            or windows_key.drive
            or ".." in posix_key.parts
        ):
            raise ValueError("Invalid storage key.")

        file_path = (self.base_path / key).resolve()

        if (
            file_path == self.base_path
            or self.base_path not in file_path.parents
        ):
            raise ValueError(
                "Storage key points outside the storage directory."
            )

        return file_path

    def save(self, key: str, content: BinaryIO) -> None:
        """Save a new file without overwriting an existing document."""

        file_path = self._get_safe_path(key)
        file_path.parent.mkdir(parents=True, exist_ok=True)

        # Exclusive creation prevents accidental overwriting.
        # If this fails, no existing file is removed.
        destination = file_path.open("xb")

        try:
            with destination:
                shutil.copyfileobj(content, destination)

        except Exception:
            # Clean up only the file this operation created.
            try:
                file_path.unlink()
            except FileNotFoundError:
                pass

            raise

    def open(self, key: str) -> BinaryIO:
        """Open a stored file in binary read mode."""

        file_path = self._get_safe_path(key)

        if not file_path.is_file():
            raise FileNotFoundError(
                f"Stored document not found: {key}"
            )

        return file_path.open("rb")

    def delete(self, key: str) -> None:
        """Delete a stored file."""

        file_path = self._get_safe_path(key)

        if file_path.is_file():
            file_path.unlink()

    def exists(self, key: str) -> bool:
        """Check whether a stored file exists."""

        file_path = self._get_safe_path(key)

        return file_path.is_file()
