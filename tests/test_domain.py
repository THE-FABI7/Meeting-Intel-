"""Unit tests for domain models and core services."""
import pytest
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from models.domain import (
    ActionItem, ActionItemList, DocumentMetadata, LLMConfig,
    ModelProvider, Priority, TemplateType,
)
from utils.file_validator import FileValidationError, validate_uploaded_file, safe_filename


# ─── Model tests ──────────────────────────────────────────────────────────────

class TestLLMConfig:
    def test_valid_config(self):
        cfg = LLMConfig(provider=ModelProvider.OPENAI, model_id="gpt-4o")
        assert cfg.model_id == "gpt-4o"
        assert cfg.temperature == 0.3

    def test_empty_model_id_raises(self):
        with pytest.raises(Exception):
            LLMConfig(provider=ModelProvider.OPENAI, model_id="  ")

    def test_temperature_bounds(self):
        with pytest.raises(Exception):
            LLMConfig(provider=ModelProvider.OPENAI, model_id="gpt-4o", temperature=3.0)


class TestActionItem:
    def test_defaults(self):
        item = ActionItem(owner="Juan", task="Actualizar firewall")
        assert item.priority == Priority.MEDIUM
        assert item.due_date is None

    def test_all_fields(self):
        item = ActionItem(
            owner="María",
            task="Revisar arquitectura",
            priority=Priority.HIGH,
            due_date="2026-06-15",
        )
        assert item.priority == Priority.HIGH
        assert item.due_date == "2026-06-15"


class TestActionItemList:
    def test_empty_list(self):
        al = ActionItemList()
        assert len(al.tasks) == 0

    def test_with_tasks(self):
        al = ActionItemList(tasks=[
            ActionItem(owner="Ana", task="Task 1", priority=Priority.LOW),
            ActionItem(owner="Bob", task="Task 2", priority=Priority.HIGH),
        ])
        assert len(al.tasks) == 2


# ─── File validator tests ─────────────────────────────────────────────────────

class TestFileValidator:
    VALID_PDF = b"%PDF-1.4 fake content here"
    VALID_DOCX = b"PK\x03\x04fake docx content"

    def test_valid_pdf(self):
        validate_uploaded_file(self.VALID_PDF, "doc.pdf", [".pdf", ".docx"], 10 * 1024 * 1024)

    def test_valid_docx(self):
        validate_uploaded_file(self.VALID_DOCX, "doc.docx", [".pdf", ".docx"], 10 * 1024 * 1024)

    def test_disallowed_extension(self):
        with pytest.raises(FileValidationError, match="Extension"):
            validate_uploaded_file(b"content", "virus.exe", [".pdf", ".docx"], 1024)

    def test_empty_file(self):
        with pytest.raises(FileValidationError, match="empty"):
            validate_uploaded_file(b"", "doc.pdf", [".pdf", ".docx"], 1024)

    def test_file_too_large(self):
        big = b"A" * (5 * 1024 * 1024 + 1)  # 5 MB + 1 byte
        with pytest.raises(FileValidationError, match="exceeds"):
            validate_uploaded_file(big, "big.pdf", [".pdf", ".docx"], 5 * 1024 * 1024)

    def test_corrupted_pdf(self):
        with pytest.raises(FileValidationError, match="valid PDF"):
            validate_uploaded_file(b"This is not a PDF", "fake.pdf", [".pdf"], 1024 * 1024)

    def test_corrupted_docx(self):
        with pytest.raises(FileValidationError, match="valid DOCX"):
            validate_uploaded_file(b"This is not a DOCX", "fake.docx", [".docx"], 1024 * 1024)

    def test_safe_filename(self):
        assert safe_filename("My Meeting 2025!.pdf") == "My_Meeting_2025_.pdf"
        assert safe_filename("../etc/passwd") == "passwd"
        assert safe_filename("normal-file_v2.docx") == "normal-file_v2.docx"


# ─── Template tests ───────────────────────────────────────────────────────────

class TestPromptTemplates:
    def test_get_all_templates(self):
        from templates.prompt_templates import get_template, list_templates
        for t in list_templates():
            tmpl = get_template(t)
            assert tmpl.system_prompt
            assert len(tmpl.system_prompt) > 50

    def test_user_prompt_includes_document(self):
        from templates.prompt_templates import get_template
        tmpl = get_template(TemplateType.EXECUTIVE)
        prompt = tmpl.build_user_prompt("Meeting transcript content here")
        assert "Meeting transcript" in prompt

    def test_custom_instructions_included(self):
        from templates.prompt_templates import get_template
        tmpl = get_template(TemplateType.TECHNICAL)
        prompt = tmpl.build_user_prompt("content", "Focus on security issues")
        assert "Focus on security" in prompt

    def test_unknown_template_raises(self):
        from templates.prompt_templates import get_template
        with pytest.raises(KeyError):
            get_template("invalid_type")  # type: ignore


# ─── AI Service parsing tests ─────────────────────────────────────────────────

class TestAIServiceParsing:
    """Test the JSON parsing logic without calling any LLM."""

    def _get_service(self):
        from services.ai_service import AIService
        return AIService()

    def test_parse_valid_json_block(self):
        svc = self._get_service()
        raw = '''# Summary\n\nContent here.\n\n## Acciones Identificadas\n\n```json\n{"tasks": [{"owner": "Juan", "task": "Update firewall", "priority": "Alta", "due_date": "2026-06-15"}]}\n```'''
        markdown, actions = svc._parse_response(raw)
        assert "# Summary" in markdown
        assert len(actions.tasks) == 1
        assert actions.tasks[0].owner == "Juan"
        assert actions.tasks[0].priority == Priority.HIGH

    def test_parse_missing_json_block(self):
        svc = self._get_service()
        raw = "# Summary\n\nNo JSON here."
        markdown, actions = svc._parse_response(raw)
        assert "# Summary" in markdown
        assert len(actions.tasks) == 0

    def test_parse_empty_tasks(self):
        svc = self._get_service()
        raw = 'Summary\n\n```json\n{"tasks": []}\n```'
        _, actions = svc._parse_response(raw)
        assert len(actions.tasks) == 0

    def test_priority_normalisation(self):
        svc = self._get_service()
        raw = '```json\n{"tasks": [{"owner": "X", "task": "Y", "priority": "high", "due_date": null}]}\n```'
        _, actions = svc._parse_response(raw)
        assert actions.tasks[0].priority == Priority.HIGH


# ─── Export service tests ─────────────────────────────────────────────────────

class TestExportService:
    def _make_summary(self):
        from datetime import datetime
        from models.domain import (
            DocumentMetadata, LLMConfig, LLMResponse, MeetingSummary,
            ModelProvider, TemplateType,
        )
        return MeetingSummary(
            template_used=TemplateType.EXECUTIVE,
            model_config_used=LLMConfig(provider=ModelProvider.OPENAI, model_id="gpt-4o"),
            document_metadata=DocumentMetadata(
                filename="test.pdf", file_size_bytes=1024, extension=".pdf", word_count=200
            ),
            summary_markdown="# Test Summary\n\nContent.",
            action_items=ActionItemList(tasks=[
                ActionItem(owner="Alice", task="Do something", priority=Priority.HIGH, due_date="2026-07-01")
            ]),
            llm_response_meta=LLMResponse(
                content="raw", model_used="gpt-4o",
                tokens_prompt=100, tokens_completion=200, tokens_total=300,
                latency_seconds=1.5,
            ),
        )

    def test_build_bundle(self):
        from services.export_service import ExportService
        svc = ExportService()
        bundle = svc.build_bundle(self._make_summary())
        assert "# Test Summary" in bundle.markdown_content
        assert "generated_at" in bundle.markdown_content
        assert "tasks" in bundle.json_content
        assert bundle.filename_base.endswith("_executive")

    def test_json_valid(self):
        import json
        from services.export_service import ExportService
        svc = ExportService()
        bundle = svc.build_bundle(self._make_summary())
        data = json.loads(bundle.json_content)
        assert "tasks" in data
        assert data["tasks"][0]["owner"] == "Alice"

    def test_markdown_task_table(self):
        from services.export_service import ExportService
        svc = ExportService()
        bundle = svc.build_bundle(self._make_summary())
        assert "| # |" in bundle.markdown_content
        assert "Alice" in bundle.markdown_content
