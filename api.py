"""
Flask API Server — Meeting Intelligence Platform
Reemplaza el frontend de Streamlit con HTML/CSS/JS puro.

Estructura esperada (coloca estos archivos en la raíz del proyecto):
  api_server.py       ← este archivo
  static/
    index.html        ← el frontend

Ejecutar:
  pip install flask flask-cors
  python api_server.py
  → http://localhost:5000
"""
from __future__ import annotations
import sys, json, traceback
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).parent))

from flask import Flask, request, jsonify, send_from_directory, Response
from flask_cors import CORS
from config.settings import get_settings
from models.domain import (
    StorageTarget, TemplateType, ExportFormat,
    MeetingSummary, LLMConfig, DocumentMetadata,
    ActionItemList, ModelProvider,
)
from services.meeting_orchestrator import MeetingOrchestrator
from services.export_service import ExportService
from utils.logging_config import configure_logging

settings = get_settings()
configure_logging(settings.log_level)

app = Flask(__name__, static_folder="static")
CORS(app)

# ── Frontend ──────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return send_from_directory("static", "index.html")

# ── /api/config ───────────────────────────────────────────────────────────────

@app.route("/api/config")
def get_config():
    return jsonify({
        "app_name":        settings.app_name,
        "app_version":     settings.app_version,
        "max_file_size_mb": settings.max_file_size_mb,
        "models":   list(settings.model_catalogue.keys()),
        "templates": [
            {"value": "executive",  "label": "Resumen Ejecutivo"},
            {"value": "technical",  "label": "Resumen Técnico"},
            {"value": "management", "label": "Resumen de Gestión"},
        ],
        "storage": [
            {"value": "local",        "label": "💾 Local"},
            {"value": "google_drive", "label": "☁️ Google Drive"},
            {"value": "github",       "label": "🐙 GitHub"},
        ],
    })

# ── /api/process ──────────────────────────────────────────────────────────────

@app.route("/api/process", methods=["POST"])
def process_meeting():
    if "file" not in request.files:
        return jsonify({"error": "No se encontró el archivo"}), 400

    file        = request.files["file"]
    model_label = request.form.get("model",       list(settings.model_catalogue.keys())[0])
    template_s  = request.form.get("template",    "executive")
    storage_s   = request.form.get("storage",     "local")
    custom_p    = request.form.get("custom_prompt", "").strip() or None
    temperature = float(request.form.get("temperature", 0.3))
    max_tokens  = int(request.form.get("max_tokens",   4096))

    try:
        template = TemplateType(template_s)
        storage  = StorageTarget(storage_s)
    except ValueError as e:
        return jsonify({"error": f"Parámetro inválido: {e}"}), 400

    try:
        orchestrator = MeetingOrchestrator()
        summary, bundle, storage_result = orchestrator.process(
            file_bytes=file.read(),
            filename=file.filename,
            model_label=model_label,
            template_type=template,
            storage_target=storage,
            custom_instructions=custom_p,
            temperature=temperature,
            max_tokens=max_tokens,
        )

        llm   = summary.llm_response_meta
        tasks = [
            {
                "task":     t.task,
                "owner":    t.owner,
                "priority": t.priority.value,
                "due_date": t.due_date,
                "notes":    t.notes,
            }
            for t in summary.action_items.tasks
        ]

        return jsonify({
            "success":          True,
            "summary_markdown": summary.summary_markdown,
            "action_items":     tasks,
            "filename_base":    bundle.filename_base,
            "json_content":     bundle.json_content,
            "metrics": {
                "latency":    round(llm.latency_seconds, 1) if llm else None,
                "tokens":     llm.tokens_total if llm else None,
                "actions":    len(tasks),
                "word_count": summary.document_metadata.word_count,
            },
            "storage": {
                "success":  storage_result.success,
                "target":   storage_result.target.value,
                "location": storage_result.location,
                "url":      storage_result.url,
                "error":    storage_result.error_message,
            },
        })

    except Exception as e:
        return jsonify({"error": str(e), "detail": traceback.format_exc()}), 500

# ── /api/export ───────────────────────────────────────────────────────────────

@app.route("/api/export", methods=["POST"])
def export_summary():
    data = request.get_json()
    if not data:
        return jsonify({"error": "JSON requerido"}), 400

    fmt_s            = data.get("format", "pdf")
    summary_markdown = data.get("summary_markdown", "")
    filename_base    = data.get("filename_base", "meeting_summary")
    json_content     = data.get("json_content", "{}")

    try:
        fmt = ExportFormat(fmt_s)
    except ValueError:
        return jsonify({"error": f"Formato inválido: {fmt_s}"}), 400

    try:
        # Reconstruct a minimal MeetingSummary for the export service
        summary = MeetingSummary(
            template_used=TemplateType.EXECUTIVE,
            model_config_used=LLMConfig(
                provider=ModelProvider.ANTHROPIC,
                model_id="claude-3-5-sonnet-20241022",
            ),
            document_metadata=DocumentMetadata(
                filename=filename_base,
                file_size_bytes=0,
                extension=".md",
            ),
            summary_markdown=summary_markdown,
            action_items=ActionItemList(),
        )

        content_bytes, extension = ExportService().export_to_format(summary, fmt)

        mime_map = {
            "md":   "text/markdown",
            "pdf":  "application/pdf",
            "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        }

        return Response(
            content_bytes,
            mimetype=mime_map.get(extension, "application/octet-stream"),
            headers={
                "Content-Disposition": f'attachment; filename="{filename_base}.{extension}"',
                "Content-Length":      str(len(content_bytes)),
            },
        )

    except Exception as e:
        return jsonify({"error": str(e), "detail": traceback.format_exc()}), 500

# ── /api/compare ──────────────────────────────────────────────────────────────

@app.route("/api/compare", methods=["POST"])
def compare_models():
    if "file" not in request.files:
        return jsonify({"error": "No se encontró el archivo"}), 400

    file        = request.files["file"]
    models_json = request.form.get("models",   "[]")
    template_s  = request.form.get("template", "executive")
    custom_p    = request.form.get("custom_prompt", "").strip() or None

    try:
        model_labels = json.loads(models_json)
        template     = TemplateType(template_s)
    except (ValueError, json.JSONDecodeError) as e:
        return jsonify({"error": f"Parámetro inválido: {e}"}), 400

    if len(model_labels) < 2:
        return jsonify({"error": "Se requieren al menos 2 modelos"}), 400

    try:
        orchestrator = MeetingOrchestrator()
        results = orchestrator.process_comparison(
            file_bytes=file.read(),
            filename=file.filename,
            model_labels=model_labels,
            template_type=template,
            custom_instructions=custom_p,
        )

        serialized = {
            label: {
                "summary_markdown": s.summary_markdown,
                "action_items":     len(s.action_items.tasks),
                "latency":          round(s.llm_response_meta.latency_seconds, 1) if s.llm_response_meta else None,
                "tokens":           s.llm_response_meta.tokens_total if s.llm_response_meta else None,
            }
            for label, s in results.items()
        }

        return jsonify({"success": True, "results": serialized})

    except Exception as e:
        return jsonify({"error": str(e), "detail": traceback.format_exc()}), 500

# ── /api/history ──────────────────────────────────────────────────────────────

@app.route("/api/history")
def get_history():
    try:
        records = MeetingOrchestrator().get_history()
        return jsonify({
            "records": [
                {
                    "id":               r.id,
                    "filename":         r.filename,
                    "template":         r.template.value,
                    "model_id":         r.model_id,
                    "provider":         r.provider.value,
                    "tokens_total":     r.tokens_total,
                    "latency_seconds":  r.latency_seconds,
                    "storage_target":   r.storage_target.value,
                    "storage_location": r.storage_location,
                    "executed_at":      r.executed_at.isoformat(),
                    "summary_snippet":  r.summary_snippet,
                }
                for r in records
            ]
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ── Entrypoint ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    Path("static").mkdir(exist_ok=True)
    print(f"\n🚀  Meeting Intelligence Platform")
    print(f"    http://localhost:5000\n")
    app.run(debug=settings.debug, host="0.0.0.0", port=5000)
