"""The text ``unique-cli web-search search`` prints, for the CLI and for a pick of results within a budget."""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from unique_sdk.cli.commands._search_fit import (
    LEFT_OUT_BODY,
    PREVIEW_CHARS,
    URL_CHARS,
    Pick,
    QueryFailed,
    QueryFound,
    SearchResults,
    ShownWebSource,
    cut_text,
    joined,
    preview,
)

_LOGGER = logging.getLogger(__name__)
_INDENT = "\n     "


def row_label_for_result(result: dict[str, Any], fallback_index: int) -> int:
    """Return the human row label for a single result.

    In the happy path ``_annotate_web_results_for_citations`` runs before
    the formatter and stamps every dict result with an ``int``
    ``sourceNumber`` that matches the ``[websourceN]`` marker the LLM is
    told to emit; the formatter then surfaces that same number as the row
    label so the on-screen list and the citation namespace agree.

    The ``fallback_index`` branch only fires when ``sourceNumber`` is
    missing or non-int — i.e. a contract violation from the annotator
    (or annotation was skipped). We never want the formatter to crash,
    but the fallback row label deliberately *will not* match a
    ``[websourceN]`` marker, so the agent would cite a number that is
    not in the manifest. Warn loudly so the bug is observable instead of
    silently degrading citations.
    """
    source_number = result.get("sourceNumber")
    if isinstance(source_number, int):
        return source_number
    _LOGGER.warning(
        "web result is missing a numeric `sourceNumber` after citation "
        "annotation; falling back to row index %d. URL=%r — this row will "
        "not be citable as [websourceN].",
        fallback_index,
        result.get("url"),
    )
    return fallback_index


def format_search_results(payload: dict[str, Any]) -> str:
    """Render a /web-search-api/search response for terminal display."""
    results: list[dict[str, Any]] = payload.get("results", [])
    engine = payload.get("engine", "unknown")
    query = payload.get("query", "")
    if not results:
        return _no_results(engine, query)
    hits: list[list[str]] = []
    for index, result in enumerate(results, start=1):
        citation = result.get("citation")
        content = result.get("content") or ""
        hits.append(
            _hit_parts(
                label=str(row_label_for_result(result, index)),
                title=f"{result.get('title', '')}",
                citation=f"{citation}" if citation else "",
                url=f"{result.get('url', '')}",
                snippet=_snippet(result.get("snippet"), PREVIEW_CHARS),
                content_chars=len(content) if content else 0,
            )
        )
    return "".join(_found_parts(engine, query, hits)).rstrip()


def format_many_search_results(
    queries: Sequence[str], outcomes: Sequence[dict[str, Any] | str]
) -> str:
    blocks: list[str] = []
    for position, (query, outcome) in enumerate(
        zip(queries, outcomes, strict=True), start=1
    ):
        body = (
            _failed_body(query, outcome)
            if isinstance(outcome, str)
            else format_search_results(outcome)
        )
        blocks.append(f"{_query_header(position, len(queries))}\n{body}")
    failed = sum(isinstance(outcome, str) for outcome in outcomes)
    if failed:
        blocks.append(_failed_line(failed, len(queries)))
    return "\n\n".join(blocks)


@dataclass(frozen=True)
class WebHit:
    """A result with a URL, as a budgeted text shows it, and the result it records."""

    url: str
    title: str
    snippet: str
    content_chars: int
    result: Mapping[str, Any]


@dataclass(frozen=True)
class WebQuery:
    """A query's results that have a URL; a result without one is not a source."""

    engine: str
    query: str
    hits: tuple[WebHit, ...]


def parse_web_query(
    payload: Mapping[str, Any], *, snippet_chars: int | None
) -> WebQuery:
    """The results of ``payload`` that have a URL, each snippet previewed to ``snippet_chars`` (whole when ``None``)."""
    hits: list[WebHit] = []
    for result in payload.get("results") or []:
        if not isinstance(result, dict):
            continue
        url = str(result.get("url") or "").strip()
        if not url:
            continue
        title = result.get("title")
        content = result.get("content") or ""
        hits.append(
            WebHit(
                url=url,
                title=title if isinstance(title, str) else "",
                snippet=_snippet(result.get("snippet"), snippet_chars),
                content_chars=len(content) if content else 0,
                result=result,
            )
        )
    return WebQuery(
        engine=f"{payload.get('engine', 'unknown')}",
        query=f"{payload.get('query', '')}",
        hits=tuple(hits),
    )


class WebText:
    """The text a pick of results shows and what it shows: a URL keeps the number the turn's
    manifest gave it, and a new URL is numbered on from ``next_number`` in text order."""

    def __init__(
        self,
        queries: Sequence[str],
        outcomes: Sequence[WebQuery | str],
        *,
        known: Mapping[str, int],
        next_number: int,
        notice: str | None,
        note: Callable[[Pick], str | None],
        label: Callable[[str], str],
    ) -> None:
        self._queries = queries
        self._outcomes = outcomes
        self._known = known
        self._next_number = next_number
        self._notice = notice
        self._note = note
        self._label = label
        self._hits = tuple(
            outcome.hits if isinstance(outcome, WebQuery) else ()
            for outcome in outcomes
        )
        self._failed = sum(isinstance(outcome, str) for outcome in outcomes)

    def parts(self, pick: Pick) -> list[str]:
        numbers = self._numbers(pick)
        cut_query = (
            None
            if pick.cut is None
            else next(index for index, ranks in enumerate(pick.shown) if ranks)
        )
        single = len(self._queries) == 1
        blocks: list[list[str]] = []
        for index, (query, outcome) in enumerate(
            zip(self._queries, self._outcomes, strict=True)
        ):
            body = (
                [_failed_body(self._label(query), self._label(outcome))]
                if isinstance(outcome, str)
                else self._query_parts(index, outcome, pick, numbers[index], cut_query)
            )
            blocks.append(
                body
                if single
                else [_query_header(index + 1, len(self._queries)), "\n", *body]
            )
        lead = [
            [paragraph] for paragraph in (self._notice, self._note(pick)) if paragraph
        ]
        tail = (
            [[_failed_line(self._failed, len(self._queries))]] if self._failed else []
        )
        return joined("\n\n", [*lead, *blocks, *tail])

    def numbered(self, *, known: Mapping[str, int], next_number: int) -> WebText:
        """This text with a URL the manifest numbered keeping its number, and a new one numbered on
        from ``next_number``."""
        return WebText(
            self._queries,
            self._outcomes,
            known=known,
            next_number=next_number,
            notice=self._notice,
            note=self._note,
            label=self._label,
        )

    def counts(self) -> list[int]:
        return [len(hits) for hits in self._hits]

    def results(self, pick: Pick, text: str) -> SearchResults[ShownWebSource]:
        numbers = self._numbers(pick)
        queries: list[QueryFound[ShownWebSource] | QueryFailed] = []
        for index, (query, outcome) in enumerate(
            zip(self._queries, self._outcomes, strict=True)
        ):
            if isinstance(outcome, str):
                queries.append(QueryFailed(query=query, message=outcome))
                continue
            queries.append(
                QueryFound(
                    query=query,
                    shown=tuple(
                        ShownWebSource(
                            number=number,
                            title=self._title(outcome.hits[rank]),
                            url=outcome.hits[rank].url,
                        )
                        for rank, number in zip(
                            pick.shown[index], numbers[index], strict=True
                        )
                    ),
                    left_out=pick.left_out[index],
                )
            )
        return SearchResults(text=text, queries=tuple(queries))

    def shown(self, pick: Pick) -> list[tuple[WebHit, int]]:
        """Each hit ``pick`` shows, in text order, with its number."""
        return [
            (self._hits[index][rank], number)
            for index, (ranks, query_numbers) in enumerate(
                zip(pick.shown, self._numbers(pick), strict=True)
            )
            for rank, number in zip(ranks, query_numbers, strict=True)
        ]

    def snippet(self, query_index: int, rank: int) -> str:
        return self._hits[query_index][rank].snippet

    def _numbers(self, pick: Pick) -> list[list[int]]:
        assigned: dict[str, int] = {}
        numbers: list[list[int]] = []
        for index, ranks in enumerate(pick.shown):
            query_numbers: list[int] = []
            for rank in ranks:
                url = self._hits[index][rank].url
                number = self._known.get(url, assigned.get(url))
                if number is None:
                    number = assigned[url] = self._next_number + len(assigned)
                query_numbers.append(number)
            numbers.append(query_numbers)
        return numbers

    def _query_parts(
        self,
        index: int,
        outcome: WebQuery,
        pick: Pick,
        numbers: list[int],
        cut_query: int | None,
    ) -> list[str]:
        engine, query = self._label(outcome.engine), self._label(outcome.query)
        if not outcome.hits:
            return [_no_results(engine, query)]
        ranks = pick.shown[index]
        if not ranks:
            return [_head_line(engine, query), "\n", LEFT_OUT_BODY]
        hits = [
            self._hit_parts(
                outcome.hits[rank],
                number,
                pick.cut if index == cut_query and not position else None,
            )
            for position, (rank, number) in enumerate(zip(ranks, numbers, strict=True))
        ]
        return _found_parts(engine, query, hits)

    def _hit_parts(self, hit: WebHit, number: int, cut: str | None) -> list[str]:
        snippet = (
            hit.snippet
            if cut is None
            else cut_text(whole=hit.snippet, shown=cut, read_rest="").replace(
                "\n", _INDENT
            )
        )
        return _hit_parts(
            label=str(number),
            title=self._title(hit),
            citation=f"websource{number}",
            url=preview(hit.url, URL_CHARS),
            snippet=snippet,
            content_chars=hit.content_chars,
        )

    def _title(self, hit: WebHit) -> str:
        return self._label(hit.title)


def all_failed_text(
    prefix: str,
    queries: Sequence[str],
    outcomes: Sequence[str],
    label: Callable[[str], str],
) -> str:
    return f"{prefix} all {len(queries)} queries failed.\n" + "\n".join(
        f"{label(query)!r}: {label(outcome)}"
        for query, outcome in zip(queries, outcomes, strict=True)
    )


def _query_header(position: int, count: int) -> str:
    return f"=== query {position}/{count} ==="


def _failed_body(query: str, error: str) -> str:
    return f"query: {query!r}\nERROR: {error}"


def _failed_line(failed: int, count: int) -> str:
    return f"{failed} of {count} queries failed."


def _no_results(engine: str, query: str) -> str:
    return f"No results found (engine={engine}, query={query!r})."


def _head_line(engine: str, query: str) -> str:
    return f"engine: {engine}    query: {query!r}"


def _found_parts(engine: str, query: str, hits: Sequence[Sequence[str]]) -> list[str]:
    return [
        f"{_head_line(engine, query)}\nFound {len(hits)} result(s):\n\n",
        *joined("\n\n", hits),
    ]


def _hit_parts(
    *, label: str, title: str, citation: str, url: str, snippet: str, content_chars: int
) -> list[str]:
    parts = ["  ", label, ". ", title]
    if citation:
        parts += [" [", citation, "]"]
    parts += [_INDENT, url]
    if snippet:
        parts += [_INDENT, snippet]
    if content_chars:
        parts += [_INDENT, "[", str(content_chars), " chars of content]"]
    return parts


def _snippet(value: Any, chars: int | None) -> str:
    snippet = (value or "").replace("\n", " ").strip()
    return snippet if chars is None else preview(snippet, chars)
