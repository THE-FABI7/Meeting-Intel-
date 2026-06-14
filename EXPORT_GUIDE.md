# Guía de Exportación de Resúmenes

## Formatos Disponibles

El sistema ahora soporta exportar resúmenes en tres formatos:

### 1. **Markdown (.md)**
- Formato de texto plano con estructura legible
- Ideal para control de versiones (Git)
- Compatible con la mayoría de plataformas
- Incluye tablas y formateo básico

### 2. **PDF (.pdf)**
- Documento formateado profesional
- Incluye estilos y colores
- Optimizado para impresión
- Contiene metadata y tabla de acciones

### 3. **Word Document (.docx)**
- Documento editable en Microsoft Word
- Tablas formateadas
- Estilos profesionales
- Fácil de compartir y editar

---

## Uso Programático

### Importar el servicio
```python
from services.export_service import ExportService
from models.domain import ExportFormat, MeetingSummary
```

### Exportar en formato específico
```python
export_service = ExportService()

# Obtener el resumen (después de procesarlo con LLM)
summary: MeetingSummary = ...  # Tu resumen generado

# Exportar a formato deseado
for export_format in [ExportFormat.MARKDOWN, ExportFormat.PDF, ExportFormat.DOC]:
    content_bytes, extension = export_service.export_to_format(summary, export_format)
    
    # Guardar archivo
    filename = f"summary_{summary.template_used.value}.{extension}"
    with open(filename, 'wb') as f:
        f.write(content_bytes)
    
    print(f"✅ Exportado: {filename}")
```

### Uso con Streamlit (UI)
```python
import streamlit as st
from services.export_service import ExportService
from models.domain import ExportFormat

export_service = ExportService()

# Selector de formato
format_choice = st.selectbox(
    "Formato de exportación:",
    [fmt.value for fmt in ExportFormat],
    format_func=lambda x: x.upper()
)

selected_format = ExportFormat(format_choice)

# Exportar
if st.button("Descargar resumen"):
    content_bytes, extension = export_service.export_to_format(
        summary, 
        selected_format
    )
    
    st.download_button(
        label=f"💾 Descargar .{extension}",
        data=content_bytes,
        file_name=f"summary_{summary.template_used.value}.{extension}",
        mime=_get_mime_type(extension)
    )

def _get_mime_type(extension: str) -> str:
    types = {
        'md': 'text/markdown',
        'pdf': 'application/pdf',
        'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    }
    return types.get(extension, 'application/octet-stream')
```

---

## Estructura de Exportación

### Contenido incluido en todos los formatos:

✅ **Metadatos:**
- Fecha y hora de generación
- Archivo original procesado
- Template utilizado
- Modelo de IA
- Tokens utilizados
- Latencia

✅ **Contenido del resumen:**
- Todo el contenido markdown generado
- Títulos y secciones formateadas
- Párrafos y estructura

✅ **Tabla de Acciones:**
- Número de acción
- Descripción de la tarea
- Responsable asignado
- Prioridad (Alta/Media/Baja)
- Fecha límite

---

## Ejemplo de Uso Completo

```python
from services.export_service import ExportService
from models.domain import ExportFormat, MeetingSummary

# Crear servicio
export_service = ExportService()

# Después de generar el resumen con el LLM...
summary: MeetingSummary = meeting_orchestrator.process_document(
    document_path="meeting.pdf",
    template_type=TemplateType.EXECUTIVE,
    model_config=llm_config
)

# Exportar a todos los formatos
export_formats = {
    ExportFormat.MARKDOWN: "summary.md",
    ExportFormat.PDF: "summary.pdf",
    ExportFormat.DOC: "summary.docx"
}

for format_type, filename in export_formats.items():
    content_bytes, _ = export_service.export_to_format(summary, format_type)
    
    with open(filename, 'wb') as f:
        f.write(content_bytes)
    
    print(f"✅ {filename}")
```

---

## Características Especiales por Formato

### Markdown
- Preserva la estructura original de headings
- Tablas en sintaxis Markdown
- Compatible con GitHub, GitLab, Notion

### PDF
- Headers con metadata
- Tablas con colores alternados
- Estilos profesionales (colores azules)
- Optimizado para lectura e impresión

### Word
- Tablas formateadas automáticamente
- Estilos integrados de Word
- Encabezados jerárquicos
- Fácil edición posterior

---

## Dependencias Requeridas

```
reportlab>=4.0.0     # Para PDF
python-docx>=1.1.2   # Para Word
```

Ambas ya están incluidas en `requirements.txt`

---

## Notas Importantes

1. **Encoding UTF-8**: Todos los documentos usan UTF-8 para soportar caracteres especiales y emojis
2. **Markdown Parsing**: El sistema intenta parsear Markdown básico para formatear correctamente en PDF y Word
3. **Tablas de Acciones**: Automáticamente generadas desde los JSON de tareas extraídas
4. **Redimensionamiento**: Las dimensiones de tabla se ajustan automáticamente en PDF y Word
