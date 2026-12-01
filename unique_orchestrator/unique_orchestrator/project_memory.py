"""Project memory for project chat turns, appended to the system prompt (UN-29145)."""

from __future__ import annotations

from logging import Logger
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, Field, field_validator
from unique_toolkit._common.pydantic.rjsf_tags import RJSFMetaTag
from unique_toolkit._common.utils.jinja.sandbox import (
    TemplateError,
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
# Rendered in place of the memory to check and measure the template.
_PLACEHOLDER = "PROJECT-MEMORY-PLACEHOLDER-3f9c2a"


class ProjectMemoryConfig(BaseModel):
    """Project memory settings. Hidden from the space UI, like user memory's."""

    model_config = get_configuration_dict(hide_input_in_errors=True)

    max_tokens: Annotated[int, RJSFMetaTag.SpecialWidget.hidden()] = Field(
        default=4000,
        ge=500,
        le=8000,
        # The nightly job keeps a memory at about this size.
        description="Maximum size of the project memory block in the system prompt, in tokens.",
    )
    prompt_template: Annotated[str, RJSFMetaTag.SpecialWidget.hidden()] = Field(
        default_factory=lambda: (
            Path(__file__).parent / "prompts" / "project_memory.jinja2"
        ).read_text(),
        description="Jinja2 template appended to the system prompt; uses `{{ project_memory }}` exactly once.",
    )

    @field_validator("prompt_template")
    @classmethod
    def validate_prompt_template(cls, value: str) -> str:
        try:
            validate_sandboxed_template(value)
            rendered = sandboxed_template(value).render(project_memory=_PLACEHOLDER)
        except TemplateError as exc:
            redacted = redact_text(value, label="prompt")
            raise ValueError(
                f"Invalid prompt template {redacted} ({type(exc).__name__})."
            ) from None
        # Exactly one verbatim insertion keeps the block within the token budget.
        if rendered.count(_PLACEHOLDER) != 1:
            raise ValueError(
                "Project memory template must insert {{ project_memory }} exactly once."
            )
        return value


def project_memory_token_budget(
    language_model: LanguageModelInfo, *, max_tokens: int
) -> int:
    """Tokens the whole project memory block may take in this model's system prompt."""
    return min(
        max_tokens,
        language_model.token_limits.token_limit_input // MODEL_INPUT_SHARE,
    )


def _render(project_memory: str, *, config: ProjectMemoryConfig) -> str:
    return (
        sandboxed_template(config.prompt_template)
        .render(project_memory=project_memory)
        .strip()
    )


def render_project_memory(
    project_memory: str,
    *,
    config: ProjectMemoryConfig,
    language_model: LanguageModelInfo,
) -> str:
    """The project memory block for the system prompt, or ``""`` without memory."""
    if not project_memory:
        return ""
    budget = project_memory_token_budget(language_model, max_tokens=config.max_tokens)
    try:
        block = _render(project_memory, config=config)
        # Safety net: the loader sized the memory; never send a cut-off block.
        if count_tokens(content=block, language_model=language_model) > budget:
            return ""
        return block
    except Exception:
        return ""


async def load_project_memory_text(
    *,
    event: ChatEvent,
    logger: Logger,
    language_model: LanguageModelInfo,
    config: ProjectMemoryConfig,
) -> str:
    """The project's memory document, sized to fit its block, or ``""``.

    Never fails the turn: a failed read or fit runs it without project memory.
    """
    if not event.payload.project_id:
        return ""
    # Errors are logged by type only: their text may carry ids or chat content.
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
        # Measured with memory present, so memory-only template parts count too.
        frame = count_tokens(
            content=_render(_PLACEHOLDER, config=config).replace(_PLACEHOLDER, ""),
            language_model=language_model,
        )
        room = budget - frame
        if room <= 0:
            logger.warning(
                "[project-memory] template leaves no room for memory: %d of %d tokens",
                frame,
                budget,
            )
            return ""
        capped = enforce_token_cap(
            content=text, max_tokens=room, language_model=language_model
        )
        if capped != text:
            logger.warning(
                "[project-memory] memory truncated to fit the model: %d -> %d tokens",
                count_tokens(content=text, language_model=language_model),
                room,
            )
    except Exception as exc:
        # E.g. the tokenizer refuses a special-token literal in chat text.
        logger.warning(
            "[project-memory] could not fit memory - running without it: [%s]",
            type(exc).__name__,
        )
        return ""
    return capped
