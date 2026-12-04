"""The text ``unique-cli search`` prints, and knowledge-base search within a byte budget."""

from __future__ import annotations

import errno
import json
import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

import unique_sdk
from unique_sdk.cli.commands.search import (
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
    utf8_size,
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


def _result(
    content_id: str, text: str | None = None, title: str | None = None
) -> MagicMock:
    result = MagicMock()
    result.id = content_id
    result.chunkId = f"chunk_{content_id}"
    result.text = f"text of {content_id}" if text is None else text
    result.order = 0
    result.key = f"{content_id}.pdf"
    result.url = None
    result.title = f"{content_id}.pdf" if title is None else title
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
    titles: dict[str, str] | None = None,
    error: str = "upstream failed for {query}",
) -> Callable[..., list[MagicMock]]:
    def _search(**kwargs: Any) -> list[MagicMock]:
        query = kwargs["searchString"]
        if query in failing:
            raise unique_sdk.APIError(error.format(query=query))
        return [
            _result(
                content_id,
                (texts or {}).get(content_id),
                (titles or {}).get(content_id),
            )
            for content_id in ids_by_query[query]
        ]

    return _search


def _block(number: int, content_id: str, text: str | None = None) -> str:
    return (
        f"<source{number}>\n"
        f"<|document|>{content_id}.pdf</|document|>\n"
        "<|page|>1</|page|>\n"
        f"<|info|>{content_id}</|info|>\n"
        f"{f'text of {content_id}' if text is None else text}\n"
        f"</source{number}>"
    )


def _manifest_rows() -> list[dict[str, Any]]:
    manifest = Path.cwd() / ".unique" / "kb-search-refs.jsonl"
    if not manifest.exists():
        return []
    return [
        json.loads(line)
        for line in manifest.read_text(encoding="utf-8").split("\n")
        if line
    ]


def _manifest_ids() -> list[str]:
    return [row["id"] for row in _manifest_rows()]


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
    "a token budget below every result": CliCase(
        queries=["revenue", "margin"],
        ids_by_query={"revenue": ["cont_r1"], "margin": ["cont_m1"]},
        token_budget="1",
        expected_text=(
            "Output budget of about 1 tokens reached: 2 lower-ranked result(s) "
            "left out. Use fewer or narrower queries, or a lower --limit, to see "
            "them.\n\n"
            "=== query 1/2 ===\nquery: 'revenue'\n"
            "Results left out: output budget reached.\n\n"
            "=== query 2/2 ===\nquery: 'margin'\n"
            "Results left out: output budget reached."
        ),
        expected_rows=[],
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
        assert (Path.cwd() / ".unique").exists() == bool(case.expected_rows)


_ONE_ADVICE = "Search again with a narrower query to see others."
_SEVERAL_ADVICE = (
    "Search again with fewer or narrower queries to see more of each query's results."
)
_QUOTED = 'say "yes"\n' * 12


def _escaped_size(text: str) -> int:
    content = [{"type": "text", "text": text}]
    return len(json.dumps(content, separators=(",", ":"), ensure_ascii=False).encode())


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
    titles: dict[str, str] | None = None
    error: str = "upstream failed for {query}"
    earlier_rows: int = 0
    output_size: Callable[[str], int] = utf8_size


BUDGET_CASES = {
    "one query over the budget, after an earlier search": BudgetCase(
        queries=["revenue"],
        ids_by_query={"revenue": ["cont_r1", "cont_r2", "cont_r3"]},
        budget=300,
        earlier_rows=1,
        expected_text=(
            "Output budget reached: 2 lower-ranked result(s) left out. "
            f"{_ONE_ADVICE}\n\n"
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
            "Output budget reached: 3 result(s) left out, none shown for 1 query(s). "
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
            "Output budget reached: 2 lower-ranked result(s) left out. "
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
    "a longer prefix that moves a shared chunk is past the first that does not fit": (
        BudgetCase(
            queries=["q1", "q2"],
            ids_by_query={
                "q1": ["cont_a", "cont_c", "cont_b", "cont_d"],
                "q2": ["cont_b", "cont_a"],
            },
            texts={"cont_d": "d" * 200},
            budget=630,
            expected_text=(
                "Output budget reached: 3 lower-ranked result(s) left out. "
                f"{_SEVERAL_ADVICE}\n\n"
                "=== query 1/2 ===\nquery: 'q1'\nFound 2 result(s):\n\n"
                + _block(1, "cont_a")
                + "\n\n"
                + _block(2, "cont_c")
                + "\n\n=== query 2/2 ===\nquery: 'q2'\nFound 1 result(s):\n\n"
                + _block(3, "cont_b")
            ),
            expected_sources=[
                ShownSource(1, "cont_a.pdf", "cont_a"),
                ShownSource(2, "cont_c.pdf", "cont_c"),
                ShownSource(3, "cont_b.pdf", "cont_b"),
            ],
            expected_left_out=[2, 1],
        )
    ),
    "a size that counts the text JSON-escaped": BudgetCase(
        queries=["revenue"],
        ids_by_query={"revenue": ["cont_r1", "cont_r2"]},
        texts={"cont_r1": _QUOTED, "cont_r2": _QUOTED},
        budget=470,
        output_size=_escaped_size,
        expected_text=(
            "Output budget reached: 1 lower-ranked result(s) left out. "
            f"{_ONE_ADVICE}\n\n"
            "Found 1 result(s):\n\n" + _block(1, "cont_r1", _QUOTED.strip())
        ),
        expected_sources=[ShownSource(1, "cont_r1.pdf", "cont_r1")],
        expected_left_out=[1],
    ),
    "a long query and a long error are previewed": BudgetCase(
        queries=["q" * 300, "margin"],
        ids_by_query={"q" * 300: ["cont_r1"]},
        failing=frozenset({"margin"}),
        error="x" * 300,
        budget=100_000,
        expected_text=(
            "1 of 2 queries failed.\n\n"
            f"=== query 1/2 ===\nquery: '{'q' * 197}...'\nFound 1 result(s):\n\n"
            + _block(1, "cont_r1")
            + f"\n\n=== query 2/2 ===\nquery: 'margin'\nERROR: search: {'x' * 189}..."
        ),
        expected_sources=[ShownSource(1, "cont_r1.pdf", "cont_r1")],
        expected_left_out=[0, None],
    ),
    "an empty top result too big to show": BudgetCase(
        queries=["revenue"],
        ids_by_query={"revenue": ["cont_r1"]},
        texts={"cont_r1": ""},
        titles={"cont_r1": "T" * 300},
        budget=150,
        expected_text=(
            "No result fits in the output budget: 1 result(s) left out.\n\n"
            "Results left out: output budget reached."
        ),
        expected_sources=[],
        expected_left_out=[1],
    ),
    "a budget below the text that shows nothing": BudgetCase(
        queries=["revenue"],
        ids_by_query={"revenue": ["cont_r1"]},
        budget=70,
        expected_text="No result fits in the output budget: 1 result(s) left out.",
        expected_sources=[],
        expected_left_out=[1],
    ),
}


def _write_earlier_rows(count: int) -> None:
    manifest = Path.cwd() / ".unique" / "kb-search-refs.jsonl"
    manifest.parent.mkdir()
    row = {"id": "cont_earlier", "text": "one\u2028two"}
    manifest.write_text(
        (json.dumps(row, ensure_ascii=False) + "\n") * count, encoding="utf-8"
    )


def _left_out_per_query(result: SearchResults[ShownSource]) -> list[int | None]:
    return [
        query.left_out if isinstance(query, QueryFound) else None
        for query in result.queries
    ]


class TestBudget:
    @pytest.mark.parametrize("case", BUDGET_CASES.values(), ids=BUDGET_CASES.keys())
    @patch("unique_sdk.Search.create")
    def test_the_text_fits_the_budget(
        self, mock_search: MagicMock, case: BudgetCase
    ) -> None:
        mock_search.side_effect = _search_by_query(
            case.ids_by_query,
            failing=case.failing,
            texts=case.texts,
            titles=case.titles,
            error=case.error,
        )
        if case.earlier_rows:
            _write_earlier_rows(case.earlier_rows)

        result = search_knowledge_base(
            _state(),
            case.queries,
            max_output_size=case.budget,
            output_size=case.output_size,
        )

        assert isinstance(result, SearchResults)
        assert result.text == case.expected_text
        assert case.output_size(result.text) <= case.budget
        assert list(result.sources) == case.expected_sources
        assert _manifest_ids()[case.earlier_rows :] == [
            source.content_id for source in case.expected_sources
        ]
        assert _left_out_per_query(result) == case.expected_left_out

    def test_a_budget_below_one_is_refused(self) -> None:
        with pytest.raises(ValueError, match="max_output_size must be at least 1"):
            search_knowledge_base(_state(), ["revenue"], max_output_size=0)


def _read_cont(source: ShownSource) -> str:
    return f"Read all of it with `unique-cli read {source.content_id}`."


def _cut_block(number: int, content_id: str, shown: str, note: str) -> str:
    return _block(number, content_id, f"{shown}\n{note}")


@dataclass(frozen=True)
class CutCase:
    ids_by_query: dict[str, list[str]]
    texts: dict[str, str]
    budget: int
    expected_text: str
    expected_left_out: list[int]
    read_rest: Callable[[ShownSource], str] | None = None
    output_size: Callable[[str], int] = utf8_size


def _a_zero_costs_ten(text: str) -> int:
    return len(text) + 9 * text.count("0")


CUT_CASES = {
    "multi-byte text, the other query showing none": CutCase(
        ids_by_query={"revenue": ["cont_r1"], "margin": ["cont_m1"]},
        texts={"cont_r1": "é" * 300},
        budget=700,
        expected_text=(
            "Output budget reached: 1 result(s) left out, none shown for 1 query(s). "
            f"{_SEVERAL_ADVICE}\n\n"
            "=== query 1/2 ===\nquery: 'revenue'\nFound 1 result(s):\n\n"
            + _cut_block(
                1,
                "cont_r1",
                "é" * 119,
                "[The rest of this result's 600 bytes is not shown: output budget reached.]",
            )
            + "\n\n=== query 2/2 ===\nquery: 'margin'\n"
            "Results left out: output budget reached."
        ),
        expected_left_out=[0, 1],
    ),
    "a measure that charges a digit more than a letter": CutCase(
        ids_by_query={"revenue": ["cont_r1"]},
        texts={"cont_r1": "x" * 1001},
        budget=226,
        output_size=_a_zero_costs_ten,
        expected_text=(
            "Found 1 result(s):\n\n"
            + _cut_block(
                1,
                "cont_r1",
                "x" * 10,
                "[The rest of this result's 1001 bytes is not shown: output budget reached.]",
            )
        ),
        expected_left_out=[0],
    ),
    "a way to read the rest": CutCase(
        ids_by_query={"revenue": ["cont_r1"]},
        texts={"cont_r1": "x" * 500},
        budget=300,
        read_rest=_read_cont,
        expected_text=(
            "Found 1 result(s):\n\n"
            + _cut_block(
                1,
                "cont_r1",
                "x" * 56,
                "[The rest of this result's 500 bytes is not shown: output budget reached. "
                "Read all of it with `unique-cli read cont_r1`.]",
            )
        ),
        expected_left_out=[0],
    ),
    "a chunk two queries found": CutCase(
        ids_by_query={"a": ["cont_c1"], "b": ["cont_c1"]},
        texts={"cont_c1": "c" * 600},
        budget=400,
        expected_text=(
            "=== query 1/2 ===\nquery: 'a'\nFound 1 result(s):\n\n"
            + _cut_block(
                1,
                "cont_c1",
                "c" * 96,
                "[The rest of this result's 600 bytes is not shown: output budget reached.]",
            )
            + "\n\n=== query 2/2 ===\nquery: 'b'\n"
            "Also matched, shown in another block: [source1]"
        ),
        expected_left_out=[0, 0],
    ),
}


class TestTopResultCut:
    @pytest.mark.parametrize("case", CUT_CASES.values(), ids=CUT_CASES.keys())
    @patch("unique_sdk.Search.create")
    def test_the_top_result_over_the_budget_is_cut_to_its_longest_start(
        self, mock_search: MagicMock, case: CutCase
    ) -> None:
        mock_search.side_effect = _search_by_query(case.ids_by_query, texts=case.texts)

        result = search_knowledge_base(
            _state(),
            list(case.ids_by_query),
            max_output_size=case.budget,
            output_size=case.output_size,
            read_rest=case.read_rest,
        )

        assert isinstance(result, SearchResults)
        assert result.text == case.expected_text
        assert case.output_size(result.text) == case.budget
        assert _left_out_per_query(result) == case.expected_left_out
        top = next(iter(case.texts))
        assert [(row["id"], row["text"]) for row in _manifest_rows()] == [
            (top, case.texts[top])
        ]


def _deny_the_folder(state: ShellState, monkeypatch: pytest.MonkeyPatch) -> None:
    state.workspace_scope_ids = ["scope_company"]


def _fill_the_rate_window(state: ShellState, monkeypatch: pytest.MonkeyPatch) -> None:
    (Path.cwd() / ".unique").mkdir()
    (Path.cwd() / ".unique" / "kb-search-calls.jsonl").write_text(
        '{"at": 1000.0}\n', encoding="utf-8"
    )
    monkeypatch.setenv(MAX_SEARCH_CALLS_PER_MINUTE_ENV, "1")


def _link_the_manifest_folder(
    state: ShellState, monkeypatch: pytest.MonkeyPatch
) -> None:
    elsewhere = Path.cwd() / "elsewhere"
    elsewhere.mkdir()
    (Path.cwd() / ".unique").symlink_to(elsewhere, target_is_directory=True)


def _fail_the_rows_write(state: ShellState, monkeypatch: pytest.MonkeyPatch) -> None:
    _write_earlier_rows(1)
    write = os.write

    def _half_then_fail(fd: int, data: bytes | memoryview) -> int:
        if b"cont_r1" not in bytes(data):
            return write(fd, data)
        write(fd, bytes(data)[: len(data) // 2])
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(os, "write", _half_then_fail)


def _fail_the_rows_write_and_its_undo(
    state: ShellState, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_earlier_rows(1)
    write = os.write

    def _fail_the_rows(fd: int, data: bytes | memoryview) -> int:
        if b"cont_r1" not in bytes(data):
            return write(fd, data)
        raise OSError(errno.ENOSPC, "No space left on device")

    def _fail(fd: int, length: int) -> None:
        raise OSError(errno.EIO, "Input/output error")

    monkeypatch.setattr(os, "write", _fail_the_rows)
    monkeypatch.setattr(os, "ftruncate", _fail)


def _nothing(state: ShellState, monkeypatch: pytest.MonkeyPatch) -> None:
    return None


@dataclass(frozen=True)
class FailureCase:
    queries: list[str]
    expected_text: Callable[[], str]
    arrange: Callable[[ShellState, pytest.MonkeyPatch], None] = _nothing
    failing: frozenset[str] = frozenset()
    options: dict[str, Any] | None = None
    budget: int = 100_000
    earlier_rows: list[str] | None = None


def _manifest_folder() -> Path:
    return Path.cwd() / ".unique"


FAILURE_CASES = {
    "no queries": FailureCase(
        queries=[], expected_text=lambda: "search: no queries provided."
    ),
    "too many queries": FailureCase(
        queries=[f"q{index}" for index in range(MAX_SEARCH_QUERIES + 1)],
        expected_text=lambda: (
            "search: too many queries (9); the limit is 8 per call. "
            "Split them across several calls."
        ),
    ),
    "a folder outside the scope": FailureCase(
        queries=["revenue"],
        arrange=_deny_the_folder,
        options={"folder": "/Excluded"},
        expected_text=lambda: (
            "search: permission denied: /Excluded is outside your task scope "
            "(folders: /Company)."
        ),
    ),
    "a full rate window": FailureCase(
        queries=["revenue", "margin"],
        arrange=_fill_the_rate_window,
        expected_text=lambda: (
            "search: 1 searches in the last minute is the limit. Wait 51 s before "
            "searching again, or answer with the sources you already have."
        ),
    ),
    "an unsafe manifest folder": FailureCase(
        queries=["revenue"],
        arrange=_link_the_manifest_folder,
        expected_text=lambda: (
            f"search: refusing unsafe refs log directory: {_manifest_folder()}"
        ),
    ),
    "every query failed": FailureCase(
        queries=["revenue", "margin"],
        failing=frozenset({"revenue", "margin"}),
        expected_text=lambda: (
            "search: all 2 queries failed.\n\n"
            "=== query 1/2 ===\nquery: 'revenue'\n"
            "ERROR: search: upstream failed for revenue\n\n"
            "=== query 2/2 ===\nquery: 'margin'\n"
            "ERROR: search: upstream failed for margin"
        ),
    ),
    "the one query failed": FailureCase(
        queries=["revenue"],
        failing=frozenset({"revenue"}),
        expected_text=lambda: "search: upstream failed for revenue",
    ),
    "a failure text over the budget": FailureCase(
        queries=["revenue", "margin"],
        failing=frozenset({"revenue", "margin"}),
        budget=60,
        expected_text=lambda: "search: all 2 queries failed.",
    ),
    "a failed write of the rows": FailureCase(
        queries=["revenue"],
        arrange=_fail_the_rows_write,
        earlier_rows=["cont_earlier"],
        expected_text=lambda: (
            "search: failed to write refs log: "
            f"{_manifest_folder() / 'kb-search-refs.jsonl'}"
        ),
    ),
    "a failed write that cannot be undone": FailureCase(
        queries=["revenue"],
        arrange=_fail_the_rows_write_and_its_undo,
        earlier_rows=["cont_earlier"],
        expected_text=lambda: (
            "search: failed to write refs log, and to remove the part written, so it "
            f"may need repair: {_manifest_folder() / 'kb-search-refs.jsonl'}"
        ),
    ),
}


class TestNothingShown:
    @pytest.mark.parametrize("case", FAILURE_CASES.values(), ids=FAILURE_CASES.keys())
    @patch("unique_sdk.Folder.get_folder_path")
    @patch("unique_sdk.cli.commands.search._resolve_folder_to_scope_id")
    @patch("unique_sdk.Search.create")
    def test_nothing_shown_is_a_failure_with_no_row(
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
        state = _state()
        case.arrange(state, monkeypatch)

        result = search_knowledge_base(
            state, case.queries, max_output_size=case.budget, **(case.options or {})
        )

        assert result == SearchFailure(case.expected_text())
        assert _manifest_ids() == (case.earlier_rows or [])
