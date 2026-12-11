"""Project memory for project chat turns, appended to the system prompt (UN-29145)."""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from logging import Logger
from typing import Literal

from unique_toolkit._common.token import count_tokens, truncate_to_token_limit
from unique_toolkit._common.utils.jinja.sandbox import sandboxed_template
from unique_toolkit.agentic.debug_info_manager.debug_info_manager import (
    AnalyticsProjectMemory,
    ProjectMemoryLoadStatus,
)
from unique_toolkit.app.schemas import ChatEvent
from unique_toolkit.language_model.infos import LanguageModelInfo
from unique_toolkit.project_memory import ProjectMemories

from unique_orchestrator.config import PROJECT_MEMORY_PLACEHOLDER, ProjectMemoryConfig

# Never more than a quarter of the model's input budget.
MODEL_INPUT_SHARE = 4
# Every project chat turn waits for this read; past this, answer without memory.
LOAD_TIMEOUT_SECONDS = 5.0
TRUNCATION_MARKER = "\n\n<!-- project memory truncated to fit -->"


@dataclass(frozen=True)
class ProjectMemoryLoad:
    """What loading the project memory for one turn produced."""

    # The memory sized to fit its block, or None to run without memory.
    text: str | None
    # Never "over_budget": that is only known when the block is rendered.
    status: ProjectMemoryLoadStatus
    truncated: bool = False
    load_ms: int = 0
    updated_at: datetime | None = None


@dataclass(frozen=True)
class ProjectMemoryRender:
    """The project memory block for the system prompt, and why it may be missing."""

    block: str | None
    tokens: int | None = None
    # Set when a memory was given but its block was dropped.
    failure: Literal["over_budget", "error"] | None = None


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
    return render_project_memory_block(
        project_memory, config=config, language_model=language_model, logger=logger
    ).block


def render_project_memory_block(
    project_memory: str | None,
    *,
    config: ProjectMemoryConfig,
    language_model: LanguageModelInfo,
    logger: Logger,
) -> ProjectMemoryRender:
    """Like :func:`render_project_memory`, with the block's size and drop reason."""
    if not project_memory:
        return ProjectMemoryRender(block=None)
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
        return ProjectMemoryRender(block=None, failure="error")
    # Safety net: the loader sized the memory; never send a cut-off block.
    if tokens > budget:
        logger.warning(
            "[project-memory] rendered block over budget - running without it: %d > %d tokens",
            tokens,
            budget,
        )
        return ProjectMemoryRender(block=None, failure="over_budget")
    return ProjectMemoryRender(block=block, tokens=tokens)


async def load_project_memory(
    *,
    event: ChatEvent,
    logger: Logger,
    language_model: LanguageModelInfo,
    config: ProjectMemoryConfig,
) -> ProjectMemoryLoad:
    """The project's memory document, sized to fit its block, and how loading went.

    For project chats only. Never fails the turn: a failed read or fit runs it
    without project memory.
    """
    started = time.perf_counter()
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
        return ProjectMemoryLoad(
            text=None,
            status="timeout" if isinstance(exc, TimeoutError) else "error",
            load_ms=_elapsed_ms(started),
        )
    load_ms = _elapsed_ms(started)
    updated_at = memory.updated_at
    text = (memory.document or "").strip()
    if not text:
        return ProjectMemoryLoad(
            text=None, status="empty", load_ms=load_ms, updated_at=updated_at
        )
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
            return ProjectMemoryLoad(
                text=None, status="no_room", load_ms=load_ms, updated_at=updated_at
            )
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
        return ProjectMemoryLoad(
            text=None, status="error", load_ms=load_ms, updated_at=updated_at
        )
    return ProjectMemoryLoad(
        text=capped,
        status="loaded",
        truncated=capped != text,
        load_ms=load_ms,
        updated_at=updated_at,
    )


def project_memory_analytics(
    load: ProjectMemoryLoad,
    render: ProjectMemoryRender | None,
    *,
    now: datetime | None = None,
) -> AnalyticsProjectMemory:
    """The analytics entry for one project-chat turn. No ids or memory text.

    ``render`` is the first render of the turn (the system prompt is rendered
    on every loop iteration with the same memory), or ``None`` if the prompt
    was never rendered.
    """
    block = render.block if render else None
    status: ProjectMemoryLoadStatus = load.status
    if render is not None and render.failure is not None:
        status = render.failure
    return AnalyticsProjectMemory(
        has_memory=block is not None,
        load_status=status,
        size_kb=round(len(block.encode("utf-8")) / 1024, 2) if block else None,
        tokens=render.tokens if render and block else None,
        truncated=load.truncated,
        age_hours=_age_hours(load.updated_at, now=now),
        load_ms=load.load_ms,
    )


def _elapsed_ms(started: float) -> int:
    return round((time.perf_counter() - started) * 1000)


def _age_hours(updated_at: datetime | None, *, now: datetime | None) -> float | None:
    if updated_at is None:
        return None
    if updated_at.tzinfo is None:
        updated_at = updated_at.replace(tzinfo=timezone.utc)
    now = now or datetime.now(timezone.utc)
    return round((now - updated_at).total_seconds() / 3600, 1)
