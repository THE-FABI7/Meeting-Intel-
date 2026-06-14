"""Storage provider factory."""
from __future__ import annotations
from models.domain import StorageTarget
from providers.storage.base import StorageProvider
from providers.storage.local_storage import LocalStorageProvider
from config.settings import get_settings


def get_storage_provider(target: StorageTarget) -> StorageProvider:
    settings = get_settings()

    if target == StorageTarget.LOCAL:
        return LocalStorageProvider(base_dir=settings.output_dir)

    elif target == StorageTarget.GITHUB:
        if not settings.github_token or not settings.github_repo:
            raise ValueError("GITHUB_TOKEN and GITHUB_REPO must be set in .env")
        from providers.storage.github_storage import GitHubStorageProvider
        return GitHubStorageProvider(
            token=settings.github_token,
            repo=settings.github_repo,
            branch=settings.github_branch,
            upload_path=settings.github_upload_path,
        )

    elif target == StorageTarget.GOOGLE_DRIVE:
        if not settings.google_credentials_path:
            raise ValueError("GOOGLE_CREDENTIALS_PATH must be set in .env")
        from providers.storage.google_drive_storage import GoogleDriveStorageProvider
        return GoogleDriveStorageProvider(
            credentials_path=settings.google_credentials_path,
            token_path=settings.google_token_path,
            folder_id=settings.google_drive_folder_id,
        )

    raise ValueError(f"Unknown storage target: {target}")
