"""
Meeting Intelligence Platform — Streamlit UI entry point.

Run with:  streamlit run app.py
"""
from __future__ import annotations
import sys
from pathlib import Path

# Add project root to path so imports resolve correctly
sys.path.insert(0, str(Path(__file__).parent))

import json
from typing import Optional
import streamlit as st
from config.settings import get_settings
from models.domain import StorageTarget, TemplateType, ExportFormat
from services.meeting_orchestrator import MeetingOrchestrator
from services.export_service import ExportService
from utils.logging_config import configure_logging
import hashlib

# ─── Bootstrap ────────────────────────────────────────────────────────────────
settings = get_settings()
configure_logging(settings.log_level)

# ─── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title=settings.app_name,
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── Custom CSS ───────────────────────────────────────────────────────────────
st.markdown("""
<style>
    /* ─── Variables y Tema Global ─── */
    :root {
        --primary: #2563eb;
        --primary-dark: #1e40af;
        --primary-light: #dbeafe;
        --secondary: #8b5cf6;
        --success: #10b981;
        --warning: #f59e0b;
        --danger: #ef4444;
        --dark: #0f172a;
        --light: #f8fafc;
        --gray-100: #f1f5f9;
        --gray-200: #e2e8f0;
        --gray-600: #475569;
        --radius: 12px;
    }

    /* ─── Reset y Tipografía ─── */
    * {
        margin: 0;
        padding: 0;
        box-sizing: border-box;
    }

    html, body {
        font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
        background: linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%);
        color: var(--dark);
    }

    [data-testid="stAppViewContainer"] {
        background: linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%);
        padding: 0;
    }

    [data-testid="stMain"] {
        background: transparent;
    }

    /* ─── Sidebar Premium ─── */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0f172a 0%, #1e293b 100%);
        box-shadow: 0 10px 30px rgba(0, 0, 0, 0.15);
    }

    [data-testid="stSidebar"] * {
        color: #e2e8f0 !important;
    }

    [data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3 {
        color: #ffffff !important;
        font-weight: 600;
        margin-bottom: 1rem;
    }

    [data-testid="stSidebar"] .stSelectbox label,
    [data-testid="stSidebar"] .stSlider label,
    [data-testid="stSidebar"] .stRadio label {
        color: #cbd5e1 !important;
        font-size: 0.9rem;
        font-weight: 500;
        margin-bottom: 0.5rem;
    }

    /* ─── Botones Premium ─── */
    .stButton > button {
        background: linear-gradient(135deg, #2563eb 0%, #1e40af 100%);
        color: white;
        border: none;
        border-radius: 10px;
        padding: 0.75rem 1.5rem;
        font-weight: 600;
        font-size: 0.95rem;
        transition: all 0.3s ease;
        box-shadow: 0 4px 12px rgba(37, 99, 235, 0.3);
        text-transform: uppercase;
        letter-spacing: 0.5px;
    }

    .stButton > button:hover {
        box-shadow: 0 8px 20px rgba(37, 99, 235, 0.4);
        transform: translateY(-2px);
    }

    /* ─── Radio Buttons Horizontales ─── */
    .stRadio {
        display: flex;
        gap: 1rem;
    }

    .stRadio > label {
        display: inline-flex;
        align-items: center;
        gap: 0.5rem;
        padding: 0.75rem 1.25rem;
        background: white;
        border: 2px solid #e2e8f0;
        border-radius: 10px;
        cursor: pointer;
        transition: all 0.2s ease;
        font-weight: 500;
    }

    .stRadio > label:hover {
        background: #f1f5f9;
        border-color: #2563eb;
    }

    /* ─── Tabs Mejoradas ─── */
    [data-testid="stTabs"] button {
        border-radius: 10px 10px 0 0 !important;
        font-weight: 600;
        color: #475569;
        border-bottom: 3px solid transparent !important;
        transition: all 0.3s ease;
        padding: 1rem !important;
    }

    [data-testid="stTabs"] button[aria-selected="true"] {
        color: #2563eb !important;
        border-bottom-color: #2563eb !important;
        background: rgba(37, 99, 235, 0.05);
    }

    /* ─── Selectbox Mejorado ─── */
    .stSelectbox > div > div > select {
        border-radius: 10px;
        border: 2px solid #e2e8f0;
        padding: 0.75rem;
        font-size: 0.95rem;
        transition: all 0.2s ease;
    }

    .stSelectbox > div > div > select:focus {
        border-color: #2563eb;
        box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.1);
    }

    /* ─── Métricas ─── */
    .metric-card {
        background: white;
        border-radius: 12px;
        padding: 1.5rem;
        border-left: 4px solid #2563eb;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
        transition: all 0.3s ease;
        margin-bottom: 0.5rem;
    }

    .metric-card:hover {
        box-shadow: 0 8px 16px rgba(0, 0, 0, 0.1);
        transform: translateY(-2px);
    }

    .task-high {
        border-left-color: #ef4444;
    }

    .task-medium {
        border-left-color: #f59e0b;
    }

    .task-low {
        border-left-color: #10b981;
    }

    /* ─── Status Badge ─── */
    .status-badge {
        display: inline-block;
        padding: 0.5rem 1rem;
        border-radius: 8px;
        font-size: 0.75rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.5px;
    }

    /* ─── Alertas ─── */
    .stAlert {
        border-radius: 12px;
        border: none;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
    }

    /* ─── Títulos ─── */
    h1 {
        color: #0f172a;
        font-size: 2.5rem;
        font-weight: 700;
        letter-spacing: -0.5px;
        margin-bottom: 1.5rem;
    }

    h2 {
        color: #1e293b;
        font-size: 1.75rem;
        font-weight: 700;
        margin: 2rem 0 1rem 0;
        padding-bottom: 1rem;
        border-bottom: 2px solid #e2e8f0;
    }

    h3 {
        color: #2563eb;
        font-size: 1.25rem;
        font-weight: 600;
        margin: 1.5rem 0 0.75rem 0;
    }

    h4 {
        color: #475569;
        font-weight: 600;
    }

    /* ─── Texto General ─── */
    p {
        color: #475569;
        line-height: 1.6;
        margin-bottom: 1rem;
    }

    /* ─── Tablas ─── */
    table {
        width: 100%;
        border-collapse: collapse;
        margin: 1.5rem 0;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
        border-radius: 12px;
        overflow: hidden;
    }

    th {
        background: linear-gradient(135deg, #2563eb 0%, #1e40af 100%);
        color: white;
        padding: 1rem;
        text-align: left;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.5px;
        font-size: 0.85rem;
    }

    td {
        padding: 0.875rem 1rem;
        border-bottom: 1px solid #e2e8f0;
        color: #475569;
    }

    tr:hover {
        background: #f8fafc;
    }

    /* ─── Divisores ─── */
    hr {
        border: none;
        height: 1px;
        background: linear-gradient(90deg, transparent, #e2e8f0, transparent);
        margin: 2rem 0;
    }

    /* ─── Expander ─── */
    .streamlit-expanderHeader {
        border-radius: 10px !important;
        font-weight: 600 !important;
        background: linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%) !important;
        border: 2px solid #e2e8f0 !important;
        transition: all 0.2s ease !important;
    }

    .streamlit-expanderHeader:hover {
        border-color: #2563eb !important;
        box-shadow: 0 4px 12px rgba(37, 99, 235, 0.1) !important;
    }

    /* ─── Slider en Sidebar ─── */
    [data-testid="stSidebar"] .stSlider {
        padding: 0;
        margin: 1rem 0;
    }

    [data-testid="stSidebar"] .stSlider > div > div > div > div {
        background: linear-gradient(90deg, #2563eb, #1e40af) !important;
        border-radius: 4px;
    }

    [data-testid="stSidebar"] .stSlider label {
        font-weight: 600;
        color: #1e293b;
    }

    /* ─── Select Slider en Sidebar ─── */
    [data-testid="stSidebar"] .stSelectSlider {
        margin: 1rem 0;
    }

    [data-testid="stSidebar"] .stSelectSlider label {
        font-weight: 600;
        color: #1e293b;
    }

    /* ─── Download Button ─── */
    .stDownloadButton > button {
        background: linear-gradient(135deg, #10b981 0%, #059669 100%) !important;
        box-shadow: 0 4px 12px rgba(16, 185, 129, 0.3) !important;
    }

    .stDownloadButton > button:hover {
        box-shadow: 0 8px 20px rgba(16, 185, 129, 0.4) !important;
    }

    /* ─── Animaciones ─── */
    @keyframes fadeIn {
        from {
            opacity: 0;
            transform: translateY(10px);
        }
        to {
            opacity: 1;
            transform: translateY(0);
        }
    }

    .stMetric, .stAlert {
        animation: fadeIn 0.3s ease-out;
    }

    /* ─── Responsive ─── */
    @media (max-width: 768px) {
        h1 {
            font-size: 1.75rem;
        }

        [data-testid="stRadio"] {
            flex-direction: column;
        }
    }
</style>
""", unsafe_allow_html=True)


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _template_label(t: TemplateType) -> str:
    return {
        TemplateType.EXECUTIVE: "📊 Resumen Ejecutivo",
        TemplateType.TECHNICAL: "🛠️ Resumen Técnico",
        TemplateType.MANAGEMENT: "📋 Resumen de Gestión",
    }[t]


def _storage_label(s: StorageTarget) -> str:
    return {
        StorageTarget.LOCAL: "💾 Local",
        StorageTarget.GOOGLE_DRIVE: "☁️ Google Drive",
        StorageTarget.GITHUB: "🐙 GitHub",
    }[s]


def _priority_color(priority: str) -> str:
    return {"Alta": "#ef5350", "Media": "#ffa726", "Baja": "#66bb6a"}.get(priority, "#90a4ae")


# ─── Sidebar ──────────────────────────────────────────────────────────────────

def render_sidebar():
    with st.sidebar:
        st.markdown("## 🧠 Meeting Intelligence")
        st.markdown(f"*v{settings.app_version}*")
        st.divider()

        # Navigation
        page = st.radio(
            "Navegación",
            ["🚀 Procesar Reunión", "🔄 Modo Comparación", "📜 Historial"],
            label_visibility="collapsed",
        )
        st.divider()

        # Model selection
        st.markdown("### 🤖 Modelo de IA")
        model_options = list(settings.model_catalogue.keys())
        selected_model = st.selectbox("Seleccionar modelo", model_options, index=0)

        # Template selection
        st.markdown("### 📝 Plantilla")
        template_options = {_template_label(t): t for t in TemplateType}
        selected_template_label = st.selectbox("Tipo de resumen", list(template_options.keys()))
        selected_template = template_options[selected_template_label]

        # Storage selection
        st.markdown("### 💾 Almacenamiento")
        storage_options = {_storage_label(s): s for s in StorageTarget}
        selected_storage_label = st.selectbox("Destino", list(storage_options.keys()))
        selected_storage = storage_options[selected_storage_label]

        # Advanced config
        with st.expander("⚙️ Configuración avanzada"):
            temperature = st.slider("Temperatura", 0.0, 1.5, 0.3, 0.05,
                                    help="Mayor temperatura = respuestas más creativas")
            max_tokens = st.select_slider(
                "Máx. tokens respuesta",
                options=[1024, 2048, 4096, 8192, 16384],
                value=4096,
            )
            st.caption(f"Max file size: {settings.max_file_size_mb} MB")

        st.divider()
        st.caption("KAVANTIC S.A.S. © 2025")

    return page, selected_model, selected_template, selected_storage, temperature, max_tokens


# ─── Page: Process ────────────────────────────────────────────────────────────

def render_process_page(model: str, template: TemplateType, storage: StorageTarget,
                         temperature: float, max_tokens: int):
    # Header moderno
    st.markdown("""
        <div style="background: linear-gradient(135deg, #2563eb 0%, #1e40af 100%); 
                    padding: 3rem 2rem; border-radius: 16px; margin-bottom: 2rem;
                    box-shadow: 0 20px 40px rgba(37, 99, 235, 0.15);">
            <h1 style="color: white; margin: 0; font-size: 2.5rem; font-weight: 700;">🚀 Procesar Reunión</h1>
            <p style="color: rgba(255,255,255,0.95); margin: 0.75rem 0 0 0; font-size: 1.1rem;">
                Carga un documento y deja que la IA genere resúmenes inteligentes y estructurados
            </p>
        </div>
    """, unsafe_allow_html=True)

    col_upload, col_prompt = st.columns([1, 1], gap="large")

    with col_upload:
        st.markdown("#### 📁 Documento")
        uploaded = st.file_uploader(
            "Carga tu PDF o DOCX",
            type=["pdf", "docx"],
            help=f"Máximo {settings.max_file_size_mb} MB",
            label_visibility="collapsed"
        )
        if uploaded:
            size_kb = uploaded.size / 1024
            st.success(f"✅ **{uploaded.name}** — {size_kb:.1f} KB")

    with col_prompt:
        st.markdown("#### 💬 Prompt Personalizado")
        custom_prompt = st.text_area(
            "Instrucciones adicionales (opcional)",
            placeholder='Ej: "Resalta todas las tareas de ciberseguridad y marca las fechas críticas"',
            height=120,
            label_visibility="collapsed",
        )
        st.caption("💡 Se combinará con la plantilla seleccionada en el panel lateral.")

    st.divider()

    # Config summary
    cfg_col1, cfg_col2, cfg_col3, cfg_col4 = st.columns(4)
    cfg_col1.metric("🤖 Modelo", model.split("(")[0].strip())
    cfg_col2.metric("📝 Plantilla", template.value.title())
    cfg_col3.metric("💾 Destino", storage.value.replace("_", " ").title())
    cfg_col4.metric("🌡️ Temperatura", str(temperature))

    st.divider()

    if not uploaded:
        st.info("⬆️ Carga un documento para comenzar el análisis.")
        return

    if st.button("⚡ Generar Resumen Inteligente", type="primary", use_container_width=True):
        _run_processing(uploaded, model, template, storage, temperature, max_tokens, custom_prompt)


def _run_processing(uploaded, model, template, storage, temperature, max_tokens, custom_prompt):
    orchestrator = MeetingOrchestrator()
    file_bytes = uploaded.read()

    progress = st.progress(0, text="Iniciando pipeline...")
    status = st.status("Procesando documento...", expanded=True)

    try:
        with status:
            st.write("📄 Validando y extrayendo texto del documento...")
            progress.progress(20, text="Extrayendo texto...")

            st.write(f"🤖 Enviando a {model} — plantilla: {template.value}...")
            progress.progress(50, text="Generando con IA...")

            summary, bundle, storage_result = orchestrator.process(
                file_bytes=file_bytes,
                filename=uploaded.name,
                model_label=model,
                template_type=template,
                storage_target=storage,
                custom_instructions=custom_prompt or None,
                temperature=temperature,
                max_tokens=max_tokens,
            )

            progress.progress(80, text="Exportando...")
            st.write(f"💾 Guardando en {storage.value}...")
            progress.progress(100, text="¡Completado!")
            status.update(label="✅ Procesamiento completado", state="complete")

        _render_results(summary, bundle, storage_result)

    except Exception as e:
        progress.empty()
        status.update(label="❌ Error en el procesamiento", state="error")
        st.error(f"**Error:** {str(e)}")
        with st.expander("Ver detalles del error"):
            import traceback
            st.code(traceback.format_exc())


def _render_results(summary, bundle, storage_result):
    st.divider()
    
    # Header mejorado para resultados
    st.markdown("""
        <div style="background: linear-gradient(135deg, rgba(37, 99, 235, 0.1) 0%, rgba(139, 92, 246, 0.1) 100%); 
                    padding: 1.5rem 1.5rem; border-radius: 12px; 
                    border-left: 4px solid #2563eb; margin-bottom: 1.5rem;">
            <h2 style="color: #0f172a; margin: 0; font-size: 1.75rem;">📊 Resultados del Procesamiento</h2>
            <p style="color: #475569; margin: 0.5rem 0 0 0;">Tu documento ha sido procesado exitosamente</p>
        </div>
    """, unsafe_allow_html=True)

    # Metrics row
    llm = summary.llm_response_meta
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("⏱️ Tiempo", f"{llm.latency_seconds:.1f}s" if llm else "—")
    m2.metric("🔢 Tokens", f"{llm.tokens_total:,}" if llm else "—")
    m3.metric("✅ Acciones", str(len(summary.action_items.tasks)))
    m4.metric("📄 Palabras orig.", f"{summary.document_metadata.word_count:,}" if summary.document_metadata.word_count else "—")

    # Tabs
    tab_summary, tab_actions, tab_json, tab_storage = st.tabs(
        ["📄 Resumen", "✅ Acciones", "🔧 JSON", "💾 Almacenamiento"]
    )

    with tab_summary:
        st.markdown(summary.summary_markdown)
        
        st.divider()
        
        # Sección de descarga mejorada
        st.markdown("""
            <div style="background: linear-gradient(135deg, rgba(16, 185, 129, 0.1) 0%, rgba(37, 99, 235, 0.1) 100%); 
                        padding: 1.5rem; border-radius: 12px; border-left: 4px solid #10b981; margin-bottom: 1.5rem;">
                <h4 style="color: #0f172a; margin: 0;">📥 Descargar Resumen</h4>
                <p style="color: #475569; margin: 0.5rem 0 0 0; font-size: 0.95rem;">Selecciona el formato que prefieres</p>
            </div>
        """, unsafe_allow_html=True)
        
        # Initialize cache for exports in session state
        if "cached_exports" not in st.session_state:
            st.session_state.cached_exports = {}
        
        # Create unique cache key based on summary content hash
        summary_hash = hashlib.md5(summary.summary_markdown.encode()).hexdigest()[:8]
        
        # Format selection with radio buttons (horizontal)
        selected_format = st.radio(
            "Elige formato de exportación:",
            [ExportFormat.MARKDOWN, ExportFormat.PDF, ExportFormat.DOC],
            format_func=lambda x: {"markdown": "📄 Markdown", "pdf": "📕 PDF", "docx": "📘 Word"}[x.value],
            horizontal=True,
            label_visibility="collapsed",
            index=1,
            key=f"export_format_radio_{summary_hash}"
        )
        
        # Create unique cache key for this export
        cache_key = f"{selected_format.value}_{summary_hash}"
        
        # Generate file only if not in cache
        if cache_key not in st.session_state.cached_exports:
            try:
                with st.spinner(f"🔄 Generando {selected_format.value.upper()}..."):
                    export_service = ExportService()
                    content_bytes, extension = export_service.export_to_format(summary, selected_format)
                    st.session_state.cached_exports[cache_key] = (content_bytes, extension)
                st.success(f"✅ {extension.upper()} generado correctamente")
            except Exception as e:
                st.error(f"❌ Error al generar {selected_format.value.upper()}: {str(e)}")
                content_bytes, extension = None, None
        else:
            content_bytes, extension = st.session_state.cached_exports[cache_key]
        
        # Show download button if file was generated
        if content_bytes is not None:
            mime_types = {
                "md": "text/markdown",
                "pdf": "application/pdf",
                "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            }
            
            col_dl, col_info = st.columns([2, 1])
            with col_dl:
                st.download_button(
                    label=f"💾 Descargar {extension.upper()}",
                    data=content_bytes,
                    file_name=f"{bundle.filename_base}.{extension}",
                    mime=mime_types[extension],
                    use_container_width=True,
                    key=f"download_{cache_key}"
                )
            
            with col_info:
                size_kb = len(content_bytes) / 1024
                st.caption(f"📊 {size_kb:.1f} KB")

    with tab_actions:
        tasks = summary.action_items.tasks
        if not tasks:
            st.info("No se identificaron acciones específicas.")
        else:
            for i, task in enumerate(tasks, 1):
                color = _priority_color(task.priority.value)
                with st.container():
                    st.markdown(
                        f"""<div class="metric-card" style="border-left-color:{color}">
                        <b>#{i} — {task.task}</b><br/>
                        👤 {task.owner} &nbsp;|&nbsp;
                        🎯 <span style="color:{color}">{task.priority.value}</span> &nbsp;|&nbsp;
                        📅 {task.due_date or 'Sin fecha'}
                        </div>""",
                        unsafe_allow_html=True,
                    )

    with tab_json:
        st.json(json.loads(bundle.json_content))
        st.download_button(
            "⬇️ Descargar JSON",
            data=bundle.json_content.encode("utf-8"),
            file_name=f"{bundle.filename_base}.json",
            mime="application/json",
            use_container_width=True,
        )

    with tab_storage:
        if storage_result.success:
            st.success(f"✅ Archivos guardados exitosamente")
            st.markdown(f"**Destino:** `{storage_result.target.value}`")
            st.markdown(f"**Ubicación:** `{storage_result.location}`")
            if storage_result.url:
                st.markdown(f"**URL:** [{storage_result.url}]({storage_result.url})")
        else:
            st.error(f"❌ Error al guardar: {storage_result.error_message}")


# ─── Page: Comparison ─────────────────────────────────────────────────────────

def render_comparison_page(template: TemplateType):
    st.title("🔄 Modo Comparación")
    st.caption("Ejecuta el mismo documento con múltiples modelos y compara los resultados")

    col1, col2 = st.columns([1, 1], gap="large")

    with col1:
        uploaded = st.file_uploader("📁 Documento", type=["pdf", "docx"])

    with col2:
        all_models = list(settings.model_catalogue.keys())
        selected_models = st.multiselect(
            "🤖 Modelos a comparar (mín. 2)",
            all_models,
            default=all_models[:2],
            help="Selecciona 2 o más modelos",
        )

    custom_prompt = st.text_area(
        "Instrucciones adicionales (opcional)", height=80, label_visibility="visible"
    )

    if not uploaded:
        st.info("⬆️ Carga un documento para continuar.")
        return

    if len(selected_models) < 2:
        st.warning("Selecciona al menos 2 modelos para comparar.")
        return

    if st.button("⚡ Comparar Modelos", type="primary", use_container_width=True):
        orchestrator = MeetingOrchestrator()
        file_bytes = uploaded.read()

        with st.spinner(f"Procesando con {len(selected_models)} modelos..."):
            results = orchestrator.process_comparison(
                file_bytes=file_bytes,
                filename=uploaded.name,
                model_labels=selected_models,
                template_type=template,
                custom_instructions=custom_prompt or None,
            )

        if not results:
            st.error("No se pudo procesar ningún modelo.")
            return

        st.divider()
        st.markdown(f"## Comparación — {len(results)} modelos")

        # Side-by-side metrics
        metrics_cols = st.columns(len(results))
        for col, (label, summary) in zip(metrics_cols, results.items()):
            llm = summary.llm_response_meta
            with col:
                st.markdown(f"**{label}**")
                st.metric("⏱️ Latencia", f"{llm.latency_seconds:.1f}s" if llm else "—")
                st.metric("🔢 Tokens", f"{llm.tokens_total:,}" if llm else "—")
                st.metric("📋 Acciones", str(len(summary.action_items.tasks)))

        st.divider()

        # Summaries side-by-side
        cols = st.columns(len(results))
        for col, (label, summary) in zip(cols, results.items()):
            with col:
                st.markdown(f"#### 📄 {label}")
                with st.container(height=600):
                    st.markdown(summary.summary_markdown)


# ─── Page: History ────────────────────────────────────────────────────────────

def render_history_page():
    st.title("📜 Historial de Ejecuciones")

    orchestrator = MeetingOrchestrator()
    records = orchestrator.get_history()

    if not records:
        st.info("No hay ejecuciones registradas todavía.")
        return

    # Summary metrics
    total_tokens = sum(r.tokens_total for r in records)
    avg_latency = sum(r.latency_seconds for r in records) / len(records)
    h1, h2, h3, h4 = st.columns(4)
    h1.metric("📊 Total ejecuciones", str(len(records)))
    h2.metric("🔢 Tokens totales", f"{total_tokens:,}")
    h3.metric("⏱️ Latencia promedio", f"{avg_latency:.1f}s")
    h4.metric("📋 Modelos usados", str(len({r.model_id for r in records})))

    st.divider()

    # Filter
    filter_model = st.selectbox(
        "Filtrar por modelo",
        ["Todos"] + list({r.model_id for r in records}),
    )
    filtered = records if filter_model == "Todos" else [r for r in records if r.model_id == filter_model]

    # Table
    for record in reversed(filtered):
        with st.expander(
            f"📄 {record.filename} — {record.model_id} — {record.executed_at.strftime('%Y-%m-%d %H:%M')}"
        ):
            c1, c2, c3, c4 = st.columns(4)
            c1.markdown(f"**Plantilla:** {record.template.value}")
            c2.markdown(f"**Provider:** {record.provider.value}")
            c3.markdown(f"**Tokens:** {record.tokens_total:,}")
            c4.markdown(f"**Latencia:** {record.latency_seconds:.1f}s")
            if record.summary_snippet:
                st.caption(f"Preview: {record.summary_snippet[:200]}...")
            if record.storage_location:
                st.markdown(f"**Ubicación:** `{record.storage_location}`")


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    page, model, template, storage, temperature, max_tokens = render_sidebar()

    if page == "🚀 Procesar Reunión":
        render_process_page(model, template, storage, temperature, max_tokens)
    elif page == "🔄 Modo Comparación":
        render_comparison_page(template)
    elif page == "📜 Historial":
        render_history_page()


if __name__ == "__main__":
    main()
