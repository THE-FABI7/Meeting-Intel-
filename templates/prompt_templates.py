"""Prompt template strategy implementations."""
from __future__ import annotations
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional
from models.domain import TemplateType


def _load_prompt(filename: str) -> str:
    """Load prompt from markdown file in prompts/ directory."""
    prompt_path = Path(__file__).parent.parent / "prompts" / filename
    if not prompt_path.exists():
        raise FileNotFoundError(f"Prompt file not found: {prompt_path}")
    return prompt_path.read_text(encoding="utf-8")


class PromptTemplate(ABC):
    template_type: TemplateType

    @property
    @abstractmethod
    def system_prompt(self) -> str: ...

    def build_user_prompt(self, document_text: str, custom_instructions: Optional[str] = None) -> str:
        custom_block = ""
        if custom_instructions and custom_instructions.strip():
            custom_block = f"\n\n## Instrucciones adicionales del usuario\n{custom_instructions.strip()}\n"

        return (
            f"## Documento a analizar\n\n{document_text}\n{custom_block}\n---\n\n"
            "Genera el resumen completo siguiendo el formato del system prompt. "
            "Responde ÚNICAMENTE con el contenido Markdown solicitado.\n\n"
            "Al final, agrega una sección `## Acciones Identificadas` con un bloque JSON:\n\n"
            '```json\n{"tasks": [{"owner": "Nombre", "task": "Descripción", '
            '"priority": "Alta|Media|Baja", "due_date": "YYYY-MM-DD o null"}]}\n```'
        )


class ExecutiveTemplate(PromptTemplate):
    template_type = TemplateType.EXECUTIVE

    @property
    def system_prompt(self) -> str:
        return _load_prompt("executive.md")


class TechnicalTemplate(PromptTemplate):
    template_type = TemplateType.TECHNICAL

    @property
    def system_prompt(self) -> str:
        return _load_prompt("technical.md")


class ManagementTemplate(PromptTemplate):
    template_type = TemplateType.MANAGEMENT

    @property
    def system_prompt(self) -> str:
        return _load_prompt("management.md")


_REGISTRY: dict[TemplateType, PromptTemplate] = {
    TemplateType.EXECUTIVE: ExecutiveTemplate(),
    TemplateType.TECHNICAL: TechnicalTemplate(),
    TemplateType.MANAGEMENT: ManagementTemplate(),
}


def get_template(template_type: TemplateType) -> PromptTemplate:
    if template_type not in _REGISTRY:
        raise KeyError(f"No template for '{template_type}'")
    return _REGISTRY[template_type]


def list_templates() -> list[TemplateType]:
    return list(_REGISTRY.keys())
