"""The runtime-agnostic core of ProjectChatSearch: one call in, sources out.

Every runtime that offers the tool wraps this engine and only differs in how
it reads the call and delivers the result: the orchestrator tool in
:mod:`unique_project_chat_search.service` returns a ``ToolCallResponse``, and
an agent runtime such as Conduct can serve the same call over MCP and write the
sources to its citation manifest. Routing, paging, the token budget, excluding
the current chat and the corrective messages live here, so they stay the same
everywhere.
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable, Mapping, Sequence
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from unique_toolkit._common.token import count_tokens
from unique_toolkit.app.schemas import ChatEvent
from unique_toolkit.content.schemas import ContentChunk
from unique_toolkit.experimental.resources.project_chat import (
    ProjectChatChunk,
    ProjectChats,
    ProjectChatSummary,
)

from unique_project_chat_search.config import ProjectChatSearchConfig
from unique_project_chat_search.schemas import ProjectChatSearchInput, parse_day
from unique_project_chat_search.sources import (
    excerpt_source,
    fit_to_budget,
    listing_source,
)

_LOGGER = logging.getLogger(__name__)

type _Fetch[ItemT] = Callable[[str | None], Awaitable[tuple[list[ItemT], str | None]]]

USAGE = (
    'Call ProjectChatSearch with a `mode`: {"mode": "search", "query": "..."}, '
    '{"mode": "read", "chat_id": "chat_..."} or {"mode": "recent"}.'
)
UNKNOWN_CHAT = (
    "No chat with that chat_id in this project, or it has no messages yet. "
    "Use a chat_id from an earlier ProjectChatSearch result."
)
CURRENT_CHAT = (
    "That is the current chat; it is already in the conversation. "
    "ProjectChatSearch only covers the project's earlier chats."
)
FAILED = "Could not search the project's earlier chats."


class ProjectChatSearchResult(BaseModel):
    """What one ProjectChatSearch call produced, for any runtime to deliver.

    At most one of ``correction`` and ``error`` is set, and then ``sources``
    is empty.
    """

    model_config = ConfigDict(frozen=True)

    sources: list[ContentChunk] = Field(
        default_factory=list[ContentChunk],
        description="Citable sources in the platform's ContentChunk shape.",
    )
    reminder: str = Field(
        default="",
        description="Paging and left-out hints for the model, kept out of the sources.",
    )
    correction: str = Field(
        default="",
        description="Arguments the model can fix; tells it what to send instead.",
    )
    error: str = Field(
        default="",
        description="A failure the model cannot fix by changing the call.",
    )


class _Correction(Exception):
    """Arguments the model can fix; the message tells it how."""


def current_chat_ids(event: ChatEvent) -> list[str]:
    """The chats a call must never return: this chat and a sub-agent's parent."""
    chat_ids = [event.payload.chat_id]
    correlation = event.payload.correlation
    if correlation and correlation.parent_chat_id not in chat_ids:
        chat_ids.append(correlation.parent_chat_id)
    return chat_ids


class ProjectChatSearchEngine:
    """Run ProjectChatSearch calls for one project, excluding the current chats."""

    def __init__(
        self,
        *,
        config: ProjectChatSearchConfig,
        project_chats: ProjectChats,
        current_chat_ids: Sequence[str],
    ) -> None:
        self._config = config
        self._project_chats = project_chats
        self._current_chat_ids = list(current_chat_ids)

    async def run(
        self, arguments: Mapping[str, object] | None
    ) -> ProjectChatSearchResult:
        """Validate the model's arguments, run the call and never raise."""
        try:
            parsed = ProjectChatSearchInput.model_validate(dict(arguments or {}))
            return await self._dispatch(parsed)
        except ValidationError:
            return ProjectChatSearchResult(correction=USAGE)
        except _Correction as correction:
            return ProjectChatSearchResult(correction=str(correction))
        except Exception as error:
            if getattr(error, "http_status", None) == 404:
                return ProjectChatSearchResult(correction=UNKNOWN_CHAT)
            _LOGGER.exception("ProjectChatSearch failed")
            return ProjectChatSearchResult(error=FAILED)

    async def _dispatch(
        self, arguments: ProjectChatSearchInput
    ) -> ProjectChatSearchResult:
        if arguments.chat_id in self._current_chat_ids:
            raise _Correction(CURRENT_CHAT)
        if arguments.mode == "search":
            return await self._search(arguments)
        if arguments.mode == "read":
            return await self._read(arguments)
        return await self._recent(arguments)

    async def _search(
        self, arguments: ProjectChatSearchInput
    ) -> ProjectChatSearchResult:
        if not arguments.query:
            raise _Correction(
                'mode "search" needs a `query`, e.g. {"mode": "search", "query": "..."}.'
            )
        after, before = self._window(arguments)
        page = await self._project_chats.search_async(
            query=arguments.query,
            chat_ids=[arguments.chat_id] if arguments.chat_id else None,
            exclude_chat_ids=self._current_chat_ids,
            created_after=after,
            created_before=before,
            limit=self._config.search_limit,
        )
        sources = [
            excerpt_source(chunk, url_template=self._config.chat_url_template)
            for chunk in page.chunks
        ]
        kept, omitted = fit_to_budget(sources, self._config.max_tokens)
        return self._sources_result(kept, omitted=omitted, next_page=None)

    async def _read(self, arguments: ProjectChatSearchInput) -> ProjectChatSearchResult:
        chat_id = arguments.chat_id
        if not chat_id:
            raise _Correction(
                'mode "read" needs a `chat_id` from an earlier result, '
                + 'e.g. {"mode": "read", "chat_id": "chat_..."}.'
            )
        self._check_page(arguments.page)

        async def fetch(
            cursor: str | None,
        ) -> tuple[list[ProjectChatChunk], str | None]:
            page = await self._project_chats.list_chunks_async(
                chat_id=chat_id, limit=self._config.chunks_per_page, after=cursor
            )
            return page.chunks, page.next_cursor

        sources, has_more = await self._collect_page(
            fetch,
            lambda chunk, _position: excerpt_source(
                chunk, url_template=self._config.chat_url_template
            ),
            page_number=arguments.page,
            per_page=self._config.chunks_per_page,
        )
        if arguments.page == 1 and not sources:
            # The endpoint answers an unknown chat id with an empty page.
            raise _Correction(UNKNOWN_CHAT)
        return self._sources_result(
            sources, next_page=arguments.page + 1 if has_more else None
        )

    async def _recent(
        self, arguments: ProjectChatSearchInput
    ) -> ProjectChatSearchResult:
        self._check_page(arguments.page)
        after, before = self._window(arguments)

        async def fetch(
            cursor: str | None,
        ) -> tuple[list[ProjectChatSummary], str | None]:
            page = await self._project_chats.list_recent_async(
                exclude_chat_ids=self._current_chat_ids,
                updated_after=after,
                updated_before=before,
                limit=self._config.recent_limit,
                after=cursor,
            )
            return page.chats, page.next_cursor

        sources, has_more = await self._collect_page(
            fetch,
            lambda chat, position: listing_source(
                chat, position=position, url_template=self._config.chat_url_template
            ),
            page_number=arguments.page,
            per_page=self._config.recent_limit,
        )
        return self._sources_result(
            sources, next_page=arguments.page + 1 if has_more else None
        )

    # ── Helpers ───────────────────────────────────────────────────────────

    @staticmethod
    def _window(
        arguments: ProjectChatSearchInput,
    ) -> tuple[datetime | None, datetime | None]:
        try:
            after = (
                parse_day(arguments.after, end_of_day=False)
                if arguments.after
                else None
            )
            before = (
                parse_day(arguments.before, end_of_day=True)
                if arguments.before
                else None
            )
        except ValueError as error:
            raise _Correction(
                "`after` and `before` must be days like 2026-11-24."
            ) from error
        return after, before

    def _check_page(self, page: int) -> None:
        if page > self._config.max_page:
            raise _Correction(
                f"`page` can be at most {self._config.max_page}. "
                + 'Narrow it down with mode "search" instead.'
            )

    async def _collect_page[ItemT](
        self,
        fetch: _Fetch[ItemT],
        to_source: Callable[[ItemT, int], ContentChunk],
        *,
        page_number: int,
        per_page: int,
    ) -> tuple[list[ContentChunk], bool]:
        """Return page ``page_number`` (from 1) as the model sees it.

        A page holds at most ``per_page`` sources and ``max_tokens`` tokens, so
        what one page leaves out starts the next page and nothing is skipped.
        A single source larger than the budget gets a page of its own. The
        endpoint's cursors are followed from the start.

        Returns:
            The page's sources (empty past the last page) and whether a further
            page exists.
        """
        page: list[ContentChunk] = []
        current = 1
        used = 0
        position = 0
        cursor: str | None = None
        while True:
            items, cursor = await fetch(cursor)
            for item in items:
                source = to_source(item, position)
                position += 1
                tokens = count_tokens(source.text)
                if page and (
                    len(page) >= per_page or used + tokens > self._config.max_tokens
                ):
                    if current == page_number:
                        return page, True
                    current += 1
                    page = []
                    used = 0
                page.append(source)
                used += tokens
            if cursor is None:
                break
            if current == page_number and len(page) >= per_page:
                # The page is full and the cursor says more exist: no need to
                # fetch the next endpoint page just to learn that.
                return page, True
        return (page if current == page_number else []), False

    def _sources_result(
        self,
        sources: list[ContentChunk],
        *,
        next_page: int | None,
        omitted: int = 0,
    ) -> ProjectChatSearchResult:
        reminders: list[str] = []
        if omitted:
            reminders.append(
                f"{omitted} more result(s) were left out to stay within the "
                + "token budget; search for something more specific to see them."
            )
        if next_page is not None:
            if next_page <= self._config.max_page:
                reminders.append(
                    "More results: call ProjectChatSearch again with the same "
                    + f"fields and page={next_page}."
                )
            else:
                reminders.append(
                    'There are more results; use mode "search" to find specific ones.'
                )
        return ProjectChatSearchResult(sources=sources, reminder="\n".join(reminders))
