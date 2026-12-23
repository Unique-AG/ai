"""Tests for ``ls --depth``: several folder levels in one listing (UN-32275)."""

from __future__ import annotations

import random
import re
import shlex
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

import unique_sdk
from unique_sdk.cli.cli import main
from unique_sdk.cli.commands import ls_tree
from unique_sdk.cli.commands.navigation import (
    LS_SEVERAL_PAGING_ERROR,
    cmd_ls,
    is_ls_error_output,
)
from unique_sdk.cli.config import Config
from unique_sdk.cli.shell import UniqueShell
from unique_sdk.cli.state import ShellState

pytestmark = pytest.mark.ai

# /Reports
#   A/            A1/  ->  A1x/
#   B/
#   H/ (not returned by folder listing)  ->  H1/
FOLDERS: dict[str, list[tuple[str, str]]] = {
    "scope_r": [("scope_b", "B"), ("scope_a", "A")],
    "scope_a": [("scope_a1", "A1")],
    "scope_a1": [("scope_a1x", "A1x")],
    "scope_a1x": [],
    "scope_b": [],
}
PATHS = {
    "scope_r": "/Reports",
    "scope_a": "/Reports/A",
    "scope_a1": "/Reports/A/A1",
    "scope_a1x": "/Reports/A/A1/A1x",
    "scope_b": "/Reports/B",
    "scope_h": "/Reports/H",
    "scope_h1": "/Reports/H/H1",
}
ID_CHAINS = {
    "scope_r": "scope_r",
    "scope_a": "scope_r/scope_a",
    "scope_a1": "scope_r/scope_a/scope_a1",
    "scope_a1x": "scope_r/scope_a/scope_a1/scope_a1x",
    "scope_b": "scope_r/scope_b",
    "scope_h1": "scope_r/scope_h/scope_h1",
}


def _file(name: str, owner: str) -> dict[str, Any]:
    """A content row owned by *owner*, with its folderIdPath chain."""
    return {
        "id": f"cont_{name}",
        "key": f"{name}.pdf",
        "title": f"{name}.pdf",
        "ownerId": owner,
        "metadata": {"folderIdPath": f"uniquepathid://{ID_CHAINS[owner]}"},
        "byteSize": 10,
        "updatedAt": "2025-01-01T00:00:00Z",
    }


FILES = [
    _file("top", "scope_r"),
    _file("in_a", "scope_a"),
    _file("in_a1", "scope_a1"),
    _file("in_a1x", "scope_a1x"),
    _file("in_b", "scope_b"),
    _file("unreachable", "scope_h1"),
]


def _matches(row: dict[str, Any], node: dict[str, Any]) -> bool:
    """Evaluate the folderIdPath contains / notContains filters the CLI sends."""
    if "and" in node:
        return all(_matches(row, child) for child in node["and"])
    chain = row["metadata"]["folderIdPath"]
    if node["operator"] == "contains":
        return node["value"] in chain
    return node["value"] not in chain


@dataclass
class FakeApi:
    """In-memory folder and content endpoints that page like the server and record calls."""

    files: list[dict[str, Any]] = field(default_factory=lambda: list(FILES))
    folder_calls: list[str] = field(default_factory=list)
    content_filters: list[dict[str, Any]] = field(default_factory=list)
    denied_folders: set[str] = field(default_factory=set)
    denied_file_folders: set[str] = field(default_factory=set)
    overcounted_file_folders: set[str] = field(default_factory=set)
    overcounted_folders: set[str] = field(default_factory=set)
    overcounted_subtree: bool = False
    folder_rows_served: int = 0

    def folder_infos(self, **params: Any) -> dict[str, Any]:
        parent = params.get("parentId")
        assert 1 <= params["take"] <= 100
        self.folder_calls.append(parent)
        if parent in self.denied_folders:
            raise unique_sdk.UniqueError("denied")
        rows = [{"id": fid, "name": name} for fid, name in FOLDERS.get(parent, [])]
        skip = params.get("skip", 0)
        extra = 5 if parent in self.overcounted_folders else 0
        self.folder_rows_served += len(rows[skip : skip + params["take"]])
        return {
            "folderInfos": rows[skip : skip + params["take"]],
            "totalCount": len(rows) + extra,
        }

    def content_infos(self, **params: Any) -> dict[str, Any]:
        assert 1 <= params["take"] <= 100
        flt = params["metadataFilter"]
        self.content_filters.append(flt)
        if "and" in flt and flt["and"][0]["value"] in self.denied_file_folders:
            raise unique_sdk.UniqueError("denied")
        rows = [r for r in self.files if _matches(r, flt)]
        skip = params.get("skip", 0)
        overcount = (
            5
            if "and" in flt and flt["and"][0]["value"] in self.overcounted_file_folders
            else 0
        )
        if "and" not in flt and self.overcounted_subtree:
            overcount = 2
        return {
            "contentInfos": rows[skip : skip + params["take"]],
            "totalCount": len(rows) + overcount,
        }

    @staticmethod
    def folder_path(**params: Any) -> dict[str, Any]:
        return {"folderPath": PATHS.get(params["scope_id"], "")}


@pytest.fixture
def api() -> Iterator[FakeApi]:
    fake = FakeApi()
    with (
        patch("unique_sdk.Folder.get_infos", side_effect=fake.folder_infos),
        patch("unique_sdk.Content.get_infos", side_effect=fake.content_infos),
        patch("unique_sdk.Folder.get_folder_path", side_effect=fake.folder_path),
    ):
        yield fake


def _state(path: str = "/Reports", scope_id: str | None = "scope_r") -> ShellState:
    """A shell whose current directory is *path*, with no chat files."""
    state = ShellState(
        Config(
            user_id="u1",
            company_id="c1",
            api_key="key",
            app_id="app",
            api_base="https://example.com",
        )
    )
    state._path = path
    state._scope_id = scope_id
    state._chat_file_content_ids_cache = set()
    return state


def test_depth_one_output_and_calls_are_unchanged(api: FakeApi) -> None:
    """Purpose: ls without --depth and ls --depth 1 behave exactly as before.
    Why this matters: Every existing agent prompt and skill relies on today's format.
    Setup summary: Same folder listed both ways; output and API calls must match.
    """
    default = cmd_ls(_state())
    calls_default = (list(api.folder_calls), list(api.content_filters))
    api.folder_calls.clear()
    api.content_filters.clear()
    explicit = cmd_ls(_state(), depth=1)
    assert explicit == default
    assert (api.folder_calls, api.content_filters) == calls_default
    assert "DIR" in default and "top.pdf" in default
    assert "in_a.pdf" not in default
    assert api.content_filters[0]["and"][1]["operator"] == "notContains"


def test_depth_two_lists_two_levels_and_counts_deeper_files(api: FakeApi) -> None:
    """Purpose: --depth 2 shows two levels in one call and counts what is deeper.
    Why this matters: The agent must see that A1 holds more without listing it.
    Setup summary: Tree four levels deep; files below level 2 are counted on A1.
    """
    out = cmd_ls(_state(), depth=2)
    lines = out.splitlines()
    assert lines[0].startswith("A/")
    assert lines[1].lstrip().startswith("A1/ (+2 files below)")
    assert lines[1].startswith("  ")
    assert "scope_a1" in lines[1]
    assert any(line.startswith("  in_a.pdf") for line in lines)
    assert any(line.startswith("  in_b.pdf") for line in lines)
    assert any(line.startswith("top.pdf") for line in lines)
    assert "in_a1.pdf" not in out and "in_a1x.pdf" not in out
    assert "unreachable" not in out
    assert "3 folder(s), 3 file(s) shown, up to 2 level(s) deep" in out
    assert "To open one: unique-cli ls <id> --depth 2" in out
    assert api.content_filters == [ls_tree._subtree_filter("scope_r")]
    assert sorted(api.folder_calls) == ["scope_a", "scope_b", "scope_r"]
    assert is_ls_error_output(out) is False


def test_depth_three_shows_third_level(api: FakeApi) -> None:
    out = cmd_ls(_state(), depth=3)
    assert "    in_a1.pdf" in out
    assert "A1x/ (+1 files below)" in out
    assert "in_a1x.pdf" not in out


def test_unreachable_file_is_never_shown_or_counted(api: FakeApi) -> None:
    """Purpose: A file whose parent folder the listing does not return stays hidden.
    Why this matters: One-level ls never shows it either; depth must not widen access.
    Setup summary: The subtree query returns a file under H/H1, H is not listed.
    """
    out = cmd_ls(_state(), depth=5)
    assert "unreachable" not in out
    assert "scope_h" not in out
    assert "4 folder(s), 5 file(s) shown" in out
    assert "below" not in out


@pytest.mark.parametrize("depth", [0, 6, -1])
def test_depth_out_of_range_is_rejected(api: FakeApi, depth: int) -> None:
    out = cmd_ls(_state(), depth=depth)
    assert out == "ls: --depth must be between 1 and 5"
    assert api.folder_calls == []


@pytest.mark.parametrize(
    "kwargs",
    [{"limit": 10}, {"all_items": True}],
)
def test_depth_with_paging_is_rejected(api: FakeApi, kwargs: dict[str, Any]) -> None:
    out = cmd_ls(_state(), depth=2, **kwargs)
    assert out == "ls: --depth cannot be combined with --limit or --all"
    assert is_ls_error_output(out) is True


def test_root_lists_one_level_with_note(api: FakeApi) -> None:
    """Purpose: The company root stays at one level and says how to go deeper.
    Why this matters: A whole-company tree is slow and floods the context.
    """
    with patch("unique_sdk.Folder.get_infos") as root_folders:
        root_folders.return_value = {
            "folderInfos": [{"id": "scope_r", "name": "Reports"}],
            "totalCount": 1,
        }
        out = cmd_ls(_state("/", None), depth=3)
    assert "Reports/" in out
    assert out.endswith("unique-cli ls <folder> --depth N")
    assert api.content_filters == []


def test_folder_limit_stops_the_walk_and_counts_files(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A full folder budget stops the walk before it opens the next level."""
    monkeypatch.setattr(ls_tree, "TREE_MAX_FOLDERS", 2)
    out = cmd_ls(_state(), depth=5)
    assert "rows hidden by task scope included) reached: 1 folder(s) not opened" in out
    assert "A/ (not opened) (+3 files below)" in out
    assert "in_b.pdf" in out and "B/ (" not in out
    assert "2 folder(s), 2 file(s) shown" in out
    assert out.endswith("Continue with:\n  unique-cli ls scope_a --depth 4")
    assert sorted(api.folder_calls) == ["scope_a", "scope_b", "scope_r"]


def test_big_tree_lists_files_within_depth_per_folder(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Purpose: A tree with more files than the cap still lists the files in range.
    Why this matters: Big trees hold few files near the top; hiding them made --depth useless.
    Setup summary: 6 files in the tree, cap 3, depth 2: the 3 files within 2 levels
    show; each subfolder is counted on its own, so A1 names the files below it.
    """
    monkeypatch.setattr(ls_tree, "TREE_MAX_FILES", 3)
    out = cmd_ls(_state(), depth=2)
    for name in ("top.pdf", "in_a.pdf", "in_b.pdf"):
        assert name in out
    assert "in_a1.pdf" not in out
    assert "A1/ (+2 files below)" in out
    assert "6 files in this tree (all levels): files are listed folder by folder" in out
    assert "file limit" not in out
    assert api.content_filters[0] == ls_tree._subtree_filter("scope_r")
    assert "and" in api.content_filters[1]
    assert sorted(f["value"] for f in api.content_filters[2:]) == ["scope_a", "scope_b"]


def test_big_tree_stops_at_file_limit_shallow_first(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ls_tree, "TREE_MAX_FILES", 2)
    out = cmd_ls(_state(), depth=3)
    assert (
        "file limit (2 files shown and 2000 read per call) reached: 1 folder(s)" in out
    )
    assert "top.pdf" in out and "in_b.pdf" in out
    assert "2 file(s) shown" in out
    assert "in_a1.pdf" not in out and "in_a.pdf" not in out
    assert "A/ (not opened)" in out and "A1/" not in out
    assert out.endswith("Continue with:\n  unique-cli ls scope_a --depth 2")


def test_subtree_files_page_past_one_hundred(api: FakeApi) -> None:
    api.files = [_file(f"f{i:03d}", "scope_a") for i in range(250)]
    out = cmd_ls(_state(), depth=2)
    assert "250 file(s) shown" in out
    assert len(api.content_filters) == 3


def test_unlistable_subfolder_is_named(api: FakeApi) -> None:
    api.denied_folders = {"scope_b"}
    out = cmd_ls(_state(), depth=2)
    assert "not listable: scope_b" in out
    assert "A1/" in out
    assert is_ls_error_output(out) is False


def test_unlistable_target_is_an_error(api: FakeApi) -> None:
    api.denied_folders = {"scope_r"}
    out = cmd_ls(_state(), depth=2)
    assert out == "ls: cannot list /Reports (not listable)"
    assert is_ls_error_output(out) is True


def test_target_outside_task_scope_is_denied(api: FakeApi) -> None:
    state = _state()
    state.workspace_metadata_filter = {
        "path": ["folderIdPath"],
        "operator": "contains",
        "value": "scope_b",
    }
    out = cmd_ls(state, "scope_a", depth=3)
    assert out.startswith("ls: permission denied")
    assert api.content_filters == []


def test_task_scope_hides_excluded_folder_and_its_files(api: FakeApi) -> None:
    """Purpose: A per-message filter that excludes a folder hides it at every depth.
    Why this matters: Excluded knowledge-base folders must not leak (UN-28458).
    Setup summary: Filter admits /Reports except B; B and in_b.pdf must not show.
    """
    state = _state()
    state.workspace_metadata_filter = {
        "and": [
            {"path": ["folderIdPath"], "operator": "contains", "value": "scope_r"},
            {"path": ["folderIdPath"], "operator": "notContains", "value": "scope_b"},
        ]
    }
    out = cmd_ls(state, depth=2)
    assert "B/" not in out and "scope_b" not in out
    assert "in_b.pdf" not in out
    assert "A1/" in out and "in_a.pdf" in out


@patch("unique_sdk.Content.get_info")
def test_task_scope_filters_files_without_refetching_each(
    get_info: MagicMock, api: FakeApi
) -> None:
    """Purpose: The task-scope file check reuses the rows the subtree query returned.
    Why this matters: One get_info per file made large trees slow under a filter.
    Setup summary: Folder + contentId allow-list; no Content.get_info call is made.
    """
    state = _state()
    state.workspace_metadata_filter = {
        "and": [
            {"path": ["folderIdPath"], "operator": "contains", "value": "scope_r"},
            {
                "path": ["contentId"],
                "operator": "in",
                "value": ["cont_top", "cont_in_a"],
            },
        ]
    }
    out = cmd_ls(state, depth=3)
    assert "top.pdf" in out and "in_a.pdf" in out
    assert "in_b.pdf" not in out and "in_a1.pdf" not in out
    assert "file(s) hidden by task scope" in out
    get_info.assert_not_called()


def test_click_passes_depth() -> None:
    runner = CliRunner()
    with (
        patch("unique_sdk.cli.cli.cmd_ls", return_value="ok") as cmd,
        patch("unique_sdk.cli.cli.LazyState.get", return_value=MagicMock()),
    ):
        result = runner.invoke(main, ["ls", "/Reports", "--depth", "3"])
    assert result.exit_code == 0, result.output
    assert cmd.call_args.kwargs["depth"] == 3


@pytest.mark.parametrize(
    "arg", ["/Reports --depth 2", "/Reports --depth=2", "-d 2 /Reports"]
)
def test_shell_parses_depth(arg: str) -> None:
    shell = UniqueShell(_state())
    with patch("unique_sdk.cli.shell.cmd_ls", return_value="ok") as cmd:
        shell.do_ls(arg)
    assert cmd.call_args.kwargs["depth"] == 2
    assert cmd.call_args.args[1] == "/Reports"


def test_task_scope_resolves_each_folder_path_once(api: FakeApi) -> None:
    """Purpose: Concurrent path prefetch keeps one lookup per folder and the same result.
    Why this matters: Scope checks on big trees were slow; they must not change.
    Setup summary: Excluding filter at depth 5; count get_folder_path per scope id.
    """
    seen: list[str] = []

    def path(**params: Any) -> dict[str, Any]:
        seen.append(params["scope_id"])
        return FakeApi.folder_path(**params)

    state = _state()
    state.workspace_metadata_filter = {
        "and": [
            {"path": ["folderIdPath"], "operator": "contains", "value": "scope_r"},
            {"path": ["folderIdPath"], "operator": "notContains", "value": "scope_b"},
        ]
    }
    with patch("unique_sdk.Folder.get_folder_path", side_effect=path):
        out = cmd_ls(state, depth=5)
    below_target = [s for s in seen if s != "scope_r"]
    assert len(below_target) == len(set(below_target))
    assert "B/" not in out and "in_b.pdf" not in out
    assert "in_a1x.pdf" in out


def test_big_tree_cap_counts_only_files_in_task_scope(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Purpose: Files the task scope hides do not use up the file cap.
    Why this matters: In-scope files were dropped when hidden rows filled the cap first.
    Setup summary: Cap 2, tree of 6; scope admits in_a and in_b; top.pdf comes first.
    """
    monkeypatch.setattr(ls_tree, "TREE_MAX_FILES", 2)
    state = _state()
    state.workspace_metadata_filter = {
        "and": [
            {"path": ["folderIdPath"], "operator": "contains", "value": "scope_r"},
            {
                "path": ["contentId"],
                "operator": "in",
                "value": ["cont_in_a", "cont_in_b"],
            },
        ]
    }
    out = cmd_ls(state, depth=2)
    assert "in_a.pdf" in out and "in_b.pdf" in out
    assert "top.pdf" not in out
    assert "file limit" not in out
    assert "(1 file(s) hidden by task scope)" in out
    assert "Many files in this tree: files are listed folder by folder" in out
    assert "6 files" not in out


def test_big_tree_folder_query_failure_is_reported(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ls_tree, "TREE_MAX_FILES", 3)
    api.denied_file_folders = {"scope_b"}
    api.overcounted_subtree = True
    out = cmd_ls(_state(), depth=2)
    assert "not listable: scope_b" in out
    assert "top.pdf" in out and "in_a.pdf" in out
    assert "in_b.pdf" not in out
    assert is_ls_error_output(out) is False


def test_big_tree_folder_total_without_rows_is_reported(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A folder whose pages end before its reported total keeps its rows and is named."""
    monkeypatch.setattr(ls_tree, "TREE_MAX_FILES", 3)
    api.overcounted_file_folders = {"scope_a"}
    api.overcounted_subtree = True
    out = cmd_ls(_state(), depth=2)
    assert "not listable: scope_a" in out
    assert "in_a.pdf" in out and "in_b.pdf" in out
    assert is_ls_error_output(out) is False


@pytest.mark.parametrize("args", [["--depth", "9"], ["--depth", "2", "--all"]])
def test_click_bad_depth_exits_non_zero(args: list[str]) -> None:
    with patch("unique_sdk.cli.cli.LazyState.get", return_value=_state()):
        result = CliRunner().invoke(main, ["ls", *args])
    assert result.exit_code != 0
    assert "ls: --depth" in result.output


def test_big_tree_scan_limit_is_named(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ls_tree, "TREE_MAX_FILES", 5)
    monkeypatch.setattr(ls_tree, "TREE_MAX_SCANNED", 2)
    api.files = list(FILES) + [_file(f"x{i}", "scope_a1x") for i in range(3)]
    out = cmd_ls(_state(), depth=3)
    assert "file limit (5 files shown and 2 read per call) reached: 1 folder(s)" in out
    assert "A1/ (not opened)" in out
    assert out.endswith("Continue with:\n  unique-cli ls scope_a1 --limit 200")


def test_parent_with_too_many_subfolders_is_marked(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Paging stops at the folder cap with a note instead of dropping folders silently."""
    monkeypatch.setattr(ls_tree, "TREE_MAX_FOLDERS", 150)
    many = [(f"scope_m{i:03d}", f"M{i:03d}") for i in range(300)]
    monkeypatch.setitem(FOLDERS, "scope_r", many)
    out = cmd_ls(_state(), depth=2)
    assert "folder limit 150 reached: showing subfolders 1-150 of 300." in out
    assert out.endswith("Continue with:\n  unique-cli ls scope_r --depth 2 --skip 150")
    assert api.folder_calls.count("scope_r") == 2


def test_subtree_query_failure_falls_back_per_folder(api: FakeApi) -> None:
    """A failed subtree query keeps the walked folders and lists files per folder."""
    original = api.content_infos

    def failing(**params: Any) -> dict[str, Any]:
        if "and" not in params["metadataFilter"]:
            raise unique_sdk.UniqueError("subtree query failed")
        return original(**params)

    with patch("unique_sdk.Content.get_infos", side_effect=failing):
        out = cmd_ls(_state(), depth=2)
    assert "A1/" in out and "in_a.pdf" in out and "top.pdf" in out
    assert "Could not count the files in this tree" in out
    assert is_ls_error_output(out) is False


def test_reported_rows_missing_is_an_error(api: FakeApi) -> None:
    """Totals without rows are a refusal, as in one-level ls."""

    def no_rows(**params: Any) -> dict[str, Any]:
        return {"folderInfos": [], "totalCount": 3}

    with patch("unique_sdk.Folder.get_infos", side_effect=no_rows):
        api.files = []
        out = cmd_ls(_state(), depth=2)
    assert out == (
        "ls: cannot list /Reports: listing returned no entries "
        "(3 folder(s), 0 file(s) reported)"
    )


def test_big_tree_first_pages_respect_scan_budget(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Per-folder first pages are fetched in worker-sized batches, not all at once."""
    monkeypatch.setattr(ls_tree, "TREE_MAX_FILES", 3)
    monkeypatch.setattr(ls_tree, "TREE_MAX_SCANNED", 3)
    monkeypatch.setattr(ls_tree, "TREE_WORKERS", 1)
    out = cmd_ls(_state(), depth=5)
    assert "file limit (3 files shown and 3 read per call) reached" in out
    assert len(api.content_filters) <= 6


@pytest.mark.parametrize("args", [["--limit", "50"], ["-l", "50"]])
def test_click_rejects_explicit_default_paging_with_depth(args: list[str]) -> None:
    with patch("unique_sdk.cli.cli.LazyState.get", return_value=_state()):
        result = CliRunner().invoke(main, ["ls", "--depth", "2", *args])
    assert result.exit_code != 0
    assert "ls: --depth cannot be combined" in result.output


@pytest.mark.parametrize(
    "arg", ["--depth 2 --limit 200", "--limit=50 --depth 2", "-d 2 --all"]
)
def test_shell_rejects_paging_with_depth(arg: str) -> None:
    shell = UniqueShell(_state())
    with (
        patch("unique_sdk.cli.shell.cmd_ls") as cmd,
        patch.object(shell, "_print") as printed,
    ):
        shell.do_ls(arg)
    cmd.assert_not_called()
    printed.assert_called_once_with(
        "ls: --depth cannot be combined with --limit or --all"
    )


def _build_tree(
    monkeypatch: pytest.MonkeyPatch,
    api: FakeApi,
    *,
    top: int,
    subs: Callable[[int], int],
    top_files: Callable[[int], int] = lambda i: 0,
    root_files: int = 0,
    name_tail: str = "",
    sub_files: int = 0,
) -> set[str]:
    """Replace /Reports with *top* folders P000.., each with ``subs(i)``
    subfolders of *sub_files* files and ``top_files(i)`` files; return every
    folder and file id. *name_tail* is appended to every folder name and file title."""
    ids: set[str] = set()
    files: list[dict[str, Any]] = [
        _file(f"r{k:03d}", "scope_r") for k in range(root_files)
    ]
    tops: list[tuple[str, str]] = []
    for i in range(top):
        pid, pname = f"scope_p{i:03d}", f"P{i:03d}{name_tail}"
        tops.append((pid, pname))
        monkeypatch.setitem(PATHS, pid, f"/Reports/{pname}")
        monkeypatch.setitem(ID_CHAINS, pid, f"scope_r/{pid}")
        children = []
        for j in range(subs(i)):
            cid, cname = f"{pid}_c{j:02d}", f"C{j:02d}{name_tail}"
            children.append((cid, cname))
            monkeypatch.setitem(PATHS, cid, f"/Reports/{pname}/{cname}")
            monkeypatch.setitem(ID_CHAINS, cid, f"scope_r/{pid}/{cid}")
            monkeypatch.setitem(FOLDERS, cid, [])
            ids.add(cid)
            files += [
                _file(f"{cid.removeprefix('scope_')}_s{k}", cid)
                for k in range(sub_files)
            ]
        monkeypatch.setitem(FOLDERS, pid, children)
        ids.add(pid)
        files += [_file(f"p{i:03d}_{k}", pid) for k in range(top_files(i))]
    monkeypatch.setitem(FOLDERS, "scope_r", tops)
    for row in files:
        row["title"] = f"{row['title']}{name_tail}"
    api.files = files
    return ids | {str(f["id"]) for f in files}


def test_exactly_two_hundred_empty_folders_is_complete(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A full folder budget with nothing below is a complete tree (real limits)."""
    monkeypatch.setattr(ls_tree, "TREE_MAX_OUTPUT_BYTES", 10**6)
    _build_tree(monkeypatch, api, top=200, subs=lambda i: 0)
    out = cmd_ls(_state(), depth=3)
    assert "200 folder(s), 0 file(s) shown" in out
    assert "folder limit" not in out and "Continue with" not in out
    assert "not opened" not in out


def test_wide_folder_continues_with_depth_and_skip(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    """250 folders side by side: 200 shown, one command lists the other 50 with depth."""
    monkeypatch.setattr(ls_tree, "TREE_MAX_OUTPUT_BYTES", 10**6)
    _build_tree(monkeypatch, api, top=250, subs=lambda i: 1)
    out = cmd_ls(_state(), depth=2)
    assert "folder limit 200 reached: showing subfolders 1-200 of 250." in out
    assert "Continue with:\n  unique-cli ls scope_r --depth 2 --skip 200" in out
    assert api.folder_calls.count("scope_r") == 2
    rest = cmd_ls(_state(), "scope_r", depth=2, skip=200)
    assert "P249/" in rest and "P199/" not in rest
    assert "showing subfolders 201-250 of 250." in rest
    assert "Continue with" not in rest


def test_root_files_under_unshown_folders_are_reported(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Files below folders past the cap are counted in the summary, not on the target."""
    monkeypatch.setattr(ls_tree, "TREE_MAX_OUTPUT_BYTES", 10**6)
    _build_tree(monkeypatch, api, top=250, subs=lambda i: 0, top_files=lambda i: 1)
    monkeypatch.setattr(ls_tree, "TREE_MAX_FILES", 300)
    out = cmd_ls(_state(), depth=2)
    assert "(+50 files below folders not shown)" in out
    assert "200 folder(s), 200 file(s) shown" in out


def test_task_scope_checks_only_folders_that_fit(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Purpose: Under a filter, folders past the budget cost no path lookup.
    Why this matters: 100 x 50 folders cost ~4,900 sequential lookups before.
    Setup summary: 100 folders with 50 subfolders each, depth 2, real limits.
    """
    _build_tree(monkeypatch, api, top=100, subs=lambda i: 50)
    state = _state()
    state.workspace_metadata_filter = {
        "path": ["folderIdPath"],
        "operator": "contains",
        "value": "scope_r",
    }
    out = cmd_ls(state, depth=2)
    lookups = unique_sdk.Folder.get_folder_path.call_count  # type: ignore[attr-defined]
    assert lookups <= 210
    assert "200 folder(s)" in out
    assert "rows hidden by task scope included) reached: 98 folder(s) not opened" in out
    assert out.count("(not opened)") == 98
    commands = out.split("Continue with:\n")[1].splitlines()
    assert [len(c.split()) - 4 for c in commands] == [50, 48]
    assert all(c.endswith(" --depth 1") for c in commands)


def test_walk_cut_with_many_files_marks_unopened_folders(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Over both limits: unopened folders are marked and the file note says what was read."""
    monkeypatch.setattr(ls_tree, "TREE_MAX_OUTPUT_BYTES", 10**6)
    _build_tree(monkeypatch, api, top=30, subs=lambda i: 10, top_files=lambda i: 20)
    out = cmd_ls(_state(), depth=2)
    assert (
        "600 files in this tree (all levels): files are listed folder by folder" in out
    )
    assert out.count("(not opened)") == 13
    assert "340 file(s) shown" in out
    assert "file limit" not in out


_ID = re.compile(r"\b(?:scope|cont)_\w+")


def _follow(
    make_state: Callable[[], ShellState],
    start: str,
    *,
    max_bytes: int = 10**9,
    outputs: list[str] | None = None,
) -> tuple[set[str], int]:
    """Run *start*, then every command the outputs print, each in a fresh shell;
    every output must stay within *max_bytes* and is appended to *outputs*.
    No output may print the command that produced it or one printed before."""
    seen: set[str] = set()
    queue, done = [start], set[str]()
    while queue:
        command = queue.pop(0)
        if command in done:
            continue
        done.add(command)
        assert len(done) < 500
        args = shlex.split(command)[2:]
        flags = next((i for i, a in enumerate(args) if a.startswith("--")), len(args))
        targets, rest = args[:flags], args[flags:]
        opts = dict(zip(rest[0::2], (int(v) for v in rest[1::2])))
        out = cmd_ls(
            make_state(),
            targets[0],
            depth=opts.get("--depth", 1),
            skip=opts.get("--skip", 0),
            limit=opts.get("--limit", 50),
            more_targets=targets[1:],
        )
        assert is_ls_error_output(out) is False, out
        assert "not listed:" not in out, out
        if outputs is not None:
            outputs.append(out)
        assert len(out.encode("utf-8")) <= max_bytes, (command, len(out.encode()))
        for line in out.splitlines():
            text = line.strip()
            printed = None
            if text.startswith("unique-cli ls "):
                printed = text
            elif text.startswith("more: "):
                printed = text.removeprefix("more: ").split(" (or:")[0]
            elif not text.startswith("not listable"):
                seen.update(_ID.findall(line))
            if printed is not None:
                assert printed != command, f"repeats its own call: {command}"
                assert printed not in done and printed not in queue, printed
                queue.append(printed)
    return seen, len(done)


@pytest.mark.parametrize("scoped", [False, True])
def test_following_printed_commands_reaches_every_id(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch, scoped: bool
) -> None:
    """Purpose: A tree above both limits is fully listed by following the output only.
    Why this matters: A cut listing must lead the agent to everything, nothing missing.
    Setup summary: 230 folders (60 with 5 subfolders), 720 files, real limits;
    with a task scope that excludes one folder, the excluded ids must never appear.
    """
    expected = _build_tree(
        monkeypatch,
        api,
        top=230,
        subs=lambda i: 5 if i < 60 else 0,
        top_files=lambda i: 3,
        root_files=30,
    )
    metadata_filter: dict[str, Any] | None = None
    if scoped:
        metadata_filter = {
            "and": [
                {"path": ["folderIdPath"], "operator": "contains", "value": "scope_r"},
                {
                    "path": ["folderIdPath"],
                    "operator": "notContains",
                    "value": "scope_p003",
                },
            ]
        }
        expected = {i for i in expected if "p003" not in i}

    def make_state() -> ShellState:
        state = _state()
        state.workspace_metadata_filter = metadata_filter
        return state

    def content_info(**params: Any) -> dict[str, Any]:
        rows = [r for r in api.files if r["id"] == params["contentId"]]
        return {"contentInfo": rows}

    with patch("unique_sdk.Content.get_info", side_effect=content_info):
        seen, commands = _follow(make_state, "unique-cli ls scope_r --depth 2")
    assert seen == expected
    assert commands < 100


def test_following_commands_past_the_file_limit_counts_rows_read(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Purpose: The continuation --skip counts rows read, including ones the scope hides.
    Why this matters: Skipping by rows shown would jump past unread files.
    Setup summary: 900 files directly in the target, every third hidden by the task
    scope, so the 500-file limit stops inside the target's own file list.
    """
    monkeypatch.setattr(ls_tree, "TREE_MAX_OUTPUT_BYTES", 10**6)
    expected = _build_tree(
        monkeypatch, api, top=100, subs=lambda i: 5 if i < 20 else 0, root_files=900
    )
    hidden = {f"cont_r{k:03d}" for k in range(0, 900, 3)}
    allowed = sorted(i for i in expected if i.startswith("cont_") and i not in hidden)
    metadata_filter = {
        "and": [
            {"path": ["folderIdPath"], "operator": "contains", "value": "scope_r"},
            {"path": ["contentId"], "operator": "in", "value": allowed},
        ]
    }

    def make_state() -> ShellState:
        state = _state()
        state.workspace_metadata_filter = metadata_filter
        return state

    def content_info(**params: Any) -> dict[str, Any]:
        return {"contentInfo": [r for r in api.files if r["id"] == params["contentId"]]}

    first = cmd_ls(make_state(), "scope_r", depth=2)
    assert "file limit 500 reached" in first
    assert "unique-cli ls scope_r --skip 751 --limit 200" in first
    with patch("unique_sdk.Content.get_info", side_effect=content_info):
        seen, _ = _follow(make_state, "unique-cli ls scope_r --depth 2")
    assert seen == expected - hidden


def test_task_scope_caps_folder_rows_read(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Purpose: Folders hidden by the task scope still count toward a read cap.
    Why this matters: Each hidden row costs a scope check and a path lookup.
    Setup summary: 100 folders with 30 subfolders each; only C00 is in scope.
    """
    _build_tree(monkeypatch, api, top=100, subs=lambda i: 30)
    state = _state()
    state.workspace_metadata_filter = {
        "path": ["folderIdPath"],
        "operator": "contains",
        "value": "scope_r",
    }
    checked: list[str] = []
    prefetched: list[str] = []

    def allowed(scope_id: str) -> bool:
        checked.append(scope_id)
        return "_c" not in scope_id or scope_id.endswith("_c00")

    def prefetch(ids: Iterable[str], *, workers: int) -> None:
        prefetched.extend(ids)

    monkeypatch.setattr(state, "folder_allowed_by_metadata_filter", allowed)
    monkeypatch.setattr(state, "prefetch_scope_paths", prefetch)
    out = cmd_ls(state, depth=2)
    assert len([c for c in checked if c != "scope_r"]) <= 400
    assert len(prefetched) <= 400
    assert api.folder_rows_served <= 400
    assert "(not opened)" in out and "_c01" not in out


def test_root_file_failure_never_moves_backwards(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A failed file query on a wide target keeps the folder continuation moving forward."""
    monkeypatch.setattr(ls_tree, "TREE_MAX_OUTPUT_BYTES", 10**6)
    _build_tree(monkeypatch, api, top=450, subs=lambda i: 0, root_files=3)
    api.denied_file_folders = {"scope_r"}
    out = cmd_ls(_state(), "scope_r", depth=2, skip=200)
    assert "showing subfolders 201-400 of 450." in out
    assert "not listable: scope_r" in out
    assert "  unique-cli ls scope_r --depth 2 --skip 400" in out
    assert "  unique-cli ls scope_r --skip 200 --limit 200" in out
    assert "--skip 0" not in out and "--skip 200\n" not in out


def test_last_level_folders_are_marked_when_files_listed_per_folder(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Folders at the last level never look empty when the files under them
    could not be counted."""
    monkeypatch.setattr(ls_tree, "TREE_MAX_FILES", 3)
    api.overcounted_subtree = True
    out = cmd_ls(_state(), depth=2)
    assert "A1/ (contents not listed)" in out
    assert "Folders at level 2 are shown without their contents. To open one" in out


def test_names_with_line_breaks_stay_on_one_row(api: FakeApi) -> None:
    """A title with a line break cannot add a fake Continue with line."""
    api.files = [
        *FILES,
        {**_file("x", "scope_a"), "title": "a\n  unique-cli ls scope_zz --depth 5"},
    ]
    out = cmd_ls(_state(), depth=2)
    assert "\n  unique-cli ls scope_zz" not in out
    assert "a   unique-cli ls scope_zz --depth 5" in out


def test_subfolder_pages_ending_early_continue_with_depth(api: FakeApi) -> None:
    """A folder whose subfolder pages end before its total gets a depth continuation."""
    api.overcounted_folders = {"scope_a"}
    out = cmd_ls(_state(), depth=3)
    assert "A/ (partly listed)" in out
    assert "  unique-cli ls scope_a --depth 2 --skip 1" in out


def test_short_subtree_query_falls_back_per_folder(api: FakeApi) -> None:
    """A subtree file query that returns fewer rows than its total is not trusted."""
    api.overcounted_subtree = True
    out = cmd_ls(_state(), depth=2)
    assert "Could not count the files in this tree" in out
    assert "top.pdf" in out and "in_a.pdf" in out and "in_b.pdf" in out


def test_deep_tree_stops_folder_requests_at_the_row_cap(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Once 400 folder rows are read, remaining folders are not requested at all."""
    _build_tree(monkeypatch, api, top=100, subs=lambda i: 100)
    out = cmd_ls(_state(), depth=3)
    assert api.folder_rows_served <= 400
    assert "(not opened)" in out


def test_short_page_in_one_level_ls_continues_from_rows_read(api: FakeApi) -> None:
    """A page shorter than asked while rows remain continues after the rows read."""
    api.overcounted_file_folders = {"scope_a"}
    out = cmd_ls(_state(), "scope_a", limit=3)
    assert "more: unique-cli ls scope_a --skip 1 --limit 3" in out


def test_long_names_stay_within_the_output_limit_when_followed(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Purpose: Long names cut the listing by size, and the commands still reach everything.
    Why this matters: Harnesses cut long shell output; a cut there loses rows silently.
    Setup summary: 120 folders with 3 subfolders and 4 files each, 150-character names;
    every printed command is followed and every output is at most the byte limit,
    in about one call per top folder.
    """
    expected = _build_tree(
        monkeypatch,
        api,
        top=120,
        subs=lambda i: 3,
        top_files=lambda i: 4,
        root_files=20,
        name_tail="ü" * 75,
    )
    first = cmd_ls(_state(), depth=3)
    assert "output limit 24000 bytes reached: showing subfolders 1-" in first
    assert "output limit (24000 bytes per call) reached:" in first
    assert "folder limit (" not in first
    seen, commands = _follow(
        _state,
        "unique-cli ls scope_r --depth 3",
        max_bytes=24_000,
    )
    assert seen == expected
    assert commands < 130


@pytest.mark.parametrize("name_tail", ["x" * 245, "漢" * 85])
def test_one_level_continuations_stay_within_the_output_limit(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch, name_tail: str
) -> None:
    """Purpose: The one-level ls commands a cut tree prints are also cut by size.
    Why this matters: Following a continuation must not produce output a harness cuts.
    Setup summary: one folder with 50 subfolders and 80 files, 250-character names;
    every printed command is followed and every output is at most 24,000 bytes.
    """
    expected = _build_tree(
        monkeypatch,
        api,
        top=1,
        subs=lambda i: 50,
        top_files=lambda i: 80,
        name_tail=name_tail,
    )
    seen, _ = _follow(_state, "unique-cli ls scope_r --depth 2", max_bytes=24_000)
    assert seen == expected
    out = cmd_ls(_state(), "scope_p000")
    assert "output limit 24000 bytes reached: fewer rows shown" in out
    assert "--all" not in out


def test_size_cut_target_always_moves_forward(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A first subfolder larger than the whole room is still shown, so --skip advances."""
    monkeypatch.setattr(ls_tree, "TREE_MAX_OUTPUT_BYTES", ls_tree._NOTES_BYTES + 10)
    _build_tree(monkeypatch, api, top=3, subs=lambda i: 0)
    out = cmd_ls(_state(), depth=2)
    assert "unique-cli ls scope_r --depth 2 --skip 1" in out


def _add_files(api: FakeApi, owner: str, count: int) -> set[str]:
    rows = [_file(f"{owner.removeprefix('scope_')}_d{k}", owner) for k in range(count)]
    api.files = [*api.files, *rows]
    return {str(r["id"]) for r in rows}


def test_tree_that_fits_the_output_is_listed_in_one_call(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Purpose: A tree whose two levels fit the output limit needs no continuation.
    Why this matters: On QA a tree of about 11 KB stopped at 8,687 bytes and took 18 calls.
    Setup summary: 80 folders with one subfolder and 2 files each, 6 files in the
    target, 3 deeper files per subfolder that are only counted; real limits.
    """
    expected = _build_tree(
        monkeypatch,
        api,
        top=80,
        subs=lambda i: 1,
        top_files=lambda i: 2,
        root_files=6,
    )
    for i in range(80):
        _add_files(api, f"scope_p{i:03d}_c00", 3)
    out = cmd_ls(_state(), depth=2)
    assert "Continue with" not in out and "not opened" not in out
    assert set(_ID.findall(out)) == expected
    assert "160 folder(s), 166 file(s) shown, up to 2 level(s) deep" in out
    assert out.count("(+3 files below)") == 80
    assert len(out.encode("utf-8")) <= 24_000


def test_folder_is_opened_only_when_its_own_files_fit(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Purpose: A folder is listed with all its files or not opened at all.
    Why this matters: Folders shown without their files each cost one more call;
    the folders left over are all named in one command.
    Setup summary: 100 folders with 3 files each and 40-character name tails, real
    limits; every opened folder lists its files, and two calls reach every id.
    """
    expected = _build_tree(
        monkeypatch,
        api,
        top=100,
        subs=lambda i: 0,
        top_files=lambda i: 3,
        name_tail="x" * 40,
    )
    first = cmd_ls(_state(), depth=2)
    opened = first.count("/  scope_p")
    left = first.count("/ (not opened) (+3 files below)  scope_p")
    assert 60 < opened < 100 and opened + left == 100
    assert f"100 folder(s), {3 * opened} file(s) shown" in first
    assert "partly listed" not in first
    assert f"output limit (24000 bytes per call) reached: {left} folder(s)" in first
    command = first.split("Continue with:\n")[1]
    assert "\n" not in command and command.endswith(" --depth 1")
    assert len(command.split()) - 4 == left
    seen, commands = _follow(
        _state, "unique-cli ls scope_r --depth 2", max_bytes=24_000
    )
    assert seen == expected
    assert commands == 2


def test_subfolder_larger_than_the_output_is_reached_by_its_command(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Purpose: A subfolder whose files exceed the whole output stays unopened,
    and the folders after it are still listed.
    Why this matters: On QA such a first subfolder ended the call after one row.
    Setup summary: 3 folders, the first with 190 files of 110-character titles
    (about 25 KB); every printed command is followed within the byte limit.
    """
    expected = _build_tree(
        monkeypatch,
        api,
        top=3,
        subs=lambda i: 0,
        top_files=lambda i: 190 if i == 0 else 2,
        name_tail="x" * 100,
    )
    first = cmd_ls(_state(), depth=2)
    assert first.startswith("P000" + "x" * 100 + "/ (not opened)")
    assert "3 folder(s), 4 file(s) shown" in first
    assert first.endswith("Continue with:\n  unique-cli ls scope_p000 --limit 200")
    seen, _ = _follow(_state, "unique-cli ls scope_r --depth 2", max_bytes=24_000)
    assert seen == expected


def test_task_scope_hides_a_folder_in_a_tree_listed_whole(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Purpose: A small tree under a task scope lists only what the scope allows.
    Why this matters: Counting every file up front must not show a hidden one.
    Setup summary: 20 folders with 2 subfolders and 3 files each; the scope
    excludes one folder, whose ids never appear, and one call lists the rest.
    """
    expected = _build_tree(
        monkeypatch,
        api,
        top=20,
        subs=lambda i: 2,
        top_files=lambda i: 3,
        root_files=5,
    )
    expected = {i for i in expected if "p003" not in i}

    def make_state() -> ShellState:
        state = _state()
        state.workspace_metadata_filter = {
            "and": [
                {"path": ["folderIdPath"], "operator": "contains", "value": "scope_r"},
                {
                    "path": ["folderIdPath"],
                    "operator": "notContains",
                    "value": "scope_p003",
                },
            ]
        }
        return state

    def content_info(**params: Any) -> dict[str, Any]:
        return {"contentInfo": [r for r in api.files if r["id"] == params["contentId"]]}

    with patch("unique_sdk.Content.get_info", side_effect=content_info):
        seen, commands = _follow(
            make_state, "unique-cli ls scope_r --depth 2", max_bytes=24_000
        )
    assert seen == expected
    assert commands == 1


@pytest.mark.parametrize("seed", range(16))
def test_random_trees_stay_within_the_limit_and_reach_every_id(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch, seed: int
) -> None:
    """Purpose: Whatever the shape, no output passes the byte limit and no id is lost.
    Why this matters: The room is now filled close to the limit, so one wrong
    estimate would be cut by the harness.
    Setup summary: 16 seeded trees (1 to 150 folders, 0 to 6 subfolders with 0 to 3
    files, 0 to 12 files per folder, up to 150 files in the target, names up to
    120 characters, some multi-byte, some subfolder totals over-reported), at
    depth 2 (deeper files counted) and depth 3 (deeper files listed).
    """
    rng = random.Random(seed)
    sub_counts = [rng.randint(0, 6) for _ in range(150)]
    file_counts = [rng.randint(0, 12) for _ in range(150)]
    sub_files = rng.choice([0, 0, 1, 3])
    expected = _build_tree(
        monkeypatch,
        api,
        top=rng.randint(1, 150),
        subs=lambda i: sub_counts[i],
        top_files=lambda i: file_counts[i],
        root_files=rng.choice([0, 4, 60, 150]),
        name_tail=rng.choice(["", "x" * 30, "ü" * 60]),
        sub_files=sub_files,
    )
    if seed % 4 == 3:
        api.overcounted_folders = {
            f"scope_p{i:03d}" for i in range(0, 150, 3) if sub_counts[i]
        }
    depth = 2 + seed % 2
    if depth == 2:
        expected = {i for i in expected if "_s" not in i}
    seen, _ = _follow(
        _state, f"unique-cli ls scope_r --depth {depth}", max_bytes=24_000
    )
    assert seen == expected


@pytest.mark.parametrize(
    ("shape", "overcounted"),
    [
        ({"top": 110, "subs": 1, "files": 3, "tail": "w" * 20}, True),
        ({"top": 190, "files": 1, "root_files": 150, "tail": "x" * 40}, False),
        ({"top": 20, "files": 0, "root_files": 300, "tail": "y" * 60}, False),
        ({"top": 0, "root_files": 300, "tail": "y" * 60}, False),
        ({"top": 20, "subs": 9, "sub_files": 2, "tail": "z" * 84}, False),
        ({"top": 30, "subs": 5, "files": 16}, False),
    ],
)
@pytest.mark.parametrize("depth", [2, 3])
def test_tight_shapes_stay_within_the_output_limit(
    api: FakeApi,
    monkeypatch: pytest.MonkeyPatch,
    shape: dict[str, Any],
    overcounted: bool,
    depth: int,
) -> None:
    """Purpose: Shapes that fill a call to the last bytes stay within the limit.
    Why this matters: Each shape passed the limit once a single charge was left
    out: the room of a partly listed folder, the target's own files, the file
    count on a folder row, or the marker of an unopened folder.
    Setup summary: Six trees from the review of the first budget change, at
    depth 2 and 3, real limits; every printed command is followed.
    """
    expected = _build_tree(
        monkeypatch,
        api,
        top=shape["top"],
        subs=lambda i: shape.get("subs", 0),
        top_files=lambda i: shape.get("files", 0),
        root_files=shape.get("root_files", 0),
        name_tail=shape.get("tail", ""),
        sub_files=shape.get("sub_files", 0),
    )
    if overcounted:
        api.overcounted_folders = {f"scope_p{i:03d}" for i in range(shape["top"])}
    if depth == 2:
        expected = {i for i in expected if "_s" not in i}
    seen, _ = _follow(
        _state, f"unique-cli ls scope_r --depth {depth}", max_bytes=24_000
    )
    assert seen == expected


def test_several_folders_are_listed_as_one_tree(api: FakeApi) -> None:
    """Purpose: Several folders named in one call come back as one tree.
    Why this matters: One continuation command can now name every folder a call
    left unopened, in place of one call per folder.
    Setup summary: A and B, one level each: a row per folder named, its files
    and subfolders one step in, and the files below A1 counted.
    """
    out = cmd_ls(_state(), "scope_a", more_targets=["scope_b"])
    assert out.splitlines()[:5] == [
        "A/  scope_a",
        "  A1/ (+2 files below)  scope_a1",
        "  in_a.pdf  cont_in_a",
        "B/  scope_b",
        "  in_b.pdf  cont_in_b",
    ]
    assert (
        "3 folder(s), 2 file(s) shown, up to 1 level(s) deep in 2 of the folders named"
        in out
    )
    assert "Continue with" not in out
    assert "top.pdf" not in out
    deeper = cmd_ls(_state(), "scope_a", depth=2, more_targets=["scope_b"])
    assert "    A1x/ (+1 files below)  scope_a1x" in deeper
    assert "    in_a1.pdf  cont_in_a1" in deeper


def test_folder_outside_task_scope_is_denied_among_several(api: FakeApi) -> None:
    """Purpose: Each folder of a several-folder call passes the task scope check.
    Why this matters: A second target must not be a way around the scope
    (UN-21780, UN-28458).
    Setup summary: The scope admits B only; A is refused with the denial of a
    single target and nothing of it is read, B is listed.
    """

    def make_state() -> ShellState:
        state = _state()
        state.workspace_metadata_filter = {
            "path": ["folderIdPath"],
            "operator": "contains",
            "value": "scope_b",
        }
        return state

    def content_info(**params: Any) -> dict[str, Any]:
        return {"contentInfo": [r for r in api.files if r["id"] == params["contentId"]]}

    single = cmd_ls(make_state(), "scope_a", depth=2)
    with patch("unique_sdk.Content.get_info", side_effect=content_info):
        out = cmd_ls(make_state(), "scope_a", depth=2, more_targets=["scope_b"])
    assert single == (
        "ls: permission denied: target is outside your task scope "
        "(folders: /Reports/B)."
    )
    assert out.endswith(
        "not listed:\n"
        "  scope_a: permission denied: target is outside your task scope\n"
        "task scope: folders: /Reports/B"
    )
    assert out.startswith("B/  scope_b\n  in_b.pdf  cont_in_b")
    assert "in_a" not in out and "A1" not in out
    assert "scope_a" not in api.folder_calls
    assert all(f.get("value") != "scope_a" for f in api.content_filters)
    alone = cmd_ls(make_state(), "scope_a", depth=2, more_targets=["scope_a1"])
    assert is_ls_error_output(alone)
    assert alone.count("permission denied") == 2
    assert alone.count("task scope: folders: /Reports/B") == 1


def test_several_folders_take_no_paging_and_at_most_fifty(api: FakeApi) -> None:
    """Paging flags and more than 50 folders are refused before anything is read."""
    for kwargs in ({"skip": 5}, {"limit": 20}, {"all_items": True}):
        out = cmd_ls(_state(), "scope_a", more_targets=["scope_b"], **kwargs)
        assert out == LS_SEVERAL_PAGING_ERROR
    many = [f"scope_x{i}" for i in range(ls_tree.LS_MAX_TARGETS)]
    out = cmd_ls(_state(), "scope_a", depth=2, more_targets=many)
    assert out == "ls: at most 50 folders in one call"
    assert api.folder_calls == []


def test_click_and_shell_pass_several_folders() -> None:
    """Both entry points hand every folder after the first to ``more_targets``."""
    with (
        patch("unique_sdk.cli.cli.cmd_ls", return_value="ok") as cmd,
        patch("unique_sdk.cli.cli.LazyState.get", return_value=MagicMock()),
    ):
        result = CliRunner().invoke(main, ["ls", "scope_a", "scope_b", "--depth", "2"])
    assert result.exit_code == 0, result.output
    assert cmd.call_args.args[1] == "scope_a"
    assert cmd.call_args.kwargs["more_targets"] == ("scope_b",)
    assert cmd.call_args.kwargs["depth"] == 2
    shell = UniqueShell(_state())
    with patch("unique_sdk.cli.shell.cmd_ls", return_value="ok") as cmd:
        shell.do_ls("scope_a scope_b scope_a1 --depth 2")
    assert cmd.call_args.args[1] == "scope_a"
    assert cmd.call_args.kwargs["more_targets"] == ["scope_b", "scope_a1"]


def test_unopened_folders_are_grouped_into_few_commands() -> None:
    """Purpose: Unopened folders share commands sized for one call each.
    Why this matters: One command per folder was the call count of large trees.
    Setup summary: Known sizes fill a command up to the room; a single folder
    with one level left gets a one-level command; unknown sizes count as 1,000
    bytes; more than 12 commands fall back to 50 folders each.
    """
    sized = ls_tree._group_commands(
        {2: [("a", 90), ("b", 60), ("c", 30)], 1: [("d", None)]}, 100
    )
    assert sized == [
        "unique-cli ls a --depth 2",
        "unique-cli ls b c --depth 2",
        "unique-cli ls d --limit 200",
    ]
    unknown = ls_tree._group_commands({3: [(f"f{i}", None) for i in range(7)]}, 3_000)
    assert unknown == [
        "unique-cli ls f0 f1 f2 --depth 3",
        "unique-cli ls f3 f4 f5 --depth 3",
        "unique-cli ls f6 --depth 3",
    ]
    big = ls_tree._group_commands({2: [(f"g{i}", 5_000) for i in range(120)]}, 100)
    assert [len(c.split()) - 4 for c in big] == [50, 50, 20]


def test_tree_above_the_file_limit_is_followed_in_few_calls(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Purpose: A tree with more files than one call reads is packed like a small one.
    Why this matters: Above 500 files every folder was split half and half
    between folders and files, about one call per folder.
    Setup summary: 40 folders of 20 files with 40-character tails, 800 files,
    about 55 KB of rows: five calls reach every id, each within the limit.
    """
    expected = _build_tree(
        monkeypatch,
        api,
        top=40,
        subs=lambda i: 0,
        top_files=lambda i: 20,
        name_tail="x" * 40,
    )
    outputs: list[str] = []
    seen, commands = _follow(
        _state, "unique-cli ls scope_r --depth 2", max_bytes=24_000, outputs=outputs
    )
    assert seen == expected
    assert commands <= 5
    assert "800 files in this tree (all levels)" in outputs[0]
    assert "partly listed" not in outputs[0]
    assert len(outputs[0].encode("utf-8")) > 18_000


def test_continued_target_lists_each_of_its_files_once(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Purpose: A target cut by its subfolders shows its files window by window.
    Why this matters: ``--skip`` moves folders and files alike, so files shown
    past the cut came back in the next call.
    Setup summary: 150 files in the target and 150 folders with 110-character
    names, more rows than one call holds; across all calls every file of the
    target is a row exactly once.
    """
    expected = _build_tree(
        monkeypatch,
        api,
        top=150,
        subs=lambda i: 0,
        root_files=150,
        name_tail="x" * 106,
    )
    outputs: list[str] = []
    seen, _ = _follow(
        _state, "unique-cli ls scope_r --depth 2", max_bytes=24_000, outputs=outputs
    )
    assert seen == expected
    assert "--depth 2 --skip" in outputs[0]
    rows = [line for out in outputs for line in out.splitlines() if "cont_r" in line]
    assert len(rows) == 150


def test_continuation_past_the_read_limit_moves_forward(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Purpose: A target cut at 200 subfolders continues past them, whatever was read.
    Why this matters: Counting the subfolders used up the 2,000 files one call
    reads, the target's own files were then not read, and the continuation was
    ``--skip 0``: the same call again, with 23 ids never reached.
    Setup summary: 210 folders, each with one subfolder of 10 files, 3 files in
    the target, depth 2: one command for the subfolders after 200, one for the
    target's files; every printed command is new and every id is reached.
    """
    expected = _build_tree(
        monkeypatch,
        api,
        top=210,
        subs=lambda i: 1,
        root_files=3,
        sub_files=10,
    )
    expected = {i for i in expected if "_s" not in i}
    first = cmd_ls(_state(), depth=2)
    assert "folder limit 200 reached: showing subfolders 1-200 of 210." in first
    assert "stopped after reading 2003 files" in first
    assert "  unique-cli ls scope_r --depth 2 --skip 200\n" in first
    assert "  unique-cli ls scope_r --limit 200\n" in first
    assert "--skip 0" not in first and "cont_r" not in first
    seen, _ = _follow(_state, "unique-cli ls scope_r --depth 2", max_bytes=24_000)
    assert seen == expected


def test_cut_folder_without_a_new_row_prints_no_repeat() -> None:
    """Purpose: A continuation always starts past the row its call started at.
    Why this matters: ``--skip`` takes the smaller of the rows read per kind; with
    no row of one kind it named the call that printed it.
    Setup summary: A cut folder at rows 200 to 400: files read up to the cut
    share one command; no file row read gives the files their own command; no
    subfolder row read gives no tree command at all.
    """

    def folder(**fields: Any) -> ls_tree._Folder:
        base: dict[str, Any] = {"opened": True, "capped": True, "first_row": 200}
        return ls_tree._Folder(id="scope_x", name="X", level=0, **{**base, **fields})

    tree_at_400 = "unique-cli ls scope_x --depth 2 --skip 400"
    whole = folder(folders_read=400, files_read=400)
    assert ls_tree._continue_commands(whole, 2) == [tree_at_400]
    part = folder(folders_read=400, files_read=260)
    assert ls_tree._continue_commands(part, 2) == [
        "unique-cli ls scope_x --depth 2 --skip 260"
    ]
    no_file = folder(folders_read=400, files_read=200)
    assert ls_tree._continue_commands(no_file, 2) == [
        tree_at_400,
        "unique-cli ls scope_x --skip 200 --limit 200",
    ]
    no_row = folder(folders_read=200, files_read=200, files_complete=True)
    assert ls_tree._continue_commands(no_row, 2) == []
    files_only = folder(folders_read=200, files_read=230)
    assert ls_tree._continue_commands(files_only, 2) == [
        "unique-cli ls scope_x --skip 230 --limit 200"
    ]


@pytest.mark.parametrize("denied_first", [False, True])
def test_refused_folders_stay_within_the_output_limit(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch, denied_first: bool
) -> None:
    """Purpose: Refusals are part of the 24,000 bytes of a several-folder call.
    Why this matters: Each refused folder repeated the description of the task
    scope outside the budget: 8 listed folders and 42 refusals printed 39 KB.
    Setup summary: 50 folders named, the task scope admits 8 with 60 files
    each, more than one call holds, named before or after the other 42; every
    call stays within the limit, names the scope once, refuses each of the 42
    once with the text of a single denied ``ls`` and lists none of them.
    """
    _build_tree(
        monkeypatch,
        api,
        top=50,
        subs=lambda i: 0,
        top_files=lambda i: 60,
        name_tail="x" * 30,
    )
    allowed = [f"scope_p{i:03d}" for i in range(8)]
    denied = [f"scope_p{i:03d}" for i in range(8, 50)]

    def make_state() -> ShellState:
        state = _state()
        state.workspace_metadata_filter = {
            "or": [
                {"path": ["folderIdPath"], "operator": "contains", "value": fid}
                for fid in allowed
            ]
        }
        return state

    def content_info(**params: Any) -> dict[str, Any]:
        return {"contentInfo": [r for r in api.files if r["id"] == params["contentId"]]}

    single = cmd_ls(make_state(), denied[0], depth=2)
    hint = single.removeprefix(
        "ls: permission denied: target is outside your task scope ("
    ).removesuffix(").")
    assert hint != single and len(hint) > 300
    outputs: list[str] = []
    queue = [denied + allowed if denied_first else allowed + denied]
    with patch("unique_sdk.Content.get_info", side_effect=content_info):
        while queue:
            assert len(outputs) < 10
            targets = queue.pop(0)
            out = cmd_ls(make_state(), targets[0], more_targets=targets[1:])
            outputs.append(out)
            for line in out.splitlines():
                if line.startswith("  unique-cli ls "):
                    args = shlex.split(line)[2:]
                    queue.append([a for a in args if a.startswith("scope_")])
    assert max(len(out.encode("utf-8")) for out in outputs) <= 24_000
    assert all(out.count(f"task scope: {hint}") <= 1 for out in outputs)
    assert all(out.count(hint) <= 1 for out in outputs)
    everything = "\n".join(outputs)
    refusal = "permission denied: target is outside your task scope"
    for fid in denied:
        assert everything.count(f"{fid}: {refusal}\n") == 1
        assert f"/  {fid}" not in everything
        assert fid not in api.folder_calls
    for fid in allowed:
        assert everything.count(f"/  {fid}\n") == 1


def test_folder_named_below_another_named_folder_loses_no_id(
    api: FakeApi, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Purpose: Every folder named is listed as deep as asked, also below another one.
    Why this matters: A1 named after its parent A was refused as "listed above"
    while A showed it one level short: its files were counted, never listed.
    Setup summary: ``ls A A1`` lists A1 once, as a folder named on its own, with
    its file; A named by id and by path is listed once; a subfolder named after
    eight other folders, when its parent is already shown, gets its own command.
    """
    out = cmd_ls(_state(), "scope_a", more_targets=["scope_a1"])
    assert out.startswith(
        "A/  scope_a\n"
        "  in_a.pdf  cont_in_a\n"
        "A1/  scope_a1\n"
        "  A1x/  scope_a1x\n"
        "  in_a1.pdf  cont_in_a1\n"
    )
    assert "not listed" not in out and out.count("scope_a1\n") == 1
    with patch("unique_sdk.Folder.get_info", return_value={"id": "scope_a"}):
        twice = cmd_ls(_state(), "scope_a", more_targets=["scope_b", "/Reports/A"])
    assert twice.count("A/  scope_a\n") == 1
    assert "not listed" not in twice and "Continue with" not in twice

    expected = _build_tree(
        monkeypatch, api, top=9, subs=lambda i: 1, top_files=lambda i: 1, sub_files=2
    )
    named = [f"scope_p{i:03d}" for i in range(9)] + ["scope_p000_c00"]
    first = cmd_ls(_state(), named[0], more_targets=named[1:])
    assert "  C00/ (+2 files below)  scope_p000_c00\n" in first
    assert "not listed:" not in first and "cont_p000_c00_s0" not in first
    assert first.endswith("Continue with:\n  unique-cli ls scope_p000_c00 --limit 200")
    seen, calls = _follow(_state, f"unique-cli ls {' '.join(named)}")
    assert {"cont_p000_c00_s0", "cont_p000_c00_s1"} <= seen
    assert seen == {i for i in expected if "_s" not in i or "p000_c00" in i}
    assert calls == 2
    deeper = cmd_ls(_state(), named[0], depth=2, more_targets=named[1:])
    assert deeper.endswith("Continue with:\n  unique-cli ls scope_p000_c00 --depth 2")


def test_repeated_folders_count_once_and_paging_flags_are_refused(
    api: FakeApi,
) -> None:
    """A folder named many times is one target; ``--skip 0`` and ``--limit 50``
    typed with several folders are refused like any other paging value."""
    assert cmd_ls(_state(), "scope_a", more_targets=["scope_a"] * 60) == cmd_ls(
        _state(), "scope_a"
    )
    repeated = ["scope_b"] * 60
    assert "B/  scope_b" in cmd_ls(_state(), "scope_a", more_targets=repeated)
    for flags in (["--skip", "0"], ["--limit", "50"]):
        with (
            patch("unique_sdk.cli.cli.cmd_ls", return_value="ok") as cmd,
            patch("unique_sdk.cli.cli.LazyState.get", return_value=MagicMock()),
        ):
            result = CliRunner().invoke(main, ["ls", "scope_a", "scope_b", *flags])
        assert result.exit_code != 0 and LS_SEVERAL_PAGING_ERROR in result.output
        cmd.assert_not_called()
    shell = UniqueShell(_state())
    with (
        patch("unique_sdk.cli.shell.cmd_ls") as cmd,
        patch.object(shell, "_print") as printed,
    ):
        shell.do_ls("scope_a scope_b --skip 0")
    cmd.assert_not_called()
    assert printed.call_args.args[0] == LS_SEVERAL_PAGING_ERROR
