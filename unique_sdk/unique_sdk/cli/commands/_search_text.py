"""The text ``unique-cli search`` prints for a pick of knowledge-base results, and what it shows."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from enum import Enum
from typing import Any

from unique_sdk.cli.commands._search_fit import (
    LEFT_OUT_BODY,
    Pick,
    QueryFailed,
    QueryFound,
    SearchResults,
    ShownSource,
    cut_text,
    joined,
)

NO_RESULTS = "No results found."
_ALSO_MATCHED = "Also matched, shown in another block: "


class Blocks(Enum):
    """One query's text as ``cmd_search`` prints it, or a headed block per query with each chunk
    shown once, as ``cmd_search_many`` prints it."""

    ONE = "one"
    PER_QUERY = "per_query"


def unchanged(text: str) -> str:
    return text


def format_source_block(source_number: int, result: Any) -> str:
    """Render one search result as a ``<sourceN>...</sourceN>`` block.

    Mirrors the legacy ``unique_ai`` source format that the Swappable
    Intelligence runner's reference post-processor recognises — ``<sourceN>``
    open/close tags with ``<|document|>``, ``<|page|>``, ``<|info|>``
    sub-sections. The chunk-level metadata (startPage, endPage, url, etc.)
    is captured in full in the JSONL manifest for the runner to consume;
    only the human-relevant bits appear in the on-screen block.
    """
    return "".join(
        _source_parts(
            str(source_number), _head(result, unchanged) + result_text(result)
        )
    )


def query_header(
    position: int, queries: Sequence[str], label: Callable[[str], str]
) -> str:
    return (
        f"=== query {position}/{len(queries)} ===\n"
        f"query: {label(queries[position - 1])!r}"
    )


def result_text(result: Any) -> str:
    return (getattr(result, "text", "") or "").strip()


class KbText:
    """The text a pick of results shows, numbered on from ``first_number``, and what it shows;
    ``label`` previews the echoed queries, errors and titles."""

    def __init__(
        self,
        queries: Sequence[str],
        outcomes: Sequence[list[Any] | str],
        *,
        blocks: Blocks,
        first_number: int,
        note: Callable[[Pick], str | None],
        label: Callable[[str], str] = unchanged,
        read_rest: Callable[[ShownSource], str] | None = None,
    ) -> None:
        self._queries = queries
        self._outcomes = outcomes
        self._blocks = blocks
        self._first_number = first_number
        self._note = note
        self._label = label
        self._read_rest = read_rest
        self._results = tuple(
            tuple(outcome) if isinstance(outcome, list) else () for outcome in outcomes
        )
        self._heads = tuple(
            tuple(_head(result, label) for result in results)
            for results in self._results
        )
        self._inners = tuple(
            tuple(
                head + result_text(result)
                for head, result in zip(heads, results, strict=True)
            )
            for heads, results in zip(self._heads, self._results, strict=True)
        )
        self._headers = tuple(
            query_header(position, queries, label)
            for position in range(1, len(queries) + 1)
        )
        self._failed = sum(isinstance(outcome, str) for outcome in outcomes)

    def parts(self, pick: Pick) -> list[str]:
        offsets = self._offsets(pick)
        cut_query = (
            None
            if pick.cut is None
            else next(index for index, ranks in enumerate(pick.shown) if ranks)
        )
        bodies = [
            self._body(index, outcome, pick, offsets, cut_query)
            for index, outcome in enumerate(self._outcomes)
        ]
        if self._blocks is Blocks.PER_QUERY:
            bodies = [
                [header, "\n", *body]
                for header, body in zip(self._headers, bodies, strict=True)
            ]
        summary = self._summary(pick)
        return joined("\n\n", [[summary], *bodies] if summary else bodies)

    def results(self, pick: Pick, text: str) -> SearchResults[ShownSource]:
        offsets = self._offsets(pick)
        queries: list[QueryFound[ShownSource] | QueryFailed] = []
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
                        self._shown_source(index, rank, offsets[index] + position)
                        for position, rank in enumerate(pick.shown[index])
                    ),
                    left_out=pick.left_out[index],
                )
            )
        return SearchResults(text=text, queries=tuple(queries))

    def shown_results(self, pick: Pick) -> list[Any]:
        """The results ``pick`` shows, in text order."""
        return [
            self._results[index][rank]
            for index, ranks in enumerate(pick.shown)
            for rank in ranks
        ]

    def _offsets(self, pick: Pick) -> list[int]:
        offsets: list[int] = []
        next_number = self._first_number
        for ranks in pick.shown:
            offsets.append(next_number)
            next_number += len(ranks)
        return offsets

    def _summary(self, pick: Pick) -> str:
        lines = (
            [f"{self._failed} of {len(self._queries)} queries failed."]
            if self._failed
            else []
        )
        note = self._note(pick)
        if note:
            lines.append(note)
        return "\n".join(lines)

    def _body(
        self,
        index: int,
        outcome: list[Any] | str,
        pick: Pick,
        offsets: list[int],
        cut_query: int | None,
    ) -> list[str]:
        if isinstance(outcome, str):
            return ["ERROR: ", self._label(outcome)]
        if not outcome:
            return [NO_RESULTS]
        sections: list[list[str]] = []
        ranks = pick.shown[index]
        if ranks:
            sources = [
                self._source(
                    index,
                    rank,
                    offsets[index] + position,
                    pick.cut if index == cut_query and not position else None,
                )
                for position, rank in enumerate(ranks)
            ]
            sections.append(
                [f"Found {len(ranks)} result(s):\n\n", *joined("\n\n", sources)]
            )
        if pick.repeats[index]:
            references = [
                ["[source", str(offsets[owner] + position), "]"]
                for owner, position in pick.repeats[index]
            ]
            sections.append([_ALSO_MATCHED, *joined(", ", references)])
        return joined("\n\n", sections) if sections else [LEFT_OUT_BODY]

    def _source(self, index: int, rank: int, number: int, cut: str | None) -> list[str]:
        inner = self._inners[index][rank]
        if cut is not None:
            rest = (
                self._read_rest(self._shown_source(index, rank, number))
                if self._read_rest
                else ""
            )
            inner = self._heads[index][rank] + cut_text(
                whole=result_text(self._results[index][rank]),
                shown=cut,
                read_rest=rest,
            )
        return _source_parts(str(number), inner)

    def _shown_source(self, index: int, rank: int, number: int) -> ShownSource:
        result = self._results[index][rank]
        return ShownSource(
            number=number,
            title=self._label(_result_title(result)),
            content_id=_result_content_id(result),
        )


def _source_parts(number: str, inner: str) -> list[str]:
    return ["<source", number, ">\n", inner, "\n</source", number, ">"]


def _head(result: Any, label: Callable[[str], str]) -> str:
    content_id = _result_content_id(result)
    start_page = getattr(result, "startPage", 0) or 0
    end_page = getattr(result, "endPage", 0) or 0
    sections = [f"<|document|>{label(_result_title(result))}</|document|>"]
    if start_page and end_page and start_page > 0 and end_page > 0:
        page_range = (
            str(start_page) if start_page == end_page else f"{start_page}-{end_page}"
        )
        sections.append(f"<|page|>{page_range}</|page|>")
    if content_id:
        sections.append(f"<|info|>{content_id}</|info|>")
    return "\n".join(sections) + "\n"


def _result_title(result: Any) -> str:
    return (
        getattr(result, "title", None)
        or getattr(result, "key", None)
        or f"content {getattr(result, 'id', '?')}"
    )


def _result_content_id(result: Any) -> str:
    return getattr(result, "id", "") or ""
