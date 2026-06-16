"""
AudioService — transcripción local con faster-whisper (sin API externa).

faster-whisper es una reimplementación de Whisper usando CTranslate2,
significativamente más rápida y sin costo de API.

Instalación:
    pip install faster-whisper

Modelos disponibles (se descargan automáticamente en el primer uso):
    tiny, base, small, medium, large-v2, large-v3
    Los modelos .en son solo en inglés pero más rápidos.

Recomendaciones:
    - CPU sin GPU:  model_size="small"  (buena relación velocidad/precisión)
    - Con GPU:      model_size="medium" o "large-v3"
    - Solo español: model_size="medium" (large-v3 mejora poco el español)

Formatos soportados: mp3, mp4, m4a, wav, webm, ogg, mpeg, mpga
(requiere ffmpeg instalado en el sistema: sudo apt install ffmpeg)
"""
from __future__ import annotations

import io
import os
import tempfile
from pathlib import Path
from typing import Optional

from utils.logging_config import get_logger

log = get_logger(__name__)

# Audio extensions handled by this service
AUDIO_EXTENSIONS = {".mp3", ".mp4", ".m4a", ".wav", ".webm", ".ogg", ".mpeg", ".mpga"}

# Default model — override via env var WHISPER_MODEL_SIZE
DEFAULT_MODEL_SIZE = os.getenv("WHISPER_MODEL_SIZE", "small")

# Device — override via env var WHISPER_DEVICE ("cpu" | "cuda" | "auto")
DEFAULT_DEVICE = os.getenv("WHISPER_DEVICE")


# Compute type — override via WHISPER_COMPUTE_TYPE
# CPU:  "int8"  (fastest), "int8_float32", "float32"
# GPU:  "float16" (fastest), "int8_float16", "float32"
DEFAULT_COMPUTE_TYPE = os.getenv("WHISPER_COMPUTE_TYPE", "int8")


class AudioTranscriptionError(Exception):
    pass


class AudioService:
    """
    Local Whisper transcription via faster-whisper.
    The model is loaded once and cached for the lifetime of the instance.
    """

    _model = None  # class-level cache so the model loads only once per process

    def __init__(
        self,
        model_size: Optional[str] = None,
        device: Optional[str] = None,
        compute_type: Optional[str] = None,
    ) -> None:
        self._model_size    = model_size    or DEFAULT_MODEL_SIZE
        self._device        = device        or DEFAULT_DEVICE
        self._compute_type  = compute_type  or DEFAULT_COMPUTE_TYPE

    # ── Public ────────────────────────────────────────────────────────────────

    def transcribe(self, file_bytes: bytes, filename: str, language: str = "es") -> str:
        """
        Transcribe an audio file to plain text using local faster-whisper.

        Args:
            file_bytes: Raw audio file content.
            filename:   Original filename (used for extension detection).
            language:   BCP-47 language code hint, e.g. 'es', 'en', 'pt'.
                        Pass None to let Whisper auto-detect.

        Returns:
            Full transcript as a single string.
        """
        ext = Path(filename).suffix.lower()
        if ext not in AUDIO_EXTENSIONS:
            raise AudioTranscriptionError(
                f"Formato de audio no soportado: '{ext}'. "
                f"Aceptados: {', '.join(sorted(AUDIO_EXTENSIONS))}"
            )

        size_mb = round(len(file_bytes) / 1024 ** 2, 2)
        log.info(
            "audio_transcription_start",
            filename=filename,
            size_mb=size_mb,
            model=self._model_size,
            device=self._device,
        )

        model = self._get_model()
        transcript = self._run_transcription(model, file_bytes, ext, language)

        log.info("audio_transcription_complete", words=len(transcript.split()))
        return transcript

    # ── Private ───────────────────────────────────────────────────────────────

    def _get_model(self):
        """Load (or return cached) faster-whisper model."""
        # Use class-level cache so model survives across requests in the same process
        if AudioService._model is not None:
            return AudioService._model

        try:
            from faster_whisper import WhisperModel
        except ImportError:
            raise AudioTranscriptionError(
                "faster-whisper no está instalado. "
                "Ejecuta: pip install faster-whisper\n"
                "También necesitas ffmpeg: sudo apt install ffmpeg"
            )

        log.info(
            "whisper_model_loading",
            model_size=self._model_size,
            device=self._device,
            compute_type=self._compute_type,
            
        )

        try:
            AudioService._model = WhisperModel(
                self._model_size,
                device=self._device,
                compute_type=self._compute_type,
            )
        except Exception as e:
            raise AudioTranscriptionError(
                f"No se pudo cargar el modelo Whisper '{self._model_size}': {e}"
            ) from e

        log.info("whisper_model_ready", model_size=self._model_size)
        return AudioService._model

    def _run_transcription(
        self,
        model,
        file_bytes: bytes,
        ext: str,
        language: Optional[str],
    ) -> str:
        """
        Write audio to a temp file (faster-whisper needs a file path),
        run transcription, collect all segments, return joined text.
        """
        # faster-whisper requires a real file path, not a BytesIO
        suffix = ext if ext.startswith(".") else f".{ext}"
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(file_bytes)
            tmp_path = tmp.name

        try:
            lang_arg = language if language and language != "auto" else None

            segments, info = model.transcribe(
                tmp_path,
                language=lang_arg,
                beam_size=5,
                vad_filter=True,          # skip silent parts (faster + cleaner)
                vad_parameters=dict(
                    min_silence_duration_ms=500,
                ),
                word_timestamps=False,
            )

            log.info(
                "whisper_detection",
                detected_language=info.language,
                language_probability=round(info.language_probability, 3),
                duration_seconds=round(info.duration, 1),
            )

            # segments is a generator — consume it
            texts = [seg.text.strip() for seg in segments if seg.text.strip()]
            transcript = " ".join(texts)

        except Exception as e:
            raise AudioTranscriptionError(f"Error durante la transcripción: {e}") from e
        finally:
            # Clean up temp file
            try:
                Path(tmp_path).unlink(missing_ok=True)
            except Exception:
                pass

        if not transcript:
            raise AudioTranscriptionError(
                "Whisper no detectó texto en el audio. "
                "Verifica que el archivo tenga audio audible."
            )

        return transcript
