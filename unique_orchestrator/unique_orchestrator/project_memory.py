"""Project memory for project chat turns, appended to the system prompt (UN-29145)."""

from __future__ import annotations

import asyncio
from logging import Logger

from unique_toolkit._common.token import count_tokens, truncate_to_token_limit
from unique_toolkit._common.utils.jinja.sandbox import sandboxed_template
from unique_toolkit.app.schemas import ChatEvent
from unique_toolkit.language_model.infos import LanguageModelInfo
from unique_toolkit.project_memory import ProjectMemories

from unique_orchestrator.config import PROJECT_MEMORY_PLACEHOLDER, ProjectMemoryConfig

# Never more than a quarter of the model's input budget.
MODEL_INPUT_SHARE = 4
# Every project chat turn waits for this read; past this, answer without memory.
LOAD_TIMEOUT_SECONDS = 5.0
TRUNCATION_MARKER = "\n\n<!-- project memory truncated to fit -->"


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
    project_memory: str | None,
    *,
    config: ProjectMemoryConfig,
    language_model: LanguageModelInfo,
    logger: Logger,
) -> str | None:
    """The project memory block for the system prompt, or ``None`` without memory."""
    if not project_memory:
        return None
    budget = project_memory_token_budget(language_model, max_tokens=config.max_tokens)
    # Errors are logged by type only: their text may carry ids or chat content.
    try:
        block = _render(project_memory, config=config)
        tokens = count_tokens(block, language_model)
    except Exception as exc:
        logger.warning(
            "[project-memory] could not render memory - running without it: [%s]",
            type(exc).__name__,
        )
        return None
    # Safety net: the loader sized the memory; never send a cut-off block.
    if tokens > budget:
        logger.warning(
            "[project-memory] rendered block over budget - running without it: %d > %d tokens",
            tokens,
            budget,
        )
        return None
    return block


async def load_project_memory_text(
    *,
    event: ChatEvent,
    logger: Logger,
    language_model: LanguageModelInfo,
    config: ProjectMemoryConfig,
) -> str | None:
    """The project's memory document, sized to fit its block, or ``None``.

    For project chats only. Never fails the turn: a failed read or fit runs it
    without project memory.
    """
    try:
        memory = await asyncio.wait_for(
            ProjectMemories.from_event(event).get_async(),
            timeout=LOAD_TIMEOUT_SECONDS,
        )
    except Exception as exc:
        logger.warning(
            "[project-memory] load failed - running without project memory: [%s]",
            type(exc).__name__,
        )
        return None
    text = (memory.document or "").strip()
    if not text:
        return None
    budget = project_memory_token_budget(language_model, max_tokens=config.max_tokens)
    try:
        # Measured with memory present, so memory-only template parts count too.
        frame = count_tokens(
            _render(PROJECT_MEMORY_PLACEHOLDER, config=config).replace(
                PROJECT_MEMORY_PLACEHOLDER, ""
            ),
            language_model,
        )
        room = budget - frame
        if room <= 0:
            logger.warning(
                "[project-memory] template leaves no room for memory: %d of %d tokens",
                frame,
                budget,
            )
            return None
        capped = truncate_to_token_limit(
            text, room, language_model, marker=TRUNCATION_MARKER
        )
        if capped != text:
            logger.warning(
                "[project-memory] memory truncated to fit the model: %d -> %d tokens",
                count_tokens(text, language_model),
                room,
            )
    except Exception as exc:
        # E.g. the tokenizer refuses a special-token literal in chat text.
        logger.warning(
            "[project-memory] could not fit memory - running without it: [%s]",
            type(exc).__name__,
        )
        return None
    return capped
