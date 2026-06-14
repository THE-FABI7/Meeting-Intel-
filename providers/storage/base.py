"""Storage provider abstract base — Strategy Pattern interface."""
from __future__ import annotations
from abc import ABC, abstractmethod
from models.domain import StorageResult


class StorageProvider(ABC):
    """
    Contract every storage backend must implement.
    Adding SharePoint, S3, or Azure Blob requires only a new subclass.
    """

    @abstractmethod
    def save(self, content: bytes, filename: str, content_type: str = "text/plain") -> StorageResult:
        """
        Persist content to the storage backend.

        Args:
            content: Raw bytes to store.
            filename: Target filename (may include sub-path).
            content_type: MIME type hint.

        Returns:
            StorageResult with location and optional URL.
        """

    @abstractmethod
    def is_available(self) -> bool:
        """Return True if the backend is configured and reachable."""
