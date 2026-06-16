"""
Document extraction service.
Handles text extraction from PDF, DOCX, and audio files (via faster-whisper local).

Audio files are transcribed locally — sin API externa, sin costo.
"""
from __future__ import annotations

import io
from pathlib import Path
from typing import Optional

from models.domain import DocumentMetadata, ProcessedDocument
from utils.logging_config import get_logger

log = get_logger(__name__)


class DocumentExtractionError(Exception):
    pass


class DocumentService:
    """
    Orchestrates document parsing.
    Audio transcription uses faster-whisper locally — no API key needed.
    """

    def __init__(
        self,
        whisper_model_size: Optional[str] = None,
        whisper_device: Optional[str] = None,
        whisper_compute_type: Optional[str] = None,
    ) -> None:
        """
        Args:
            whisper_model_size:   faster-whisper model ('tiny','small','medium','large-v3').
                                  Defaults to env WHISPER_MODEL_SIZE or 'small'.
            whisper_device:       'cpu', 'cuda', or 'auto'. Defaults to env WHISPER_DEVICE.
            whisper_compute_type: 'int8', 'float16', etc. Defaults to env WHISPER_COMPUTE_TYPE.
        """
        self._whisper_model_size    = whisper_model_size
        self._whisper_device        = whisper_device
        self._whisper_compute_type  = whisper_compute_type

    def extract(self, file_bytes: bytes, filename: str, language: str = "es") -> ProcessedDocument:
        """
        Extract text from an uploaded document or audio file.

        Args:
            file_bytes: Raw file content.
            filename:   Original filename (determines parser/transcriber).
            language:   BCP-47 language hint for audio transcription (default 'es').

        Returns:
            ProcessedDocument with metadata and extracted text.
        """
        from services.audio_service import AUDIO_EXTENSIONS

        ext = Path(filename).suffix.lower()
        log.info("document_extraction_start", filename=filename, ext=ext)

        if ext == ".pdf":
            text, page_count = self._extract_pdf(file_bytes)
            source_type = "pdf"
        elif ext == ".docx":
            text, page_count = self._extract_docx(file_bytes)
            source_type = "docx"
        elif ext in AUDIO_EXTENSIONS:
            text, page_count = self._extract_audio(file_bytes, filename, language)
            source_type = "audio"
        else:
            raise DocumentExtractionError(
                f"Tipo de archivo no soportado: '{ext}'. "
                "Aceptados: .pdf, .docx, .mp3, .mp4, .m4a, .wav, .webm, .ogg"
            )

        word_count = len(text.split())
        metadata = DocumentMetadata(
            filename=filename,
            file_size_bytes=len(file_bytes),
            extension=ext,
            word_count=word_count,
            page_count=page_count,
        )

        log.info(
            "document_extraction_complete",
            filename=filename,
            source_type=source_type,
            words=word_count,
            pages=page_count,
            chars=len(text),
        )
        return ProcessedDocument(metadata=metadata, raw_text=text)

    # ── PDF ───────────────────────────────────────────────────────────────────

    def _extract_pdf(self, file_bytes: bytes) -> tuple[str, int]:
        try:
            return self._extract_pdf_pdfplumber(file_bytes)
        except Exception as e:
            log.warning("pdfplumber_failed", error=str(e), fallback="pypdf")
            try:
                return self._extract_pdf_pypdf(file_bytes)
            except Exception as e2:
                raise DocumentExtractionError(f"PDF extraction failed: {e2}") from e2

    def _extract_pdf_pdfplumber(self, file_bytes: bytes) -> tuple[str, int]:
        import pdfplumber
        pages_text: list[str] = []
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            for page in pdf.pages:
                text = page.extract_text() or ""
                pages_text.append(text)
        full_text = "\n\n".join(p for p in pages_text if p.strip())
        if not full_text.strip():
            raise DocumentExtractionError("pdfplumber no extrajo texto (¿PDF escaneado?).")
        return full_text, len(pages_text)

    def _extract_pdf_pypdf(self, file_bytes: bytes) -> tuple[str, int]:
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(file_bytes))
        pages_text = [page.extract_text() or "" for page in reader.pages]
        full_text = "\n\n".join(p for p in pages_text if p.strip())
        if not full_text.strip():
            raise DocumentExtractionError("pypdf no extrajo texto.")
        return full_text, len(reader.pages)

    # ── DOCX ──────────────────────────────────────────────────────────────────

    def _extract_docx(self, file_bytes: bytes) -> tuple[str, int]:
        try:
            from docx import Document
        except ImportError:
            raise DocumentExtractionError("python-docx no instalado. Run: pip install python-docx")
        doc = Document(io.BytesIO(file_bytes))
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    if cell.text.strip():
                        paragraphs.append(cell.text.strip())
        full_text = "\n\n".join(paragraphs)
        if not full_text.strip():
            raise DocumentExtractionError("El DOCX parece estar vacío.")
        estimated_pages = max(1, len(full_text.split()) // 250)
        return full_text, estimated_pages

    # ── Audio ─────────────────────────────────────────────────────────────────

    def _extract_audio(self, file_bytes: bytes, filename: str, language: str) -> tuple[str, int]:
        """
        Transcribe audio con faster-whisper local.
        No requiere ninguna API key ni conexión a internet.
        """
        from services.audio_service import AudioService, AudioTranscriptionError as ATE

        try:
            service = AudioService(
                model_size=self._whisper_model_size,
                device=self._whisper_device,
                compute_type=self._whisper_compute_type,
            )
            transcript = service.transcribe(file_bytes, filename, language)
        except ATE as e:
            raise DocumentExtractionError(str(e)) from e

        if not transcript.strip():
            raise DocumentExtractionError("Whisper no detectó texto en el audio.")

        # Wrap con header para que el LLM sepa que es una transcripción
        wrapped = (
            f"[TRANSCRIPCIÓN DE AUDIO: {filename}]\n\n"
            f"{transcript}\n\n"
            f"[FIN DE TRANSCRIPCIÓN]"
        )

        # Estimar minutos de audio: ~130 palabras/minuto en promedio
        word_count = len(transcript.split())
        estimated_minutes = max(1, round(word_count / 130))

        return wrapped, estimated_minutes
