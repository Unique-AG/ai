"""Project memory for project chat turns (UN-29145).

The memory is loaded for chats in a project and rendered with its own
template (``prompts/project_memory.jinja2``), which the orchestrator appends
to the system prompt. The space's system prompt template needs no change.
"""

from __future__ import annotations

from logging import Logger
from pathlib import Path
from typing import Annotated

from jinja2 import TemplateError
from pydantic import BaseModel, Field, field_validator
from unique_toolkit._common.pydantic.rjsf_tags import RJSFMetaTag
from unique_toolkit._common.utils.jinja.sandbox import (
    sandboxed_template,
    validate_sandboxed_template,
)
from unique_toolkit.agentic.tools.config import get_configuration_dict
from unique_toolkit.app.schemas import ChatEvent
from unique_toolkit.experimental.resources.project_memory import ProjectMemories
from unique_toolkit.language_model.infos import LanguageModelInfo
from unique_toolkit.log_redaction import redact_text
from unique_user_memory.user_memory import count_tokens, enforce_token_cap

# Never more than a quarter of the model's input budget.
MODEL_INPUT_SHARE = 4


class ProjectMemoryConfig(BaseModel):
    """Project memory settings. Hidden from the space UI, like user memory's."""

    model_config = get_configuration_dict(hide_input_in_errors=True)

    max_tokens: Annotated[int, RJSFMetaTag.SpecialWidget.hidden()] = Field(
        default=4000,
        ge=500,
        le=8000,
        # The nightly job keeps a memory at about this size.
        description="Maximum size of the project memory in the system prompt, in tokens.",
    )
    prompt_template: Annotated[str, RJSFMetaTag.SpecialWidget.hidden()] = Field(
        default_factory=lambda: (
            Path(__file__).parent / "prompts" / "project_memory.jinja2"
        ).read_text(),
        description="Jinja2 template appended to the system prompt; receives `project_memory`.",
    )

    @field_validator("prompt_template")
    @classmethod
    def validate_prompt_template(cls, value: str) -> str:
        try:
            return validate_sandboxed_template(value)
        except TemplateError as exc:
            redacted = redact_text(value, label="prompt")
            raise ValueError(
                f"Invalid prompt template {redacted} ({type(exc).__name__})."
            ) from None


def project_memory_token_budget(
    language_model: LanguageModelInfo, *, max_tokens: int
) -> int:
    """Tokens the project memory may take in this model's system prompt."""
    return min(
        max_tokens,
        language_model.token_limits.token_limit_input // MODEL_INPUT_SHARE,
    )


def render_project_memory(project_memory: str, *, config: ProjectMemoryConfig) -> str:
    """The project memory block for the system prompt, or ``""`` without memory."""
    if not project_memory:
        return ""
    return (
        sandboxed_template(config.prompt_template)
        .render(project_memory=project_memory)
        .strip()
    )


async def load_project_memory_text(
    *,
    event: ChatEvent,
    logger: Logger,
    language_model: LanguageModelInfo,
    config: ProjectMemoryConfig,
) -> str:
    """The project's memory document for the system prompt, or ``""``.

    Empty for chats outside a project and for projects without a memory yet.
    A failed read never fails the turn: it runs without project memory. A
    document over the model's budget is cut at a line, with a marker.
    """
    if not event.payload.project_id:
        return ""
    try:
        document = await ProjectMemories.from_event(event).get_document_async()
    except Exception as exc:
        logger.warning(
            "[project-memory] load failed - running without project memory: [%s]",
            type(exc).__name__,
        )
        return ""
    text = (document or "").strip()
    if not text:
        return ""
    budget = project_memory_token_budget(language_model, max_tokens=config.max_tokens)
    try:
        capped = enforce_token_cap(
            content=text, max_tokens=budget, language_model=language_model
        )
        if capped != text:
            logger.warning(
                "[project-memory] memory truncated to fit the model: %d -> %d tokens",
                count_tokens(content=text, language_model=language_model),
                budget,
            )
    except Exception as exc:
        # E.g. the tokenizer refuses a special-token literal in chat text.
        logger.warning(
            "[project-memory] could not fit memory - running without it: [%s]",
            type(exc).__name__,
        )
        return ""
    return capped
