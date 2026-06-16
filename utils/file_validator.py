"""File validation utilities — supports documents and audio files."""
from __future__ import annotations

from pathlib import Path
from utils.logging_config import get_logger

log = get_logger(__name__)


class FileValidationError(Exception):
    pass


# Extensions that don't have reliable magic bytes (container formats vary)
_NO_MAGIC_CHECK = {".mp4", ".m4a", ".webm", ".ogg", ".mpeg", ".mpga"}


def validate_uploaded_file(
    file_bytes: bytes,
    filename: str,
    allowed_extensions: list[str],
    max_size_bytes: int,
) -> None:
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

    if ext not in allowed_extensions:
        raise FileValidationError(
            f"Extension '{ext}' not allowed. Accepted: {', '.join(sorted(allowed_extensions))}"
        )
    if len(file_bytes) == 0:
        raise FileValidationError("File is empty.")
    if len(file_bytes) > max_size_bytes:
        size_mb  = len(file_bytes) / (1024 * 1024)
        limit_mb = max_size_bytes / (1024 * 1024)
        raise FileValidationError(
            f"File size {size_mb:.1f} MB exceeds limit of {limit_mb:.0f} MB."
        )

    if ext not in _NO_MAGIC_CHECK:
        _check_magic_bytes(file_bytes, ext, filename)


def _check_magic_bytes(file_bytes: bytes, ext: str, filename: str) -> None:
    header = file_bytes[:12]

    if ext == ".pdf":
        if not header.startswith(b"%PDF"):
            raise FileValidationError(f"'{filename}' is not a valid PDF.")

    elif ext == ".docx":
        if not header.startswith(b"PK\x03\x04"):
            raise FileValidationError(f"'{filename}' is not a valid DOCX.")

    elif ext == ".mp3":
        # ID3 tag or MPEG sync word
        if not (header[:3] == b"ID3" or header[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2")):
            raise FileValidationError(f"'{filename}' does not appear to be a valid MP3.")

    elif ext == ".wav":
        if not (header[:4] == b"RIFF" and header[8:12] == b"WAVE"):
            raise FileValidationError(f"'{filename}' is not a valid WAV file.")

    # Other audio containers (.mp4, .m4a, .webm, .ogg, etc.) vary too much
    # in their headers to check reliably without a full parser — skipped.


def safe_filename(filename: str) -> str:
    """Sanitise filename — strips path components and replaces unsafe chars."""
    basename = Path(filename).name
    if "." in basename:
        stem, ext = basename.rsplit(".", 1)
        ext = "." + ext.lower()
    else:
        stem, ext = basename, ""
    safe_stem = "".join(c if c.isalnum() or c in "-_" else "_" for c in stem)
    return f"{safe_stem}{ext}"