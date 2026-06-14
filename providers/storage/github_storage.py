"""GitHub repository storage provider via REST API."""
from __future__ import annotations
import base64
from datetime import datetime
from typing import Optional
import requests
from models.domain import StorageResult, StorageTarget
from providers.storage.base import StorageProvider
from utils.logging_config import get_logger

log = get_logger(__name__)


class GitHubStorageProvider(StorageProvider):
    """
    Uploads files to a GitHub repository using the Contents API.
    Requires a personal access token with 'repo' scope.
    """

    API_BASE = "https://api.github.com"

    def __init__(self, token: str, repo: str, branch: str = "main", upload_path: str = "meeting-summaries") -> None:
        self.token = token
        self.repo = repo          # "owner/repo-name"
        self.branch = branch
        self.upload_path = upload_path
        self._headers = {
            "Authorization": f"token {self.token}",
            "Accept": "application/vnd.github.v3+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    def save(self, content: bytes, filename: str, content_type: str = "text/plain") -> StorageResult:
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        remote_path = f"{self.upload_path}/{timestamp}_{filename}"
        encoded = base64.b64encode(content).decode()

        url = f"{self.API_BASE}/repos/{self.repo}/contents/{remote_path}"
        payload = {
            "message": f"chore: add meeting summary {filename}",
            "content": encoded,
            "branch": self.branch,
        }

        # Check if file exists (for update flow)
        existing_sha = self._get_existing_sha(url)
        if existing_sha:
            payload["sha"] = existing_sha

        resp = requests.put(url, json=payload, headers=self._headers, timeout=30)
        resp.raise_for_status()

        data = resp.json()
        html_url = data.get("content", {}).get("html_url", "")
        log.info("github_save", remote_path=remote_path, url=html_url)

        return StorageResult(
            target=StorageTarget.GITHUB,
            location=f"{self.repo}/{remote_path}",
            url=html_url,
            success=True,
        )

    def _get_existing_sha(self, url: str) -> Optional[str]:
        try:
            resp = requests.get(url, headers=self._headers, params={"ref": self.branch}, timeout=10)
            if resp.status_code == 200:
                return resp.json().get("sha")
        except Exception:
            pass
        return None

    def is_available(self) -> bool:
        try:
            resp = requests.get(
                f"{self.API_BASE}/repos/{self.repo}",
                headers=self._headers,
                timeout=5,
            )
            return resp.status_code == 200
        except Exception:
            return False
