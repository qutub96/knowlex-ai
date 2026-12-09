
from abc import ABC, abstractmethod
from typing import BinaryIO


class StorageBackend(ABC):
    """
    Abstract interface for document storage.

    Every storage implementation must provide these operations.
    """

    @abstractmethod
    def save(self, key: str, content: BinaryIO) -> None:
        """Save a file using its storage key."""
        raise NotImplementedError

    @abstractmethod
    def open(self, key: str) -> BinaryIO:
        """Open a stored file for reading."""
        raise NotImplementedError

    @abstractmethod
    def delete(self, key: str) -> None:
        """Delete a stored file."""
        raise NotImplementedError
    

    @abstractmethod
    def exists(self, key: str) -> bool:
        """Check whether a stored file exists."""
        raise NotImplementedError
