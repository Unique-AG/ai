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
import re
import time
from collections.abc import Callable, Hashable, Sequence
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Any

import unique_sdk
from unique_sdk import UQLCombinator, UQLOperator
from unique_sdk.cli.commands._citation_manifest import (
    UnsafeRefsLogPathError,
    _append_turn_refs_manifest_entries,
    _locked_turn_refs_manifest,
    _read_turn_refs_manifest,
    _rewrite_turn_refs_manifest,
)
from unique_sdk.cli.commands._search_fit import (
    FetchPool,
    Measure,
    Occurrence,
    Pick,
    SearchFailure,
    SearchResults,
    ShownSource,
    budget_note,
    fitted,
    fitted_text,
    previewed,
    round_robin,
    taken,
    unchanged,
    utf8_size,
    within,
)
from unique_sdk.cli.commands._search_fit import QueryFailed as QueryFailed
from unique_sdk.cli.commands._search_fit import QueryFound as QueryFound
from unique_sdk.cli.commands._search_text import Blocks, KbText, query_header
from unique_sdk.cli.commands._search_text import (
    format_source_block as _format_source_block,
)
from unique_sdk.cli.commands._search_text import result_text as _result_text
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

_FETCH_POOL = FetchPool(per_call=MAX_SEARCH_QUERIES, name="unique-search")


@dataclass(frozen=True)
class _Unbounded:
    """Every result is shown."""


@dataclass(frozen=True)
class _EstimatedTokens:
    """Results are shown round-robin by rank until their estimated tokens pass ``tokens``."""

    tokens: int


@dataclass(frozen=True)
class _OutputSize:
    """Results are shown round-robin by rank while the text fits ``max_size`` by ``measure``."""

    max_size: int
    measure: Measure
    read_rest: Callable[[ShownSource], str] | None


_Budget = _Unbounded | _EstimatedTokens | _OutputSize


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


_SLASH_RUN = re.compile(r"\s*/[\s/]*")

# Errors that say nothing about whether the folder exists: they propagate
# instead of being read as "no such folder".
_TRANSPORT_ERRORS = (
    unique_sdk.APIConnectionError,
    unique_sdk.AuthenticationError,
    unique_sdk.RateLimitError,
)


def _normalize_folder(folder: str) -> str:
    """Trim *folder*, collapse `` / `` and repeated slashes, drop a trailing slash.

    ``Speed benchmark / Policy library/`` becomes ``Speed benchmark/Policy library``.
    A ``scope_`` id is only trimmed.
    """
    folder = folder.strip()
    if folder.startswith("scope_"):
        return folder
    folder = _SLASH_RUN.sub("/", folder)
    return folder.rstrip("/") or folder


def _folder_id_at(state: ShellState, path: str) -> str | None:
    """The scope id of the folder at absolute *path*, or ``None`` when there is none.

    A missing folder may come back without an ``id`` or as an API error; both
    mean ``None``. Connection, authentication and rate-limit errors propagate.
    """
    try:
        info = unique_sdk.Folder.get_info(
            user_id=state.config.user_id,
            company_id=state.config.company_id,
            folderPath=path,
        )
    except _TRANSPORT_ERRORS:
        raise
    except unique_sdk.UniqueError:
        return None
    return info.get("id") or None


def _scope_root_paths(state: ShellState) -> list[str]:
    """Absolute paths of the folders the active scope grants.

    The per-message metadata filter's navigable folders when one is set (it is
    the scope authority for the turn), otherwise the static ``scopeIds`` folders.
    """
    if state.workspace_metadata_filter is not None:
        folders, _, _ = state.metadata_filter_navigable_scope()
        return [f.rstrip("/") for f in folders if f.rstrip("/")]
    return state._resolve_workspace_scope_paths()


def _outside_static_scope(state: ShellState, scope_id: str, path: str) -> bool:
    """True when ``search`` would deny the folder at *path* for the ``scopeIds`` boundary.

    Mirrors the check in ``_search_params``, which applies only without a
    per-message filter. A folder listed in ``scopeIds`` is in scope with no
    call; otherwise the path is compared with the scope folders' paths, which
    that check resolves anyway (cached), so a folder in scope costs no extra call.
    """
    if state.workspace_metadata_filter is not None or not state.workspace_scope_ids:
        return False
    if scope_id in state.workspace_scope_ids:
        return False
    return not state.is_folder_target_within_workspace(path)


def _find_under_scope_roots(
    state: ShellState, folder: str, tried: str
) -> dict[str, str]:
    """Scope id to path of each folder named *folder* directly under a scope folder.

    Skips *tried*, the path the cwd lookup already asked for.
    """
    matches: dict[str, str] = {}
    for root in _scope_root_paths(state):
        candidate = f"{root}/{folder}"
        if candidate == tried:
            continue
        found = _folder_id_at(state, candidate)
        if found and found not in matches:
            matches[found] = candidate
    return matches


def _ambiguous(folder: str, matches: dict[str, str]) -> ValueError:
    return ValueError(
        f"Folder {folder} matches {len(matches)} folders: "
        f"{', '.join(matches.values())}. Pass one of these paths."
    )


def _resolve_folder_to_scope_id(state: ShellState, folder: str) -> str:
    """Resolve a folder path, a name or a scope id to a scope id.

    Order: a ``scope_`` id as given; an absolute path; a relative name under
    the cwd. A relative name is also looked up under each scope folder (see
    ``_scope_root_paths``) when it is not under the cwd, or when the folder
    under the cwd lies outside the ``scopeIds`` boundary, as a top-level folder
    can share a name with one inside the scope. Exactly one match there wins.
    Only those cases cost extra API calls. See UN-30503.

    Raises ``ValueError`` when nothing or more than one folder matches.
    """
    folder = _normalize_folder(folder)
    if folder.startswith("scope_"):
        return folder

    if folder.startswith("/"):
        tried = folder
    else:
        tried = f"{state.cwd.rstrip('/')}/{folder}"
    scope_id = _folder_id_at(state, tried)
    if folder.startswith("/"):
        if scope_id:
            return scope_id
    else:
        if scope_id and not _outside_static_scope(state, scope_id, tried):
            return scope_id
        # Not under the cwd, or there but outside the scope: look inside the scope.
        matches = _find_under_scope_roots(state, folder, tried)
        if len(matches) > 1:
            raise _ambiguous(folder, matches)
        if matches:
            return next(iter(matches))
        if scope_id:
            # Only the out-of-scope folder exists: search reports the denial.
            return scope_id

    message = (
        f"Could not resolve folder: {folder} (not found). Pass a scope id (scope_…) "
        'or an absolute path starting with "/".'
    )
    if state.workspace_scope_ids or state.workspace_metadata_filter is not None:
        message += f" In scope: {state.scope_denial_hint()}."
    raise ValueError(message)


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
        blocks=Blocks.ONE,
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
        blocks=Blocks.PER_QUERY,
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
    max_output_size: int,
    output_size: Callable[[str], int] = utf8_size,
    read_rest: Callable[[ShownSource], str] | None = None,
    folder: str | None = None,
    metadata: Sequence[tuple[str, str]] | None = None,
    limit: int = DEFAULT_LIMIT,
    refs_log_path: Path | None = None,
) -> SearchResults[ShownSource] | SearchFailure:
    """``unique-cli search`` for a library caller: its whole text at most ``max_output_size`` by ``output_size``,
    and only the results it shows numbered and recorded (``docs/cli/search.md`` § From Python)."""
    if max_output_size < 1:
        raise ValueError(f"max_output_size must be at least 1, got {max_output_size}")
    return _search(
        state,
        queries,
        blocks=Blocks.ONE if len(queries) == 1 else Blocks.PER_QUERY,
        budget=_OutputSize(max_output_size, Measure(output_size), read_rest),
        folder=folder,
        metadata=metadata,
        limit=limit,
        refs_log_path=refs_log_path,
    )


def _search(
    state: ShellState,
    queries: Sequence[str],
    *,
    blocks: Blocks,
    budget: _Budget,
    folder: str | None,
    metadata: Sequence[tuple[str, str]] | None,
    limit: int,
    refs_log_path: Path | None,
) -> SearchResults[ShownSource] | SearchFailure:
    """Check the arguments, claim a call in the rate window, fetch every query, then
    pick, number, record and render the results."""
    failure = partial(_failure, budget)
    if not queries:
        return failure(f"{SEARCH_ERROR_PREFIX} no queries provided.")
    if len(queries) > MAX_SEARCH_QUERIES:
        return failure(
            f"{SEARCH_ERROR_PREFIX} too many queries ({len(queries)}); "
            f"the limit is {MAX_SEARCH_QUERIES} per call. "
            "Split them across several calls."
        )

    try:
        search_params = _search_params(state, folder, metadata, limit)
    except (ValueError, unique_sdk.UniqueError) as e:
        return failure(f"{SEARCH_ERROR_PREFIX} {e}")
    if isinstance(search_params, str):
        return failure(search_params)

    log_path = refs_log_path or workspace_manifest_path(_REFS_LOG_RELATIVE_PATH)
    refused = _claim_search_call(log_path)
    if refused:
        return failure(refused)

    outcomes = _fetch_all(state, queries, search_params)
    failures = [outcome for outcome in outcomes if isinstance(outcome, str)]
    if len(failures) == len(queries):
        return failure(_all_failed_text(queries, failures, blocks, _label(budget)))

    try:
        return _record_and_render(
            queries, outcomes, blocks=blocks, budget=budget, refs_log_path=log_path
        )
    except UnsafeRefsLogPathError as exc:
        return failure(f"{SEARCH_ERROR_PREFIX} {exc}")


def _failure(budget: _Budget, text: str) -> SearchFailure:
    match budget:
        case _OutputSize(max_size=max_size, measure=measure):
            return SearchFailure(within(text, max_size=max_size, measure=measure))
        case _Unbounded() | _EstimatedTokens():
            return SearchFailure(text)


def _label(budget: _Budget) -> Callable[[str], str]:
    match budget:
        case _OutputSize():
            return previewed
        case _Unbounded() | _EstimatedTokens():
            return unchanged


def _fetch_all(
    state: ShellState, queries: Sequence[str], search_params: dict[str, Any]
) -> list[list[Any] | str]:
    return _FETCH_POOL.each(
        partial(_fetch_results, state, search_params=search_params),
        queries,
        concurrency=_positive_int_from_env(SEARCH_CONCURRENCY_ENV, SEARCH_CONCURRENCY),
    )


def _all_failed_text(
    queries: Sequence[str],
    failures: Sequence[str],
    blocks: Blocks,
    label: Callable[[str], str],
) -> str:
    if blocks is Blocks.ONE:
        return label(failures[0])
    return f"{SEARCH_ERROR_PREFIX} all {len(queries)} queries failed.\n\n" + (
        "\n\n".join(
            f"{query_header(position, queries, label)}\nERROR: {label(failure)}"
            for position, failure in enumerate(failures, start=1)
        )
    )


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
    blocks: Blocks,
    budget: _Budget,
    refs_log_path: Path,
) -> SearchResults[ShownSource]:
    """Pick, number and record the shown results, then render them; without a shown result the
    manifest is not touched."""
    ranked = tuple(
        tuple(outcome) if isinstance(outcome, list) else () for outcome in outcomes
    )
    counts = [len(results) for results in ranked]
    order = round_robin(
        [
            [
                _chunk_key(result) if blocks is Blocks.PER_QUERY else (index, rank)
                for rank, result in enumerate(results)
            ]
            for index, results in enumerate(ranked)
        ]
    )
    match budget:
        case _OutputSize():
            return _fit_and_record(
                queries,
                outcomes,
                ranked,
                order,
                blocks=blocks,
                budget=budget,
                refs_log_path=refs_log_path,
            )
        case _Unbounded():
            pick = taken(counts, order)
            note = _no_note
        case _EstimatedTokens(tokens=tokens):
            pick = taken(counts, order[: _within_tokens(order, ranked, tokens)])
            note = partial(_token_note, tokens)
    shown = _shown(ranked, pick)
    first_number = _record(refs_log_path, shown) if shown else 1
    kb_text = KbText(
        queries, outcomes, blocks=blocks, first_number=first_number, note=note
    )
    return kb_text.results(pick, "".join(kb_text.parts(pick)))


def _fit_and_record(
    queries: Sequence[str],
    outcomes: Sequence[list[Any] | str],
    ranked: tuple[tuple[Any, ...], ...],
    order: tuple[Occurrence, ...],
    *,
    blocks: Blocks,
    budget: _OutputSize,
    refs_log_path: Path,
) -> SearchResults[ShownSource]:
    """The pick whose whole text fits ``budget``, numbered, rendered and then recorded under the
    manifest lock, since a block's size depends on its number."""
    counts = [len(ranked_results) for ranked_results in ranked]

    def kb_text(first_number: int) -> KbText:
        return KbText(
            queries,
            outcomes,
            blocks=blocks,
            first_number=first_number,
            note=partial(budget_note, several=blocks is Blocks.PER_QUERY),
            label=_label(budget),
            read_rest=budget.read_rest,
        )

    def fits(text: KbText, pick: Pick) -> bool:
        return budget.measure(text.parts(pick)) <= budget.max_size

    def results(text: KbText, pick: Pick) -> SearchResults[ShownSource]:
        return text.results(
            pick,
            fitted_text(
                pick,
                text.parts(pick),
                max_size=budget.max_size,
                measure=budget.measure,
            ),
        )

    if not order:
        return results(kb_text(1), taken(counts, ()))
    with _locked_turn_refs_manifest(refs_log_path, lock_filename=_LOCK_FILENAME):
        text = kb_text(len(_read_turn_refs_manifest(refs_log_path)) + 1)
        top = ranked[order[0].query_index][order[0].rank]
        pick = fitted(
            order, counts, fits=partial(fits, text), cuttable=_result_text(top)
        )
        shown = results(text, pick)
        _append_turn_refs_manifest_entries(
            refs_log_path,
            [_result_to_chunk_payload(result) for result in _shown(ranked, pick)],
        )
    return shown


def _record(refs_log_path: Path, shown: Sequence[Any]) -> int:
    """Append the rows of ``shown`` in one write under the manifest lock; the first one's number."""
    with _locked_turn_refs_manifest(refs_log_path, lock_filename=_LOCK_FILENAME):
        first_number = len(_read_turn_refs_manifest(refs_log_path)) + 1
        _append_turn_refs_manifest_entries(
            refs_log_path, [_result_to_chunk_payload(result) for result in shown]
        )
    return first_number


def _shown(ranked: tuple[tuple[Any, ...], ...], pick: Pick) -> list[Any]:
    return [
        ranked[index][rank] for index, ranks in enumerate(pick.shown) for rank in ranks
    ]


def _chunk_key(result: Any) -> tuple[str, Any]:
    return (getattr(result, "id", "") or "", getattr(result, "chunkId", None))


def _within_tokens(
    order: Sequence[Occurrence], ranked: tuple[tuple[Any, ...], ...], tokens: int
) -> int:
    """How many of ``order`` are taken before a new chunk's estimated tokens pass ``tokens``."""
    seen: set[Hashable] = set()
    spent = 0
    for count, occurrence in enumerate(order):
        if occurrence.key in seen:
            continue
        cost = _estimated_tokens(ranked[occurrence.query_index][occurrence.rank])
        if spent + cost > tokens:
            return count
        spent += cost
        seen.add(occurrence.key)
    return len(order)


def _no_note(pick: Pick) -> None:
    return None


def _token_note(tokens: int, pick: Pick) -> str | None:
    left_out = sum(pick.left_out)
    if not left_out:
        return None
    return (
        f"Output budget of about {tokens} tokens reached: "
        f"{left_out} lower-ranked result(s) left out. Use fewer or "
        "narrower queries, or a lower --limit, to see them."
    )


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
            blocks=Blocks.ONE,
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
