"""What a ChatHistorySearch call shows in the chat's Steps panel.

Like InternalSearch and WebSearch, a call shows what it looked for (the query,
or which chat it read, or the recent listing) and which earlier chats it found,
each linking to that chat. Only the orchestrator tool writes steps; the
engine does not depend on them.
"""

from __future__ import annotations

from collections.abc import Mapping

from pydantic import ValidationError
from unique_toolkit.chat.schemas import MessageLogEvent
from unique_toolkit.content.schemas import ContentChunk, ContentReference

from unique_chat_history_search.engine import ChatHistorySearchResult
from unique_chat_history_search.schemas import ChatHistorySearchInput

STEP_SOURCE = "ChatHistorySearch"
SEARCHING = "_Searching earlier chats_"
NOTHING_FOUND = "_No earlier chats found_"
FAILED = "_Search failed_"


def step_event(
    arguments: Mapping[str, object] | None, result: ChatHistorySearchResult
) -> MessageLogEvent | None:
    """One line saying what the call looked for, or None for an unusable call.

    The ``InternalSearch`` event type renders as a search line with a search
    icon; the frontend has no project chat type.
    """
    try:
        parsed = ChatHistorySearchInput.model_validate(dict(arguments or {}))
    except ValidationError:
        return None
    if parsed.mode == "search":
        text = f'"{parsed.query}"' if parsed.query else "Search"
        if parsed.chat_id:
            text += f" in {_first_title(result) or 'one earlier chat'}"
    elif parsed.mode == "read":
        text = f"Read {_first_title(result) or 'an earlier chat'}"
    else:
        text = "Recent chats"
    if parsed.mode != "read":
        text += _window(parsed)
    if parsed.mode != "search" and parsed.page > 1:
        text += f" (page {parsed.page})"
    return MessageLogEvent(type="InternalSearch", text=text)


def step_references(sources: list[ContentChunk]) -> list[ContentReference]:
    """One reference per earlier chat found, in result order, linking to it."""
    references: list[ContentReference] = []
    seen: set[str] = set()
    for source in sources:
        if source.id in seen:
            continue
        seen.add(source.id)
        references.append(
            ContentReference(
                name=source.title or source.key or source.id,
                url=source.url or "",
                sequence_number=len(references),
                source=STEP_SOURCE,
                source_id=source.id,
            )
        )
    return references


def step_message(result: ChatHistorySearchResult) -> str:
    """The progress line under the step header once the call is done."""
    if result.error:
        return FAILED
    if not result.sources:
        return NOTHING_FOUND
    return ""


def _first_title(result: ChatHistorySearchResult) -> str | None:
    title = result.sources[0].title if result.sources else None
    return f'"{title}"' if title else None


def _window(parsed: ChatHistorySearchInput) -> str:
    parts: list[str] = []
    if parsed.after:
        parts.append(f"from {parsed.after}")
    if parsed.before:
        parts.append(f"until {parsed.before}")
    return f" ({', '.join(parts)})" if parts else ""
