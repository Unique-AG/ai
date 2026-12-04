"""Web-search command: query a search engine and crawl URLs through the API.

Mirrors the assistants-core ``unique-websearch`` CLI (search + crawl) but
talks to the Unique platform via :class:`unique_sdk.WebSearch` /
:class:`unique_sdk.WebCrawl` instead of instantiating engines / crawlers
locally. Engine and crawler are resolved server-side from
``ACTIVE_SEARCH_ENGINES`` / ``ACTIVE_INHOUSE_CRAWLERS``; per-call
overrides use the same discriminated-union shapes the server expects.

When the call carries a chat id, the batch is sent once to
``POST /web-search-api/review`` before any search. A space with query
review off searches as before. A space with review on does not search
until the user approves the queries; this command does not poll.

Override precedence (highest first):
    1. Inline ``--engine-config`` / ``--crawler-config`` / ``--fetch-size`` flags
    2. Config file (``--config``, ``$UNIQUE_WEBSEARCH_CONFIG``, or
       ``~/.unique-websearch.json``) — shape-compatible with the
       reference ``unique-websearch`` CLI
    3. Server-side defaults (``ACTIVE_SEARCH_ENGINES`` etc.)
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Any, Generic, TypeVar, cast

import unique_sdk
from unique_sdk.cli.commands._citation_manifest import (
    UnsafeRefsLogPathError,
    _append_turn_refs_manifest_entries,
    _locked_turn_refs_manifest,
    _read_turn_refs_manifest,
)
from unique_sdk.cli.commands._search_fit import (
    ELLIPSIS,
    PREVIEW_CHARS,
    FetchPool,
    Measure,
    Pick,
    SearchFailure,
    SearchResults,
    ShownWebSource,
    budget_note,
    fitted,
    fitted_text,
    previewed,
    round_robin,
    taken,
    unchanged,
    utf8_size,
    valid_text,
    within,
)
from unique_sdk.cli.commands._search_fit import QueryFailed as QueryFailed
from unique_sdk.cli.commands._search_fit import QueryFound as QueryFound
from unique_sdk.cli.commands._web_search_text import (
    WebQuery,
    WebText,
    all_failed_text,
    format_many_search_results,
    parse_web_query,
)
from unique_sdk.cli.commands._web_search_text import (
    format_search_results as _format_search_results,
)
from unique_sdk.cli.commands._web_search_text import (
    row_label_for_result as _row_label_for_result,
)
from unique_sdk.cli.commands.web_search_config import (
    ConfigOverrides,
    WebSearchCLIConfigError,
    load_overrides,
)
from unique_sdk.cli.state import ShellState
from unique_sdk.cli.workspace import manifest_path as workspace_manifest_path

_LOGGER = logging.getLogger(__name__)

DEFAULT_PARALLEL = 10
MAX_SEARCH_QUERIES = 8
SEARCH_CONCURRENCY = MAX_SEARCH_QUERIES
_CONTENT_PREVIEW_LIMIT = 500
_WEB_REFS_LOG_RELATIVE_PATH = Path(".unique") / "web-refs.jsonl"
_WEB_REFS_LOCK_FILENAME = "web-refs.lock"

WEB_SEARCH_ERROR_PREFIX = "web-search:"
WEB_CRAWL_ERROR_PREFIX = "web-crawl:"

_FETCH_POOL = FetchPool(per_call=MAX_SEARCH_QUERIES, name="unique-web-search")

# The server clamps a review form's lifetime to this. One supervised
# ``elicit wait`` of this length covers every configured review window.
QUERY_REVIEW_WAIT_TIMEOUT_SECONDS = 300
USER_APPROVED_QUERIES_NOTICE = "These are the user-approved queries."
_REVIEW_TERMINAL_ERRORS = {
    "DECLINED": (
        "The user declined the web search queries. "
        "Tell the user that the web search did not run."
    ),
    "CANCELLED": (
        "The user did not approve the web search queries in time. "
        "Tell the user that the web search did not run."
    ),
    "EXPIRED": (
        "The user did not approve the web search queries in time. "
        "Tell the user that the web search did not run."
    ),
}

ValueT = TypeVar("ValueT")


@dataclass(frozen=True)
class CrawledPage:
    """A crawled page with its ``[websourceN]`` number; for a failed fetch ``content`` is ``None`` and ``error``
    says why."""

    url: str
    number: int
    title: str | None
    content: str | None
    error: str | None


@dataclass(frozen=True)
class ShownPages(Generic[ValueT]):
    """What ``crawl_web``'s ``show`` returns: its value, and the URLs of the pages it shows, which alone get
    manifest rows."""

    value: ValueT
    urls: frozenset[str]


def _source_numbers_by_url(entries: list[dict[str, Any]]) -> dict[str, int]:
    by_url: dict[str, int] = {}
    for entry in entries:
        url = entry.get("url")
        source_number = entry.get("sourceNumber")
        if isinstance(url, str) and isinstance(source_number, int):
            by_url.setdefault(url.strip(), source_number)
    return by_url


def _next_source_number(entries: list[dict[str, Any]]) -> int:
    source_numbers = [
        entry["sourceNumber"]
        for entry in entries
        if isinstance(entry.get("sourceNumber"), int)
    ]
    return max(source_numbers, default=0) + 1


def fetch_error_message(content: Any) -> str | None:
    """Extract the failure message when ``content`` is a crawl-error payload.

    The web-search backend reports per-URL fetch failures in-band: proxy
    crawlers return ``"URL: <url>\\n\\nError: <message>"``, Tavily/Jina a
    bare ``"Error: <message>"``. Returns the message for error payloads and
    ``None`` for real page content.

    Any leading ``URL: …`` line is skipped without matching it against the
    result's own URL — redirects or normalization can make the reported URL
    differ from the requested one. Only a body that is that one ``Error:``
    line counts: a page whose text starts with ``Error:`` and goes on is page
    text.
    """
    if not isinstance(content, str):
        return None
    stripped = content.strip()
    first_line, _, rest = stripped.partition("\n")
    if first_line.startswith("URL:"):
        stripped = rest.lstrip()
    if stripped.startswith("Error:") and "\n" not in stripped:
        return stripped[len("Error:") :].strip() or "unknown crawl error"
    return None


def _annotate_web_results_for_citations(
    payload: dict[str, Any],
    *,
    refs_log_path: Path | None = None,
) -> dict[str, Any]:
    """Add per-turn web citation numbers and append the refs manifest.

    Web results are deduped by URL: the same URL keeps the same
    ``sourceNumber`` across consecutive ``search`` / ``crawl`` calls in
    the same turn, so the crawled-content row carries the same citation
    marker the search-snippet row already advertised.

    Crawl-error payloads (``fetch_error_message``) are kept out of the
    manifest's ``content`` field and recorded under ``error`` instead: the
    platform grounds the hallucination judge on manifest ``content``, so an
    in-band fetch error stored as content turns a correctly cited,
    snippet-verifiable source into a false "high hallucination" verdict
    (UN-23356). The on-screen result still shows the error text so the
    agent can react to the failed fetch.
    """
    results = _dict_results(payload)
    return _numbered_and_recorded(
        results,
        show=partial(_every_result_numbered, payload, results),
        refs_log_path=refs_log_path,
    )


def _dict_results(payload: Mapping[str, Any]) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for result in payload.get("results") or []:
        if isinstance(result, dict):
            results.append(result)
        else:
            _LOGGER.warning(
                "skipping non-dict web result while annotating citations: %r",
                result,
            )
    return results


def _first_per_url(results: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """The first result for each URL with one, so a URL the caller shows is recorded once."""
    first: dict[str, dict[str, Any]] = {}
    for result in results:
        first.setdefault(_result_url(result), result)
    return [result for url, result in first.items() if url]


def _every_result_numbered(
    payload: Mapping[str, Any],
    results: Sequence[dict[str, Any]],
    pages: tuple[CrawledPage, ...],
) -> ShownPages[dict[str, Any]]:
    numbers = {page.url: page.number for page in pages}
    annotated: list[dict[str, Any]] = []
    for result in results:
        number = numbers.get(_result_url(result))
        annotated.append(
            dict(result)
            if number is None
            else {**result, "sourceNumber": number, "citation": f"websource{number}"}
        )
    return ShownPages(value={**payload, "results": annotated}, urls=frozenset(numbers))


def _numbered_and_recorded(
    results: Sequence[dict[str, Any]],
    *,
    show: Callable[[tuple[CrawledPage, ...]], ShownPages[ValueT]],
    refs_log_path: Path | None,
) -> ValueT:
    """``show``'s value for ``results`` numbered as the turn's manifest numbers them; under the manifest lock, so a
    concurrent call numbers after the rows written for the pages ``show`` shows, and only for those."""
    refs_log_path = refs_log_path or workspace_manifest_path(
        _WEB_REFS_LOG_RELATIVE_PATH
    )
    with _locked_turn_refs_manifest(
        refs_log_path, lock_filename=_WEB_REFS_LOCK_FILENAME
    ):
        entries = _read_turn_refs_manifest(refs_log_path)
        numbers = _source_numbers_by_url(entries)
        next_number = _next_source_number(entries)
        numbered: list[tuple[CrawledPage, dict[str, Any]]] = []
        for result in results:
            url = _result_url(result)
            if not url:
                continue
            if url not in numbers:
                numbers[url] = next_number
                next_number += 1
            numbered.append((_crawled_page(result, url, numbers[url]), result))
        shown = show(tuple(page for page, _ in numbered))
        _append_turn_refs_manifest_entries(
            refs_log_path,
            [
                _manifest_entry(result, url=page.url, source_number=page.number)
                for page, result in numbered
                if page.url in shown.urls
            ],
        )
    return shown.value


def _result_url(result: Mapping[str, Any]) -> str:
    return str(result.get("url") or "").strip()


def _crawled_page(result: Mapping[str, Any], url: str, number: int) -> CrawledPage:
    content, error = _fetched(result)
    return CrawledPage(
        url=url,
        number=number,
        title=_text(result.get("title")),
        content=_text(content),
        error=_text(error),
    )


def _text(value: Any) -> str | None:
    return value if isinstance(value, str) else None


def _fetched(result: Mapping[str, Any]) -> tuple[Any, Any]:
    """The result's content and error, an in-band fetch error moved from content to error."""
    content = result.get("content")
    error = result.get("error")
    fetch_error = fetch_error_message(content)
    if fetch_error is not None:
        return None, error or fetch_error
    return content, error


def _manifest_entry(
    result: Mapping[str, Any], *, url: str, source_number: int
) -> dict[str, Any]:
    content, error = _fetched(result)
    return {
        "sourceNumber": source_number,
        "url": url,
        "title": result.get("title"),
        "snippet": result.get("snippet"),
        "content": content,
        "error": error,
    }


def _search_results_projection(payload: dict[str, Any]) -> dict[str, Any]:
    """Stable projection — drops the SDK envelope ``object`` discriminator."""
    return {
        "engine": payload.get("engine"),
        "query": payload.get("query"),
        "results": payload.get("results", []),
    }


def _format_search_results_json(payload: dict[str, Any]) -> str:
    return json.dumps(
        _search_results_projection(payload),
        indent=2,
        ensure_ascii=False,
    )


def _format_crawl_results(payload: dict[str, Any]) -> str:
    """Render a /web-search-api/crawl response for terminal display."""
    results: list[dict[str, Any]] = payload.get("results", [])
    crawler = payload.get("crawler", "unknown")

    if not results:
        return f"No crawl results (crawler={crawler})."

    lines: list[str] = [f"crawler: {crawler}"]
    lines.append(f"Crawled {len(results)} URL(s):\n")

    for i, entry in enumerate(results, start=1):
        url = entry.get("url", "")
        content = entry.get("content") or ""
        error = entry.get("error")

        citation = entry.get("citation")
        citation_suffix = f" [{citation}]" if citation else ""
        row_label = _row_label_for_result(entry, i)
        lines.append(f"  {row_label}. {url}{citation_suffix}")
        if error:
            lines.append(f"     ERROR: {error}")
        elif content.strip():
            lines.append(f"     [{len(content)} chars]")
            preview = content[:_CONTENT_PREVIEW_LIMIT].replace("\n", " ").strip()
            if len(content) > _CONTENT_PREVIEW_LIMIT:
                preview += "..."
            lines.append(f"     {preview}")
        else:
            lines.append("     (empty)")

        lines.append("")

    return "\n".join(lines).rstrip()


def _format_crawl_results_json(payload: dict[str, Any]) -> str:
    return json.dumps(
        {
            "crawler": payload.get("crawler"),
            "results": payload.get("results", []),
        },
        indent=2,
        ensure_ascii=False,
    )


def _payload_from_resource(resource: Any) -> dict[str, Any]:
    """Extract a plain dict envelope from a UniqueObject-style SDK response.

    The SDK base class exposes ``.to_dict_recursive()``; falling back to
    raw attribute access keeps this resilient to lighter mock responses
    in tests.
    """
    to_dict = getattr(resource, "to_dict_recursive", None)
    if callable(to_dict):
        return cast(dict[str, Any], to_dict())
    if isinstance(resource, dict):
        return cast(dict[str, Any], resource)
    # Last-resort: rebuild from the few fields we care about.
    return {
        key: getattr(resource, key)
        for key in ("engine", "query", "crawler", "results")
        if hasattr(resource, key)
    }


def _parse_engine_config(raw: str | None) -> dict[str, Any] | None:
    if raw is None:
        return None
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"--engine-config is not valid JSON: {exc}") from exc
    if not isinstance(parsed, dict):
        raise ValueError("--engine-config must be a JSON object")
    return parsed


def _parse_crawler_config(raw: str | None) -> dict[str, Any] | None:
    if raw is None:
        return None
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"--crawler-config is not valid JSON: {exc}") from exc
    if not isinstance(parsed, dict):
        raise ValueError("--crawler-config must be a JSON object")
    return parsed


def _load_file_overrides(config_path: str | None) -> ConfigOverrides | str:
    """Load config-file overrides, returning a string error on failure.

    Returns either a populated :class:`ConfigOverrides` (possibly empty
    when no file is discovered) or a ``"web-search: ..."`` error string
    that callers can return verbatim.
    """
    try:
        return load_overrides(config_path)
    except WebSearchCLIConfigError as exc:
        return f"{WEB_SEARCH_ERROR_PREFIX} {exc}"


def cmd_web_search(
    state: ShellState,
    query: str,
    fetch_size: int | None = None,
    include_content: bool = False,
    engine_config_raw: str | None = None,
    crawler_config_raw: str | None = None,
    output_json: bool = False,
    config_path: str | None = None,
    chat_id: str | None = None,
    *,
    refs_log_path: Path | None = None,
    message_id: str | None = None,
    review_id: str | None = None,
) -> str:
    """Run a web search via the public API.

    Args:
        state: Shell state carrying user/company credentials.
        query: Search query string.
        fetch_size: Override the engine's default ``fetchSize``. Wins
            over any value loaded from a config file.
        include_content: When ``True``, populate ``result.content`` via
            the configured crawler when the engine requires scraping.
        engine_config_raw: Optional JSON string overriding the
            ``searchEngineConfig`` discriminated union (e.g.
            ``{"searchEngineName": "Google", "fetchSize": 5}``). Wins
            over the config file's full-platform engine block.
        crawler_config_raw: Optional JSON string overriding the
            ``crawlerConfig`` discriminated union. Wins over the config
            file's full-platform crawler block.
        config_path: Optional path to a JSON config file shape-compatible
            with the reference ``unique-websearch`` CLI (full
            ``WebSearchConfig`` payload or simple-overrides). When
            ``None``, falls back to ``$UNIQUE_WEBSEARCH_CONFIG`` and
            then ``~/.unique-websearch.json``.
        output_json: When ``True``, return a JSON envelope instead of a
            human-friendly table.
        chat_id: Optional chat id this call is made on behalf of. When
            set, the space's Web Search toggle is enforced server-side
            and query review runs once before the search.
        refs_log_path: The per-turn web citation manifest. When ``None``,
            it resolves from the workspace root.
        message_id: Optional assistant message the review form is attached
            to. Sent as ``messageId`` on the review call only; the search
            endpoint does not accept it.
        review_id: Id of a review the user already answered. The query is
            searched with that id. Without a chat id this is ignored.

    Returns:
        str: The formatted search, a pending-review instruction, or a
        ``web-search:`` error. A single query keeps today's text unless
        the user approved a different query.
    """
    return _execute_web_searches(
        state,
        [query],
        single_format=True,
        fetch_size=fetch_size,
        include_content=include_content,
        engine_config_raw=engine_config_raw,
        crawler_config_raw=crawler_config_raw,
        output_json=output_json,
        config_path=config_path,
        chat_id=chat_id,
        refs_log_path=refs_log_path,
        message_id=message_id,
        review_id=review_id,
    )


def _search_request_options(
    *,
    fetch_size: int | None,
    include_content: bool,
    engine_config_raw: str | None,
    crawler_config_raw: str | None,
    config_path: str | None,
    chat_id: str | None,
) -> dict[str, Any] | str:
    """Build the request fields shared by every query, or return an error string."""
    file_overrides = _load_file_overrides(config_path)
    if isinstance(file_overrides, str):
        return file_overrides

    try:
        engine_override = _parse_engine_config(engine_config_raw)
        crawler_override = _parse_crawler_config(crawler_config_raw)
    except ValueError as exc:
        return f"{WEB_SEARCH_ERROR_PREFIX} {exc}"

    if engine_override is None:
        engine_override = file_overrides.engine_config
    if crawler_override is None:
        crawler_override = file_overrides.crawler_config
    if fetch_size is None:
        fetch_size = file_overrides.fetch_size

    options: dict[str, Any] = {}
    if fetch_size is not None:
        options["fetchSize"] = fetch_size
    if include_content:
        options["includeContent"] = True
    if engine_override is not None:
        options["searchEngineConfig"] = engine_override
    if crawler_override is not None:
        options["crawlerConfig"] = crawler_override
    if chat_id:
        options["chatId"] = chat_id
    return options


def _fetch_search_payload(
    state: ShellState,
    query: str,
    options: dict[str, Any],
) -> dict[str, Any] | str:
    """Run one search request; return the payload, or an error string."""
    try:
        resource = unique_sdk.WebSearch.search(
            user_id=state.config.user_id,
            company_id=state.config.company_id,
            query=query,
            **options,
        )
    except (ValueError, unique_sdk.UniqueError) as exc:
        return f"{WEB_SEARCH_ERROR_PREFIX} {exc}"
    return _payload_from_resource(resource)


def _nonempty(value: str | None) -> str | None:
    """Return ``value`` stripped, or ``None`` when it is blank."""
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def _query_count_error(queries: list[str]) -> str | None:
    """The batch-size error, or ``None`` when the batch may be searched."""
    if not queries:
        return f"{WEB_SEARCH_ERROR_PREFIX} no queries provided."
    if len(queries) > MAX_SEARCH_QUERIES:
        return (
            f"{WEB_SEARCH_ERROR_PREFIX} too many queries ({len(queries)}); "
            f"the limit is {MAX_SEARCH_QUERIES} per call. "
            "Split them across several calls."
        )
    return None


def _resource_dict(resource: Any) -> dict[str, Any]:
    """Read a SDK response as a dict, including the lighter test doubles."""
    to_dict = getattr(resource, "to_dict_recursive", None)
    if callable(to_dict):
        converted = to_dict()
        if isinstance(converted, dict):
            return converted
    if isinstance(resource, dict):
        return resource
    return {}


def _string_list(value: Any) -> list[str] | None:
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        return value
    return None


@dataclass(frozen=True)
class _PendingReview:
    """A review the user has not answered yet. Nothing was searched."""

    review_id: str
    chat_id: str

    def render(self, *, output_json: bool) -> str:
        if output_json:
            return json.dumps(
                {
                    "status": "PENDING",
                    "reviewId": self.review_id,
                    "chatId": self.chat_id,
                },
                indent=2,
            )
        return _pending_query_review_output(self.review_id, self.chat_id)


def _pending_query_review_output(review_id: str, chat_id: str) -> str:
    """Tell the agent how to wait, without searching or blocking.

    Args:
        review_id (str): Review id, which is also the elicitation id.
        chat_id (str): Chat the review belongs to. The resume command repeats
            it so the search does not depend on the environment.

    Returns:
        str: Non-error instructions. The text does not include the queries.
    """
    return (
        "The user must approve the web search queries before they are sent.\n"
        f"Review id: {review_id}\n"
        "Wait for the answer, then search the approved queries:\n"
        f"unique-cli elicit wait {review_id} "
        f"--timeout {QUERY_REVIEW_WAIT_TIMEOUT_SECONDS}\n"
        f"unique-cli web-search search --chat-id {chat_id} --review-id {review_id}\n"
        "Repeat any other options you used, such as --json, "
        "--include-content or -n."
    )


def _review_terminal_error(status: str) -> str:
    detail = _REVIEW_TERMINAL_ERRORS.get(
        status,
        (
            "The user did not approve the web search queries. "
            "Tell the user that the web search did not run."
        ),
    )
    return f"{WEB_SEARCH_ERROR_PREFIX} {detail}"


def _load_approved_queries(
    state: ShellState, review_id: str, chat_id: str
) -> list[str] | _PendingReview | str:
    """Read ``responseContent.queries`` from the review elicitation.

    Uses the same ``Elicitation.get_elicitation`` call as
    ``cli/commands/elicitation.py``. Only an ACCEPTED review yields queries.
    A review the user has not answered yet returns a pending marker instead
    of searching.

    Args:
        state (ShellState): Credentials for the get call.
        review_id (str): Elicitation id returned by the review endpoint.
        chat_id (str): Chat the review belongs to, repeated in the resume command.

    Returns:
        list[str] | _PendingReview | str: The approved queries, a pending
        review, or text to return as the command output.
    """
    try:
        elicitation = unique_sdk.Elicitation.get_elicitation(
            user_id=state.config.user_id,
            company_id=state.config.company_id,
            elicitation_id=review_id,
        )
    except (ValueError, unique_sdk.UniqueError) as exc:
        return f"{WEB_SEARCH_ERROR_PREFIX} {exc}"

    payload = _resource_dict(elicitation)
    status = str(payload.get("status") or "").upper()
    if status == "ACCEPTED":
        content = payload.get("responseContent")
        queries = _string_list(
            content.get("queries") if isinstance(content, dict) else None
        )
        if queries:
            return queries
    elif status in _REVIEW_TERMINAL_ERRORS:
        return _review_terminal_error(status)
    elif status in {"", "PENDING", "CREATED"}:
        return _PendingReview(review_id, chat_id)
    return (
        f"{WEB_SEARCH_ERROR_PREFIX} review {review_id} has no approved queries. "
        "The search did not run."
    )


@dataclass(frozen=True)
class _SearchPlan:
    """Queries to search and the request fields shared by every query."""

    queries: list[str]
    options: dict[str, Any]
    notice: str | None


def _request_query_review(
    state: ShellState,
    *,
    chat_id: str,
    message_id: str | None,
    queries: list[str],
    options: dict[str, Any],
) -> _SearchPlan | _PendingReview | str:
    """Ask once for the batch. Return a plan, or output to show instead.

    Every chat-scoped search without ``review_id`` posts to
    ``/web-search-api/review``, including spaces with review off. A 404 from
    that call falls back to a plain search. The gate is the server's search
    check, not this call: a platform without the route has no review feature,
    and on a platform with it a 404 means an unknown chat, which the search
    then answers with the same 404. Every other error is a ``web-search:``
    error and the search does not run.

    Args:
        state (ShellState): Credentials for the review call.
        chat_id (str): Chat whose space decides whether review is on.
        message_id (str | None): Assistant message the form is attached to.
        queries (list[str]): Proposed queries. Not logged.
        options (dict[str, Any]): Search fields already built for the batch.

    Returns:
        _SearchPlan | _PendingReview | str: A plan whose queries are safe to
        search, a pending review, or command output that means the search
        did not run.
    """
    try:
        if message_id:
            resource = unique_sdk.WebSearchReview.review(
                user_id=state.config.user_id,
                company_id=state.config.company_id,
                chatId=chat_id,
                messageId=message_id,
                queries=queries,
            )
        else:
            resource = unique_sdk.WebSearchReview.review(
                user_id=state.config.user_id,
                company_id=state.config.company_id,
                chatId=chat_id,
                queries=queries,
            )
    except unique_sdk.UniqueError as exc:
        if exc.http_status == 404:
            return _SearchPlan(queries=queries, options=options, notice=None)
        return f"{WEB_SEARCH_ERROR_PREFIX} {exc}"
    except ValueError as exc:
        return f"{WEB_SEARCH_ERROR_PREFIX} {exc}"

    payload = _resource_dict(resource)
    status = payload.get("status")
    if status == "NOT_REQUIRED":
        return _SearchPlan(queries=queries, options=options, notice=None)
    if status == "PENDING":
        review_id = payload.get("reviewId")
        if not isinstance(review_id, str) or not review_id:
            return (
                f"{WEB_SEARCH_ERROR_PREFIX} the query review is pending but "
                "no review id was returned. The search did not run."
            )
        return _PendingReview(review_id, chat_id)
    if status == "ACCEPTED":
        approved = _string_list(payload.get("queries"))
        if not approved:
            return (
                f"{WEB_SEARCH_ERROR_PREFIX} The user did not approve any "
                "web search queries. Tell the user that the web search did not run."
            )
        count_error = _query_count_error(approved)
        if count_error:
            return count_error
        review_id = payload.get("reviewId")
        if not isinstance(review_id, str) or not review_id:
            return (
                f"{WEB_SEARCH_ERROR_PREFIX} the accepted query review did not "
                "include a review id. The search did not run."
            )
        return _SearchPlan(
            queries=approved,
            options={**options, "reviewId": review_id},
            notice=USER_APPROVED_QUERIES_NOTICE,
        )
    if isinstance(status, str) and status in _REVIEW_TERMINAL_ERRORS:
        return _review_terminal_error(status)
    return (
        f"{WEB_SEARCH_ERROR_PREFIX} unexpected web search query review "
        f"status {status!r}. The search did not run."
    )


def _plan_web_search(
    state: ShellState,
    queries: list[str],
    *,
    fetch_size: int | None,
    include_content: bool,
    engine_config_raw: str | None,
    crawler_config_raw: str | None,
    config_path: str | None,
    chat_id: str | None,
    message_id: str | None,
    review_id: str | None,
) -> _SearchPlan | _PendingReview | str:
    """Resolve review, then return the queries and options to search.

    Without ``chat_id`` the plan is today's search: no review call and no
    ``reviewId``. With ``review_id`` the review endpoint is not called again.
    """
    review_id = _nonempty(review_id)
    if chat_id and review_id and not queries:
        loaded = _load_approved_queries(state, review_id, chat_id)
        if not isinstance(loaded, list):
            return loaded
        queries = loaded

    count_error = _query_count_error(queries)
    if count_error:
        return count_error

    options = _search_request_options(
        fetch_size=fetch_size,
        include_content=include_content,
        engine_config_raw=engine_config_raw,
        crawler_config_raw=crawler_config_raw,
        config_path=config_path,
        chat_id=chat_id,
    )
    if isinstance(options, str):
        return options
    if not chat_id:
        return _SearchPlan(queries=queries, options=options, notice=None)
    if review_id:
        return _SearchPlan(
            queries=queries,
            options={**options, "reviewId": review_id},
            notice=None,
        )
    return _request_query_review(
        state,
        chat_id=chat_id,
        message_id=message_id,
        queries=queries,
        options=options,
    )


def _render_one_search(
    state: ShellState,
    query: str,
    options: dict[str, Any],
    *,
    output_json: bool,
    refs_log_path: Path | None,
) -> str:
    payload = _fetch_payloads(state, [query], options)[0]
    if isinstance(payload, str):
        return payload
    try:
        payload = _annotate_web_results_for_citations(
            payload, refs_log_path=refs_log_path
        )
    except UnsafeRefsLogPathError as exc:
        return f"{WEB_SEARCH_ERROR_PREFIX} {exc}"
    if output_json:
        return _format_search_results_json(payload)
    return _format_search_results(payload)


def _render_many_searches(
    state: ShellState,
    queries: list[str],
    options: dict[str, Any],
    *,
    output_json: bool,
    refs_log_path: Path | None,
) -> str:
    fetched = _fetch_payloads(state, queries, options)
    outcomes: list[dict[str, Any] | str] = []
    for item in fetched:
        if isinstance(item, str):
            outcomes.append(item)
            continue
        try:
            outcomes.append(
                _annotate_web_results_for_citations(item, refs_log_path=refs_log_path)
            )
        except UnsafeRefsLogPathError as exc:
            return f"{WEB_SEARCH_ERROR_PREFIX} {exc}"

    failures = [outcome for outcome in outcomes if isinstance(outcome, str)]
    if len(failures) == len(queries):
        return all_failed_text(WEB_SEARCH_ERROR_PREFIX, queries, failures, unchanged)
    if output_json:
        return _format_many_search_results_json(queries, outcomes)
    return format_many_search_results(queries, outcomes)


def _fetch_payloads(
    state: ShellState, queries: Sequence[str], options: dict[str, Any]
) -> list[dict[str, Any] | str]:
    return _FETCH_POOL.each(
        partial(_fetch_search_payload, state, options=options),
        queries,
        concurrency=SEARCH_CONCURRENCY,
    )


def _with_user_approved_notice(output: str, *, output_json: bool) -> str:
    """Mark a successful search as the queries the user approved.

    Text gains a leading sentence. JSON gains a ``notice`` field so the
    document stays parseable.
    """
    if not output_json:
        return f"{USER_APPROVED_QUERIES_NOTICE}\n\n{output}"
    parsed = json.loads(output)
    if isinstance(parsed, dict):
        noted: Any = {"notice": USER_APPROVED_QUERIES_NOTICE, **parsed}
    elif isinstance(parsed, list):
        noted = [
            {"notice": USER_APPROVED_QUERIES_NOTICE, **entry}
            if isinstance(entry, dict)
            else entry
            for entry in parsed
        ]
    else:
        return output
    return json.dumps(noted, indent=2, ensure_ascii=False)


def _execute_web_searches(
    state: ShellState,
    queries: list[str],
    *,
    single_format: bool,
    fetch_size: int | None,
    include_content: bool,
    engine_config_raw: str | None,
    crawler_config_raw: str | None,
    output_json: bool,
    config_path: str | None,
    chat_id: str | None,
    refs_log_path: Path | None,
    message_id: str | None,
    review_id: str | None,
) -> str:
    """Review the batch once, then search. One query keeps today's format."""
    plan = _plan_web_search(
        state,
        queries,
        fetch_size=fetch_size,
        include_content=include_content,
        engine_config_raw=engine_config_raw,
        crawler_config_raw=crawler_config_raw,
        config_path=config_path,
        chat_id=chat_id,
        message_id=message_id,
        review_id=review_id,
    )
    if isinstance(plan, _PendingReview):
        return plan.render(output_json=output_json)
    if isinstance(plan, str):
        return plan
    if single_format and len(plan.queries) == 1:
        output = _render_one_search(
            state,
            plan.queries[0],
            plan.options,
            output_json=output_json,
            refs_log_path=refs_log_path,
        )
    else:
        output = _render_many_searches(
            state,
            plan.queries,
            plan.options,
            output_json=output_json,
            refs_log_path=refs_log_path,
        )
    if plan.notice and not output.startswith(WEB_SEARCH_ERROR_PREFIX):
        return _with_user_approved_notice(output, output_json=output_json)
    return output


def cmd_web_search_many(
    state: ShellState,
    queries: list[str],
    fetch_size: int | None = None,
    include_content: bool = False,
    engine_config_raw: str | None = None,
    crawler_config_raw: str | None = None,
    output_json: bool = False,
    config_path: str | None = None,
    chat_id: str | None = None,
    *,
    refs_log_path: Path | None = None,
    message_id: str | None = None,
    review_id: str | None = None,
) -> str:
    """Run several web searches in one call and return one block per query.

    Requests run concurrently, at most ``SEARCH_CONCURRENCY`` at a time.
    Citation numbers are assigned afterwards, one query at a time in the
    order given, so ``[websourceN]`` is the same on every run. A URL found
    by several queries keeps one number; the manifest gets one row per search.

    A failed query shows its own error and does not drop the others. The
    output is a ``web-search:`` error only when every query failed.
    ``output_json`` returns a list with one entry per query, also when a
    resume approves exactly one: the usual ``{engine, query, results}``
    object, or ``{query, error}`` on failure. A pending review in JSON mode
    is the object ``{"status": "PENDING", "reviewId": ..., "chatId": ...}``.
    ``refs_log_path`` is the per-turn web citation manifest; ``None``
    resolves it from the workspace root. ``message_id`` is sent as
    ``messageId`` on the review call only.

    Query review, when ``chat_id`` is set, runs once for the whole batch.
    ``review_id`` searches queries the user already approved. With no
    queries it reads ``responseContent.queries`` from that elicitation.

    Args:
        state (ShellState): Shell state carrying user/company credentials.
        queries (list[str]): Queries to search. Empty only with ``review_id``.
        review_id (str | None): Accepted review to search under.
        message_id (str | None): Assistant message the review is attached to.
        chat_id (str | None): Chat the searches are made for. Without it,
            review is skipped and the output matches a call that never
            heard of query review.

    Returns:
        str: One block per query, a pending review (instructions, or the JSON
        object in JSON mode), or a ``web-search:`` error.
    """
    return _execute_web_searches(
        state,
        list(queries),
        single_format=False,
        fetch_size=fetch_size,
        include_content=include_content,
        engine_config_raw=engine_config_raw,
        crawler_config_raw=crawler_config_raw,
        output_json=output_json,
        config_path=config_path,
        chat_id=chat_id,
        refs_log_path=refs_log_path,
        message_id=message_id,
        review_id=review_id,
    )


def cmd_web_search_resume(
    state: ShellState,
    review_id: str,
    chat_id: str | None,
    fetch_size: int | None = None,
    include_content: bool = False,
    engine_config_raw: str | None = None,
    crawler_config_raw: str | None = None,
    output_json: bool = False,
    config_path: str | None = None,
    *,
    refs_log_path: Path | None = None,
) -> str:
    """Search the queries the user approved in ``review_id``.

    The command-line variant of a resume: one approved query is formatted
    like a single search, several like ``cmd_web_search_many``. Programmatic
    callers use ``cmd_web_search_many``, whose JSON is always a list.

    Returns:
        str: The formatted searches, a pending review, or a ``web-search:``
        error.
    """
    return _execute_web_searches(
        state,
        [],
        single_format=True,
        fetch_size=fetch_size,
        include_content=include_content,
        engine_config_raw=engine_config_raw,
        crawler_config_raw=crawler_config_raw,
        output_json=output_json,
        config_path=config_path,
        chat_id=chat_id,
        refs_log_path=refs_log_path,
        message_id=None,
        review_id=review_id,
    )


@dataclass(frozen=True)
class WebSearchPending:
    """The user has not yet answered the query review: nothing was searched and no row was written.
    Once they approve, ``search_web(state, [], max_output_size=…, chat_id=…, review_id=…)`` searches the approved queries."""

    review_id: str
    chat_id: str


def search_web(
    state: ShellState,
    queries: list[str] | tuple[str, ...],
    *,
    max_output_size: int,
    output_size: Callable[[str], int] = utf8_size,
    snippet_chars: int | None = PREVIEW_CHARS,
    fetch_size: int | None = None,
    include_content: bool = False,
    engine_config_raw: str | None = None,
    crawler_config_raw: str | None = None,
    config_path: str | None = None,
    chat_id: str | None = None,
    message_id: str | None = None,
    review_id: str | None = None,
    refs_log_path: Path | None = None,
) -> SearchResults[ShownWebSource] | WebSearchPending | SearchFailure:
    """``unique-cli web-search search`` for a library caller: its whole text at most ``max_output_size`` by
    ``output_size``, and only the results it shows numbered and recorded (``docs/cli/web_search.md`` § From Python)."""
    if max_output_size < 1:
        raise ValueError(f"max_output_size must be at least 1, got {max_output_size}")
    if snippet_chars is not None and snippet_chars <= len(ELLIPSIS):
        raise ValueError(
            f"snippet_chars must leave room for a character before {ELLIPSIS!r}, got {snippet_chars}"
        )
    measure = Measure(output_size)
    label = previewed

    def failure(text: str) -> SearchFailure:
        return SearchFailure(within(text, max_size=max_output_size, measure=measure))

    plan = _plan_web_search(
        state,
        list(queries),
        fetch_size=fetch_size,
        include_content=include_content,
        engine_config_raw=engine_config_raw,
        crawler_config_raw=crawler_config_raw,
        config_path=config_path,
        chat_id=chat_id,
        message_id=message_id,
        review_id=review_id,
    )
    if isinstance(plan, _PendingReview):
        return WebSearchPending(review_id=plan.review_id, chat_id=plan.chat_id)
    if isinstance(plan, str):
        return failure(plan)
    outcomes = _fetch_payloads(state, plan.queries, plan.options)
    failures = [outcome for outcome in outcomes if isinstance(outcome, str)]
    if len(failures) == len(plan.queries):
        return failure(
            label(failures[0])
            if len(failures) == 1
            else all_failed_text(WEB_SEARCH_ERROR_PREFIX, plan.queries, failures, label)
        )
    try:
        return _fit_and_record(
            plan.queries,
            [
                outcome
                if isinstance(outcome, str)
                else parse_web_query(outcome, snippet_chars=snippet_chars)
                for outcome in outcomes
            ],
            notice=plan.notice,
            label=label,
            max_size=max_output_size,
            measure=measure,
            refs_log_path=refs_log_path
            or workspace_manifest_path(_WEB_REFS_LOG_RELATIVE_PATH),
        )
    except UnsafeRefsLogPathError as exc:
        return failure(f"{WEB_SEARCH_ERROR_PREFIX} {exc}")


def _fit_and_record(
    queries: Sequence[str],
    outcomes: Sequence[WebQuery | str],
    *,
    notice: str | None,
    label: Callable[[str], str],
    max_size: int,
    measure: Measure,
    refs_log_path: Path,
) -> SearchResults[ShownWebSource]:
    """The pick whose whole text fits ``max_size``, numbered, rendered and then recorded under the
    manifest lock, since a result's size depends on its number."""
    hits = [
        outcome.hits if isinstance(outcome, WebQuery) else () for outcome in outcomes
    ]
    counts = [len(query_hits) for query_hits in hits]
    order = round_robin(
        [[(index, rank) for rank in range(count)] for index, count in enumerate(counts)]
    )

    def web_text(entries: list[dict[str, Any]]) -> WebText:
        return WebText(
            queries,
            outcomes,
            known=_source_numbers_by_url(entries),
            next_number=_next_source_number(entries),
            notice=notice,
            note=partial(budget_note, several=len(queries) > 1),
            label=label,
        )

    def results(text: WebText, pick: Pick) -> SearchResults[ShownWebSource]:
        return text.results(
            pick,
            fitted_text(pick, text.parts(pick), max_size=max_size, measure=measure),
        )

    if not order:
        return results(web_text([]), taken(counts, ()))
    with _locked_turn_refs_manifest(
        refs_log_path, lock_filename=_WEB_REFS_LOCK_FILENAME
    ):
        text = web_text(_read_turn_refs_manifest(refs_log_path))
        top = order[0]
        pick = fitted(
            order,
            counts,
            fits=lambda candidate: measure(text.parts(candidate)) <= max_size,
            cuttable=hits[top.query_index][top.rank].snippet,
        )
        shown = results(text, pick)
        _append_turn_refs_manifest_entries(
            refs_log_path,
            [
                _manifest_entry(hit.result, url=hit.url, source_number=number)
                for hit, number in text.shown(pick)
            ],
        )
    return shown


def _format_many_search_results_json(
    queries: list[str],
    outcomes: list[dict[str, Any] | str],
) -> str:
    entries = [
        {"query": query, "error": outcome}
        if isinstance(outcome, str)
        else _search_results_projection(outcome)
        for query, outcome in zip(queries, outcomes, strict=True)
    ]
    return json.dumps(entries, indent=2, ensure_ascii=False)


def cmd_web_crawl(
    state: ShellState,
    urls: list[str],
    parallel: int = DEFAULT_PARALLEL,
    crawler_config_raw: str | None = None,
    output_json: bool = False,
    config_path: str | None = None,
    chat_id: str | None = None,
    *,
    refs_log_path: Path | None = None,
    message_id: str | None = None,
) -> str:
    """Crawl a list of URLs via the public API.

    Args:
        state: Shell state carrying user/company credentials.
        urls: List of URLs to crawl.
        parallel: Number of URLs the server should crawl concurrently per
            batch (must be ``>= 1``).
        crawler_config_raw: Optional JSON string overriding the
            ``crawlerConfig`` discriminated union. Wins over the config
            file's full-platform crawler block.
        config_path: Optional path to a JSON config file shape-compatible
            with the reference ``unique-websearch`` CLI. See
            :func:`cmd_web_search` for resolution rules.
        output_json: When ``True``, return a JSON envelope instead of a
            human-friendly table.
        chat_id: Optional chat id this call is made on behalf of. When
            set, the space's Web Search toggle is enforced server-side.
        refs_log_path: The per-turn web citation manifest. When ``None``,
            it resolves from the workspace root.
        message_id: Optional assistant message this call serves; sent as
            ``messageId`` only when set.
    """
    payload = _fetch_crawl_payload(
        state,
        urls,
        parallel=parallel,
        crawler_config_raw=crawler_config_raw,
        config_path=config_path,
        chat_id=chat_id,
        message_id=message_id,
    )
    if isinstance(payload, str):
        return payload
    try:
        payload = _annotate_web_results_for_citations(
            payload, refs_log_path=refs_log_path
        )
    except UnsafeRefsLogPathError as exc:
        return f"{WEB_CRAWL_ERROR_PREFIX} {exc}"
    if output_json:
        return _format_crawl_results_json(payload)
    return _format_crawl_results(payload)


def crawl_web(
    state: ShellState,
    urls: list[str] | tuple[str, ...],
    *,
    show: Callable[[tuple[CrawledPage, ...]], ShownPages[ValueT]],
    parallel: int = DEFAULT_PARALLEL,
    crawler_config_raw: str | None = None,
    config_path: str | None = None,
    chat_id: str | None = None,
    message_id: str | None = None,
    refs_log_path: Path | None = None,
) -> ValueT | SearchFailure:
    """``unique-cli web-search crawl`` for a library caller: ``show``'s value for the crawled pages, numbered, with
    manifest rows only for the pages it shows (``docs/cli/web_search.md`` § From Python)."""
    payload = _fetch_crawl_payload(
        state,
        urls,
        parallel=parallel,
        crawler_config_raw=crawler_config_raw,
        config_path=config_path,
        chat_id=chat_id,
        message_id=message_id,
    )
    if isinstance(payload, str):
        return SearchFailure(payload)
    try:
        return _numbered_and_recorded(
            _first_per_url(_dict_results(payload)),
            show=show,
            refs_log_path=refs_log_path,
        )
    except UnsafeRefsLogPathError as exc:
        return SearchFailure(f"{WEB_CRAWL_ERROR_PREFIX} {exc}")


def _fetch_crawl_payload(
    state: ShellState,
    urls: Sequence[str],
    *,
    parallel: int,
    crawler_config_raw: str | None,
    config_path: str | None,
    chat_id: str | None,
    message_id: str | None,
) -> dict[str, Any] | str:
    """Run one crawl request; return the payload as ``valid_text`` makes it, or an error string."""
    if not urls:
        return f"{WEB_CRAWL_ERROR_PREFIX} no URLs provided. Pass URLs as arguments or use --stdin."
    if parallel < 1:
        return f"{WEB_CRAWL_ERROR_PREFIX} --parallel must be >= 1 (got {parallel})."

    try:
        file_overrides = load_overrides(config_path)
    except WebSearchCLIConfigError as exc:
        return f"{WEB_CRAWL_ERROR_PREFIX} {exc}"

    try:
        crawler_override = _parse_crawler_config(crawler_config_raw)
    except ValueError as exc:
        return f"{WEB_CRAWL_ERROR_PREFIX} {exc}"

    if crawler_override is None:
        crawler_override = file_overrides.crawler_config

    params: dict[str, Any] = {"urls": list(urls), "parallel": parallel}
    if crawler_override is not None:
        params["crawlerConfig"] = crawler_override
    if chat_id:
        params["chatId"] = chat_id
    if message_id:
        params["messageId"] = message_id

    try:
        resource = unique_sdk.WebCrawl.crawl(
            user_id=state.config.user_id,
            company_id=state.config.company_id,
            **params,
        )
    except (ValueError, unique_sdk.UniqueError) as exc:
        return f"{WEB_CRAWL_ERROR_PREFIX} {exc}"
    return valid_text(_payload_from_resource(resource))


def is_error_output(output: str) -> bool:
    """Return ``True`` when ``output`` is a CLI error message.

    Used by the Click layer to translate a returned error string into a
    non-zero exit code without changing the existing string-returning
    contract of the ``cmd_*`` functions.
    """
    return output.startswith(WEB_SEARCH_ERROR_PREFIX) or output.startswith(
        WEB_CRAWL_ERROR_PREFIX
    )
