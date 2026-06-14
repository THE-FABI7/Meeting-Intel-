"""
Export service — generates Markdown, PDF, and DOCX artifacts from a MeetingSummary.
Fixes:
  - PDF/DOCX ya no incluyen la cabecera con modelo/tokens/latencia
  - Nombre del archivo refleja el documento original
  - Renderizado de Markdown mejorado (bold, listas, emojis, links)
"""
from __future__ import annotations
import json, re
from datetime import datetime
from io import BytesIO
from models.domain import ExportBundle, ExportFormat, MeetingSummary
from utils.logging_config import get_logger

from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_JUSTIFY
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable, ListFlowable, ListItem
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT

from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

log = get_logger(__name__)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _strip_emoji(text: str) -> str:
    """Remove emoji characters that ReportLab cannot render."""
    return re.sub(
        r'[\U00010000-\U0010ffff'
        r'\U0001F300-\U0001F9FF'
        r'\u2600-\u26FF'
        r'\u2700-\u27BF'
        r'\u2300-\u23FF'
        r'\u25A0-\u25FF'
        r'\u2B50\u2B55'
        r'\u231A\u231B'
        r'\u23E9-\u23F3'
        r']',
        '', text
    ).strip()


def _md_to_rl(text: str) -> str:
    """Convert inline Markdown to ReportLab XML tags."""
    # Escape XML special chars first (except & already handled)
    text = text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    # Bold+italic ***text***
    text = re.sub(r'\*\*\*(.+?)\*\*\*', r'<b><i>\1</i></b>', text)
    # Bold **text**
    text = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', text)
    # Italic *text*
    text = re.sub(r'\*(.+?)\*', r'<i>\1</i>', text)
    # Inline code `text`
    text = re.sub(r'`(.+?)`', r'<font name="Courier">\1</font>', text)
    return text


def _parse_markdown_blocks(md_text: str) -> list[dict]:
    """
    Parse markdown into a list of block dicts:
      {"type": "h1"|"h2"|"h3"|"bullet"|"numbered"|"hr"|"para"|"blank", "text": str, "level": int}
    """
    blocks = []
    lines = md_text.split('\n')
    i = 0
    numbered_re = re.compile(r'^\d+\.\s+(.*)')

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            blocks.append({"type": "blank"})
        elif stripped.startswith('---') and len(stripped) >= 3 and set(stripped) == {'-'}:
            blocks.append({"type": "hr"})
        elif stripped.startswith('### '):
            blocks.append({"type": "h3", "text": stripped[4:].strip()})
        elif stripped.startswith('## '):
            blocks.append({"type": "h2", "text": stripped[3:].strip()})
        elif stripped.startswith('# '):
            blocks.append({"type": "h1", "text": stripped[2:].strip()})
        elif stripped.startswith('- ') or stripped.startswith('* '):
            blocks.append({"type": "bullet", "text": stripped[2:].strip()})
        elif numbered_re.match(stripped):
            m = numbered_re.match(stripped)
            blocks.append({"type": "numbered", "text": m.group(1).strip()})
        elif stripped.startswith('> '):
            blocks.append({"type": "quote", "text": stripped[2:].strip()})
        elif stripped.startswith('|'):
            # Table row — collect all table rows
            table_lines = [stripped]
            while i + 1 < len(lines) and lines[i + 1].strip().startswith('|'):
                i += 1
                table_lines.append(lines[i].strip())
            blocks.append({"type": "table", "rows": table_lines})
        else:
            blocks.append({"type": "para", "text": stripped})

        i += 1

    return blocks


# ── ExportService ─────────────────────────────────────────────────────────────

class ExportService:
    """Converts a MeetingSummary into exportable byte payloads."""

    # ── Public API ────────────────────────────────────────────────────────────

    def build_bundle(self, summary: MeetingSummary) -> ExportBundle:
        markdown = self._build_markdown(summary)
        json_str = self._build_json(summary)
        filename_base = self._build_filename(summary)
        log.info("export_bundle_created", filename_base=filename_base)
        return ExportBundle(
            markdown_content=markdown,
            json_content=json_str,
            filename_base=filename_base,
        )

    def export_to_format(self, summary: MeetingSummary, export_format: ExportFormat) -> tuple[bytes, str]:
        if export_format == ExportFormat.MARKDOWN:
            return self._build_markdown(summary).encode("utf-8"), "md"
        elif export_format == ExportFormat.PDF:
            return self._build_pdf(summary), "pdf"
        elif export_format == ExportFormat.DOC:
            return self._build_doc(summary), "docx"
        else:
            raise ValueError(f"Unsupported export format: {export_format}")

    # ── Filename ──────────────────────────────────────────────────────────────

    def _build_filename(self, summary: MeetingSummary) -> str:
        """Timestamp + original document name stem + template."""
        ts = summary.generated_at.strftime("%Y%m%d_%H%M%S")
        # Use the original uploaded filename, strip extension
        raw_stem = summary.document_metadata.filename.rsplit(".", 1)[0]
        safe_stem = "".join(c if c.isalnum() or c in "-_" else "_" for c in raw_stem)[:40]
        return f"{ts}_{safe_stem}_{summary.template_used.value}"

    # ── Markdown export ───────────────────────────────────────────────────────

    def _build_markdown(self, summary: MeetingSummary) -> str:
        """Clean markdown export — YAML front-matter with only relevant fields."""
        meta = summary.document_metadata
        header = (
            f"---\n"
            f"generado: {summary.generated_at.strftime('%Y-%m-%d %H:%M')}\n"
            f"archivo: {meta.filename}\n"
            f"plantilla: {summary.template_used.value}\n"
            f"---\n\n"
        )
        tasks_section = self._build_tasks_markdown(summary)
        return f"{header}{summary.summary_markdown}\n\n{tasks_section}"

    def _build_tasks_markdown(self, summary: MeetingSummary) -> str:
        tasks = summary.action_items.tasks
        if not tasks:
            return "## 📋 Acciones Identificadas\n\n_No se identificaron acciones._\n"
        rows = [
            "## 📋 Acciones Identificadas\n",
            "| # | Tarea | Responsable | Prioridad | Fecha límite |",
            "|---|-------|-------------|-----------|--------------|",
        ]
        for i, t in enumerate(tasks, 1):
            due = t.due_date or "—"
            rows.append(f"| {i} | {t.task} | {t.owner} | {t.priority.value} | {due} |")
        return "\n".join(rows) + "\n"

    # ── JSON export ───────────────────────────────────────────────────────────

    def _build_json(self, summary: MeetingSummary) -> str:
        llm = summary.llm_response_meta
        payload = {
            "metadata": {
                "generado": summary.generated_at.isoformat(),
                "archivo": summary.document_metadata.filename,
                "palabras": summary.document_metadata.word_count,
                "plantilla": summary.template_used.value,
                "modelo": summary.model_config_used.model_id,
                "tokens_total": llm.tokens_total if llm else 0,
                "latencia_segundos": llm.latency_seconds if llm else 0,
            },
            "resumen_markdown": summary.summary_markdown,
            "tareas": [
                {
                    "tarea": t.task,
                    "responsable": t.owner,
                    "prioridad": t.priority.value,
                    "fecha_limite": t.due_date,
                    "notas": t.notes,
                }
                for t in summary.action_items.tasks
            ],
        }
        return json.dumps(payload, ensure_ascii=False, indent=2)

    # ── PDF export ────────────────────────────────────────────────────────────

    def _build_pdf(self, summary: MeetingSummary) -> bytes:
        buffer = BytesIO()
        doc = SimpleDocTemplate(
            buffer, pagesize=letter,
            rightMargin=0.85 * inch, leftMargin=0.85 * inch,
            topMargin=0.9 * inch, bottomMargin=0.9 * inch,
        )

        styles = getSampleStyleSheet()
        TEAL   = colors.HexColor('#0F766E')
        TEAL2  = colors.HexColor('#134E4A')
        GRAY   = colors.HexColor('#6B7280')
        LGRAY  = colors.HexColor('#F3F4F6')
        BORDER = colors.HexColor('#E5E7EB')

        # Style palette
        s_title = ParagraphStyle(
            'DocTitle', parent=styles['Normal'],
            fontSize=22, textColor=TEAL2, fontName='Helvetica-Bold',
            spaceAfter=4, alignment=TA_LEFT, leading=28,
        )
        s_subtitle = ParagraphStyle(
            'DocSubtitle', parent=styles['Normal'],
            fontSize=11, textColor=GRAY, fontName='Helvetica',
            spaceAfter=14, alignment=TA_LEFT,
        )
        s_h2 = ParagraphStyle(
            'H2', parent=styles['Normal'],
            fontSize=13, textColor=TEAL, fontName='Helvetica-Bold',
            spaceBefore=14, spaceAfter=5, leading=17,
        )
        s_h3 = ParagraphStyle(
            'H3', parent=styles['Normal'],
            fontSize=11, textColor=TEAL2, fontName='Helvetica-Bold',
            spaceBefore=8, spaceAfter=4, leading=15,
        )
        s_body = ParagraphStyle(
            'Body', parent=styles['Normal'],
            fontSize=10.5, textColor=colors.HexColor('#111827'),
            spaceAfter=6, leading=16, alignment=TA_JUSTIFY,
        )
        s_bullet = ParagraphStyle(
            'Bullet', parent=styles['Normal'],
            fontSize=10.5, textColor=colors.HexColor('#374151'),
            spaceAfter=4, leading=15, leftIndent=14,
            bulletIndent=0, bulletFontSize=10,
        )
        s_quote = ParagraphStyle(
            'Quote', parent=styles['Normal'],
            fontSize=10, textColor=GRAY, fontName='Helvetica-Oblique',
            leftIndent=18, spaceAfter=6, leading=15,
            borderPadding=(4, 8, 4, 8),
        )
        s_table_hdr = ParagraphStyle(
            'TblHdr', parent=styles['Normal'],
            fontSize=9, textColor=colors.white, fontName='Helvetica-Bold',
        )
        s_table_cell = ParagraphStyle(
            'TblCell', parent=styles['Normal'],
            fontSize=9, textColor=colors.HexColor('#111827'),
        )

        story = []

        # ── Document title (filename without extension) ──
        doc_name = summary.document_metadata.filename.rsplit(".", 1)[0]
        tmpl_labels = {
            "executive": "Resumen Ejecutivo",
            "technical":  "Resumen Técnico",
            "management": "Resumen de Gestión",
        }
        tmpl_label = tmpl_labels.get(summary.template_used.value, summary.template_used.value.title())

        story.append(Paragraph(_md_to_rl(doc_name), s_title))
        story.append(Paragraph(
            f"{tmpl_label}  ·  {summary.generated_at.strftime('%d/%m/%Y %H:%M')}",
            s_subtitle,
        ))
        story.append(HRFlowable(width="100%", thickness=1.5, color=TEAL, spaceAfter=16))

        # ── Parse and render summary markdown ──
        blocks = _parse_markdown_blocks(summary.summary_markdown)
        bullet_buffer: list[str] = []
        numbered_buffer: list[str] = []

        def flush_bullets():
            if bullet_buffer:
                items = [
                    ListItem(Paragraph(_md_to_rl(_strip_emoji(t)), s_bullet), bulletColor=TEAL, value='bullet')
                    for t in bullet_buffer
                ]
                story.append(ListFlowable(items, bulletType='bullet', leftIndent=12, bulletFontSize=8, spaceAfter=6))
                bullet_buffer.clear()

        def flush_numbered():
            if numbered_buffer:
                items = [
                    ListItem(Paragraph(_md_to_rl(_strip_emoji(t)), s_bullet))
                    for t in numbered_buffer
                ]
                story.append(ListFlowable(items, bulletType='1', leftIndent=14, spaceAfter=6))
                numbered_buffer.clear()

        for block in blocks:
            btype = block.get("type")
            text  = block.get("text", "")

            if btype == "blank":
                flush_bullets(); flush_numbered()
                story.append(Spacer(1, 0.06 * inch))

            elif btype == "hr":
                flush_bullets(); flush_numbered()
                story.append(HRFlowable(width="100%", thickness=0.5, color=BORDER, spaceAfter=8, spaceBefore=8))

            elif btype == "h1":
                flush_bullets(); flush_numbered()
                clean = _strip_emoji(text)
                story.append(Paragraph(_md_to_rl(clean), s_h2))

            elif btype == "h2":
                flush_bullets(); flush_numbered()
                clean = _strip_emoji(text)
                story.append(Paragraph(_md_to_rl(clean), s_h2))
                story.append(HRFlowable(width="100%", thickness=0.5, color=BORDER, spaceBefore=2, spaceAfter=6))

            elif btype == "h3":
                flush_bullets(); flush_numbered()
                clean = _strip_emoji(text)
                story.append(Paragraph(_md_to_rl(clean), s_h3))

            elif btype == "bullet":
                flush_numbered()
                bullet_buffer.append(text)

            elif btype == "numbered":
                flush_bullets()
                numbered_buffer.append(text)

            elif btype == "quote":
                flush_bullets(); flush_numbered()
                story.append(Paragraph(f"<i>{_md_to_rl(_strip_emoji(text))}</i>", s_quote))

            elif btype == "table":
                flush_bullets(); flush_numbered()
                rows_raw = block.get("rows", [])
                # Filter out separator lines (|---|---|)
                table_rows = [r for r in rows_raw if not re.match(r'^\|[-| :]+\|$', r)]
                if len(table_rows) >= 1:
                    parsed = []
                    for row in table_rows:
                        cells = [c.strip() for c in row.strip('|').split('|')]
                        parsed.append(cells)
                    # Normalize column count
                    ncols = max(len(r) for r in parsed)
                    for r in parsed:
                        while len(r) < ncols: r.append('')

                    # Build table data with Paragraphs
                    tdata = []
                    for ri, row in enumerate(parsed):
                        style = s_table_hdr if ri == 0 else s_table_cell
                        tdata.append([Paragraph(_md_to_rl(_strip_emoji(c)), style) for c in row])

                    col_w = (6.5 * inch) / ncols
                    tbl = Table(tdata, colWidths=[col_w] * ncols, repeatRows=1)
                    tbl.setStyle(TableStyle([
                        ('BACKGROUND',  (0, 0), (-1, 0),  TEAL),
                        ('BACKGROUND',  (0, 1), (-1, -1), colors.white),
                        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, LGRAY]),
                        ('GRID',        (0, 0), (-1, -1), 0.5, BORDER),
                        ('ALIGN',       (0, 0), (-1, -1), 'LEFT'),
                        ('VALIGN',      (0, 0), (-1, -1), 'TOP'),
                        ('TOPPADDING',  (0, 0), (-1, -1), 5),
                        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
                        ('LEFTPADDING', (0, 0), (-1, -1), 6),
                    ]))
                    story.append(tbl)
                    story.append(Spacer(1, 0.1 * inch))

            elif btype == "para":
                flush_bullets(); flush_numbered()
                if text:
                    story.append(Paragraph(_md_to_rl(_strip_emoji(text)), s_body))

        flush_bullets()
        flush_numbered()

        # ── Action items table ──
        tasks = summary.action_items.tasks
        story.append(Spacer(1, 0.2 * inch))
        story.append(HRFlowable(width="100%", thickness=1, color=TEAL, spaceAfter=10))
        story.append(Paragraph("Acciones Identificadas", s_h2))

        if tasks:
            PRIORITY_COLORS = {
                "Alta":  colors.HexColor('#FEE2E2'),
                "Media": colors.HexColor('#FEF3C7'),
                "Baja":  colors.HexColor('#D1FAE5'),
            }
            task_data = [[
                Paragraph("N°", s_table_hdr),
                Paragraph("Tarea", s_table_hdr),
                Paragraph("Responsable", s_table_hdr),
                Paragraph("Prioridad", s_table_hdr),
                Paragraph("Fecha límite", s_table_hdr),
            ]]
            for i, t in enumerate(tasks, 1):
                due = t.due_date or "—"
                task_data.append([
                    Paragraph(str(i), s_table_cell),
                    Paragraph(_md_to_rl(t.task), s_table_cell),
                    Paragraph(_md_to_rl(t.owner), s_table_cell),
                    Paragraph(t.priority.value, s_table_cell),
                    Paragraph(due, s_table_cell),
                ])

            tasks_tbl = Table(
                task_data,
                colWidths=[0.35*inch, 2.8*inch, 1.4*inch, 0.9*inch, 1.05*inch],
                repeatRows=1,
            )
            # Priority row colors
            style_cmds = [
                ('BACKGROUND',  (0, 0), (-1, 0),  TEAL),
                ('GRID',        (0, 0), (-1, -1), 0.5, BORDER),
                ('ALIGN',       (0, 0), (-1, -1), 'LEFT'),
                ('VALIGN',      (0, 0), (-1, -1), 'TOP'),
                ('TOPPADDING',  (0, 0), (-1, -1), 5),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
                ('LEFTPADDING', (0, 0), (-1, -1), 6),
            ]
            for i, t in enumerate(tasks, 1):
                pc = PRIORITY_COLORS.get(t.priority.value, colors.white)
                style_cmds.append(('BACKGROUND', (3, i), (3, i), pc))
            tasks_tbl.setStyle(TableStyle(style_cmds))
            story.append(tasks_tbl)
        else:
            story.append(Paragraph("No se identificaron acciones.", s_body))

        doc.build(story)
        pdf_bytes = buffer.getvalue()
        buffer.close()
        return pdf_bytes

    # ── DOCX export ───────────────────────────────────────────────────────────

    def _build_doc(self, summary: MeetingSummary) -> bytes:
        doc = Document()

        # ── Page margins ──
        for section in doc.sections:
            section.top_margin    = Inches(1.0)
            section.bottom_margin = Inches(1.0)
            section.left_margin   = Inches(1.1)
            section.right_margin  = Inches(1.1)

        TEAL = RGBColor(0x0F, 0x76, 0x6E)
        GRAY = RGBColor(0x6B, 0x72, 0x80)

        def add_run_styled(para, text, bold=False, italic=False, color=None, size=None):
            run = para.add_run(text)
            run.bold   = bold
            run.italic = italic
            if color: run.font.color.rgb = color
            if size:  run.font.size = Pt(size)
            return run

        # ── Document title (original filename, no extension) ──
        doc_name = summary.document_metadata.filename.rsplit(".", 1)[0]
        tmpl_labels = {
            "executive": "Resumen Ejecutivo",
            "technical":  "Resumen Técnico",
            "management": "Resumen de Gestión",
        }
        tmpl_label = tmpl_labels.get(summary.template_used.value, summary.template_used.value.title())
        date_str   = summary.generated_at.strftime("%d/%m/%Y %H:%M")

        title_para = doc.add_paragraph()
        title_para.alignment = WD_ALIGN_PARAGRAPH.LEFT
        add_run_styled(title_para, doc_name, bold=True, color=TEAL, size=20)

        sub_para = doc.add_paragraph()
        add_run_styled(sub_para, f"{tmpl_label}  ·  {date_str}", italic=True, color=GRAY, size=10)

        # Thin horizontal rule via bottom border on sub_para
        p = sub_para._p
        pPr = p.get_or_add_pPr()
        pBdr = OxmlElement('w:pBdr')
        bottom = OxmlElement('w:bottom')
        bottom.set(qn('w:val'), 'single')
        bottom.set(qn('w:sz'), '6')
        bottom.set(qn('w:space'), '4')
        bottom.set(qn('w:color'), '0F766E')
        pBdr.append(bottom)
        pPr.append(pBdr)

        doc.add_paragraph()  # spacing

        # ── Parse and render markdown ──
        blocks = _parse_markdown_blocks(summary.summary_markdown)

        def _apply_inline(para, text):
            """Apply bold/italic inline markdown to a paragraph."""
            segments = re.split(r'(\*\*\*.*?\*\*\*|\*\*.*?\*\*|\*.*?\*|`.*?`)', text)
            for seg in segments:
                if seg.startswith('***') and seg.endswith('***'):
                    r = para.add_run(seg[3:-3]); r.bold = True; r.italic = True
                elif seg.startswith('**') and seg.endswith('**'):
                    r = para.add_run(seg[2:-2]); r.bold = True
                elif seg.startswith('*') and seg.endswith('*') and len(seg) > 2:
                    r = para.add_run(seg[1:-1]); r.italic = True
                elif seg.startswith('`') and seg.endswith('`'):
                    r = para.add_run(seg[1:-1]); r.font.name = 'Courier New'; r.font.size = Pt(9)
                elif seg:
                    para.add_run(seg)

        for block in blocks:
            btype = block.get("type")
            text  = block.get("text", "")

            if btype == "blank":
                pass  # Word handles spacing via style spacing

            elif btype == "hr":
                p = doc.add_paragraph()
                pPr = p._p.get_or_add_pPr()
                pBdr = OxmlElement('w:pBdr')
                bot = OxmlElement('w:bottom')
                bot.set(qn('w:val'), 'single')
                bot.set(qn('w:sz'), '4')
                bot.set(qn('w:space'), '1')
                bot.set(qn('w:color'), 'E5E7EB')
                pBdr.append(bot)
                pPr.append(pBdr)

            elif btype in ("h1", "h2"):
                clean = _strip_emoji(text)
                h = doc.add_heading(level=2)
                h.clear()
                r = h.add_run(clean)
                r.bold = True
                r.font.color.rgb = TEAL
                r.font.size = Pt(13)

            elif btype == "h3":
                clean = _strip_emoji(text)
                h = doc.add_heading(level=3)
                h.clear()
                r = h.add_run(clean)
                r.bold = True
                r.font.color.rgb = RGBColor(0x13, 0x4E, 0x4A)
                r.font.size = Pt(11)

            elif btype == "bullet":
                p = doc.add_paragraph(style='List Bullet')
                _apply_inline(p, text)

            elif btype == "numbered":
                p = doc.add_paragraph(style='List Number')
                _apply_inline(p, text)

            elif btype == "quote":
                p = doc.add_paragraph()
                r = p.add_run(text)
                r.italic = True
                r.font.color.rgb = GRAY
                pPr = p._p.get_or_add_pPr()
                ind = OxmlElement('w:ind')
                ind.set(qn('w:left'), '360')
                pPr.append(ind)

            elif btype == "table":
                rows_raw = block.get("rows", [])
                table_rows = [r for r in rows_raw if not re.match(r'^\|[-| :]+\|$', r)]
                if len(table_rows) >= 1:
                    parsed = [[c.strip() for c in r.strip('|').split('|')] for r in table_rows]
                    ncols = max(len(r) for r in parsed)
                    for r in parsed:
                        while len(r) < ncols: r.append('')

                    tbl = doc.add_table(rows=len(parsed), cols=ncols)
                    tbl.style = 'Table Grid'

                    for ri, row in enumerate(parsed):
                        for ci, cell_text in enumerate(row):
                            cell = tbl.cell(ri, ci)
                            cell.text = ''
                            p = cell.paragraphs[0]
                            p.add_run(_strip_emoji(cell_text))
                            if ri == 0:
                                p.runs[0].bold = True
                                p.runs[0].font.color.rgb = RGBColor(255, 255, 255)
                                # Teal background for header row
                                tc_pr = cell._tc.get_or_add_tcPr()
                                shd = OxmlElement('w:shd')
                                shd.set(qn('w:val'), 'clear')
                                shd.set(qn('w:color'), 'auto')
                                shd.set(qn('w:fill'), '0F766E')
                                tc_pr.append(shd)
                    doc.add_paragraph()

            elif btype == "para":
                if text:
                    p = doc.add_paragraph()
                    _apply_inline(p, text)

        # ── Action items ──
        doc.add_paragraph()
        h = doc.add_heading(level=2)
        h.clear()
        r = h.add_run("Acciones Identificadas")
        r.bold = True; r.font.color.rgb = TEAL; r.font.size = Pt(13)

        tasks = summary.action_items.tasks
        if tasks:
            tbl = doc.add_table(rows=1 + len(tasks), cols=5)
            tbl.style = 'Table Grid'
            headers = ["N°", "Tarea", "Responsable", "Prioridad", "Fecha límite"]
            PRIORITY_BG = {"Alta": "FEE2E2", "Media": "FEF3C7", "Baja": "D1FAE5"}

            for ci, h_text in enumerate(headers):
                cell = tbl.cell(0, ci)
                cell.text = ''
                run = cell.paragraphs[0].add_run(h_text)
                run.bold = True; run.font.color.rgb = RGBColor(255, 255, 255)
                tc_pr = cell._tc.get_or_add_tcPr()
                shd = OxmlElement('w:shd')
                shd.set(qn('w:val'), 'clear')
                shd.set(qn('w:color'), 'auto')
                shd.set(qn('w:fill'), '0F766E')
                tc_pr.append(shd)

            for ri, task in enumerate(tasks, 1):
                row = tbl.rows[ri]
                vals = [str(ri), task.task, task.owner, task.priority.value, task.due_date or "—"]
                for ci, val in enumerate(vals):
                    cell = row.cells[ci]
                    cell.text = val
                    # Color-code priority cell
                    if ci == 3:
                        bg = PRIORITY_BG.get(task.priority.value, "FFFFFF")
                        tc_pr = cell._tc.get_or_add_tcPr()
                        shd = OxmlElement('w:shd')
                        shd.set(qn('w:val'), 'clear')
                        shd.set(qn('w:color'), 'auto')
                        shd.set(qn('w:fill'), bg)
                        tc_pr.append(shd)
        else:
            doc.add_paragraph("No se identificaron acciones.")

        buffer = BytesIO()
        doc.save(buffer)
        doc_bytes = buffer.getvalue()
        buffer.close()
        return doc_bytes
