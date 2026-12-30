"""One usage report per web search query, handed to the host app for counting."""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from enum import StrEnum

import httpx
from unique_search_proxy_core.context import EntryPoint, RequestContext
from unique_search_proxy_core.errors import EmptySearchResultsError

_LOGGER = logging.getLogger(__name__)

# Flows that are counted here. Any other entry point is counted elsewhere or not at all.
# CHAT_TOOL is the WebSearch tool in any space, whatever started the run
# (chat UI, API message, scheduled task or benchmark).
_ENTRY_POINT_PATHS = {
    EntryPoint.CHAT_TOOL: "/web-search/unique-ai",
    EntryPoint.DEEP_RESEARCH: "/web-search/deep-research/unique",
}


class SearchOutcome(StrEnum):
    """How a query ended, by the same rule as unique-api: 422 is a ``SERVER_ERROR``."""

    SUCCESS = "SUCCESS"
    CLIENT_ERROR = "CLIENT_ERROR"
    SERVER_ERROR = "SERVER_ERROR"


@dataclass(frozen=True)
class SearchReport:
    """What the host app gets for one query: who, which flow and how it ended, no query text."""

    company_id: str
    user_id: str
    assistant_id: str | None
    path: str
    outcome: SearchOutcome


SearchReporter = Callable[[SearchReport], None]

_reporter: SearchReporter | None = None


def set_search_reporter(reporter: SearchReporter | None) -> None:
    """Register the host app's reporter; ``None`` turns reporting off.

    It is called on the event loop once per query, so it must return at once and
    do any I/O in the background.
    """
    global _reporter
    _reporter = reporter


@dataclass
class _Request:
    """What is known so far about one running query, used to work out its outcome."""

    status_code: int | None = None
    error: BaseException | None = None


# One tool call can search concurrently, so each query keeps its own entry.
_request: ContextVar[_Request | None] = ContextVar(
    "web_search_report_request", default=None
)


def note_status_code(status_code: int) -> None:
    """Keep the HTTP status, for engines whose error does not carry it."""
    if (request := _request.get()) is not None:
        request.status_code = status_code


def note_swallowed_error(error: Exception) -> None:
    """The engine failed but returns normally."""
    if (request := _request.get()) is not None:
        request.error = error


@contextmanager
def report_search(context: RequestContext) -> Iterator[None]:
    """Report the query sent in this block once, whether it succeeds or fails."""
    path = _ENTRY_POINT_PATHS.get(context.entry_point)
    if _reporter is None or path is None:
        yield
        return
    request = _Request()
    token = _request.set(request)
    try:
        yield
    except BaseException as exc:
        # Cancellation (user Stop) is a BaseException; the query was already sent.
        request.error = exc
        raise
    finally:
        _request.reset(token)
        _report(context, path, request)


def _report(context: RequestContext, path: str, request: _Request) -> None:
    if (reporter := _reporter) is None:
        return
    try:
        reporter(
            SearchReport(
                company_id=context.company_id,
                user_id=context.user_id,
                assistant_id=context.assistant_id,
                path=path,
                outcome=_outcome(request),
            )
        )
    except Exception as exc:
        _LOGGER.error(
            "Could not report the web search; the count is lost (errorName=%s)",
            type(exc).__name__,
        )


def _outcome(request: _Request) -> SearchOutcome:
    error = request.error
    if isinstance(error, EmptySearchResultsError):
        # The proxy answers 404 when a working search finds nothing.
        return SearchOutcome.SUCCESS
    status_code = request.status_code
    if error is not None:
        status_code = _status_code_of(error) or status_code
    if status_code is not None and status_code >= 400:
        # Same rule as unique-api: 422 means the upstream service failed.
        if status_code >= 500 or status_code == 422:
            return SearchOutcome.SERVER_ERROR
        return SearchOutcome.CLIENT_ERROR
    return SearchOutcome.SUCCESS if error is None else SearchOutcome.SERVER_ERROR


def _status_code_of(error: BaseException) -> int | None:
    """Status from the proxy, OpenAI and Azure (``status_code``), httpx or Google (``code``)."""
    if isinstance(error, httpx.HTTPStatusError):
        return error.response.status_code
    for name in ("status_code", "code"):
        value = getattr(error, name, None)
        if isinstance(value, int):
            return value
    return None
