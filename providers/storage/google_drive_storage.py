"""Google Drive storage provider via OAuth2."""
from __future__ import annotations
from pathlib import Path
from typing import Optional
from models.domain import StorageResult, StorageTarget
from providers.storage.base import StorageProvider
from utils.logging_config import get_logger

log = get_logger(__name__)

SCOPES = ["https://www.googleapis.com/auth/drive.file"]


class GoogleDriveStorageProvider(StorageProvider):
    """
    Uploads files to Google Drive using OAuth2 user credentials.
    Requires a credentials.json from Google Cloud Console.
    """

    def __init__(
        self,
        credentials_path: Path,
        token_path: Path,
        folder_id: Optional[str] = None,
    ) -> None:
        self.credentials_path = credentials_path
        self.token_path = token_path
        self.folder_id = folder_id

    def _get_service(self):
        """Authenticate and return the Drive API service client."""
        try:
            from google.oauth2.credentials import Credentials
            from google_auth_oauthlib.flow import InstalledAppFlow
            from google.auth.transport.requests import Request
            from googleapiclient.discovery import build
        except ImportError:
            raise RuntimeError(
                "Google Drive dependencies missing. "
                "Install: pip install google-api-python-client google-auth-httplib2 google-auth-oauthlib"
            )

        creds = None
        if self.token_path.exists():
            creds = Credentials.from_authorized_user_file(str(self.token_path), SCOPES)

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(str(self.credentials_path), SCOPES)
                creds = flow.run_local_server(port=0)
            self.token_path.parent.mkdir(parents=True, exist_ok=True)
            self.token_path.write_text(creds.to_json())

        return build("drive", "v3", credentials=creds)

    def save(self, content: bytes, filename: str, content_type: str = "text/plain") -> StorageResult:
        import io
        from googleapiclient.http import MediaIoBaseUpload

        service = self._get_service()
        file_metadata: dict = {"name": filename}
        if self.folder_id:
            file_metadata["parents"] = [self.folder_id]

        media = MediaIoBaseUpload(io.BytesIO(content), mimetype=content_type, resumable=True)
        file = service.files().create(body=file_metadata, media_body=media, fields="id,webViewLink").execute()

        file_id = file.get("id", "")
        web_url = file.get("webViewLink", f"https://drive.google.com/file/d/{file_id}/view")
        log.info("gdrive_save", file_id=file_id)

        return StorageResult(
            target=StorageTarget.GOOGLE_DRIVE,
            location=file_id,
            url=web_url,
            success=True,
        )

    def is_available(self) -> bool:
        return self.credentials_path is not None and Path(self.credentials_path).exists()
