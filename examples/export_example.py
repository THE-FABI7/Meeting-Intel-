"""
Ejemplo práctico de uso del nuevo sistema de exportación.
Ejecuta esto para probar la exportación a múltiples formatos.

Run with: python examples/export_example.py
"""

from pathlib import Path
from datetime import datetime
from models.domain import (
    ExportFormat,
    MeetingSummary,
    DocumentMetadata,
    LLMConfig,
    LLMResponse,
    ModelProvider,
    TemplateType,
    ActionItem,
    ActionItemList,
    Priority,
)
from services.export_service import ExportService


def create_sample_summary() -> MeetingSummary:
    """
    Crear un MeetingSummary de ejemplo para demostración.
    En la práctica, esto vendría del orchestrator después de procesar.
    """
    
    # Metadata del documento original
    metadata = DocumentMetadata(
        filename="meeting_2025_06_11.pdf",
        file_size_bytes=2500000,
        extension=".pdf",
        uploaded_at=datetime.now(),
        word_count=3500,
        page_count=15,
    )
    
    # Configuración del LLM
    llm_config = LLMConfig(
        provider=ModelProvider.GEMINI,
        model_id="gemini/gemini-2.5-flash",
        temperature=0.3,
        max_tokens=4096,
    )
    
    # Respuesta del LLM
    llm_response = LLMResponse(
        content="Resumen generado por IA",
        model_used="gemini/gemini-2.5-flash",
        tokens_prompt=1250,
        tokens_completion=890,
        tokens_total=2140,
        latency_seconds=3.45,
    )
    
    # Acciones identificadas
    action_items = ActionItemList(
        tasks=[
            ActionItem(
                owner="Juan Pérez",
                task="Implementar autenticación de dos factores en producción",
                priority=Priority.HIGH,
                due_date="2025-06-20",
                notes="Crítico para seguridad del sistema",
            ),
            ActionItem(
                owner="María García",
                task="Documentar API endpoints nuevos",
                priority=Priority.MEDIUM,
                due_date="2025-06-25",
                notes="Incluir ejemplos de requests/responses",
            ),
            ActionItem(
                owner="Carlos López",
                task="Realizar pruebas de carga en staging",
                priority=Priority.MEDIUM,
                due_date="2025-06-18",
                notes="Verificar comportamiento en 1000 usuarios concurrentes",
            ),
            ActionItem(
                owner="Ana Martínez",
                task="Actualizar dependencias de seguridad",
                priority=Priority.LOW,
                due_date="2025-07-01",
                notes="Revisar vulnerabilidades conocidas",
            ),
        ]
    )
    
    # Contenido del resumen
    summary_markdown = """
# Resumen Ejecutivo de Reunión Técnica

## 🎯 Objetivo de la Reunión

Reunión de cierre de sprint para revisar hitos técnicos alcanzados y planificar el siguiente sprint con énfasis en seguridad y performance.

## 📋 Resumen General

En esta reunión se discutieron los siguientes puntos clave:

- **Estado del proyecto:** 85% completado según roadmap planeado
- **Performance:** Reducción de 40% en tiempos de respuesta gracias a optimizaciones de BD
- **Seguridad:** Identificadas 3 vulnerabilidades críticas que serán parcheadas en sprint próximo
- **Equipo:** Todos los recursos disponibles, no hay bloqueos de RH

## ✅ Decisiones Tomadas

1. **Priorizar autenticación de 2FA** - Se aprobó inicio inmediato en producción
2. **Migrar a CDN global** - Reducirá latencia para usuarios en LATAM
3. **Standup diario en 15:00 UTC** - Mejorar alineación entre timezones
4. **Implementar feature flags** - Permitir deployments más frecuentes y seguros

## ⚠️ Riesgos Identificados

| Riesgo | Impacto | Mitigación |
|--------|---------|-----------|
| Dependencia externa de vendor de SMS para 2FA | Alto | Contactar alternativas, Plan B |
| Cambios en API de terceros sin notificación previa | Medio | Implementar health checks |
| Burnout del equipo por sprint cortos | Medio | Asignar recursos adicionales |

## 🚀 Próximos Pasos

1. Implementar cambios de seguridad en rama develop
2. Preparar staging environment para pruebas
3. Coordinar rollout strategy con ops team
4. Comunicar cambios a usuarios vía changelog

---

## Notas Adicionales

- Se actualizó la documentación técnica en Wiki
- Se programó sesión de knowledge transfer para el equipo de soporte
- Los SLOs se mantienen en 99.9% (sin regresión)
"""
    
    # Crear el summary
    summary = MeetingSummary(
        template_used=TemplateType.EXECUTIVE,
        model_config_used=llm_config,
        document_metadata=metadata,
        summary_markdown=summary_markdown,
        action_items=action_items,
        custom_prompt_used="Enfocarse en decisiones de negocio y riesgos",
        llm_response_meta=llm_response,
    )
    
    return summary


def main():
    """Ejecutar exportación a todos los formatos."""
    
    print("🚀 Ejemplo de Exportación a Múltiples Formatos")
    print("=" * 60)
    
    # Crear summary de ejemplo
    print("\n📝 Creando summary de ejemplo...")
    summary = create_sample_summary()
    print(f"✅ Summary creado: {summary.document_metadata.filename}")
    
    # Crear servicio
    export_service = ExportService()
    
    # Crear directorio para outputs
    output_dir = Path("exports/examples")
    output_dir.mkdir(parents=True, exist_ok=True)
    print(f"\n📁 Directorio de salida: {output_dir}")
    
    # Exportar a cada formato
    print("\n" + "=" * 60)
    print("🔄 Exportando a todos los formatos...")
    print("=" * 60)
    
    for export_format in ExportFormat:
        print(f"\n📌 Procesando formato: {export_format.value.upper()}")
        
        try:
            content_bytes, extension = export_service.export_to_format(
                summary, 
                export_format
            )
            
            # Guardar archivo
            filename = f"sample_summary_{summary.template_used.value}.{extension}"
            filepath = output_dir / filename
            
            with open(filepath, 'wb') as f:
                f.write(content_bytes)
            
            size_kb = len(content_bytes) / 1024
            print(f"   ✅ Exportado: {filepath}")
            print(f"   📊 Tamaño: {size_kb:.1f} KB")
            
        except Exception as e:
            print(f"   ❌ Error: {str(e)}")
    
    print("\n" + "=" * 60)
    print("✨ Exportación completada exitosamente!")
    print(f"📂 Revisa los archivos en: {output_dir.absolute()}")
    print("=" * 60)


if __name__ == "__main__":
    main()
