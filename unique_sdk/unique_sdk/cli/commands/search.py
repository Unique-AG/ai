"""Search command: combined KB search with folder/metadata filters.

Always emits results wrapped in ``<sourceN>...</sourceN>`` blocks and
appends a per-turn ContentChunk-shaped manifest at
``<cwd>/.unique/kb-search-refs.jsonl``. The Swappable Intelligence
runner reads that manifest after the turn to convert ``[sourceN]``
markers in the LLM answer into ``<sup>N</sup>`` footnotes plus
clickable reference chips on the Unique platform.

The manifest format is identical to the legacy ``bundled_skills/kb-search``
``search.py`` from the monorepo — that bundle is being retired in favor of
this CLI command.
"""

from __future__ import annotations

import os
import time
from bisect import bisect_right
from collections.abc import Callable, Hashable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

import unique_sdk
from unique_sdk import UQLCombinator, UQLOperator
from unique_sdk.cli.commands._citation_manifest import (
    UnsafeRefsLogPathError,
    _append_turn_refs_manifest_entry,
    _locked_turn_refs_manifest,
    _read_turn_refs_manifest,
    _rewrite_turn_refs_manifest,
)
from unique_sdk.cli.state import ShellState
from unique_sdk.cli.workspace import manifest_path as workspace_manifest_path

DEFAULT_LIMIT = 200
MAX_SEARCH_QUERIES = 8
SEARCH_CONCURRENCY = 4
SEARCH_CONCURRENCY_ENV = "UNIQUE_CLI_SEARCH_CONCURRENCY"
MULTI_QUERY_TOKEN_BUDGET = 100_000
MULTI_QUERY_TOKEN_BUDGET_ENV = "UNIQUE_CLI_SEARCH_TOKEN_BUDGET"
_CHARS_PER_TOKEN = 4
MAX_SEARCH_CALLS_PER_MINUTE = 100
MAX_SEARCH_CALLS_PER_MINUTE_ENV = "UNIQUE_CLI_SEARCH_MAX_CALLS_PER_MINUTE"
_RATE_WINDOW_S = 60.0

SEARCH_ERROR_PREFIX = "search:"
UPLOADED_SEARCH_ERROR_PREFIX = "uploaded-search:"

_REFS_LOG_RELATIVE_PATH = Path(".unique") / "kb-search-refs.jsonl"
_LOCK_FILENAME = "kb-search-refs.lock"
_CALLS_FILENAME = "kb-search-calls.jsonl"

_NO_RESULTS = "No results found."
_LEFT_OUT_BODY = "Results left out: output budget reached."
_ALSO_MATCHED = "Also matched, shown in another block: "


@dataclass(frozen=True)
class ShownSource:
    """A result the text shows as ``<sourceN>``; its manifest row is row ``number``."""

    number: int
    title: str
    content_id: str


@dataclass(frozen=True)
class QueryFound:
    """A query that ran: the results its block shows, in rank order, and how many it
    left out; each one left out ranks below every result the block shows."""

    query: str
    shown: tuple[ShownSource, ...]
    left_out: int


@dataclass(frozen=True)
class QueryFailed:
    """A query whose request failed; ``message`` is the ``search:`` text its block shows."""

    query: str
    message: str


@dataclass(frozen=True)
class SearchResults:
    """The text of a search that ran, and what it shows for each query, in the order asked."""

    text: str
    queries: tuple[QueryFound | QueryFailed, ...]

    @property
    def sources(self) -> tuple[ShownSource, ...]:
        """Every shown source in text order; the numbers are contiguous."""
        return tuple(
            source
            for query in self.queries
            if isinstance(query, QueryFound)
            for source in query.shown
        )

    @property
    def left_out(self) -> int:
        return sum(
            query.left_out for query in self.queries if isinstance(query, QueryFound)
        )


@dataclass(frozen=True)
class SearchFailure:
    """Nothing was shown and no manifest row was written; ``text`` is what
    ``unique-cli search`` prints for it."""

    text: str


class _Blocks(Enum):
    """One query's text as ``cmd_search`` prints it, or a headed block per query with
    each chunk shown once, as ``cmd_search_many`` prints it."""

    ONE = "one"
    PER_QUERY = "per_query"


@dataclass(frozen=True)
class _Unbounded:
    """Every result is shown."""


@dataclass(frozen=True)
class _EstimatedTokens:
    """Results are shown round-robin by rank until their estimated tokens pass ``tokens``."""

    tokens: int


@dataclass(frozen=True)
class _OutputBytes:
    """Results are shown round-robin by rank while the text fits ``max_bytes`` of UTF-8."""

    max_bytes: int


_Budget = _Unbounded | _EstimatedTokens | _OutputBytes


@dataclass(frozen=True)
class _Occurrence:
    query_index: int
    result: Any
    key: Hashable


@dataclass(frozen=True)
class _Shown:
    result: Any
    text: str


@dataclass(frozen=True)
class _Pick:
    """Per query: the results its block shows, the ``(query, position)`` of its matches
    another block shows, and how many of its results are left out."""

    shown: tuple[tuple[_Shown, ...], ...]
    repeats: tuple[tuple[tuple[int, int], ...], ...]
    left_out: tuple[int, ...]


def _build_metadata_filter(
    folder_scope_id: str | None,
    extra_metadata: Sequence[tuple[str, str]] | None,
) -> dict[str, Any] | None:
    """Build a UniqueQL metadata filter from folder scope and key=value pairs."""
    conditions: list[dict[str, Any]] = []

    if folder_scope_id:
        conditions.append(
            {
                "path": ["folderIdPath"],
                "operator": UQLOperator.CONTAINS,
                "value": f"uniquepathid://{folder_scope_id}",
            }
        )

    if extra_metadata:
        for key, value in extra_metadata:
            conditions.append(
                {
                    "path": [key],
                    "operator": UQLOperator.EQUALS,
                    "value": value,
                }
            )

    if not conditions:
        return None

    if len(conditions) == 1:
        return conditions[0]

    return {UQLCombinator.AND: conditions}


def _resolve_folder_to_scope_id(state: ShellState, folder: str) -> str:
    """Resolve a folder path or scope ID to a scope ID."""
    if folder.startswith("scope_"):
        return folder

    if not folder.startswith("/"):
        folder = f"{state.cwd.rstrip('/')}/{folder}"

    info = unique_sdk.Folder.get_info(
        user_id=state.config.user_id,
        company_id=state.config.company_id,
        folderPath=folder,
    )
    scope_id = info.get("id")
    if not scope_id:
        raise ValueError(f"Could not resolve folder: {folder}")
    return scope_id


def _format_source_block(
    source_number: int, result: Any, text: str | None = None
) -> str:
    """Render one search result as a ``<sourceN>...</sourceN>`` block.

    Mirrors the legacy ``unique_ai`` source format that the Swappable
    Intelligence runner's reference post-processor recognises — ``<sourceN>``
    open/close tags with ``<|document|>``, ``<|page|>``, ``<|info|>``
    sub-sections. The chunk-level metadata (startPage, endPage, url, etc.)
    is captured in full in the JSONL manifest for the runner to consume;
    only the human-relevant bits appear in the on-screen block. ``text``
    replaces the result's own text.
    """
    content_id = _result_content_id(result)
    start_page = getattr(result, "startPage", 0) or 0
    end_page = getattr(result, "endPage", 0) or 0

    sections: list[str] = []
    sections.append(f"<|document|>{_result_title(result)}</|document|>")
    if start_page and end_page and start_page > 0 and end_page > 0:
        page_range = (
            str(start_page) if start_page == end_page else f"{start_page}-{end_page}"
        )
        sections.append(f"<|page|>{page_range}</|page|>")
    if content_id:
        sections.append(f"<|info|>{content_id}</|info|>")
    sections.append(_result_text(result) if text is None else text)

    body = "\n".join(sections)
    return f"<source{source_number}>\n{body}\n</source{source_number}>"


def _result_title(result: Any) -> str:
    return (
        getattr(result, "title", None)
        or getattr(result, "key", None)
        or f"content {getattr(result, 'id', '?')}"
    )


def _result_content_id(result: Any) -> str:
    return getattr(result, "id", "") or ""


def _result_text(result: Any) -> str:
    return (getattr(result, "text", "") or "").strip()


def _result_to_chunk_payload(result: Any) -> dict[str, Any]:
    """Convert a ``unique_sdk.Search`` result into a ContentChunk-shaped dict.

    Keys are camelCase aliases of ``unique_toolkit.content.ContentChunk``
    fields so the runner can rehydrate them via
    ``ContentChunk.model_validate(...)``. All keys are emitted (with
    ``None`` when absent) to keep the per-line shape stable.
    """

    def _get(name: str, default: Any = None) -> Any:
        return getattr(result, name, default)

    metadata = _get("metadata")
    return {
        "id": _get("id", "") or "",
        "chunkId": _get("chunkId"),
        "text": _get("text", "") or "",
        "order": _get("order", 0) or 0,
        "key": _get("key"),
        "url": _get("url"),
        "title": _get("title"),
        "startPage": _get("startPage"),
        "endPage": _get("endPage"),
        "metadata": metadata if isinstance(metadata, dict) else None,
        "createdAt": _get("createdAt"),
        "updatedAt": _get("updatedAt"),
    }


def cmd_search(
    state: ShellState,
    query: str,
    folder: str | None = None,
    metadata: list[tuple[str, str]] | None = None,
    limit: int = DEFAULT_LIMIT,
    *,
    refs_log_path: Path | None = None,
) -> str:
    """Execute a combined search with optional folder and metadata filters.

    Args:
        state: Shell state carrying user/company credentials and cwd.
        query: Search string.
        folder: Optional folder path, name, or scope ID. Overrides
            ``state.scope_id`` and ``state.workspace_scope_ids``.
        metadata: Optional ``[(key, value), ...]`` metadata filters
            combined with AND.
        limit: Maximum number of results.
        refs_log_path: Override the per-turn citation manifest path —
            for tests; production callers leave this ``None`` so the
            manifest lives at ``<cwd>/.unique/kb-search-refs.jsonl`` and
            the Swappable Intelligence runner can find it.
    """
    return _search(
        state,
        [query],
        blocks=_Blocks.ONE,
        budget=_Unbounded(),
        folder=folder,
        metadata=metadata,
        limit=limit,
        refs_log_path=refs_log_path,
    ).text


def cmd_search_many(
    state: ShellState,
    queries: list[str],
    folder: str | None = None,
    metadata: list[tuple[str, str]] | None = None,
    limit: int = DEFAULT_LIMIT,
    *,
    refs_log_path: Path | None = None,
) -> str:
    """Run several searches in one call and return one block per query.

    The folder and metadata filters are resolved once and apply to every
    query; ``limit`` applies per query. Requests run concurrently, at most
    ``SEARCH_CONCURRENCY`` at a time (override with
    ``UNIQUE_CLI_SEARCH_CONCURRENCY``).

    Results are taken round-robin by rank, the best result of every query
    first, until the estimated output reaches ``MULTI_QUERY_TOKEN_BUDGET``
    tokens (override with ``UNIQUE_CLI_SEARCH_TOKEN_BUDGET``); the rest is
    left out. A chunk found by several queries keeps one source number.
    Source numbers follow the query order and keep counting across calls
    in the turn.

    A failed query shows its own error and does not drop the others. The
    output is a ``search:`` error only when every query failed.
    """
    return _search(
        state,
        queries,
        blocks=_Blocks.PER_QUERY,
        budget=_EstimatedTokens(
            _positive_int_from_env(
                MULTI_QUERY_TOKEN_BUDGET_ENV, MULTI_QUERY_TOKEN_BUDGET
            )
        ),
        folder=folder,
        metadata=metadata,
        limit=limit,
        refs_log_path=refs_log_path,
    ).text


def search_knowledge_base(
    state: ShellState,
    queries: list[str] | tuple[str, ...],
    *,
    max_output_bytes: int,
    folder: str | None = None,
    metadata: Sequence[tuple[str, str]] | None = None,
    limit: int = DEFAULT_LIMIT,
    refs_log_path: Path | None = None,
) -> SearchResults | SearchFailure:
    """``unique-cli search`` for a library caller, its text within ``max_output_bytes`` of
    UTF-8; only the results it shows are numbered and recorded (``docs/cli/search.md``)."""
    if max_output_bytes < 1:
        raise ValueError(f"max_output_bytes must be at least 1, got {max_output_bytes}")
    return _search(
        state,
        queries,
        blocks=_Blocks.ONE if len(queries) == 1 else _Blocks.PER_QUERY,
        budget=_OutputBytes(max_output_bytes),
        folder=folder,
        metadata=metadata,
        limit=limit,
        refs_log_path=refs_log_path,
    )


def _search(
    state: ShellState,
    queries: Sequence[str],
    *,
    blocks: _Blocks,
    budget: _Budget,
    folder: str | None,
    metadata: Sequence[tuple[str, str]] | None,
    limit: int,
    refs_log_path: Path | None,
) -> SearchResults | SearchFailure:
    """Check the arguments, claim a call in the rate window, fetch every query, then
    pick, number, record and render the results."""
    if not queries:
        return SearchFailure(f"{SEARCH_ERROR_PREFIX} no queries provided.")
    if len(queries) > MAX_SEARCH_QUERIES:
        return SearchFailure(
            f"{SEARCH_ERROR_PREFIX} too many queries ({len(queries)}); "
            f"the limit is {MAX_SEARCH_QUERIES} per call. "
            "Split them across several calls."
        )

    try:
        search_params = _search_params(state, folder, metadata, limit)
    except (ValueError, unique_sdk.UniqueError) as e:
        return SearchFailure(f"{SEARCH_ERROR_PREFIX} {e}")
    if isinstance(search_params, str):
        return SearchFailure(search_params)

    log_path = refs_log_path or workspace_manifest_path(_REFS_LOG_RELATIVE_PATH)
    refused = _claim_search_call(log_path)
    if refused:
        return SearchFailure(refused)

    outcomes = _fetch_all(state, queries, search_params)
    failures = [outcome for outcome in outcomes if isinstance(outcome, str)]
    if len(failures) == len(queries):
        return SearchFailure(_all_failed_text(queries, failures, blocks))

    try:
        return _record_and_render(
            queries, outcomes, blocks=blocks, budget=budget, refs_log_path=log_path
        )
    except UnsafeRefsLogPathError as exc:
        return SearchFailure(f"{SEARCH_ERROR_PREFIX} {exc}")


def _fetch_all(
    state: ShellState, queries: Sequence[str], search_params: dict[str, Any]
) -> list[list[Any] | str]:
    concurrency = _positive_int_from_env(SEARCH_CONCURRENCY_ENV, SEARCH_CONCURRENCY)
    with ThreadPoolExecutor(max_workers=min(concurrency, len(queries))) as executor:
        return list(
            executor.map(
                lambda query: _fetch_results(state, query, search_params), queries
            )
        )


def _all_failed_text(
    queries: Sequence[str], failures: Sequence[str], blocks: _Blocks
) -> str:
    if blocks is _Blocks.ONE:
        return failures[0]
    return f"{SEARCH_ERROR_PREFIX} all {len(queries)} queries failed.\n\n" + (
        "\n\n".join(
            f"{_query_header(position, queries)}\nERROR: {failure}"
            for position, failure in enumerate(failures, start=1)
        )
    )


def _query_header(position: int, queries: Sequence[str]) -> str:
    return f"=== query {position}/{len(queries)} ===\nquery: {queries[position - 1]!r}"


def _claim_search_call(refs_log_path: Path) -> str | None:
    """Record one search in the rate window; the refusal text when the window is full."""
    if not refs_log_path.parent.is_dir():
        return None
    cap = _positive_int_from_env(
        MAX_SEARCH_CALLS_PER_MINUTE_ENV, MAX_SEARCH_CALLS_PER_MINUTE
    )
    calls_path = refs_log_path.parent / _CALLS_FILENAME
    now = time.time()
    try:
        with _locked_turn_refs_manifest(refs_log_path, lock_filename=_LOCK_FILENAME):
            recent = sorted(
                started
                for entry in _read_turn_refs_manifest(calls_path)
                if isinstance(started := entry.get("at"), (int, float))
                and now - _RATE_WINDOW_S < started <= now
            )
            if len(recent) >= cap:
                wait_s = int(recent[-cap] + _RATE_WINDOW_S - now) + 1
                return (
                    f"{SEARCH_ERROR_PREFIX} {cap} searches in the last minute is "
                    f"the limit. Wait {wait_s} s before searching again, or "
                    "answer with the sources you already have."
                )
            _rewrite_turn_refs_manifest(
                calls_path, [{"at": started} for started in [*recent, now]]
            )
    except UnsafeRefsLogPathError as exc:
        return f"{SEARCH_ERROR_PREFIX} {exc}"
    return None


def _positive_int_from_env(name: str, default: int) -> int:
    try:
        value = int(os.environ.get(name, ""))
    except ValueError:
        return default
    return value if value > 0 else default


def _estimated_tokens(result: Any) -> int:
    return len(_format_source_block(0, result)) // _CHARS_PER_TOKEN + 1


def _record_and_render(
    queries: Sequence[str],
    outcomes: Sequence[list[Any] | str],
    *,
    blocks: _Blocks,
    budget: _Budget,
    refs_log_path: Path,
) -> SearchResults:
    """Pick, number and record the shown results under the manifest lock, then render
    them; without any result the manifest is not touched."""
    ranked = tuple(
        tuple(outcome) if isinstance(outcome, list) else () for outcome in outcomes
    )
    order = _round_robin(ranked, dedupe=blocks is _Blocks.PER_QUERY)
    if not order:
        return _rendered(
            queries,
            outcomes,
            _taken(ranked, order),
            first_number=1,
            blocks=blocks,
            budget=budget,
        )

    with _locked_turn_refs_manifest(refs_log_path, lock_filename=_LOCK_FILENAME):
        first_number = len(_read_turn_refs_manifest(refs_log_path)) + 1
        pick = _pick(
            ranked,
            order,
            budget=budget,
            render=lambda candidate: (
                _rendered(
                    queries,
                    outcomes,
                    candidate,
                    first_number=first_number,
                    blocks=blocks,
                    budget=budget,
                ).text
            ),
        )
        for query_shown in pick.shown:
            for shown in query_shown:
                _append_turn_refs_manifest_entry(
                    refs_log_path, _result_to_chunk_payload(shown.result)
                )
    return _rendered(
        queries, outcomes, pick, first_number=first_number, blocks=blocks, budget=budget
    )


def _round_robin(
    ranked: tuple[tuple[Any, ...], ...], *, dedupe: bool
) -> tuple[_Occurrence, ...]:
    """Every query's best result, then every query's second, and so on; with ``dedupe``
    a chunk has the same key in every query."""
    deepest = max((len(results) for results in ranked), default=0)
    return tuple(
        _Occurrence(
            query_index=query_index,
            result=results[rank],
            key=_chunk_key(results[rank]) if dedupe else (query_index, rank),
        )
        for rank in range(deepest)
        for query_index, results in enumerate(ranked)
        if rank < len(results)
    )


def _chunk_key(result: Any) -> tuple[str, Any]:
    return (getattr(result, "id", "") or "", getattr(result, "chunkId", None))


def _pick(
    ranked: tuple[tuple[Any, ...], ...],
    order: tuple[_Occurrence, ...],
    *,
    budget: _Budget,
    render: Callable[[_Pick], str],
) -> _Pick:
    match budget:
        case _Unbounded():
            return _taken(ranked, order)
        case _EstimatedTokens(tokens=tokens):
            return _taken(ranked, order[: _within_tokens(order, tokens)])
        case _OutputBytes(max_bytes=max_bytes):
            return _within_bytes(ranked, order, max_bytes=max_bytes, render=render)


def _taken(
    ranked: tuple[tuple[Any, ...], ...], taken: tuple[_Occurrence, ...]
) -> _Pick:
    """Each taken chunk shown whole in the first query block that took it; a later
    block that took it refers to it."""
    shown: list[list[_Shown]] = [[] for _ in ranked]
    repeats: list[list[tuple[int, int]]] = [[] for _ in ranked]
    counts = [0] * len(ranked)
    shown_at: dict[Hashable, tuple[int, int]] = {}
    for occurrence in sorted(taken, key=lambda occurrence: occurrence.query_index):
        query_index = occurrence.query_index
        counts[query_index] += 1
        if occurrence.key in shown_at:
            repeats[query_index].append(shown_at[occurrence.key])
            continue
        shown_at[occurrence.key] = (query_index, len(shown[query_index]))
        shown[query_index].append(
            _Shown(occurrence.result, _result_text(occurrence.result))
        )
    return _Pick(
        shown=tuple(tuple(query_shown) for query_shown in shown),
        repeats=tuple(tuple(query_repeats) for query_repeats in repeats),
        left_out=tuple(
            len(results) - count for results, count in zip(ranked, counts, strict=True)
        ),
    )


def _within_tokens(order: tuple[_Occurrence, ...], tokens: int) -> int:
    """How many of ``order`` are taken before a new chunk's estimated tokens pass ``tokens``."""
    seen: set[Hashable] = set()
    spent = 0
    for taken, occurrence in enumerate(order):
        if occurrence.key in seen:
            continue
        cost = _estimated_tokens(occurrence.result)
        if spent + cost > tokens:
            return taken
        spent += cost
        seen.add(occurrence.key)
    return len(order)


def _within_bytes(
    ranked: tuple[tuple[Any, ...], ...],
    order: tuple[_Occurrence, ...],
    *,
    max_bytes: int,
    render: Callable[[_Pick], str],
) -> _Pick:
    """The longest prefix of ``order`` whose text fits; a longer prefix renders a longer
    text, so a binary search finds it. The top result is cut when no prefix fits."""
    whole = _taken(ranked, order)
    if _utf8_size(render(whole)) <= max_bytes:
        return whole
    fitting = bisect_right(
        range(1, len(order)),
        max_bytes,
        key=lambda length: _utf8_size(render(_taken(ranked, order[:length]))),
    )
    if fitting:
        return _taken(ranked, order[:fitting])
    return _top_result_cut(ranked, order[0], max_bytes=max_bytes, render=render)


def _top_result_cut(
    ranked: tuple[tuple[Any, ...], ...],
    top: _Occurrence,
    *,
    max_bytes: int,
    render: Callable[[_Pick], str],
) -> _Pick:
    """``top`` alone, its text cut to the longest start that fits and followed by a line
    naming the bytes not shown."""
    whole = _result_text(top.result)
    whole_bytes = _utf8_size(whole)

    def cut_to(shown: str) -> _Pick:
        note = (
            f"[{whole_bytes - _utf8_size(shown)} of this result's {whole_bytes} "
            "bytes not shown: output budget reached.]"
        )
        return _Pick(
            shown=tuple(
                (_Shown(top.result, f"{shown}\n{note}" if shown else note),)
                if query_index == top.query_index
                else ()
                for query_index in range(len(ranked))
            ),
            repeats=tuple(() for _ in ranked),
            left_out=tuple(
                len(results) - 1 if query_index == top.query_index else len(results)
                for query_index, results in enumerate(ranked)
            ),
        )

    room = max_bytes - _utf8_size(render(cut_to(""))) - len("\n")
    return cut_to(_utf8_prefix(whole, room))


def _rendered(
    queries: Sequence[str],
    outcomes: Sequence[list[Any] | str],
    pick: _Pick,
    *,
    first_number: int,
    blocks: _Blocks,
    budget: _Budget,
) -> SearchResults:
    """The text that shows ``pick`` numbered on from ``first_number``, and what it shows
    for each query."""
    offsets: list[int] = []
    next_number = first_number
    for query_shown in pick.shown:
        offsets.append(next_number)
        next_number += len(query_shown)

    found: list[QueryFound | QueryFailed] = []
    bodies: list[str] = []
    for query, outcome, query_shown, query_repeats, left_out, offset in zip(
        queries, outcomes, pick.shown, pick.repeats, pick.left_out, offsets, strict=True
    ):
        if isinstance(outcome, str):
            found.append(QueryFailed(query=query, message=outcome))
            bodies.append(f"ERROR: {outcome}")
            continue
        found.append(
            QueryFound(
                query=query,
                shown=tuple(
                    ShownSource(
                        number=offset + position,
                        title=_result_title(shown.result),
                        content_id=_result_content_id(shown.result),
                    )
                    for position, shown in enumerate(query_shown)
                ),
                left_out=left_out,
            )
        )
        bodies.append(
            _query_body(
                outcome, query_shown, query_repeats, offset=offset, offsets=offsets
            )
        )

    failed = sum(isinstance(query, QueryFailed) for query in found)
    summary = [f"{failed} of {len(queries)} queries failed."] if failed else []
    note = _left_out_note(budget, blocks, sum(pick.left_out))
    if note:
        summary.append(note)
    match blocks:
        case _Blocks.ONE:
            parts = bodies
        case _Blocks.PER_QUERY:
            parts = [
                f"{_query_header(position, queries)}\n{body}"
                for position, body in enumerate(bodies, start=1)
            ]
    text = "\n\n".join(["\n".join(summary), *parts] if summary else parts)
    return SearchResults(text=text, queries=tuple(found))


def _query_body(
    outcome: list[Any],
    shown: tuple[_Shown, ...],
    repeats: tuple[tuple[int, int], ...],
    *,
    offset: int,
    offsets: list[int],
) -> str:
    if not outcome:
        return _NO_RESULTS
    parts: list[str] = []
    if shown:
        parts.append(
            f"Found {len(shown)} result(s):\n\n"
            + "\n\n".join(
                _format_source_block(offset + position, result.result, result.text)
                for position, result in enumerate(shown)
            )
        )
    if repeats:
        parts.append(
            _ALSO_MATCHED
            + ", ".join(
                f"[source{offsets[owner] + position}]" for owner, position in repeats
            )
        )
    return "\n\n".join(parts) if parts else _LEFT_OUT_BODY


def _left_out_note(budget: _Budget, blocks: _Blocks, left_out: int) -> str | None:
    match budget:
        case _EstimatedTokens(tokens=tokens) if left_out:
            return (
                f"Output budget of about {tokens} tokens reached: "
                f"{left_out} lower-ranked result(s) left out. Use fewer or "
                "narrower queries, or a lower --limit, to see them."
            )
        case _OutputBytes(max_bytes=max_bytes) if left_out:
            advice = (
                "Search again with a narrower query to see others."
                if blocks is _Blocks.ONE
                else "Search again with fewer or narrower queries to see more of "
                "each query's results."
            )
            return (
                f"Output budget of {max_bytes} bytes reached: "
                f"{left_out} lower-ranked result(s) left out. {advice}"
            )
        case _:
            return None


def _utf8_size(text: str) -> int:
    return len(text.encode("utf-8"))


def _utf8_prefix(text: str, max_bytes: int) -> str:
    return text.encode("utf-8")[: max(max_bytes, 0)].decode("utf-8", errors="ignore")


def _fetch_results(
    state: ShellState,
    query: str,
    search_params: dict[str, Any],
) -> list[Any] | str:
    """Run one search request; return the results, or an error string."""
    try:
        # The API answers with a list envelope, so this is a ``ListObject``
        # at runtime; callers tell results from an error by ``list``.
        return list(
            unique_sdk.Search.create(
                user_id=state.config.user_id,
                company_id=state.config.company_id,
                searchString=query,
                **search_params,
            )
        )
    except (ValueError, unique_sdk.UniqueError) as e:
        return f"{SEARCH_ERROR_PREFIX} {e}"


def _search_params(
    state: ShellState,
    folder: str | None,
    metadata: Sequence[tuple[str, str]] | None,
    limit: int,
) -> dict[str, Any] | str:
    """Build the request fields shared by every query, or return an error string.

    Raises ``ValueError`` or ``unique_sdk.UniqueError`` when the folder
    cannot be resolved.
    """
    folder_scope_id: str | None = None
    if folder:
        folder_scope_id = _resolve_folder_to_scope_id(state, folder)
        # Without a per-message filter, --folder replaces the static
        # scopeIds, so it must lie inside them. See UN-28458.
        if (
            not state.workspace_metadata_filter
            and not state.is_folder_target_within_workspace(folder_scope_id)
        ):
            return (
                f"{SEARCH_ERROR_PREFIX} permission denied: {folder} is "
                f"outside your task scope ({state.scope_denial_hint()})."
            )
    elif state.scope_id and not state.workspace_metadata_filter:
        # The incidental cwd narrows search only when there is no
        # per-message filter. With a filter active, only an explicit
        # --folder narrows further: ANDing the cwd would turn a scope
        # mismatch into an empty result. See UN-21780.
        folder_scope_id = state.scope_id

    scope_ids: list[str] | None = None
    if folder_scope_id:
        scope_ids = [folder_scope_id]
    elif not folder and state.workspace_scope_ids:
        scope_ids = state.workspace_scope_ids

    metadata_filter = _build_metadata_filter(
        folder_scope_id if metadata else None,
        metadata,
    )

    # A per-message workspace metadata filter (written to
    # .unique-search.json by the Swappable Intelligence runner from an
    # Agentic Table column's scope_rules) replaces the static workspace
    # scope_ids for this call. It can express scopes a flat scopeIds list
    # cannot (recursive folder CONTAINS, contentId IN, boolean trees).
    #
    # It is never *dropped*: an in-session selection (--folder, a cwd
    # scope, --metadata) only narrows further via AND. Yielding to those
    # would let a prompt-controlled `--folder`/`--metadata` argument
    # escape the task boundary entirely. See UN-21780.
    if state.workspace_metadata_filter:
        if metadata_filter:
            metadata_filter = {
                "and": [state.workspace_metadata_filter, metadata_filter]
            }
        else:
            metadata_filter = state.workspace_metadata_filter
        if folder_scope_id is None:
            # No explicit folder selection: the per-message filter is the
            # authority; don't reapply the broader static workspace
            # scope_ids. An explicit folder stays as scopeIds and the
            # server ANDs it with the metadata filter.
            scope_ids = None

    search_params: dict[str, Any] = {
        "searchType": "COMBINED",
        "limit": limit,
        # An unscoped search must send an explicit ``scopeIds: null``,
        # never omit the key. An absent key reaches node-ingestion as
        # ``undefined`` and is destructure-defaulted to ``[]``, which
        # getScopes treats as "restrict to zero scopes" — an entire-KB
        # search then returns nothing on companies without file-based
        # access. A JSON ``null`` bypasses both the default and the
        # truthy check, matching what unique_toolkit's
        # search_content_chunks sends. See UN-22753.
        "scopeIds": scope_ids or None,
    }
    if metadata_filter:
        search_params["metaDataFilter"] = metadata_filter
    return search_params


def cmd_uploaded_search(
    state: ShellState,
    query: str,
    limit: int = DEFAULT_LIMIT,
    *,
    refs_log_path: Path | None = None,
) -> str:
    """Search the **uploaded** documents the current message selects.

    Uploaded documents (a chat's uploads, or an Agentic Table row's documents)
    live outside the knowledge-base folder scopes, so the scope-bound
    ``unique-cli search`` cannot return them. This mirrors the platform's
    UploadedSearch tool: a chat-scoped ``Search.create`` (``chatOnly=True``)
    over the owning chat and the selected content ids, which the Conduct
    runner writes to ``.unique-uploaded.json`` for each message. See UN-21780.

    Results share the same per-turn ``<sourceN>`` manifest as
    ``unique-cli search`` (``_record_and_render`` appends under the
    same lock), so ``[sourceN]`` citation numbering stays continuous across
    both commands within a turn.

    Args:
        state: Shell state carrying user/company credentials and the uploaded
            document scope loaded from ``.unique-uploaded.json``.
        query: Search string.
        limit: Maximum number of results.
        refs_log_path: Override the per-turn citation manifest path — for
            tests; production callers leave this ``None``.
    """
    if not state.uploaded_search_available:
        return (
            f"{UPLOADED_SEARCH_ERROR_PREFIX} no documents are selected for "
            "this message. Workspace files can still be read directly; use "
            "`unique-cli search` for the knowledge base if you have it."
        )

    try:
        search_params: dict[str, Any] = {
            "searchString": query,
            "searchType": "COMBINED",
            "chatOnly": True,
            "limit": limit,
        }
        if state.uploaded_search_chat_id:
            search_params["chatId"] = state.uploaded_search_chat_id
        if state.uploaded_search_content_ids:
            search_params["contentIds"] = state.uploaded_search_content_ids

        results = unique_sdk.Search.create(
            user_id=state.config.user_id,
            company_id=state.config.company_id,
            **search_params,
        )
    except (ValueError, unique_sdk.UniqueError) as e:
        return f"{UPLOADED_SEARCH_ERROR_PREFIX} {e}"

    log_path = refs_log_path or workspace_manifest_path(_REFS_LOG_RELATIVE_PATH)
    try:
        return _record_and_render(
            [query],
            [list(results)],
            blocks=_Blocks.ONE,
            budget=_Unbounded(),
            refs_log_path=log_path,
        ).text
    except UnsafeRefsLogPathError as exc:
        return f"{UPLOADED_SEARCH_ERROR_PREFIX} {exc}"


def is_error_output(output: str) -> bool:
    """Return ``True`` when ``output`` is a CLI error message.

    Mirrors :func:`unique_sdk.cli.commands.web_search.is_error_output` so
    the Click layer can translate a returned error string into a non-zero
    exit code without changing the existing string-returning contract.
    """
    return output.startswith(SEARCH_ERROR_PREFIX)


def is_uploaded_search_error_output(output: str) -> bool:
    """Return ``True`` when ``output`` is an ``uploaded-search`` error message."""
    return output.startswith(UPLOADED_SEARCH_ERROR_PREFIX)
