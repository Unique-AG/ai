"""Tests for ``find``: locate files by name with one call (UN-32275)."""

from __future__ import annotations

import json
import re
import threading
import time
import unicodedata
from collections.abc import Iterator
from typing import Any
from unittest.mock import patch

import pytest
from click.testing import CliRunner

import unique_sdk
from unique_sdk.cli.cli import main
from unique_sdk.cli.commands import find as find_module
from unique_sdk.cli.commands.find import FIND_DEFAULT_LIMIT, cmd_find
from unique_sdk.cli.commands.ls_tree import TREE_MAX_OUTPUT_BYTES
from unique_sdk.cli.config import Config
from unique_sdk.cli.shell import UniqueShell
from unique_sdk.cli.state import ShellState

pytestmark = pytest.mark.ai

PATHS = {
    "scope_r": "/Reports",
    "scope_a": "/Reports/A",
    "scope_x": "/Other",
}
CHAINS = {
    "scope_r": "scope_r",
    "scope_a": "scope_r/scope_a",
    "scope_x": "scope_x",
}


def _file(title: str, owner: str, index: int = 0) -> dict[str, Any]:
    return {
        "id": f"cont_{index}_{title.lower().replace(' ', '_')}",
        "key": f"{title}.pdf",
        "title": f"{title}.pdf",
        "ownerId": owner,
        "metadata": {"folderIdPath": f"uniquepathid://{CHAINS[owner]}"},
    }


def _leaves(node: dict[str, Any]) -> Iterator[dict[str, Any]]:
    for key in ("and", "or"):
        if key in node:
            for child in node[key]:
                yield from _leaves(child)
            return
    yield node


def _matches(row: dict[str, Any], node: dict[str, Any]) -> bool:
    if "and" in node:
        return all(_matches(row, child) for child in node["and"])
    if "or" in node:
        return any(_matches(row, child) for child in node["or"])
    field = node["path"][0]
    if node["operator"] == "in":
        return row["id"] in node["value"]
    if field == "folderIdPath":
        return node["value"] in (row["metadata"] or {}).get("folderIdPath", "")
    return re.search(node["value"], str(row.get(field, ""))) is not None


class FakeApi:
    def __init__(self, files: list[dict[str, Any]]) -> None:
        self.files = files
        self.filters: list[dict[str, Any]] = []
        self.takes: list[int] = []
        self.denied_infos: set[str] = set()

    def content_infos(self, **params: Any) -> dict[str, Any]:
        flt = params["metadataFilter"]
        self.filters.append(flt)
        self.takes.append(params["take"])
        rows = [r for r in self.files if _matches(r, flt)]
        skip = params.get("skip", 0)
        return {
            "contentInfos": rows[skip : skip + params["take"]],
            "totalCount": len(rows),
        }

    def content_info(self, **params: Any) -> dict[str, Any]:
        if params["contentId"] in self.denied_infos:
            raise unique_sdk.UniqueError("denied")
        for row in self.files:
            if row["id"] == params["contentId"]:
                return {"contentInfo": [row]}
        return {"contentInfo": []}

    @staticmethod
    def folder_path(**params: Any) -> dict[str, Any]:
        return {"folderPath": PATHS.get(params["scope_id"], "")}

    @staticmethod
    def folder_info(**params: Any) -> dict[str, Any]:
        for scope_id, path in PATHS.items():
            if path == params.get("folderPath") or scope_id == params.get("scopeId"):
                return {"id": scope_id, "name": path.rsplit("/", 1)[-1]}
        raise unique_sdk.UniqueError("not found")


FILES = [
    _file("Annual Report 2024", "scope_a", 1),
    _file("annual budget", "scope_r", 2),
    _file("Secret Annual Plan", "scope_x", 3),
    _file("notes (draft) v1.2", "scope_r", 4),
]


@pytest.fixture
def api() -> Iterator[FakeApi]:
    fake = FakeApi(list(FILES))
    with (
        patch("unique_sdk.Content.get_infos", side_effect=fake.content_infos),
        patch("unique_sdk.Content.get_info", side_effect=fake.content_info),
        patch("unique_sdk.Folder.get_folder_path", side_effect=fake.folder_path),
        patch("unique_sdk.Folder.get_info", side_effect=fake.folder_info),
    ):
        yield fake


def _state() -> ShellState:
    state = ShellState(
        Config(
            user_id="u1",
            company_id="c1",
            api_key="key",
            app_id="app",
            api_base="https://example.com",
        )
    )
    state._chat_file_content_ids_cache = set()
    return state


def test_find_matches_words_in_any_order_ignoring_case(api: FakeApi) -> None:
    """One call returns files whose name holds every word, any case."""
    out = cmd_find(_state(), "REPORT annual")
    assert "Annual Report 2024.pdf" in out
    assert "/Reports/A" in out
    assert "annual budget" not in out
    assert "cont_1_annual_report_2024" in out


def test_find_escapes_regex_characters_in_the_query(api: FakeApi) -> None:
    """Characters such as ( and . are matched literally."""
    out = cmd_find(_state(), "(draft) v1.2")
    assert "notes (draft) v1.2.pdf" in out
    sent = json.dumps(api.filters[0])
    assert "\\\\(" in sent and "\\\\." in sent


def test_find_without_scope_searches_everywhere(api: FakeApi) -> None:
    """With no task scope the search covers the whole knowledge base."""
    out = cmd_find(_state(), "annual")
    assert "Secret Annual Plan.pdf" in out
    assert "Annual Report 2024.pdf" in out and "annual budget.pdf" in out


def test_find_leaves_out_files_attached_to_a_chat(api: FakeApi) -> None:
    """Chat files are not listed and do not use up a page of results."""
    attached = {
        "key": "annual upload.pdf",
        "title": "annual upload.pdf",
        "ownerId": "chat_1",
        "metadata": None,
    }
    api.files = [{**attached, "id": f"cont_chat_{i}"} for i in range(5)] + FILES
    out = cmd_find(_state(), "annual", limit=3)
    assert "cont_chat_" not in out
    assert "Annual Report 2024.pdf" in out and "Secret Annual Plan.pdf" in out
    assert "rows 1-3 of 3 read" in out


def test_find_folder_option_limits_the_search_to_that_subtree(api: FakeApi) -> None:
    """--folder restricts results to that folder and below."""
    out = cmd_find(_state(), "annual", folder="/Reports")
    assert "Annual Report 2024.pdf" in out
    assert "annual budget.pdf" in out
    assert "Secret" not in out


def test_find_never_shows_a_file_outside_the_task_scope(api: FakeApi) -> None:
    """A file ls would hide is never shown, even when the server returns it."""
    state = _state()
    state.workspace_scope_ids = ["scope_r"]
    state._workspace_scope_paths = ["/Reports"]
    real = api.content_infos

    def ignore_folder_filter(**params: Any) -> dict[str, Any]:
        flt = params["metadataFilter"]
        loose = flt["and"][0] if "and" in flt and "or" in flt["and"][0] else flt
        return real(**{**params, "metadataFilter": loose})

    with patch("unique_sdk.Content.get_infos", side_effect=ignore_folder_filter):
        out = cmd_find(state, "annual")
    assert "Secret Annual Plan" not in out
    assert "/Other" not in out
    assert "cont_3_" not in out
    assert "Annual Report 2024.pdf" in out
    assert "hidden" not in out


def test_find_scope_sends_the_scope_folders_to_the_server(api: FakeApi) -> None:
    """Under a scope the server filter is narrowed to the scope folders."""
    state = _state()
    state.workspace_scope_ids = ["scope_r"]
    state._workspace_scope_paths = ["/Reports"]
    cmd_find(state, "annual")
    sent = json.dumps(api.filters[0])
    assert "scope_r" in sent and "scope_x" not in sent


def test_find_looks_up_each_folder_path_once_under_a_folder_scope(
    api: FakeApi,
) -> None:
    """25 hits in 25 folders cost one path request each, plus one for the scope."""
    paths = {"scope_r": "/Reports"} | {
        f"scope_{i}": f"/Reports/F{i}" for i in range(25)
    }
    api.files = [
        {
            **_file(f"annual {i}", "scope_r", i),
            "ownerId": f"scope_{i}",
        }
        for i in range(25)
    ]
    state = _state()
    state.workspace_scope_ids = ["scope_r"]
    with patch(
        "unique_sdk.Folder.get_folder_path",
        side_effect=lambda **params: {"folderPath": paths[params["scope_id"]]},
    ) as lookups:
        out = cmd_find(state, "annual")
    assert "25 file(s) shown" in out
    assert lookups.call_count == 26


@pytest.mark.parametrize("path", ["", "Other", "/Reports-old", "/Other"])
def test_find_hides_a_hit_whose_folder_path_is_not_in_the_scope(
    api: FakeApi, path: str
) -> None:
    """A folder without a path, or with one outside the scope, is not shown."""
    api.files = [{**_file("annual", "scope_r", 1), "ownerId": "scope_z"}]
    state = _state()
    state.workspace_scope_ids = ["scope_r"]
    state._scope_id, state._path = "scope_r", "/Reports"
    with patch(
        "unique_sdk.Folder.get_folder_path",
        side_effect=lambda **params: {
            "folderPath": "/Reports" if params["scope_id"] == "scope_r" else path
        },
    ):
        assert "annual.pdf" not in cmd_find(state, "annual")


def test_find_refuses_a_folder_path_that_resolves_to_an_ancestor(api: FakeApi) -> None:
    """A path the server answers with an ancestor folder is refused before any search."""
    with patch(
        "unique_sdk.Folder.get_info", return_value={"id": "scope_r", "name": "Reports"}
    ):
        out = cmd_find(_state(), "annual", folder="/Reports/A/Deeper")
    assert out == "find: cannot search /Reports/A/Deeper: resolved to /Reports instead"
    assert find_module.is_find_error_output(out)
    assert api.filters == []


def test_find_folder_outside_scope_is_denied_like_ls(api: FakeApi) -> None:
    """--folder outside the task scope fails with permission denied."""
    state = _state()
    state.workspace_scope_ids = ["scope_r"]
    state._workspace_scope_paths = ["/Reports"]
    out = cmd_find(state, "annual", folder="/Other")
    assert out.startswith("find: permission denied")
    assert api.filters == []


def test_find_metadata_filter_scope_hides_files_the_filter_excludes(
    api: FakeApi,
) -> None:
    """A per-message filter hides files it excludes, as ls does."""
    state = _state()
    state.workspace_metadata_filter = {
        "and": [
            {
                "path": ["folderIdPath"],
                "operator": "contains",
                "value": "scope_r",
            },
            {
                "path": ["contentId"],
                "operator": "in",
                "value": ["cont_1_annual_report_2024"],
            },
        ]
    }
    state._scope_path_cache.update(
        {"scope_r": "/Reports", "scope_a": "/Reports/A", "scope_x": "/Other"}
    )
    out = cmd_find(state, "annual")
    ls_visible = {
        row["id"]
        for row in FILES
        if state.folder_navigable(row["ownerId"])
        and state.is_content_within_workspace(row["id"])
    }
    shown = {row["id"] for row in FILES if row["id"] in out}
    assert shown <= ls_visible
    assert "cont_3_" not in out
    assert "cont_2_" not in out


def _filtered_state() -> ShellState:
    state = _state()
    state.workspace_metadata_filter = {
        "and": [
            {"path": ["folderIdPath"], "operator": "contains", "value": "scope_r"},
            {
                "path": ["contentId"],
                "operator": "in",
                "value": ["cont_1_annual_report_2024"],
            },
        ]
    }
    state._scope_path_cache.update(
        {"scope_r": "/Reports", "scope_a": "/Reports/A", "scope_x": "/Other"}
    )
    return state


def test_find_sends_the_per_message_filter_to_the_server(api: FakeApi) -> None:
    """Under a per-message filter the server query contains that filter."""
    state = _filtered_state()
    cmd_find(state, "annual")
    sent = api.filters[0]
    assert sent["and"][1] == state.workspace_metadata_filter
    assert len(sent["and"]) == 2
    cmd_find(state, "annual", folder="/Reports")
    assert api.filters[1]["and"][1] == state.workspace_metadata_filter
    assert len(api.filters[1]["and"]) == 3
    out = cmd_find(state, "annual")
    assert "Annual Report 2024.pdf" in out
    assert "annual budget" not in out and "Secret" not in out


def test_find_output_does_not_depend_on_files_the_filter_excludes(
    api: FakeApi,
) -> None:
    """Names of excluded files cannot be told apart through find's output."""
    excluded = [FILES[1], FILES[2]]

    def serve(rows: list[dict[str, Any]], total: int = 7) -> Any:
        def fake(**params: Any) -> dict[str, Any]:
            return {"contentInfos": rows[: params["take"]], "totalCount": total}

        return fake

    def run(rows: list[dict[str, Any]], total: int = 7, **kwargs: Any) -> str:
        with patch("unique_sdk.Content.get_infos", side_effect=serve(rows, total)):
            return cmd_find(_filtered_state(), "annual", **kwargs)

    for kwargs, rows in (
        ({"limit": 1}, excluded[:1]),
        ({"limit": 2}, excluded),
        ({"limit": 25}, excluded),
        ({"limit": 1, "skip": 3}, excluded[:1]),
    ):
        empty = run([], **kwargs)
        out = run(rows, **kwargs)
        assert out.split("\nmore:")[0] == empty
        assert not re.search(r"\d", out.replace(repr("annual"), "").split("more:")[0])
        assert "hidden" not in out and "rows " not in out and "7" not in out
        assert ("more:" in out) == (len(rows) == kwargs["limit"])

    admitted = [FILES[0]]
    clean = run(admitted, total=1, limit=25)
    mixed = run(admitted + excluded, total=9, limit=25)
    assert mixed == clean
    assert "Annual Report 2024.pdf" in clean
    assert "hidden" not in clean and "of 9" not in mixed


def test_find_pages_and_names_the_next_command(api: FakeApi) -> None:
    """A result larger than --limit ends with the command for the next page."""
    first = cmd_find(_state(), "annual", limit=2)
    assert "rows 1-2 of 3 read" in first
    assert "more: unique-cli find annual --skip 2 --limit 2" in first
    second = cmd_find(_state(), "annual", skip=2, limit=2)
    assert "rows 3-3 of 3 read" in second
    assert "more:" not in second


def test_find_next_command_names_the_folder_by_id(api: FakeApi) -> None:
    """The next command carries the folder's id, however long the given path is."""
    out = cmd_find(_state(), "annual", folder="/Reports", limit=1)
    assert "more: unique-cli find annual --folder scope_r --skip 1 --limit 1" in out
    assert "/Reports --skip" not in out


def test_find_cuts_output_at_the_byte_limit(api: FakeApi) -> None:
    """The output never exceeds the shared 24,000 byte limit."""
    api.files = [
        _file("budget " + "x" * 400 + str(i), "scope_r", i) for i in range(100)
    ]
    out = cmd_find(_state(), "budget", limit=100)
    assert len(out.encode()) <= TREE_MAX_OUTPUT_BYTES
    assert "output limit 24000 bytes reached" in out
    assert "more: unique-cli find budget --skip" in out
    assert "--limit 100" in out


def test_find_no_match_says_folders_are_not_searched(api: FakeApi) -> None:
    """An empty result tells the agent what find does not cover."""
    out = cmd_find(_state(), "zzzz")
    assert "no file name matches" in out
    assert "Folders are not searched by name" in out
    assert not out.startswith("find:")


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"query": "  "}, "give part of a file name"),
        ({"query": "a" * 101}, "at most"),
        ({"query": "a b c d e f g"}, "at most"),
        ({"query": "a", "limit": 0}, "--limit"),
        ({"query": "a", "limit": 101}, "--limit"),
        ({"query": "a", "skip": -1}, "--skip"),
    ],
)
def test_find_rejects_bad_arguments(
    api: FakeApi, kwargs: dict[str, Any], message: str
) -> None:
    """Bad input fails before any API call."""
    out = cmd_find(_state(), **kwargs)
    assert out.startswith("find:") and message in out
    assert api.filters == []


SHORT_WORDS_ERROR = (
    "find: use a word of at least 3 letters or digits, or name a folder with --folder"
)


@pytest.mark.parametrize("query", ["an", "a b", "v1 .2", "a-b c_d", "öl", "(1)"])
def test_find_refuses_only_short_words_over_the_whole_knowledge_base(
    api: FakeApi, query: str
) -> None:
    """Without --folder or a task scope, a query of short words fails before any API call."""
    out = cmd_find(_state(), query)
    assert out == SHORT_WORDS_ERROR
    assert find_module.is_find_error_output(out)
    assert api.filters == []


def test_find_refuses_short_words_when_the_folder_is_the_root(api: FakeApi) -> None:
    """--folder / covers the whole knowledge base, so short words are refused there too."""
    assert cmd_find(_state(), "an", folder="/") == SHORT_WORDS_ERROR
    assert api.filters == []


def test_find_allows_short_words_inside_a_folder(api: FakeApi) -> None:
    """With --folder a query of short words runs and finds its files."""
    out = cmd_find(_state(), "an", folder="/Reports")
    assert "Annual Report 2024.pdf" in out
    assert "annual budget.pdf" in out
    assert "Secret" not in out


def test_find_allows_short_words_under_a_folder_scope(api: FakeApi) -> None:
    """Under a task scope of folders a query of short words runs within the scope."""
    state = _state()
    state.workspace_scope_ids = ["scope_r"]
    state._workspace_scope_paths = ["/Reports"]
    out = cmd_find(state, "an")
    assert "annual budget.pdf" in out
    assert "scope_r" in json.dumps(api.filters[0])


def test_find_allows_short_words_under_a_per_message_filter(api: FakeApi) -> None:
    """Under a per-message filter a query of short words runs within the filter."""
    out = cmd_find(_filtered_state(), "an")
    assert "Annual Report 2024.pdf" in out
    assert len(api.filters) == 1


@pytest.mark.parametrize(
    ("query", "title"),
    [
        ("an report", "Annual Report 2024"),
        ("v1 (draft)", "notes (draft) v1.2"),
        ("202", "Annual Report 2024"),
        ("üfb", "Prüfbericht"),
        ("年度報", "年度報告"),
    ],
)
def test_find_allows_a_query_with_one_word_of_three_letters_or_digits(
    api: FakeApi, query: str, title: str
) -> None:
    """One long enough word is enough; non-ASCII letters and digits count."""
    api.files = [
        *FILES,
        _file("Prüfbericht", "scope_r", 5),
        _file("年度報告", "scope_r", 6),
    ]
    out = cmd_find(_state(), query)
    assert f"{title}.pdf" in out


def test_find_one_shot_exits_non_zero_on_short_words(api: FakeApi) -> None:
    """The one-shot CLI exits 1 on the short-word refusal and 0 with --folder."""
    runner = CliRunner()
    with patch("unique_sdk.cli.cli.LazyState.get", return_value=_state()):
        refused = runner.invoke(main, ["find", "an"])
        allowed = runner.invoke(main, ["find", "an", "--folder", "/Reports"])
    assert refused.exit_code == 1
    assert SHORT_WORDS_ERROR in refused.output
    assert allowed.exit_code == 0
    assert "annual budget.pdf" in allowed.output


def test_find_one_shot_exits_non_zero_on_error(api: FakeApi) -> None:
    """The one-shot CLI exits 1 and writes errors to stderr."""
    runner = CliRunner()
    with patch("unique_sdk.cli.cli.LazyState.get", return_value=_state()):
        bad = runner.invoke(main, ["find", "a", "--limit", "0"])
        good = runner.invoke(main, ["find", "annual", "--folder", "/Reports"])
    assert bad.exit_code == 1
    assert good.exit_code == 0
    assert "Annual Report 2024.pdf" in good.output


def test_find_shell_command_parses_options(api: FakeApi) -> None:
    """The interactive shell accepts the same words and options."""
    shell = UniqueShell(_state())
    printed: list[str] = []
    with patch.object(shell, "_print", side_effect=printed.append):
        shell.do_find("annual --folder=/Reports --limit 1")
        shell.do_find("annual --bogus")
        shell.do_find("annual --limit x")
    assert "rows 1-1 of 2 read" in printed[0]
    assert printed[1] == "find: unknown option --bogus"
    assert printed[2] == "find: --limit needs a whole number"


def test_find_shell_command_reads_a_double_dash_as_an_option_value() -> None:
    """A `--` that follows `--folder` is the folder, and later options still count."""
    shell = UniqueShell(_state())
    printed: list[str] = []
    with (
        patch.object(shell, "_print", side_effect=printed.append),
        patch("unique_sdk.cli.shell.cmd_find", return_value="ok") as find,
    ):
        shell.do_find("--folder -- --limit=2 annual")
        shell.do_find("--folder -- --skip 4 -- -draft --limit")
    assert printed == ["ok", "ok"]
    assert find.call_args_list[0].args[1] == "annual"
    assert find.call_args_list[0].kwargs == {"folder": "--", "skip": 0, "limit": 2}
    assert find.call_args_list[1].args[1] == "-draft --limit"
    assert find.call_args_list[1].kwargs == {
        "folder": "--",
        "skip": 4,
        "limit": FIND_DEFAULT_LIMIT,
    }


def test_find_stops_with_a_message_when_the_server_is_slow() -> None:
    """A search the server does not answer in time ends with a clear message."""
    release = threading.Event()

    def blocked(**_params: Any) -> dict[str, Any]:
        release.wait(5)
        return {"contentInfos": [], "totalCount": 0}

    with (
        patch("unique_sdk.Content.get_infos", side_effect=blocked),
        patch.object(find_module, "FIND_TIME_LIMIT_S", 0.05),
    ):
        started = time.monotonic()
        out = cmd_find(_state(), "annual")
        waited = time.monotonic() - started
    release.set()
    assert out.startswith("find: no result after")
    assert "--folder" in out
    assert waited < 2


def test_find_reports_a_server_error_from_the_timed_query() -> None:
    """An API error inside the timed query is reported as a find error."""
    with patch(
        "unique_sdk.Content.get_infos", side_effect=unique_sdk.UniqueError("boom")
    ):
        out = cmd_find(_state(), "annual")
    assert out.startswith("find: ")
    assert "boom" in out


def test_find_lists_a_file_whose_title_looks_like_an_error(api: FakeApi) -> None:
    """A hit titled `find: ...` is a listing, with exit code 0."""
    api.files = [_file("find: budget", "scope_r", 1)]
    out = cmd_find(_state(), "budget")
    assert out.startswith("find: budget")
    assert not find_module.is_find_error_output(out)
    assert find_module.is_find_error_output(cmd_find(_state(), ""))
    with patch("unique_sdk.cli.cli.LazyState.get", return_value=_state()):
        result = CliRunner().invoke(main, ["find", "budget"])
    assert result.exit_code == 0


def test_word_pattern_matches_both_forms_of_sharp_s() -> None:
    """A query with either one-letter sharp s matches both."""
    for query in ("ß", "ẞ"):
        pattern = find_module._word_pattern(query)
        assert re.fullmatch(pattern, "ß")
        assert re.fullmatch(pattern, "ẞ")
        assert not re.fullmatch(pattern, "SS")


def test_word_pattern_matches_every_form_of_greek_sigma() -> None:
    """A query in either case matches a name with a final sigma, and the reverse."""
    for query in ("ΦΩΣ", "φως", "φωσ"):
        pattern = find_module._word_pattern(query)
        for name in ("ΦΩΣ", "φως", "φωσ"):
            assert re.fullmatch(pattern, name)
    assert find_module._word_pattern("Σ.") == "[σςΣ]\\."


def test_find_matches_a_name_that_ends_in_final_sigma(api: FakeApi) -> None:
    """An upper-case Greek query finds a lower-case name that ends in ς."""
    api.files = [_file("φως", "scope_r", 1)]
    assert "φως.pdf" in cmd_find(_state(), "ΦΩΣ")


@pytest.mark.parametrize("query_form", ["NFC", "NFD"])
@pytest.mark.parametrize("name_form", ["NFC", "NFD"])
@pytest.mark.parametrize(
    ("query", "name"),
    [("MÜLLER", "Müller Übersicht"), ("übersicht", "Müller Übersicht"), ("ệ", "Việt")],
)
def test_find_matches_accented_names_in_both_unicode_forms(
    api: FakeApi, query: str, name: str, query_form: Any, name_form: Any
) -> None:
    """A query in either Unicode form finds a name stored in either form."""
    stored = unicodedata.normalize(name_form, name)
    api.files = [_file(stored, "scope_r", 1), _file("Muller Ubersicht", "scope_r", 2)]
    out = cmd_find(
        _state(), unicodedata.normalize(query_form, query), folder="/Reports"
    )
    assert f"{stored}.pdf" in out
    assert "Muller" not in out


@pytest.mark.parametrize("form", ["NFC", "NFD"])
def test_find_counts_accented_letters_alike_in_both_unicode_forms(
    api: FakeApi, form: Any
) -> None:
    """The 3-letter rule gives the same answer for both Unicode forms."""
    assert cmd_find(_state(), unicodedata.normalize(form, "öäü")) != SHORT_WORDS_ERROR
    assert cmd_find(_state(), unicodedata.normalize(form, "öä")) == SHORT_WORDS_ERROR


def test_word_pattern_is_case_insensitive_and_literal() -> None:
    """The pattern builder matches both cases and escapes metacharacters."""
    pattern = re.compile(find_module._word_pattern("a.b(1)"))
    assert pattern.search("xA.B(1)y")
    assert not pattern.search("axb(1)")


def test_find_keeps_a_letter_whose_other_case_is_two_letters_literal() -> None:
    """A letter such as ß, whose upper case is "SS", is matched as itself."""
    pattern = find_module._word_pattern("Straße")
    assert "[ßSS]" not in pattern
    assert re.search(pattern, "strasse") is None
    assert re.search(pattern, "STRAßE") is not None


def test_find_shows_a_row_whose_name_is_longer_than_the_output(api: FakeApi) -> None:
    """A page always shows at least one row and its next command moves on."""
    api.files = [
        {
            **_file("budget " + "y" * 30_000 + str(i), "scope_r", i),
            "id": f"cont_long{i}",
        }
        for i in range(2)
    ]
    out = cmd_find(_state(), "budget")
    assert len(out.encode()) <= TREE_MAX_OUTPUT_BYTES
    assert "2 file(s) shown" in out
    assert "…" in out
    assert "more:" not in out


def test_find_does_not_print_a_next_command_it_would_refuse(api: FakeApi) -> None:
    """Past the largest --skip the output says so and prints no command."""
    api.files = [_file(f"annual {i}", "scope_r", i) for i in range(5)]
    with patch.object(find_module, "FIND_MAX_SKIP", 2):
        out = cmd_find(_state(), "annual", skip=1, limit=2)
    assert "more:" not in out
    assert "rows after 2 cannot be read" in out


def test_find_next_command_protects_a_word_with_a_leading_dash(api: FakeApi) -> None:
    """The printed next command runs when a query word starts with a dash."""
    api.files = [_file(f"-draft {i}", "scope_r", i) for i in range(3)]
    out = cmd_find(_state(), "-draft", limit=2)
    assert "more: unique-cli find --skip 2 --limit 2 -- -draft" in out
    shell = UniqueShell(_state())
    printed: list[str] = []
    with patch.object(shell, "_print", side_effect=printed.append):
        shell.do_find("--skip 2 --limit 2 -- -draft")
    assert "-draft 2.pdf" in printed[0]
    with patch("unique_sdk.cli.cli.LazyState.get", return_value=_state()):
        result = CliRunner().invoke(
            main, ["find", "--skip", "2", "--limit", "2", "--", "-draft"]
        )
    assert result.exit_code == 0
    assert "-draft 2.pdf" in result.output
