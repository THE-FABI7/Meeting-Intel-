"""
Document extraction service.
Handles text extraction from PDF and DOCX files.
Supports both pdfplumber (preferred) and pypdf (fallback) for PDFs.
"""
from __future__ import annotations
import io
from pathlib import Path
from models.domain import DocumentMetadata, ProcessedDocument
from utils.logging_config import get_logger

log = get_logger(__name__)


class DocumentExtractionError(Exception):
    pass


class DocumentService:
    """Orchestrates document parsing — decoupled from file upload concerns."""

    def extract(self, file_bytes: bytes, filename: str) -> ProcessedDocument:
        """
        Extract text from an uploaded document.

        Args:
            file_bytes: Raw file content.
            filename: Original filename (used to determine parser).

        Returns:
            ProcessedDocument with metadata and extracted text.
        """
        ext = Path(filename).suffix.lower()
        log.info("document_extraction_start", filename=filename, ext=ext)

        if ext == ".pdf":
            text, page_count = self._extract_pdf(file_bytes)
        elif ext == ".docx":
            text, page_count = self._extract_docx(file_bytes)
        else:
            raise DocumentExtractionError(f"Unsupported file type: {ext}")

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
            words=word_count,
            pages=page_count,
            chars=len(text),
        )
        return ProcessedDocument(metadata=metadata, raw_text=text)

    def _extract_pdf(self, file_bytes: bytes) -> tuple[str, int]:
        """Try pdfplumber first, fall back to pypdf."""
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
            raise DocumentExtractionError("pdfplumber extracted no text (possibly scanned PDF).")
        return full_text, len(pages_text)

    def _extract_pdf_pypdf(self, file_bytes: bytes) -> tuple[str, int]:
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(file_bytes))
        pages_text = [page.extract_text() or "" for page in reader.pages]
        full_text = "\n\n".join(p for p in pages_text if p.strip())
        if not full_text.strip():
            raise DocumentExtractionError("pypdf extracted no text.")
        return full_text, len(reader.pages)

    def _extract_docx(self, file_bytes: bytes) -> tuple[str, int]:
        try:
            from docx import Document
        except ImportError:
            raise DocumentExtractionError(
                "python-docx not installed. Run: pip install python-docx"
            )
        doc = Document(io.BytesIO(file_bytes))
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        # Also extract table content
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    if cell.text.strip():
                        paragraphs.append(cell.text.strip())
        full_text = "\n\n".join(paragraphs)
        if not full_text.strip():
            raise DocumentExtractionError("DOCX appears to be empty.")
        # DOCX doesn't have a native page count; estimate from word count
        estimated_pages = max(1, len(full_text.split()) // 250)
        return full_text, estimated_pages
