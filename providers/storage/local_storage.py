"""Local filesystem storage provider."""
from __future__ import annotations
from pathlib import Path
from models.domain import StorageResult, StorageTarget
from providers.storage.base import StorageProvider
from utils.logging_config import get_logger

log = get_logger(__name__)


class LocalStorageProvider(StorageProvider):
    def __init__(self, base_dir: Path = Path("exports")) -> None:
        self.base_dir = base_dir
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def save(self, content: bytes, filename: str, content_type: str = "text/plain") -> StorageResult:
        target_path = self.base_dir / filename
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_bytes(content)
        log.info("local_save", path=str(target_path))
        return StorageResult(
            target=StorageTarget.LOCAL,
            location=str(target_path.resolve()),
            url=f"file://{target_path.resolve()}",
            success=True,
        )

    def is_available(self) -> bool:
        return True
