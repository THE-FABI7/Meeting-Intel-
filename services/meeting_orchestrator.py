"""
MeetingOrchestrator — top-level application service (Facade).

Coordinates the full pipeline:
  validate → extract (doc or audio) → generate → export → store → record

Audio files are transparently supported: Whisper transcribes them first,
then the transcript flows through the same AI summarisation pipeline.
"""
from __future__ import annotations

from typing import Optional

from config.settings import get_settings
from models.domain import (
    ExportBundle, LLMConfig, MeetingSummary, ModelProvider,
    StorageResult, StorageTarget, TemplateType,
)
from providers.llm.factory import get_llm_provider
from providers.storage.factory import get_storage_provider
from services.ai_service import AIService
from services.document_service import DocumentService
from services.export_service import ExportService
from services.history_service import HistoryService
from utils.file_validator import FileValidationError, validate_uploaded_file
from utils.logging_config import get_logger

log = get_logger(__name__)
settings = get_settings()


class MeetingOrchestrator:
    """
    Facade that coordinates the full meeting intelligence pipeline.
    Now supports PDF, DOCX, and audio files (mp3, mp4, m4a, wav, webm, ogg).
    """

    def __init__(self) -> None:
        # Pass OpenAI key so DocumentService can use Whisper for audio files
        self._doc_service     = DocumentService(
            whisper_model_size=settings.whisper_model_size,
            whisper_device=settings.whisper_device,
            whisper_compute_type=settings.whisper_compute_type,
        )
        self._ai_service      = AIService()
        self._export_service  = ExportService()
        self._history_service = HistoryService(settings.history_file)

    def process(
        self,
        file_bytes: bytes,
        filename: str,
        model_label: str,
        template_type: TemplateType,
        storage_target: StorageTarget,
        custom_instructions: Optional[str] = None,
        temperature: float = 0.3,
        max_tokens: int = 4096,
        audio_language: str = "es",
    ) -> tuple[MeetingSummary, ExportBundle, StorageResult]:
        """
        Execute the full processing pipeline.

        Args:
            file_bytes: Raw uploaded file content.
            filename: Original filename (determines parser/transcriber).
            model_label: Human-readable model name from catalogue.
            template_type: Which summary structure to use.
            storage_target: Where to persist the output.
            custom_instructions: Optional extra user prompt.
            temperature: LLM temperature setting.
            max_tokens: Max tokens for LLM response.
            audio_language: BCP-47 code passed to Whisper (default 'es').

        Returns:
            Tuple of (MeetingSummary, ExportBundle, StorageResult)
        """
        # 1. Validate file
        validate_uploaded_file(
            file_bytes=file_bytes,
            filename=filename,
            allowed_extensions=settings.allowed_extensions,
            max_size_bytes=settings.max_file_size_bytes,
        )

        # 2. Build LLM config
        llm_config = self._build_llm_config(model_label, temperature, max_tokens)

        # 3. Extract text (PDF/DOCX) or transcribe (audio)
        document = self._doc_service.extract(file_bytes, filename, language=audio_language)

        # 4. Generate AI summary
        summary = self._ai_service.generate_summary(
            document=document,
            llm_config=llm_config,
            template_type=template_type,
            custom_instructions=custom_instructions,
        )

        # 5. Build export artifacts
        bundle = self._export_service.build_bundle(summary)

        # 6. Persist to chosen storage
        storage = get_storage_provider(storage_target)
        storage_result = self._save_bundle(storage, bundle)

        # 7. Record in history
        self._history_service.record(summary, storage_result)

        log.info(
            "pipeline_complete",
            filename=filename,
            model=llm_config.model_id,
            template=template_type.value,
            storage=storage_target.value,
            tasks_found=len(summary.action_items.tasks),
        )

        return summary, bundle, storage_result

    def process_comparison(
        self,
        file_bytes: bytes,
        filename: str,
        model_labels: list[str],
        template_type: TemplateType,
        custom_instructions: Optional[str] = None,
        audio_language: str = "es",
    ) -> dict[str, MeetingSummary]:
        """
        Run the same document/audio through multiple models.
        Storage for comparisons always goes to local to avoid quota issues.
        """
        results: dict[str, MeetingSummary] = {}
        for label in model_labels:
            log.info("comparison_model_start", model=label)
            try:
                summary, _, _ = self.process(
                    file_bytes=file_bytes,
                    filename=filename,
                    model_label=label,
                    template_type=template_type,
                    storage_target=StorageTarget.LOCAL,
                    custom_instructions=custom_instructions,
                    audio_language=audio_language,
                )
                results[label] = summary
            except Exception as e:
                log.error("comparison_model_failed", model=label, error=str(e))
        return results

    # ── Private ───────────────────────────────────────────────────────────────

    def _build_llm_config(self, model_label: str, temperature: float, max_tokens: int) -> LLMConfig:
        model_id = settings.model_catalogue.get(model_label)
        if not model_id:
            raise ValueError(f"Model '{model_label}' not found in catalogue.")

        provider = self._infer_provider(model_id)
        api_key  = self._get_api_key(provider)

        return LLMConfig(
            provider=provider,
            model_id=model_id,
            api_key=api_key,
            base_url=settings.ollama_base_url if provider == ModelProvider.OLLAMA else None,
            temperature=temperature,
            max_tokens=max_tokens,
        )

    @staticmethod
    def _infer_provider(model_id: str) -> ModelProvider:
        if model_id.startswith("gemini/"):
            return ModelProvider.GEMINI
        elif model_id.startswith("groq/"):
            return ModelProvider.GROQ
        elif model_id.startswith("ollama/"):
            return ModelProvider.OLLAMA
        elif "claude" in model_id:
            return ModelProvider.ANTHROPIC
        else:
            return ModelProvider.OPENAI

    def _get_api_key(self, provider: ModelProvider) -> Optional[str]:
        key_map = {
            ModelProvider.OPENAI:    settings.openai_api_key,
            ModelProvider.ANTHROPIC: settings.anthropic_api_key,
            ModelProvider.GEMINI:    settings.gemini_api_key,
            ModelProvider.GROQ:      settings.groq_api_key,
        }
        return key_map.get(provider)

    def _save_bundle(self, storage, bundle) -> StorageResult:
        storage.save(
            bundle.json_content.encode("utf-8"),
            f"{bundle.filename_base}.json",
            "application/json",
        )
        return storage.save(
            bundle.markdown_content.encode("utf-8"),
            f"{bundle.filename_base}.md",
            "text/markdown",
        )

    def get_history(self):
        return self._history_service.load_all()
