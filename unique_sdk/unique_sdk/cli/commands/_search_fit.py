"""Search results a library caller passes on: the typed results, and the rule that fits them to its output budget
(``docs/cli/search.md`` § From Python); every size is the caller's ``output_size``, measured part by part."""

from __future__ import annotations

import os
from collections.abc import Callable, Hashable, Sequence
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import dataclass, replace
from typing import Generic, Protocol, TypeVar, cast

PREVIEW_CHARS = 200
"""How much of a line a text previews: a web snippet, and in a budgeted text a query, an error or a title."""
URL_CHARS = 2_048
"""The longest URL a budgeted text shows whole: the sitemaps protocol's limit on a URL."""
CONCURRENT_SEARCH_CALLS = 32
"""How many searches one process runs at once with no call's fetches waiting for another's: the most threads Python's
default executor runs (``asyncio.to_thread``), ``min(32, os.cpu_count() + 4)`` by the ``ThreadPoolExecutor`` docs."""
LEFT_OUT_BODY = "Results left out: output budget reached."
ELLIPSIS = "..."

_ONE_QUERY_ADVICE = "Search again with a narrower query to see others."
_SEVERAL_QUERIES_ADVICE = (
    "Search again with fewer or narrower queries to see more of each query's results."
)


class _Numbered(Protocol):
    @property
    def number(self) -> int: ...


SourceT = TypeVar("SourceT", bound=_Numbered)
ItemT = TypeVar("ItemT")
ResultT = TypeVar("ResultT")
ValueT = TypeVar("ValueT")


@dataclass(frozen=True)
class ShownSource:
    """A knowledge-base result the text shows as ``<sourceN>``; its manifest row is row ``number``."""

    number: int
    title: str
    content_id: str


@dataclass(frozen=True)
class ShownWebSource:
    """A web result the text shows with ``[websourceN]``; its manifest rows carry ``number``."""

    number: int
    title: str
    url: str


@dataclass(frozen=True)
class QueryFound(Generic[SourceT]):
    """A query that ran: the results its block shows, in rank order, and how many it
    left out; each one left out ranks below every result the block shows."""

    query: str
    shown: tuple[SourceT, ...]
    left_out: int


@dataclass(frozen=True)
class QueryFailed:
    """A query whose request failed, and the request's error."""

    query: str
    message: str


@dataclass(frozen=True)
class SearchResults(Generic[SourceT]):
    """The text of a search that ran, and what it shows for each query, in the order asked."""

    text: str
    queries: tuple[QueryFound[SourceT] | QueryFailed, ...]

    @property
    def sources(self) -> tuple[SourceT, ...]:
        """Each shown source once, in text order."""
        by_number: dict[int, SourceT] = {}
        for query in self.queries:
            if isinstance(query, QueryFound):
                for source in query.shown:
                    by_number.setdefault(source.number, source)
        return tuple(by_number.values())

    @property
    def left_out(self) -> int:
        return sum(
            query.left_out for query in self.queries if isinstance(query, QueryFound)
        )


@dataclass(frozen=True)
class SearchFailure:
    """Nothing was shown and no manifest row was written; ``text`` says why."""

    text: str


@dataclass(frozen=True)
class Occurrence:
    """One query's result at one rank; a chunk several queries found has one ``key``."""

    query_index: int
    rank: int
    key: Hashable


@dataclass(frozen=True)
class Pick:
    """Per query, the ranks its block shows, the ``(query, position)`` of its matches another block
    shows and how many it leaves out; ``cut`` is the shown start of the top result's text."""

    shown: tuple[tuple[int, ...], ...]
    repeats: tuple[tuple[tuple[int, int], ...], ...]
    left_out: tuple[int, ...]
    cut: str | None = None

    @property
    def cut_query(self) -> int | None:
        """The query whose block shows the cut result: the first that shows any."""
        if self.cut is None:
            return None
        return next(index for index, ranks in enumerate(self.shown) if ranks)


def round_robin(keys: Sequence[Sequence[Hashable]]) -> tuple[Occurrence, ...]:
    """Every query's best result, then every query's second, and so on."""
    deepest = max((len(query_keys) for query_keys in keys), default=0)
    return tuple(
        Occurrence(query_index=query_index, rank=rank, key=query_keys[rank])
        for rank in range(deepest)
        for query_index, query_keys in enumerate(keys)
        if rank < len(query_keys)
    )


def taken(counts: Sequence[int], occurrences: Sequence[Occurrence]) -> Pick:
    """Each taken chunk shown in the first query block that took it; a later block that took it
    refers to it."""
    shown: list[list[int]] = [[] for _ in counts]
    repeats: list[list[tuple[int, int]]] = [[] for _ in counts]
    taken_per_query = [0] * len(counts)
    shown_at: dict[Hashable, tuple[int, int]] = {}
    for occurrence in sorted(
        occurrences, key=lambda occurrence: occurrence.query_index
    ):
        query_index = occurrence.query_index
        taken_per_query[query_index] += 1
        if occurrence.key in shown_at:
            repeats[query_index].append(shown_at[occurrence.key])
            continue
        shown_at[occurrence.key] = (query_index, len(shown[query_index]))
        shown[query_index].append(occurrence.rank)
    return Pick(
        shown=tuple(tuple(ranks) for ranks in shown),
        repeats=tuple(tuple(query_repeats) for query_repeats in repeats),
        left_out=tuple(
            count - taken_count
            for count, taken_count in zip(counts, taken_per_query, strict=True)
        ),
    )


def fitted(
    order: Sequence[Occurrence],
    counts: Sequence[int],
    *,
    fits: Callable[[Pick], bool],
    cuttable: str,
) -> Pick:
    """Every result when its text fits; else ``order``'s steps up to the first whose text does not fit; else the
    first step with the longest start of ``cuttable`` that fits; else nothing (``_steps``)."""
    every = taken(counts, order)
    if fits(every):
        return every
    steps = _steps(order)
    nothing = taken(counts, ())
    best = nothing
    occurrences: list[Occurrence] = []
    for step in steps[:-1]:
        occurrences.extend(step)
        candidate = taken(counts, occurrences)
        if not fits(candidate):
            break
        best = candidate
    if best is not nothing:
        return best
    cut = _top_cut(steps[0], counts, fits=fits, cuttable=cuttable)
    return nothing if cut is None else cut


def _steps(order: Sequence[Occurrence]) -> list[list[Occurrence]]:
    """``order`` with each result and its repeats in the same round as one step: a repeat can shorten the text,
    so a result fits or not together with them."""
    steps: dict[tuple[int, Hashable], list[Occurrence]] = {}
    for occurrence in order:
        steps.setdefault((occurrence.rank, occurrence.key), []).append(occurrence)
    return list(steps.values())


def _top_cut(
    top: Sequence[Occurrence],
    counts: Sequence[int],
    *,
    fits: Callable[[Pick], bool],
    cuttable: str,
) -> Pick | None:
    whole = taken(counts, top)
    start = longest_start(cuttable, fits=lambda text: fits(replace(whole, cut=text)))
    return None if start is None else replace(whole, cut=start)


def longest_start(text: str, *, fits: Callable[[str], bool]) -> str | None:
    """The longest non-empty start of ``text`` that ``fits``, cut between characters; ``None`` when
    not even one character fits."""
    if not text or not fits(text[:1]):
        return None
    fitting, too_long = 1, len(text) + 1
    while too_long - fitting > 1:
        middle = (fitting + too_long) // 2
        if fits(text[:middle]):
            fitting = middle
        else:
            too_long = middle
    return text[:fitting]


def cut_text(*, whole: str, shown: str, read_rest: str) -> str:
    """``shown``, then a line naming the size of ``whole`` and, when set, how to read the rest; the line does not
    depend on how much is shown, so under any measure that adds up over a join a longer cut never measures less."""
    if shown == whole:
        return whole
    rest = f" {read_rest}" if read_rest else ""
    return (
        f"{shown}\n[The rest of this result's {utf8_size(whole)} bytes is not shown: "
        f"output budget reached.{rest}]"
    )


def budget_note(pick: Pick, *, several: bool) -> str | None:
    """The line a budgeted text starts with when it leaves results out: how many, and how to see more."""
    left_out = sum(pick.left_out)
    if not left_out:
        return None
    if not any(pick.shown):
        return f"No result fits in the output budget: {left_out} result(s) left out."
    advice = _SEVERAL_QUERIES_ADVICE if several else _ONE_QUERY_ADVICE
    starved = sum(
        bool(left) and not shown and not repeats
        for left, shown, repeats in zip(
            pick.left_out, pick.shown, pick.repeats, strict=True
        )
    )
    if starved:
        return (
            f"Output budget reached: {left_out} result(s) left out, none shown for "
            f"{starved} query(s). {advice}"
        )
    return (
        f"Output budget reached: {left_out} lower-ranked result(s) left out. {advice}"
    )


def preview(text: str, chars: int) -> str:
    """``text`` when it has at most ``chars`` characters; else its start and ``...`` in ``chars``."""
    return text if len(text) <= chars else text[: chars - len(ELLIPSIS)] + ELLIPSIS


def previewed(text: str) -> str:
    """``text`` as a budgeted text echoes it: previewed to ``PREVIEW_CHARS``."""
    return preview(text, PREVIEW_CHARS)


def unchanged(text: str) -> str:
    return text


def query_banner(position: int, count: int) -> str:
    return f"=== query {position}/{count} ==="


def failed_line(failed: int, count: int) -> str:
    return f"{failed} of {count} queries failed."


def search_results(
    text: str,
    queries: Sequence[str],
    outcomes: Sequence[object],
    pick: Pick,
    shown: Callable[[int], tuple[SourceT, ...]],
) -> SearchResults[SourceT]:
    """``text`` with, per query, the sources ``shown(query_index)`` gives, or its error when it failed."""
    return SearchResults(
        text=text,
        queries=tuple(
            QueryFailed(query=query, message=outcome)
            if isinstance(outcome, str)
            else QueryFound(
                query=query, shown=shown(index), left_out=pick.left_out[index]
            )
            for index, (query, outcome) in enumerate(
                zip(queries, outcomes, strict=True)
            )
        ),
    )


def joined(separator: str, pieces: Sequence[Sequence[str]]) -> list[str]:
    """The parts of ``pieces`` with ``separator`` between each two."""
    parts: list[str] = []
    for position, piece in enumerate(pieces):
        if position:
            parts.append(separator)
        parts.extend(piece)
    return parts


def utf8_size(text: str) -> int:
    """The UTF-8 byte length of ``text``: the default output size."""
    return len(text.encode("utf-8"))


class Measure:
    """``output_size`` of a text joined from parts, each distinct part measured once; ``output_size``
    must add up over a join, as a per-character size does."""

    def __init__(self, output_size: Callable[[str], int]) -> None:
        self._output_size = output_size
        self._empty = output_size("")
        self._sizes: dict[str, int] = {}

    def __call__(self, parts: Sequence[str]) -> int:
        return self._empty + sum(map(self._part, parts))

    def _part(self, part: str) -> int:
        size = self._sizes.get(part)
        if size is None:
            size = self._sizes[part] = self._output_size(part) - self._empty
        return size


def within(text: str, *, max_size: int, measure: Measure) -> str:
    """``text`` when it fits; else its longest start of whole paragraphs that fits, else of whole lines,
    else of characters."""
    if measure([text]) <= max_size:
        return text
    for separator in ("\n\n", "\n"):
        pieces = text.split(separator)
        kept = 0
        while (
            kept < len(pieces)
            and measure(joined(separator, [[piece] for piece in pieces[: kept + 1]]))
            <= max_size
        ):
            kept += 1
        if kept:
            return separator.join(pieces[:kept])
    return longest_start(text, fits=lambda start: measure([start]) <= max_size) or ""


def fitted_text(
    pick: Pick, parts: Sequence[str], *, max_size: int, measure: Measure
) -> str:
    """``parts`` joined: as ``fitted`` proved they fit when ``pick`` shows a result, else cut by ``within``."""
    text = "".join(parts)
    if any(pick.shown):
        return text
    return within(text, max_size=max_size, measure=measure)


class FetchPool:
    """Threads that live on across calls, so each keeps its HTTP session, an idle one reused first: enough for
    ``CONCURRENT_SEARCH_CALLS`` calls of ``per_call`` fetches at once; a forked child starts its own."""

    def __init__(self, *, per_call: int, name: str) -> None:
        self._workers = per_call * CONCURRENT_SEARCH_CALLS
        self._name = name
        self._executor = self._new_executor()
        os.register_at_fork(after_in_child=self._restart)

    def each(
        self,
        fetch: Callable[[ItemT], ResultT],
        items: Sequence[ItemT],
        *,
        concurrency: int,
    ) -> list[ResultT]:
        """``fetch`` of every item as ``valid_text`` makes it, in order, at most ``concurrency`` at a time."""
        stride = min(concurrency, len(items))
        futures = [
            self._executor.submit(_every, fetch, items, start, stride)
            for start in range(stride)
        ]
        wait(futures)
        done = dict(pair for future in futures for pair in future.result())
        return [done[index] for index in range(len(items))]

    def _restart(self) -> None:
        self._executor = self._new_executor()

    def _new_executor(self) -> ThreadPoolExecutor:
        return ThreadPoolExecutor(
            max_workers=self._workers, thread_name_prefix=self._name
        )


def _every(
    fetch: Callable[[ItemT], ResultT], items: Sequence[ItemT], start: int, stride: int
) -> list[tuple[int, ResultT]]:
    return [
        (index, valid_text(fetch(items[index])))
        for index in range(start, len(items), stride)
    ]


def valid_text(value: ValueT) -> ValueT:
    """``value`` with U+FFFD for each lone surrogate in its strings, a dict's or list's changed in place: JSON can carry
    one, no Unicode encoding can, so the text could not be measured, shown or recorded."""
    if isinstance(value, str):
        return cast(
            ValueT,
            value.encode("utf-16-le", "surrogatepass").decode("utf-16-le", "replace"),
        )
    if isinstance(value, dict):
        items = [(valid_text(key), valid_text(item)) for key, item in value.items()]
        dict.clear(value)
        dict.update(value, items)
    elif isinstance(value, list):
        value[:] = [valid_text(item) for item in value]
    return value
