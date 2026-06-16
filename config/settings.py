"""
Centralised configuration loaded from environment variables via pydantic-settings.
All API keys and sensitive values are injected here — never hard-coded elsewhere.
"""

from __future__ import annotations
from functools import lru_cache
from pathlib import Path
from typing import Optional
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Meeting Intelligence Platform"
    app_version: str = "1.0.0"
    debug: bool = False
    log_level: str = "INFO"

    max_file_size_mb: int = Field(default=20, ge=1, le=200)
    allowed_extensions: list[str] = Field(default=[".pdf", ".docx", ".mp3", ".mp4", ".m4a", ".wav", ".webm", ".ogg", ".mpeg", ".mpga"])

    output_dir: Path = Path("exports")
    history_file: Path = Path("exports/history.json")

    # ── faster-whisper (transcripción local) ──────────────────────────────────
    # Modelos: tiny | base | small | medium | large-v2 | large-v3
    whisper_model_size: str = "small"
    # Dispositivo: auto | cpu | cuda
    whisper_device: str = "auto"
    # Tipo de cómputo: int8 (CPU rápido) | float16 (GPU) | float32
    whisper_compute_type: str = "int8"

    openai_api_key: Optional[str] = None   # solo para LLM GPT — NO para audio
    anthropic_api_key: Optional[str] = None
    gemini_api_key: Optional[str] = None
    groq_api_key: Optional[str] = None
    ollama_base_url: str = "http://localhost:11434"

    google_credentials_path: Optional[Path] = None
    google_token_path: Path = Path("config/google_token.json")
    google_drive_folder_id: Optional[str] = None

    github_token: Optional[str] = None
    github_repo: Optional[str] = None
    github_branch: str = "main"
    github_upload_path: str = "meeting-summaries"

    model_catalogue: dict[str, str] = Field(default={
        "GPT-4o": "gpt-4o",
        "GPT-4o Mini": "gpt-4o-mini",
        "GPT-3.5 Turbo": "gpt-3.5-turbo",
        "Claude 3.5 Sonnet": "claude-3-5-sonnet-20241022",
        "Claude 3 Haiku": "claude-3-haiku-20240307",
        "Gemini 1.5 Pro": "gemini/gemini-1.5-pro",
        "Gemini 1.5 Flash": "gemini/gemini-1.5-flash",
        "Gemini 2.5 Flash": "gemini/gemini-2.5-flash",
        "Llama 3.1 70B (Groq)": "groq/llama-3.1-70b-versatile",
        "Mixtral 8x7B (Groq)": "groq/mixtral-8x7b-32768",
        "Llama 3.1 8B (Local)": "ollama/llama3.1",
        "Mistral 7B (Local)": "ollama/mistral",
        "Gemma 4 (Local)": "ollama/gemma4:e4b",
        "Qwen 2.5 7B (Local)": "ollama/qwen2.5:7b",
        "Qwen 3.5 (Local)": "ollama/qwen3.5:latest",
    })

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        upper = v.upper()
        if upper not in allowed:
            raise ValueError(f"log_level must be one of {allowed}")
        return upper

    @property
    def max_file_size_bytes(self) -> int:
        return self.max_file_size_mb * 1024 * 1024


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
