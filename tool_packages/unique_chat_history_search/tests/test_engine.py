"""Tests of the runtime-agnostic ChatHistorySearch engine.

They need no chat event and no orchestrator: that is the contract other
runtimes such as Conduct rely on. The tool tests in
``test_chat_history_search.py`` cover the same behaviour through the
orchestrator wrapper.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from unique_toolkit.content.schemas import ContentChunk
from unique_toolkit.experimental.resources.project_chat import (
    ProjectChatChunk,
    ProjectChatChunkPage,
    ProjectChatSummary,
    ProjectChatSummaryPage,
)

from unique_chat_history_search import (
    ChatHistorySearchConfig,
    ChatHistorySearchEngine,
)
from unique_chat_history_search.engine import CURRENT_CHAT, FAILED, USAGE

pytestmark = pytest.mark.ai

CURRENT = "chat_current"
OTHER = "chat_other"


def _chunk(index: int = 0) -> ProjectChatChunk:
    return ProjectChatChunk(
        chat_id=OTHER,
        chat_title="Homemade Tiramisu",
        chunk_index=index,
        pair_index_start=index + 1,
        pair_index_end=index + 1,
        message_ids=["msg_a", "msg_b"],
        text="User: tiramisu?\nAssistant: Mascarpone, eggs, coffee.",
        token_count=12,
        is_open=False,
        created_at=datetime(2026, 12, 2, 13, 39, tzinfo=UTC),
        updated_at=datetime(2026, 12, 2, 13, 40, tzinfo=UTC),
        score=1.0,
        highlights=[],
    )


def _summary() -> ProjectChatSummary:
    return ProjectChatSummary(
        chat_id=OTHER,
        chat_title="Homemade Tiramisu",
        chat_created_at=datetime(2026, 12, 2, 13, 39, tzinfo=UTC),
        updated_at=datetime(2026, 12, 2, 13, 40, tzinfo=UTC),
        chunk_count=1,
    )


def _engine(project_chats: MagicMock) -> ChatHistorySearchEngine:
    return ChatHistorySearchEngine(
        config=ChatHistorySearchConfig(),
        project_chats=project_chats,
        current_chat_ids=[CURRENT],
    )


async def test_search_returns_sources_and_excludes_the_current_chat() -> None:
    """
    Purpose: The engine alone runs a search and returns citable sources.
    Why this matters: runtimes other than the orchestrator call the engine
    directly with their own current chat ids.
    Setup summary: Mock ProjectChats; run mode=search; check the call and result.
    """
    project_chats = MagicMock()
    project_chats.search_async = AsyncMock(
        return_value=ProjectChatChunkPage(chunks=[_chunk()])
    )

    result = await _engine(project_chats).run({"mode": "search", "query": "tiramisu"})

    kwargs = project_chats.search_async.await_args.kwargs
    assert kwargs["exclude_chat_ids"] == [CURRENT]
    assert [source.id for source in result.sources] == [OTHER]
    assert (result.correction, result.error) == ("", "")


@pytest.mark.parametrize(
    ("arguments", "expected"),
    [
        (None, USAGE),
        ({"mode": "delete"}, USAGE),
        ({"mode": "read", "chat_id": CURRENT}, CURRENT_CHAT),
    ],
    ids=["no-arguments", "unknown-mode", "current-chat"],
)
async def test_fixable_calls_return_a_correction(
    arguments: dict[str, str] | None, expected: str
) -> None:
    """
    Purpose: Calls the model can fix come back as a correction, not an error.
    Why this matters: every runtime shows the correction to the model so it
    can retry with the right arguments.
    Setup summary: Run the engine with bad arguments; no API call is needed.
    """
    result = await _engine(MagicMock()).run(arguments)

    assert result.correction == expected
    assert (result.sources, result.error) == ([], "")


async def test_api_failures_become_an_error_and_never_raise() -> None:
    """
    Purpose: An unexpected API failure is reported as an error result.
    Why this matters: runtimes rely on `run` never raising.
    Setup summary: ProjectChats raises a RuntimeError on list_recent.
    """
    project_chats = MagicMock()
    project_chats.list_recent_async = AsyncMock(side_effect=RuntimeError("boom"))

    result = await _engine(project_chats).run({"mode": "recent"})

    assert result.error == FAILED
    assert result.sources == []


async def test_sources_survive_a_conduct_style_citation_manifest() -> None:
    """
    Purpose: Every source round-trips through a JSON line with camelCase keys
    and comes back equal via ContentChunk.model_validate.
    Why this matters: Conduct writes sources to its per-turn citation manifest
    this way and rebuilds the reference chips from it; a source that does not
    round-trip loses its link or citation there.
    Setup summary: Run search and recent; dump each source by alias to JSON,
    load it back and compare.
    """
    project_chats = MagicMock()
    project_chats.search_async = AsyncMock(
        return_value=ProjectChatChunkPage(chunks=[_chunk()])
    )
    project_chats.list_recent_async = AsyncMock(
        return_value=ProjectChatSummaryPage(chats=[_summary()])
    )
    engine = _engine(project_chats)

    sources = (await engine.run({"mode": "search", "query": "tiramisu"})).sources + (
        await engine.run({"mode": "recent"})
    ).sources

    assert len(sources) == 2
    for source in sources:
        line = json.dumps(source.model_dump(mode="json", by_alias=True))
        restored = ContentChunk.model_validate(json.loads(line))
        assert restored == source
        assert isinstance(restored.chunk_id, str)
        assert restored.url == f"unique://chat/{OTHER}"
