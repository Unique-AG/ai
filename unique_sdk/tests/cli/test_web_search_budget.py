"""The text ``unique-cli web-search search`` prints, web search within an output budget, and a crawl that records
only the pages its caller shows."""

from __future__ import annotations

import json
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

import unique_sdk
from unique_sdk.cli.commands.web_search import (
    CrawledPage,
    QueryFailed,
    QueryFound,
    SearchFailure,
    SearchResults,
    ShownPages,
    ShownWebSource,
    WebSearchPending,
    cmd_web_crawl,
    cmd_web_search,
    cmd_web_search_many,
    crawl_web,
    search_web,
)
from unique_sdk.cli.config import Config
from unique_sdk.cli.state import ShellState

pytestmark = pytest.mark.ai


def _state() -> ShellState:
    return ShellState(
        Config(
            user_id="u1",
            company_id="c1",
            api_key="key",
            app_id="app",
            api_base="https://example.com",
        )
    )


class _Resource:
    def __init__(self, payload: dict[str, Any]) -> None:
        self._payload = payload

    def to_dict_recursive(self) -> dict[str, Any]:
        return self._payload


def _hit(url: str, **fields: str) -> dict[str, str]:
    return {
        "url": url,
        "title": f"T {url}",
        "snippet": f"S {url}",
        "content": "",
        **fields,
    }


def _search_by_query(
    hits_by_query: dict[str, list[dict[str, str]]],
    *,
    failing: frozenset[str] = frozenset(),
) -> Any:
    def _search(**kwargs: Any) -> _Resource:
        query = kwargs["query"]
        if query in failing:
            raise unique_sdk.APIError(f"upstream failed for {query}")
        return _Resource(
            {"engine": "Google", "query": query, "results": hits_by_query[query]}
        )

    return _search


def _manifest_rows() -> list[tuple[int, str]]:
    manifest = Path.cwd() / ".unique" / "web-refs.jsonl"
    if not manifest.exists():
        return []
    return [
        (row["sourceNumber"], row["url"])
        for row in map(json.loads, manifest.read_text(encoding="utf-8").splitlines())
    ]


def _write_manifest(rows: tuple[tuple[int, str], ...]) -> None:
    if not rows:
        return
    manifest = Path.cwd() / ".unique" / "web-refs.jsonl"
    manifest.parent.mkdir()
    manifest.write_text(
        "".join(
            json.dumps({"sourceNumber": number, "url": url}) + "\n"
            for number, url in rows
        ),
        encoding="utf-8",
    )


@dataclass(frozen=True)
class CliCase:
    queries: list[str]
    hits_by_query: dict[str, list[dict[str, str]]]
    expected_text: str
    expected_rows: list[tuple[int, str]]
    failing: frozenset[str] = frozenset()


CLI_CASES = {
    "one query": CliCase(
        queries=["revenue"],
        hits_by_query={
            "revenue": [
                _hit("https://a.example/1", title="Alpha", snippet="first\nline"),
                _hit(
                    "https://b.example/2",
                    title="Beta",
                    snippet="x" * 250,
                    content="page text",
                ),
                _hit("", title="No link", snippet=""),
            ]
        },
        expected_text=(
            "engine: Google    query: 'revenue'\n"
            "Found 3 result(s):\n\n"
            "  1. Alpha [websource1]\n"
            "     https://a.example/1\n"
            "     first line\n\n"
            "  2. Beta [websource2]\n"
            "     https://b.example/2\n"
            f"     {'x' * 197}...\n"
            "     [9 chars of content]\n\n"
            "  3. No link"
        ),
        expected_rows=[(1, "https://a.example/1"), (2, "https://b.example/2")],
    ),
    "several queries": CliCase(
        queries=["revenue", "margin", "headcount", "costs"],
        hits_by_query={
            "revenue": [_hit("a1"), _hit("b2")],
            "margin": [_hit("b2"), _hit("c3")],
            "costs": [],
        },
        failing=frozenset({"headcount"}),
        expected_text=(
            "=== query 1/4 ===\n"
            "engine: Google    query: 'revenue'\n"
            "Found 2 result(s):\n\n"
            "  1. T a1 [websource1]\n     a1\n     S a1\n\n"
            "  2. T b2 [websource2]\n     b2\n     S b2\n\n"
            "=== query 2/4 ===\n"
            "engine: Google    query: 'margin'\n"
            "Found 2 result(s):\n\n"
            "  2. T b2 [websource2]\n     b2\n     S b2\n\n"
            "  3. T c3 [websource3]\n     c3\n     S c3\n\n"
            "=== query 3/4 ===\n"
            "query: 'headcount'\n"
            "ERROR: web-search: upstream failed for headcount\n\n"
            "=== query 4/4 ===\n"
            "No results found (engine=Google, query='costs').\n\n"
            "1 of 4 queries failed."
        ),
        expected_rows=[(1, "a1"), (2, "b2"), (2, "b2"), (3, "c3")],
    ),
}


class TestCliText:
    @pytest.mark.parametrize("case", CLI_CASES.values(), ids=CLI_CASES.keys())
    @patch("unique_sdk.WebSearch.search")
    def test_the_cli_text_is_unchanged(
        self, mock_search: MagicMock, case: CliCase
    ) -> None:
        mock_search.side_effect = _search_by_query(
            case.hits_by_query, failing=case.failing
        )

        if len(case.queries) == 1:
            text = cmd_web_search(_state(), case.queries[0])
        else:
            text = cmd_web_search_many(_state(), case.queries)

        assert text == case.expected_text
        assert _manifest_rows() == case.expected_rows


_SEVERAL_NOTE = (
    "Search again with fewer or narrower queries to see more of each query's results."
)


@dataclass(frozen=True)
class BudgetCase:
    queries: list[str]
    hits_by_query: dict[str, list[dict[str, str]]]
    max_output_size: int
    expected: SearchResults[ShownWebSource] | WebSearchPending | SearchFailure
    expected_rows: list[tuple[int, str]]
    failing: frozenset[str] = frozenset()
    earlier_rows: tuple[tuple[int, str], ...] = ()
    options: dict[str, Any] = field(default_factory=dict)
    review: dict[str, str] | None = None


BUDGET_CASES = {
    "over budget after an earlier row": BudgetCase(
        queries=["revenue", "margin"],
        hits_by_query={
            "revenue": [_hit("a1"), _hit("b2"), _hit("c3", snippet="x" * 100)],
            "margin": [
                _hit("b2"),
                _hit("", title="No link"),
                _hit("d4", snippet="x" * 100),
            ],
        },
        earlier_rows=((1, "b2"),),
        max_output_size=409,
        expected=SearchResults(
            text=(
                "Output budget reached: 2 lower-ranked result(s) left out. "
                f"{_SEVERAL_NOTE}\n\n"
                "=== query 1/2 ===\n"
                "engine: Google    query: 'revenue'\n"
                "Found 2 result(s):\n\n"
                "  2. T a1 [websource2]\n     a1\n     S a1\n\n"
                "  1. T b2 [websource1]\n     b2\n     S b2\n\n"
                "=== query 2/2 ===\n"
                "engine: Google    query: 'margin'\n"
                "Found 1 result(s):\n\n"
                "  1. T b2 [websource1]\n     b2\n     S b2"
            ),
            queries=(
                QueryFound(
                    query="revenue",
                    shown=(
                        ShownWebSource(number=2, title="T a1", url="a1"),
                        ShownWebSource(number=1, title="T b2", url="b2"),
                    ),
                    left_out=1,
                ),
                QueryFound(
                    query="margin",
                    shown=(ShownWebSource(number=1, title="T b2", url="b2"),),
                    left_out=1,
                ),
            ),
        ),
        expected_rows=[(1, "b2"), (2, "a1"), (1, "b2"), (1, "b2")],
    ),
    "everything fits": BudgetCase(
        queries=CLI_CASES["several queries"].queries,
        hits_by_query=CLI_CASES["several queries"].hits_by_query,
        failing=CLI_CASES["several queries"].failing,
        max_output_size=10_000,
        expected=SearchResults(
            text=CLI_CASES["several queries"].expected_text,
            queries=(
                QueryFound(
                    query="revenue",
                    shown=(
                        ShownWebSource(number=1, title="T a1", url="a1"),
                        ShownWebSource(number=2, title="T b2", url="b2"),
                    ),
                    left_out=0,
                ),
                QueryFound(
                    query="margin",
                    shown=(
                        ShownWebSource(number=2, title="T b2", url="b2"),
                        ShownWebSource(number=3, title="T c3", url="c3"),
                    ),
                    left_out=0,
                ),
                QueryFailed(
                    query="headcount",
                    message="web-search: upstream failed for headcount",
                ),
                QueryFound(query="costs", shown=(), left_out=0),
            ),
        ),
        expected_rows=CLI_CASES["several queries"].expected_rows,
    ),
    "the top snippet cut": BudgetCase(
        queries=["revenue"],
        hits_by_query={"revenue": [_hit("a1", snippet="s" * 250), _hit("b2")]},
        max_output_size=312,
        expected=SearchResults(
            text=(
                "Output budget reached: 1 lower-ranked result(s) left out. "
                "Search again with a narrower query to see others.\n\n"
                "engine: Google    query: 'revenue'\n"
                "Found 1 result(s):\n\n"
                "  1. T a1 [websource1]\n"
                "     a1\n"
                f"     {'s' * 32}\n"
                "     [The rest of this result's 200 bytes is not shown: output budget reached.]"
            ),
            queries=(
                QueryFound(
                    query="revenue",
                    shown=(ShownWebSource(number=1, title="T a1", url="a1"),),
                    left_out=1,
                ),
            ),
        ),
        expected_rows=[(1, "a1")],
    ),
    "a long query, title and URL previewed, a 2,000-character snippet whole": (
        BudgetCase(
            queries=["q" * 250],
            hits_by_query={
                "q" * 250: [_hit("u" * 2_100, title="T" * 300, snippet="s" * 2_000)]
            },
            options={"snippet_chars": 2_000},
            max_output_size=4_526,
            expected=SearchResults(
                text=(
                    f"engine: Google    query: '{'q' * 197}...'\n"
                    "Found 1 result(s):\n\n"
                    f"  1. {'T' * 197}... [websource1]\n"
                    f"     {'u' * 2_045}...\n"
                    f"     {'s' * 2_000}"
                ),
                queries=(
                    QueryFound(
                        query="q" * 250,
                        shown=(
                            ShownWebSource(
                                number=1, title=f"{'T' * 197}...", url="u" * 2_100
                            ),
                        ),
                        left_out=0,
                    ),
                ),
            ),
            expected_rows=[(1, "u" * 2_100)],
        )
    ),
    "a snippet holding line breaks a JSON string keeps raw": BudgetCase(
        queries=["revenue"],
        hits_by_query={"revenue": [_hit("a1", snippet="S\u0085a b c")]},
        max_output_size=10_000,
        expected=SearchResults(
            text=(
                "engine: Google    query: 'revenue'\n"
                "Found 1 result(s):\n\n"
                "  1. T a1 [websource1]\n     a1\n     S\u0085a b c"
            ),
            queries=(
                QueryFound(
                    query="revenue",
                    shown=(ShownWebSource(number=1, title="T a1", url="a1"),),
                    left_out=0,
                ),
            ),
        ),
        expected_rows=[(1, "a1")],
    ),
    "a lone surrogate in a title and a snippet": BudgetCase(
        queries=["revenue"],
        hits_by_query={"revenue": [_hit("a1", title="T \ud800", snippet="S \udfff")]},
        max_output_size=10_000,
        expected=SearchResults(
            text=(
                "engine: Google    query: 'revenue'\n"
                "Found 1 result(s):\n\n"
                "  1. T � [websource1]\n     a1\n     S �"
            ),
            queries=(
                QueryFound(
                    query="revenue",
                    shown=(ShownWebSource(number=1, title="T �", url="a1"),),
                    left_out=0,
                ),
            ),
        ),
        expected_rows=[(1, "a1")],
    ),
    "no result fits": BudgetCase(
        queries=["revenue"],
        hits_by_query={"revenue": [_hit("a1")]},
        max_output_size=60,
        expected=SearchResults(
            text="No result fits in the output budget: 1 result(s) left out.",
            queries=(QueryFound(query="revenue", shown=(), left_out=1),),
        ),
        expected_rows=[],
    ),
    "every query failed over budget": BudgetCase(
        queries=["revenue", "margin"],
        hits_by_query={},
        failing=frozenset({"revenue", "margin"}),
        max_output_size=40,
        expected=SearchFailure(text="web-search: all 2 queries failed."),
        expected_rows=[],
    ),
    "a pending review": BudgetCase(
        queries=["revenue"],
        hits_by_query={},
        options={"chat_id": "chat-1"},
        review={"status": "PENDING", "reviewId": "review-1"},
        max_output_size=10_000,
        expected=WebSearchPending(review_id="review-1", chat_id="chat-1"),
        expected_rows=[],
    ),
}


class TestSearchWeb:
    @pytest.mark.parametrize("case", BUDGET_CASES.values(), ids=BUDGET_CASES.keys())
    @patch("unique_sdk.WebSearchReview.review")
    @patch("unique_sdk.WebSearch.search")
    def test_the_text_fits_and_only_shown_results_are_recorded(
        self, mock_search: MagicMock, mock_review: MagicMock, case: BudgetCase
    ) -> None:
        mock_search.side_effect = _search_by_query(
            case.hits_by_query, failing=case.failing
        )
        mock_review.return_value = _Resource(case.review or {})
        _write_manifest(case.earlier_rows)

        result = search_web(
            _state(),
            case.queries,
            max_output_size=case.max_output_size,
            **case.options,
        )

        assert result == case.expected
        if isinstance(result, SearchResults | SearchFailure):
            assert len(result.text.encode("utf-8")) <= case.max_output_size
        assert _manifest_rows() == case.expected_rows

    @pytest.mark.parametrize(
        "options",
        [{"max_output_size": 0}, {"max_output_size": 10_000, "snippet_chars": 3}],
        ids=["a budget below 1", "a snippet length with no room before the ellipsis"],
    )
    @patch("unique_sdk.WebSearch.search")
    def test_an_argument_it_cannot_honour_is_refused(
        self, mock_search: MagicMock, options: dict[str, int]
    ) -> None:
        with pytest.raises(ValueError):
            search_web(_state(), ["revenue"], **options)

        mock_search.assert_not_called()


def _crawl(results: list[dict[str, Any]]) -> _Resource:
    return _Resource({"crawler": "BasicCrawler", "results": results})


def _page(url: str, content: str | None = None) -> dict[str, Any]:
    return {"url": url, "content": content or f"page {url}", "error": None}


def _crawled(url: str, number: int, content: str | None = None) -> CrawledPage:
    return CrawledPage(
        url=url, number=number, title=None, content=content or f"page {url}", error=None
    )


_Pages = tuple[CrawledPage, ...]


def _showing(urls: frozenset[str]) -> Callable[[_Pages], ShownPages[_Pages]]:
    def show(pages: _Pages) -> ShownPages[_Pages]:
        return ShownPages(value=pages, urls=urls)

    return show


@dataclass(frozen=True)
class CrawlCase:
    results: list[dict[str, Any]]
    shown: frozenset[str]
    expected_pages: tuple[CrawledPage, ...]
    expected_rows: list[tuple[int, str]]
    earlier_rows: tuple[tuple[int, str], ...] = ()


CRAWL_CASES = {
    "only the pages shown are recorded": CrawlCase(
        results=[
            _page("a1"),
            _page("b2", content="URL: b2\n\nError: HTTP 403"),
            _page("c3"),
        ],
        shown=frozenset({"a1", "b2"}),
        expected_pages=(
            _crawled("a1", 1),
            CrawledPage(url="b2", number=2, title=None, content=None, error="HTTP 403"),
            _crawled("c3", 3),
        ),
        expected_rows=[(1, "a1"), (2, "b2")],
    ),
    "a URL a search numbered keeps its number and gets its crawled row": CrawlCase(
        results=[_page("b2"), _page("a1")],
        earlier_rows=((1, "a1"),),
        shown=frozenset({"a1", "b2"}),
        expected_pages=(_crawled("b2", 2), _crawled("a1", 1)),
        expected_rows=[(1, "a1"), (2, "b2"), (1, "a1")],
    ),
    "a URL the crawl returns twice is one page with one row": CrawlCase(
        results=[_page("a1"), _page("a1", content="another body")],
        shown=frozenset({"a1"}),
        expected_pages=(_crawled("a1", 1),),
        expected_rows=[(1, "a1")],
    ),
    "a lone surrogate in a page": CrawlCase(
        results=[_page("a1", content="page \ud800")],
        shown=frozenset({"a1"}),
        expected_pages=(_crawled("a1", 1, content="page \ufffd"),),
        expected_rows=[(1, "a1")],
    ),
}


class TestCrawlWeb:
    @pytest.mark.parametrize("case", CRAWL_CASES.values(), ids=CRAWL_CASES.keys())
    @patch("unique_sdk.WebCrawl.crawl")
    def test_show_sees_the_numbered_pages_and_only_those_it_shows_are_recorded(
        self, mock_crawl: MagicMock, case: CrawlCase
    ) -> None:
        mock_crawl.return_value = _crawl(case.results)
        _write_manifest(case.earlier_rows)

        result = crawl_web(
            _state(),
            [page["url"] for page in case.results],
            show=_showing(case.shown),
        )

        assert result == case.expected_pages
        assert _manifest_rows() == case.expected_rows

    @patch("unique_sdk.WebCrawl.crawl")
    def test_the_number_of_a_page_not_shown_is_free_for_the_next_call(
        self, mock_crawl: MagicMock
    ) -> None:
        mock_crawl.side_effect = [_crawl([_page("a1")]), _crawl([_page("b2")])]

        crawl_web(_state(), ["a1"], show=_showing(frozenset()))
        second = crawl_web(_state(), ["b2"], show=_showing(frozenset({"b2"})))

        assert second == (_crawled("b2", 1),)
        assert _manifest_rows() == [(1, "b2")]

    @pytest.mark.parametrize(
        "options",
        [
            {"urls": []},
            {"urls": ["a1"], "parallel": 0},
            {"urls": ["a1"], "crawler_config_raw": "garbage"},
            {"urls": ["a1"], "refs_log_path": Path("linked") / "web-refs.jsonl"},
        ],
        ids=[
            "no URLs",
            "parallel below 1",
            "an invalid crawler config",
            "an unsafe manifest path",
        ],
    )
    @patch("unique_sdk.WebCrawl.crawl")
    def test_a_failure_has_the_cli_text_and_shows_nothing(
        self, mock_crawl: MagicMock, options: dict[str, Any]
    ) -> None:
        mock_crawl.return_value = _crawl([_page("a1")])
        (Path.cwd() / "real").mkdir()
        (Path.cwd() / "linked").symlink_to(Path.cwd() / "real")
        show = MagicMock()

        result = crawl_web(_state(), show=show, **options)

        assert result == SearchFailure(cmd_web_crawl(_state(), **options))
        show.assert_not_called()
        assert _manifest_rows() == []

    @patch("unique_sdk.WebCrawl.crawl")
    def test_a_failed_request_has_the_cli_text(self, mock_crawl: MagicMock) -> None:
        mock_crawl.side_effect = unique_sdk.APIError("upstream failed")

        result = crawl_web(_state(), ["a1"], show=_showing(frozenset({"a1"})))

        assert result == SearchFailure(cmd_web_crawl(_state(), ["a1"]))
        assert result == SearchFailure("web-crawl: upstream failed")

    @patch("unique_sdk.WebCrawl.crawl")
    def test_a_call_in_the_same_turn_numbers_after_the_pages_another_is_showing(
        self, mock_crawl: MagicMock
    ) -> None:
        mock_crawl.side_effect = lambda **kwargs: _crawl(
            [_page(url) for url in kwargs["urls"]]
        )
        first_showing = threading.Event()
        second_showing = threading.Event()
        second: list[object] = []

        def show_first(pages: _Pages) -> ShownPages[_Pages]:
            first_showing.set()
            second_showing.wait(timeout=0.5)
            return ShownPages(value=pages, urls=frozenset({"a1"}))

        def show_second(pages: _Pages) -> ShownPages[_Pages]:
            second_showing.set()
            return ShownPages(value=pages, urls=frozenset({"b2"}))

        def crawl_second() -> None:
            first_showing.wait()
            second.append(crawl_web(_state(), ["b2"], show=show_second))

        thread = threading.Thread(target=crawl_second)
        thread.start()
        first = crawl_web(_state(), ["a1"], show=show_first)
        thread.join()

        assert (first, second) == ((_crawled("a1", 1),), [(_crawled("b2", 2),)])
        assert _manifest_rows() == [(1, "a1"), (2, "b2")]
