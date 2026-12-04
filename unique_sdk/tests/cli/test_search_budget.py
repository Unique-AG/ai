"""The text ``unique-cli search`` prints, and knowledge-base search within a byte budget."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

import unique_sdk
from unique_sdk.cli.commands.search import (
    MAX_SEARCH_CALLS_PER_MINUTE,
    MAX_SEARCH_CALLS_PER_MINUTE_ENV,
    MAX_SEARCH_QUERIES,
    MULTI_QUERY_TOKEN_BUDGET_ENV,
    QueryFound,
    SearchFailure,
    SearchResults,
    ShownSource,
    cmd_search,
    cmd_search_many,
    search_knowledge_base,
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


def _result(content_id: str, text: str | None = None) -> MagicMock:
    result = MagicMock()
    result.id = content_id
    result.chunkId = f"chunk_{content_id}"
    result.text = f"text of {content_id}" if text is None else text
    result.order = 0
    result.key = f"{content_id}.pdf"
    result.url = None
    result.title = f"{content_id}.pdf"
    result.startPage = 1
    result.endPage = 1
    result.metadata = None
    result.createdAt = None
    result.updatedAt = None
    return result


def _search_by_query(
    ids_by_query: dict[str, list[str]],
    *,
    failing: frozenset[str] = frozenset(),
    texts: dict[str, str] | None = None,
) -> Callable[..., list[MagicMock]]:
    def _search(**kwargs: Any) -> list[MagicMock]:
        query = kwargs["searchString"]
        if query in failing:
            raise unique_sdk.APIError(f"upstream failed for {query}")
        return [
            _result(content_id, (texts or {}).get(content_id))
            for content_id in ids_by_query[query]
        ]

    return _search


def _block(number: int, content_id: str) -> str:
    return (
        f"<source{number}>\n"
        f"<|document|>{content_id}.pdf</|document|>\n"
        "<|page|>1</|page|>\n"
        f"<|info|>{content_id}</|info|>\n"
        f"text of {content_id}\n"
        f"</source{number}>"
    )


def _manifest_ids() -> list[str]:
    manifest = Path.cwd() / ".unique" / "kb-search-refs.jsonl"
    return [
        json.loads(line)["id"]
        for line in manifest.read_text(encoding="utf-8").splitlines()
    ]


@dataclass(frozen=True)
class CliCase:
    queries: list[str]
    ids_by_query: dict[str, list[str]]
    expected_text: str
    expected_rows: list[str]
    failing: frozenset[str] = frozenset()
    token_budget: str | None = None


CLI_CASES = {
    "one query": CliCase(
        queries=["revenue"],
        ids_by_query={"revenue": ["cont_r1", "cont_r2"]},
        expected_text=(
            "Found 2 result(s):\n\n"
            + _block(1, "cont_r1")
            + "\n\n"
            + _block(2, "cont_r2")
        ),
        expected_rows=["cont_r1", "cont_r2"],
    ),
    "several queries": CliCase(
        queries=["revenue", "margin"],
        ids_by_query={"revenue": ["cont_r1", "cont_r2"], "margin": ["cont_m1"]},
        expected_text=(
            "=== query 1/2 ===\nquery: 'revenue'\nFound 2 result(s):\n\n"
            + _block(1, "cont_r1")
            + "\n\n"
            + _block(2, "cont_r2")
            + "\n\n=== query 2/2 ===\nquery: 'margin'\nFound 1 result(s):\n\n"
            + _block(3, "cont_m1")
        ),
        expected_rows=["cont_r1", "cont_r2", "cont_m1"],
    ),
    "token budget reached": CliCase(
        queries=["revenue", "margin", "headcount"],
        ids_by_query={
            "revenue": ["cont_r1", "cont_r2"],
            "margin": ["cont_m1"],
            "headcount": ["cont_h1"],
        },
        token_budget="60",
        expected_text=(
            "Output budget of about 60 tokens reached: 2 lower-ranked result(s) "
            "left out. Use fewer or narrower queries, or a lower --limit, to see "
            "them.\n\n"
            "=== query 1/3 ===\nquery: 'revenue'\nFound 1 result(s):\n\n"
            + _block(1, "cont_r1")
            + "\n\n=== query 2/3 ===\nquery: 'margin'\nFound 1 result(s):\n\n"
            + _block(2, "cont_m1")
            + "\n\n=== query 3/3 ===\nquery: 'headcount'\n"
            "Results left out: output budget reached."
        ),
        expected_rows=["cont_r1", "cont_m1"],
    ),
    "a failed query": CliCase(
        queries=["revenue", "margin"],
        ids_by_query={"revenue": ["cont_r1"], "margin": []},
        failing=frozenset({"margin"}),
        expected_text=(
            "1 of 2 queries failed.\n\n"
            "=== query 1/2 ===\nquery: 'revenue'\nFound 1 result(s):\n\n"
            + _block(1, "cont_r1")
            + "\n\n=== query 2/2 ===\nquery: 'margin'\n"
            "ERROR: search: upstream failed for margin"
        ),
        expected_rows=["cont_r1"],
    ),
    "a chunk two queries found": CliCase(
        queries=["revenue", "growth"],
        ids_by_query={"revenue": ["cont_a", "cont_b"], "growth": ["cont_b", "cont_c"]},
        expected_text=(
            "=== query 1/2 ===\nquery: 'revenue'\nFound 2 result(s):\n\n"
            + _block(1, "cont_a")
            + "\n\n"
            + _block(2, "cont_b")
            + "\n\n=== query 2/2 ===\nquery: 'growth'\nFound 1 result(s):\n\n"
            + _block(3, "cont_c")
            + "\n\nAlso matched, shown in another block: [source2]"
        ),
        expected_rows=["cont_a", "cont_b", "cont_c"],
    ),
}


class TestCliText:
    @pytest.mark.parametrize("case", CLI_CASES.values(), ids=CLI_CASES.keys())
    @patch("unique_sdk.Search.create")
    def test_the_cli_text_is_unchanged(
        self, mock_search: MagicMock, case: CliCase, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        mock_search.side_effect = _search_by_query(
            case.ids_by_query, failing=case.failing
        )
        if case.token_budget is not None:
            monkeypatch.setenv(MULTI_QUERY_TOKEN_BUDGET_ENV, case.token_budget)

        if len(case.queries) == 1:
            text = cmd_search(_state(), case.queries[0])
        else:
            text = cmd_search_many(_state(), case.queries)

        assert text == case.expected_text
        assert _manifest_ids() == case.expected_rows


_SEVERAL_ADVICE = (
    "Search again with fewer or narrower queries to see more of each query's results."
)


@dataclass(frozen=True)
class BudgetCase:
    queries: list[str]
    ids_by_query: dict[str, list[str]]
    budget: int
    expected_text: str
    expected_sources: list[ShownSource]
    expected_left_out: list[int | None]
    failing: frozenset[str] = frozenset()
    texts: dict[str, str] | None = None
    earlier_rows: int = 0


BUDGET_CASES = {
    "one query over the budget, after an earlier search": BudgetCase(
        queries=["revenue"],
        ids_by_query={"revenue": ["cont_r1", "cont_r2", "cont_r3"]},
        budget=300,
        earlier_rows=1,
        expected_text=(
            "Output budget of 300 bytes reached: 2 lower-ranked result(s) left out. "
            "Search again with a narrower query to see others.\n\n"
            "Found 1 result(s):\n\n" + _block(2, "cont_r1")
        ),
        expected_sources=[ShownSource(2, "cont_r1.pdf", "cont_r1")],
        expected_left_out=[2],
    ),
    "several queries over the budget, one showing none": BudgetCase(
        queries=["revenue", "margin", "headcount"],
        ids_by_query={
            "revenue": ["cont_r1", "cont_r2"],
            "margin": ["cont_m1", "cont_m2"],
            "headcount": ["cont_h1"],
        },
        texts={"cont_h1": "h" * 2000},
        budget=1000,
        expected_text=(
            "Output budget of 1000 bytes reached: 3 lower-ranked result(s) left out. "
            f"{_SEVERAL_ADVICE}\n\n"
            "=== query 1/3 ===\nquery: 'revenue'\nFound 1 result(s):\n\n"
            + _block(1, "cont_r1")
            + "\n\n=== query 2/3 ===\nquery: 'margin'\nFound 1 result(s):\n\n"
            + _block(2, "cont_m1")
            + "\n\n=== query 3/3 ===\nquery: 'headcount'\n"
            "Results left out: output budget reached."
        ),
        expected_sources=[
            ShownSource(1, "cont_r1.pdf", "cont_r1"),
            ShownSource(2, "cont_m1.pdf", "cont_m1"),
        ],
        expected_left_out=[1, 1, 1],
    ),
    "a failed query among others": BudgetCase(
        queries=["revenue", "margin"],
        ids_by_query={"revenue": ["cont_r1", "cont_r2", "cont_r3"], "margin": []},
        failing=frozenset({"margin"}),
        budget=450,
        expected_text=(
            "1 of 2 queries failed.\n"
            "Output budget of 450 bytes reached: 2 lower-ranked result(s) left out. "
            f"{_SEVERAL_ADVICE}\n\n"
            "=== query 1/2 ===\nquery: 'revenue'\nFound 1 result(s):\n\n"
            + _block(1, "cont_r1")
            + "\n\n=== query 2/2 ===\nquery: 'margin'\n"
            "ERROR: search: upstream failed for margin"
        ),
        expected_sources=[ShownSource(1, "cont_r1.pdf", "cont_r1")],
        expected_left_out=[2, None],
    ),
    "everything fits": BudgetCase(
        queries=["revenue", "margin"],
        ids_by_query={"revenue": ["cont_r1", "cont_r2"], "margin": ["cont_m1"]},
        budget=100_000,
        expected_text=CLI_CASES["several queries"].expected_text,
        expected_sources=[
            ShownSource(1, "cont_r1.pdf", "cont_r1"),
            ShownSource(2, "cont_r2.pdf", "cont_r2"),
            ShownSource(3, "cont_m1.pdf", "cont_m1"),
        ],
        expected_left_out=[0, 0],
    ),
}


def _write_earlier_rows(count: int) -> None:
    manifest = Path.cwd() / ".unique" / "kb-search-refs.jsonl"
    manifest.parent.mkdir()
    manifest.write_text('{"id": "cont_earlier"}\n' * count, encoding="utf-8")


def _left_out_per_query(result: SearchResults) -> list[int | None]:
    return [
        query.left_out if isinstance(query, QueryFound) else None
        for query in result.queries
    ]


class TestByteBudget:
    @pytest.mark.parametrize("case", BUDGET_CASES.values(), ids=BUDGET_CASES.keys())
    @patch("unique_sdk.Search.create")
    def test_the_text_fits_the_byte_budget(
        self, mock_search: MagicMock, case: BudgetCase
    ) -> None:
        mock_search.side_effect = _search_by_query(
            case.ids_by_query, failing=case.failing, texts=case.texts
        )
        if case.earlier_rows:
            _write_earlier_rows(case.earlier_rows)

        result = search_knowledge_base(
            _state(), case.queries, max_output_bytes=case.budget
        )

        assert isinstance(result, SearchResults)
        assert result.text == case.expected_text
        assert len(result.text.encode("utf-8")) <= case.budget
        assert list(result.sources) == case.expected_sources
        assert _manifest_ids()[case.earlier_rows :] == [
            source.content_id for source in case.expected_sources
        ]
        assert _left_out_per_query(result) == case.expected_left_out
        assert result.left_out == sum(
            count for count in case.expected_left_out if count is not None
        )

    @patch("unique_sdk.Search.create")
    def test_the_top_result_over_the_budget_is_cut(
        self, mock_search: MagicMock
    ) -> None:
        whole = "é" * 300
        mock_search.side_effect = _search_by_query(
            {"revenue": ["cont_r1"], "margin": ["cont_m1"]},
            texts={"cont_r1": whole},
        )

        result = search_knowledge_base(
            _state(), ["revenue", "margin"], max_output_bytes=700
        )

        assert isinstance(result, SearchResults)
        assert len(result.text.encode("utf-8")) <= 700
        head = (
            "<source1>\n<|document|>cont_r1.pdf</|document|>\n"
            "<|page|>1</|page|>\n<|info|>cont_r1</|info|>\n"
        )
        block = result.text[result.text.index(head) : result.text.index("</source1>")]
        cut, _, note = block[len(head) :].rstrip("\n").rpartition("\n")
        not_shown = int(note.removeprefix("[").split(" ", 1)[0])
        assert cut and whole.startswith(cut)
        assert note == (
            f"[{not_shown} of this result's 600 bytes not shown: "
            "output budget reached.]"
        )
        assert len(cut.encode("utf-8")) + not_shown == 600
        assert _left_out_per_query(result) == [0, 1]
        manifest = Path.cwd() / ".unique" / "kb-search-refs.jsonl"
        rows = [json.loads(line) for line in manifest.read_text().splitlines()]
        assert [row["text"] for row in rows] == [whole]


def _deny_the_folder(state: ShellState) -> dict[str, Any]:
    state.workspace_scope_ids = ["scope_company"]
    return {"folder": "/Excluded"}


def _fill_the_rate_window(state: ShellState) -> dict[str, Any]:
    (Path.cwd() / ".unique").mkdir()
    (Path.cwd() / ".unique" / "kb-search-calls.jsonl").write_text(
        '{"at": 1000.0}\n', encoding="utf-8"
    )
    return {}


def _link_the_manifest_folder(state: ShellState) -> dict[str, Any]:
    elsewhere = Path.cwd() / "elsewhere"
    elsewhere.mkdir()
    (Path.cwd() / ".unique").symlink_to(elsewhere, target_is_directory=True)
    return {}


def _nothing(state: ShellState) -> dict[str, Any]:
    return {}


@dataclass(frozen=True)
class FailureCase:
    queries: list[str]
    arrange: Callable[[ShellState], dict[str, Any]] = _nothing
    failing: frozenset[str] = frozenset()
    calls_per_minute: int = MAX_SEARCH_CALLS_PER_MINUTE


FAILURE_CASES = {
    "too many queries": FailureCase(
        queries=[f"q{index}" for index in range(MAX_SEARCH_QUERIES + 1)]
    ),
    "a folder outside the scope": FailureCase(
        queries=["revenue"], arrange=_deny_the_folder
    ),
    "a full rate window": FailureCase(
        queries=["revenue", "margin"],
        arrange=_fill_the_rate_window,
        calls_per_minute=1,
    ),
    "an unsafe manifest folder": FailureCase(
        queries=["revenue"], arrange=_link_the_manifest_folder
    ),
    "every query failed": FailureCase(
        queries=["revenue", "margin"], failing=frozenset({"revenue", "margin"})
    ),
    "the one query failed": FailureCase(
        queries=["revenue"], failing=frozenset({"revenue"})
    ),
}


class TestNothingShown:
    @pytest.mark.parametrize("case", FAILURE_CASES.values(), ids=FAILURE_CASES.keys())
    @patch("unique_sdk.Folder.get_folder_path")
    @patch("unique_sdk.cli.commands.search._resolve_folder_to_scope_id")
    @patch("unique_sdk.Search.create")
    def test_nothing_shown_is_a_failure(
        self,
        mock_search: MagicMock,
        mock_resolve: MagicMock,
        mock_folder_path: MagicMock,
        case: FailureCase,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        mock_search.side_effect = _search_by_query(
            {"revenue": ["cont_r1"], "margin": ["cont_m1"]}, failing=case.failing
        )
        mock_resolve.return_value = "scope_excluded"
        mock_folder_path.side_effect = lambda **kwargs: {
            "folderPath": {"scope_company": "/Company"}.get(
                kwargs["scope_id"], "/Excluded"
            )
        }
        monkeypatch.setattr("unique_sdk.cli.commands.search.time.time", lambda: 1010.0)
        monkeypatch.setenv(MAX_SEARCH_CALLS_PER_MINUTE_ENV, str(case.calls_per_minute))
        state = _state()
        options = case.arrange(state)

        if len(case.queries) == 1:
            cli_text = cmd_search(state, case.queries[0], **options)
        else:
            cli_text = cmd_search_many(state, case.queries, **options)
        result = search_knowledge_base(
            state, case.queries, max_output_bytes=100_000, **options
        )

        assert result == SearchFailure(cli_text)
        assert not list(Path.cwd().rglob("kb-search-refs.jsonl"))
