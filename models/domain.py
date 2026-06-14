"""
Domain models for Meeting Intelligence Platform.
These are the core data contracts used across all layers of the application.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Optional
from pydantic import BaseModel, Field, field_validator


class TemplateType(str, Enum):
    EXECUTIVE = "executive"
    TECHNICAL = "technical"
    MANAGEMENT = "management"


class StorageTarget(str, Enum):
    LOCAL = "local"
    GOOGLE_DRIVE = "google_drive"
    GITHUB = "github"


class ExportFormat(str, Enum):
    MARKDOWN = "markdown"
    PDF = "pdf"
    DOC = "docx"


class Priority(str, Enum):
    HIGH = "Alta"
    MEDIUM = "Media"
    LOW = "Baja"


class ModelProvider(str, Enum):
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    GEMINI = "gemini"
    GROQ = "groq"
    OLLAMA = "ollama"


class DocumentMetadata(BaseModel):
    filename: str
    file_size_bytes: int
    extension: str
    uploaded_at: datetime = Field(default_factory=datetime.utcnow)
    word_count: Optional[int] = None
    page_count: Optional[int] = None


class ProcessedDocument(BaseModel):
    metadata: DocumentMetadata
    raw_text: str
    char_count: int = 0

    def model_post_init(self, __context: Any) -> None:
        self.char_count = len(self.raw_text)


class LLMConfig(BaseModel):
    provider: ModelProvider
    model_id: str
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    temperature: float = Field(default=0.3, ge=0.0, le=2.0)
    max_tokens: int = Field(default=4096, ge=128, le=32768)

    @field_validator("model_id")
    @classmethod
    def model_id_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("model_id cannot be empty")
        return v.strip()


class LLMResponse(BaseModel):
    content: str
    model_used: str
    tokens_prompt: int = 0
    tokens_completion: int = 0
    tokens_total: int = 0
    latency_seconds: float = 0.0


class ActionItem(BaseModel):
    owner: str
    task: str
    priority: Priority = Priority.MEDIUM
    due_date: Optional[str] = None
    notes: Optional[str] = None


class ActionItemList(BaseModel):
    tasks: list[ActionItem] = Field(default_factory=list)


class MeetingSummary(BaseModel):
    template_used: TemplateType
    model_config_used: LLMConfig
    document_metadata: DocumentMetadata
    summary_markdown: str
    action_items: ActionItemList
    custom_prompt_used: Optional[str] = None
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    llm_response_meta: Optional[LLMResponse] = None


class StorageResult(BaseModel):
    target: StorageTarget
    location: str
    url: Optional[str] = None
    success: bool = True
    error_message: Optional[str] = None


class ExportBundle(BaseModel):
    markdown_content: str
    json_content: str
    filename_base: str


class ExecutionRecord(BaseModel):
    id: str
    filename: str
    template: TemplateType
    model_id: str
    provider: ModelProvider
    tokens_total: int = 0
    latency_seconds: float = 0.0
    storage_target: StorageTarget
    storage_location: Optional[str] = None
    custom_prompt_used: bool = False
    executed_at: datetime = Field(default_factory=datetime.utcnow)
    summary_snippet: str = ""


class ComparisonResult(BaseModel):
    document_filename: str
    results: dict[str, MeetingSummary]
    compared_at: datetime = Field(default_factory=datetime.utcnow)
