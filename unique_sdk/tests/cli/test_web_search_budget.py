"""The text ``unique-cli web-search search`` prints, and web search within an output budget."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

import unique_sdk
from unique_sdk.cli.commands.web_search import cmd_web_search, cmd_web_search_many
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
    return [
        (row["sourceNumber"], row["url"])
        for row in map(json.loads, manifest.read_text(encoding="utf-8").splitlines())
    ]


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
