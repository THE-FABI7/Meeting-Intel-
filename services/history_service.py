"""
History service — persists execution records to a local JSON file.
Provides audit trail, metrics tracking, and comparison support.
"""
from __future__ import annotations
import json
import uuid
from pathlib import Path
from models.domain import ExecutionRecord, MeetingSummary, StorageResult
from utils.logging_config import get_logger

log = get_logger(__name__)


class HistoryService:
    def __init__(self, history_file: Path = Path("exports/history.json")) -> None:
        self.history_file = history_file
        self.history_file.parent.mkdir(parents=True, exist_ok=True)

    def record(self, summary: MeetingSummary, storage_result: StorageResult) -> ExecutionRecord:
        """Append an execution record and return it."""
        llm = summary.llm_response_meta
        record = ExecutionRecord(
            id=str(uuid.uuid4()),
            filename=summary.document_metadata.filename,
            template=summary.template_used,
            model_id=summary.model_config_used.model_id,
            provider=summary.model_config_used.provider,
            tokens_total=llm.tokens_total if llm else 0,
            latency_seconds=llm.latency_seconds if llm else 0,
            storage_target=storage_result.target,
            storage_location=storage_result.location,
            custom_prompt_used=bool(summary.custom_prompt_used),
            summary_snippet=summary.summary_markdown[:200],
        )
        self._append(record)
        return record

    def load_all(self) -> list[ExecutionRecord]:
        if not self.history_file.exists():
            return []
        try:
            raw = json.loads(self.history_file.read_text(encoding="utf-8"))
            return [ExecutionRecord(**r) for r in raw]
        except Exception as e:
            log.warning("history_load_failed", error=str(e))
            return []

    def _append(self, record: ExecutionRecord) -> None:
        records = self.load_all()
        records.append(record)
        data = [r.model_dump(mode="json") for r in records]
        self.history_file.write_text(
            json.dumps(data, ensure_ascii=False, indent=2, default=str),
            encoding="utf-8",
        )
        log.info("history_record_saved", id=record.id)
