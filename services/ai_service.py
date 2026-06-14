"""
AI orchestration service.
Coordinates the LLM provider, prompt template, and JSON action extraction.
This is the core intelligence layer of the platform.
"""
from __future__ import annotations
import json
import re
from typing import Optional
from models.domain import (
    ActionItem, ActionItemList, LLMConfig, LLMResponse,
    MeetingSummary, Priority, ProcessedDocument, TemplateType,
)
from providers.llm.factory import get_llm_provider
from templates.prompt_templates import get_template
from utils.logging_config import get_logger

log = get_logger(__name__)


class AIOrchestrationError(Exception):
    pass


class AIService:
    """
    Orchestrates the full AI pipeline:
      1. Select prompt template
      2. Build system + user prompts
      3. Call LLM provider
      4. Parse structured JSON actions from response
      5. Return typed MeetingSummary
    """

    def generate_summary(
        self,
        document: ProcessedDocument,
        llm_config: LLMConfig,
        template_type: TemplateType,
        custom_instructions: Optional[str] = None,
    ) -> MeetingSummary:
        """
        Full pipeline: document → MeetingSummary.

        Args:
            document: Extracted document content.
            llm_config: Which model and parameters to use.
            template_type: Structural template to apply.
            custom_instructions: Optional extra user instructions.

        Returns:
            MeetingSummary with markdown content and parsed action items.
        """
        template = get_template(template_type)
        provider = get_llm_provider(llm_config)

        system_prompt = template.system_prompt
        user_prompt = template.build_user_prompt(
            document_text=self._truncate_for_context(document.raw_text, llm_config.max_tokens),
            custom_instructions=custom_instructions,
        )

        log.info(
            "ai_pipeline_start",
            template=template_type,
            model=llm_config.model_id,
            doc=document.metadata.filename,
        )

        llm_response: LLMResponse = provider.complete(system_prompt, user_prompt, llm_config)

        summary_markdown, action_items = self._parse_response(llm_response.content)

        return MeetingSummary(
            template_used=template_type,
            model_config_used=llm_config,
            document_metadata=document.metadata,
            summary_markdown=summary_markdown,
            action_items=action_items,
            custom_prompt_used=custom_instructions,
            llm_response_meta=llm_response,
        )

    def _truncate_for_context(self, text: str, max_tokens: int) -> str:
        """
        Rough truncation to keep document within context limits.
        Uses a conservative 3.5 chars/token estimate.
        """
        char_limit = int(max_tokens * 3.5 * 0.6)  # Use 60% of budget for document
        if len(text) > char_limit:
            log.warning("document_truncated", original_chars=len(text), truncated_to=char_limit)
            return text[:char_limit] + "\n\n[... documento truncado por límite de contexto ...]"
        return text

    def _parse_response(self, raw_content: str) -> tuple[str, ActionItemList]:
        """
        Split the LLM response into:
          - Summary markdown (everything before the JSON block)
          - ActionItemList (parsed from the embedded JSON block)
        """
        # Extract JSON block from markdown code fence
        json_pattern = re.compile(r"```json\s*(\{.*?\})\s*```", re.DOTALL | re.IGNORECASE)
        match = json_pattern.search(raw_content)

        action_items = ActionItemList(tasks=[])

        if match:
            json_str = match.group(1)
            try:
                data = json.loads(json_str)
                raw_tasks = data.get("tasks", [])
                parsed_tasks = []
                for t in raw_tasks:
                    try:
                        priority_str = t.get("priority", "Media")
                        # Normalise priority to enum
                        priority_map = {
                            "alta": Priority.HIGH, "high": Priority.HIGH,
                            "media": Priority.MEDIUM, "medium": Priority.MEDIUM, "normal": Priority.MEDIUM,
                            "baja": Priority.LOW, "low": Priority.LOW,
                        }
                        priority = priority_map.get(priority_str.lower(), Priority.MEDIUM)
                        parsed_tasks.append(ActionItem(
                            owner=t.get("owner", "Sin asignar"),
                            task=t.get("task", ""),
                            priority=priority,
                            due_date=t.get("due_date"),
                            notes=t.get("notes"),
                        ))
                    except Exception as task_err:
                        log.warning("action_parse_task_failed", error=str(task_err))
                action_items = ActionItemList(tasks=parsed_tasks)
            except json.JSONDecodeError as e:
                log.warning("action_json_parse_failed", error=str(e))

            # Remove the JSON section from the summary markdown
            summary_markdown = raw_content[:match.start()].strip()
        else:
            log.warning("no_json_block_found_in_response")
            summary_markdown = raw_content.strip()

        return summary_markdown, action_items
