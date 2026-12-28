"""Tests for ``ls`` paging: --skip, --limit, --all and the truncation note (UN-27614)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from unique_sdk.cli.cli import main
from unique_sdk.cli.commands import navigation
from unique_sdk.cli.commands.navigation import (
    LS_DEFAULT_LIMIT,
    LS_MAX_LIMIT,
    cmd_ls,
    is_ls_error_output,
)
from unique_sdk.cli.config import Config
from unique_sdk.cli.shell import UniqueShell
from unique_sdk.cli.state import ShellState


def _state() -> ShellState:
    """A shell inside /Reports: the root lists no files of its own."""
    state = ShellState(
        Config(
            user_id="u1",
            company_id="c1",
            api_key="key",
            app_id="app",
            api_base="https://example.com",
        )
    )
    state._path = "/Reports"
    state._scope_id = "scope_r"
    return state


def _fake_infos(
    rows_key: str, rows: list[dict[str, Any]], calls: list[dict[str, Any]]
) -> Callable[..., dict[str, Any]]:
    """A paged endpoint: honours skip/take and rejects take > 100 like the server."""

    def get_infos(**params: Any) -> dict[str, Any]:
        skip = params.get("skip", 0)
        take = params.get("take", 50)
        assert 1 <= take <= 100
        calls.append({"skip": skip, "take": take})
        return {rows_key: rows[skip : skip + take], "totalCount": len(rows)}

    return get_infos


def _files(n: int) -> list[dict[str, Any]]:
    return [
        {
            "id": f"cont_{i:04d}",
            "key": f"file-{i:04d}.txt",
            "title": f"file-{i:04d}.txt",
            "mimeType": "text/plain",
            "byteSize": 10,
            "createdAt": "2025-01-01T00:00:00Z",
            "updatedAt": "2025-01-01T00:00:00Z",
        }
        for i in range(1, n + 1)
    ]


def _folders(n: int) -> list[dict[str, Any]]:
    return [
        {
            "id": f"scope_{i:04d}",
            "name": f"dir-{i:04d}",
            "createdAt": "2025-01-01T00:00:00Z",
            "updatedAt": "2025-01-01T00:00:00Z",
        }
        for i in range(1, n + 1)
    ]


class _Backend:
    def __init__(self, files: int, folders: int = 0) -> None:
        self.file_calls: list[dict[str, Any]] = []
        self.folder_calls: list[dict[str, Any]] = []
        self._patches = [
            patch(
                "unique_sdk.Content.get_infos",
                side_effect=_fake_infos("contentInfos", _files(files), self.file_calls),
            ),
            patch(
                "unique_sdk.Folder.get_folder_path",
                return_value={"folderPath": "/Reports"},
            ),
            patch(
                "unique_sdk.Folder.get_infos",
                side_effect=_fake_infos(
                    "folderInfos", _folders(folders), self.folder_calls
                ),
            ),
        ]

    def __enter__(self) -> _Backend:
        for p in self._patches:
            p.start()
        return self

    def __exit__(self, *_: object) -> None:
        for p in self._patches:
            p.stop()


def _rows(output: str, kind: str) -> list[str]:
    return [line for line in output.splitlines() if line.startswith(kind)]


@pytest.mark.ai
def test_cmd_ls_default_shows_50_and_says_the_rest_is_hidden() -> None:
    """Purpose: A truncated listing is never silent.
    Why this matters: A silent 50-row cap made agents loop (UN-27614).
    Setup summary: 120 files at the root; default limit.
    """
    with _Backend(files=120):
        out = cmd_ls(_state())
    assert len(_rows(out, "FILE")) == LS_DEFAULT_LIMIT
    assert "0 folder(s), 120 file(s)" in out
    assert "showing files 1-50 of 120" in out
    assert "--skip 50" in out
    assert "--all" in out


@pytest.mark.ai
def test_cmd_ls_complete_listing_has_no_paging_note() -> None:
    """Purpose: A listing that fits keeps its summary line and has no paging note.
    Why this matters: Existing callers parse the summary line; with no subfolder
    it stays the last line.
    Setup summary: 3 files, 2 folders; then 3 files and no folder.
    """
    with _Backend(files=3, folders=2):
        out = cmd_ls(_state())
    assert "\n2 folder(s), 3 file(s)" in out
    assert "showing" not in out and "more:" not in out
    with _Backend(files=3):
        assert cmd_ls(_state()).endswith("0 folder(s), 3 file(s)")


@pytest.mark.ai
def test_cmd_ls_names_depth_when_the_folder_has_subfolders() -> None:
    """Purpose: A first one-level listing with subfolders ends with the --depth command.
    Why this matters: Without it agents listed every subfolder with its own call.
    Setup summary: 2 folders and 3 files listed plainly, paged, and from the root;
    only the plain listing of a folder names --depth.
    """
    hint = (
        "\nsubfolders with their contents: unique-cli ls /Reports --depth 2"
        "\nfile by name: unique-cli find <part of name> --folder scope_r"
    )
    root = _state()
    root._path, root._scope_id = "/", None
    with _Backend(files=3, folders=2):
        out = cmd_ls(_state())
        others = [
            cmd_ls(_state(), skip=1),
            cmd_ls(_state(), limit=10),
            cmd_ls(_state(), all_items=True),
            cmd_ls(root),
        ]
    assert out.endswith("2 folder(s), 3 file(s)" + hint)
    assert all("--depth" not in other for other in others)
    assert all("unique-cli find" not in other for other in others)
    assert all("folder(s)" in other for other in others)


@pytest.mark.ai
def test_cmd_ls_names_find_once_and_only_when_the_folder_has_subfolders() -> None:
    """A plain listing names find once when it shows subfolders, and never without them."""
    with _Backend(files=3, folders=2):
        assert cmd_ls(_state()).count("unique-cli find") == 1
    with _Backend(files=3):
        assert "unique-cli find" not in cmd_ls(_state())


@pytest.mark.ai
def test_cmd_ls_depth_listing_does_not_name_find() -> None:
    """A --depth listing carries no find hint."""
    with _Backend(files=3, folders=2):
        out = cmd_ls(_state(), depth=2)
    assert "dir-0001" in out
    assert "unique-cli find" not in out


@pytest.mark.ai
@pytest.mark.parametrize("name_chars", range(590, 650, 3))
def test_cmd_ls_counts_the_hints_in_the_output_limit(name_chars: int) -> None:
    """A listing cut at the output limit stays within it with both hints printed."""
    folders = [{**row, "name": "d" * name_chars + row["name"]} for row in _folders(50)]
    with (
        _Backend(files=0),
        patch(
            "unique_sdk.Folder.get_infos",
            side_effect=_fake_infos("folderInfos", folders, []),
        ),
    ):
        out = cmd_ls(_state())
    assert "output limit 24000 bytes reached" in out
    assert out.count("--depth 2") == 1
    assert out.count("unique-cli find") == 1
    assert len(out.encode("utf-8")) <= 24_000


@pytest.mark.ai
def test_depth_hint_for_a_dashed_name_runs_in_cli_and_shell() -> None:
    """Purpose: The --depth hint for a folder named "-team" is a command that runs.
    Why this matters: Copied as `ls -team --depth 2`, the name is read as an option.
    Setup summary: Hint text, then the hinted words through click and the shell.
    """
    hint = navigation._depth_hint("-team")
    assert hint.endswith("unique-cli ls --depth 2 -- -team")
    assert navigation._depth_hint("/Reports").endswith(
        "unique-cli ls /Reports --depth 2"
    )
    with (
        patch("unique_sdk.cli.cli.LazyState.get", return_value=_state()),
        patch("unique_sdk.cli.cli.cmd_ls", return_value="ok") as cli_ls,
    ):
        result = CliRunner().invoke(main, ["ls", "--depth", "2", "--", "-team"])
    assert result.exit_code == 0, result.output
    assert "-team" in cli_ls.call_args.args + tuple(cli_ls.call_args.kwargs.values())
    shell = UniqueShell(_state())
    with (
        patch.object(shell, "_print"),
        patch("unique_sdk.cli.shell.cmd_ls", return_value="ok") as shell_ls,
    ):
        shell.do_ls("--depth 2 -- -team")
    assert shell_ls.call_args.args[1] == "-team"
    assert shell_ls.call_args.kwargs["depth"] == 2


@pytest.mark.ai
def test_cmd_ls_skip_pages_to_the_next_rows() -> None:
    """Purpose: --skip reaches rows past the first page.
    Why this matters: Needles at position 51+ must be reachable.
    Setup summary: 120 files; skip 50.
    """
    with _Backend(files=120):
        out = cmd_ls(_state(), skip=50)
    names = [line.split()[1] for line in _rows(out, "FILE")]
    assert names[0] == "file-0051.txt"
    assert names[-1] == "file-0100.txt"
    assert "showing files 51-100 of 120" in out
    assert "--skip 100" in out


@pytest.mark.ai
def test_cmd_ls_last_page_has_range_but_no_more_hint() -> None:
    """Purpose: The last page says where it ends and stops pointing forward.
    Why this matters: The agent must know the listing is complete.
    Setup summary: 120 files; skip 100.
    """
    with _Backend(files=120):
        out = cmd_ls(_state(), skip=100)
    assert len(_rows(out, "FILE")) == 20
    assert "showing files 101-120 of 120" in out
    assert "more:" not in out


@pytest.mark.ai
def test_cmd_ls_all_pages_in_batches_of_100() -> None:
    """Purpose: --all lists every row with server-legal page sizes.
    Why this matters: The server rejects take > 100.
    Setup summary: 230 files; --all.
    """
    with _Backend(files=230) as backend:
        out = cmd_ls(_state(), all_items=True)
    assert len(_rows(out, "FILE")) == 230
    assert "showing" not in out
    assert [c["take"] for c in backend.file_calls] == [100, 100, 100]
    assert [c["skip"] for c in backend.file_calls] == [0, 100, 200]


@pytest.mark.ai
def test_cmd_ls_all_stops_at_the_safety_cap(monkeypatch: pytest.MonkeyPatch) -> None:
    """Purpose: --all is bounded.
    Why this matters: One call must not page a whole knowledge base.
    Setup summary: more files than the cap; the output limit lifted.
    """
    monkeypatch.setattr(navigation, "TREE_MAX_OUTPUT_BYTES", 10**7)
    with _Backend(files=LS_MAX_LIMIT + 150) as backend:
        out = cmd_ls(_state(), all_items=True)
    assert len(_rows(out, "FILE")) == LS_MAX_LIMIT
    assert len(backend.file_calls) == LS_MAX_LIMIT // 100
    assert f"--skip {LS_MAX_LIMIT}" in out
    # --all restarts at row 0, so at the cap it would only repeat these rows.
    assert "--all" not in out


@pytest.mark.ai
def test_cmd_ls_later_page_does_not_offer_all() -> None:
    """Purpose: --all is only suggested when it reaches rows this call did not.
    Why this matters: --all restarts at row 0; offering it mid-listing loops (Bugbot).
    Setup summary: 230 files; skip 50.
    """
    with _Backend(files=230):
        out = cmd_ls(_state(), skip=50)
    assert "--skip 100" in out
    assert "--all" not in out


@pytest.mark.ai
def test_cmd_ls_limit_and_skip_apply_to_folders_and_files() -> None:
    """Purpose: Both row types page together.
    Why this matters: A folder with many sub-folders is capped like a file list.
    Setup summary: 70 folders, 70 files, limit 60.
    """
    with _Backend(files=70, folders=70):
        out = cmd_ls(_state(), limit=60)
    assert len(_rows(out, "DIR")) == 60
    assert len(_rows(out, "FILE")) == 60
    assert "folders 1-60 of 70" in out
    assert "files 1-60 of 70" in out
    assert "--limit 60" in out


@pytest.mark.ai
@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"skip": -1}, "--skip"),
        ({"limit": 0}, "--limit"),
        ({"limit": LS_MAX_LIMIT + 1}, "--limit"),
    ],
)
def test_cmd_ls_rejects_bad_numbers(kwargs: dict[str, int], message: str) -> None:
    """Purpose: Bad numbers fail before any API call.
    Why this matters: The one-shot CLI must exit non-zero.
    Setup summary: Negative skip, zero limit, limit above the cap.
    """
    with _Backend(files=1) as backend:
        out = cmd_ls(_state(), **kwargs)
    assert out.startswith("ls:")
    assert message in out
    assert is_ls_error_output(out) is True
    assert backend.file_calls == []


@pytest.mark.ai
@pytest.mark.parametrize("kwargs", [{"all_items": True}, {"skip": 5, "limit": 5}])
def test_cmd_ls_root_paging_never_reads_company_wide_files(
    kwargs: dict[str, Any],
) -> None:
    """Purpose: Paging at the root pages root folders only and never reads content.
    Why this matters: A company-wide file read there let an agent page the whole
    knowledge base as if it were top level (UN-24304).
    Setup summary: Root with 12 folders and a content backend that must stay unused.
    """
    state = _state()
    state._path = "/"
    state._scope_id = None
    with _Backend(files=500, folders=12) as backend:
        out = cmd_ls(state, **kwargs)
    assert backend.file_calls == []
    assert _rows(out, "FILE") == []
    assert "0 file(s)" in out
    assert len(backend.folder_calls) >= 1


@pytest.mark.ai
def test_cmd_ls_all_with_limit_is_rejected() -> None:
    """Purpose: --all together with --limit is an error, not a silent --all.
    Why this matters: The caller asked for a window the CLI would not honour.
    Setup summary: 120 files; --all with limit 20.
    """
    with _Backend(files=120) as backend:
        out = cmd_ls(_state(), limit=20, all_items=True)
    assert out == "ls: --all and --limit cannot be combined"
    assert is_ls_error_output(out) is True
    assert backend.file_calls == []


@pytest.mark.ai
def test_cmd_ls_skip_at_scoped_root_is_rejected() -> None:
    """Purpose: --skip at a task-scoped root says paging is unsupported.
    Why this matters: The root list is fixed; ignoring --skip hid that.
    Setup summary: Root with a workspace scope id; skip 50.
    """
    state = _state()
    state._path = "/"
    state._scope_id = None
    state.workspace_scope_ids = ["scope_a"]
    out = cmd_ls(state, skip=50)
    assert out == "ls: paging is not supported at the scoped root"
    assert is_ls_error_output(out) is True


@pytest.mark.ai
def test_cmd_ls_task_scope_note_says_rows_were_hidden() -> None:
    """Purpose: The paging note does not claim rows the task scope hid.
    Why this matters: "showing files 1-50" next to a shorter table misled agents.
    Setup summary: 120 files, task scope keeps the even-numbered ones.
    """
    state = _state()
    state.workspace_metadata_filter = {"and": []}
    with (
        _Backend(files=120),
        patch.object(
            ShellState, "folder_allowed_by_metadata_filter", return_value=True
        ),
        patch.object(
            ShellState,
            "is_content_within_workspace",
            side_effect=lambda cid: int(cid[-4:]) % 2 == 0,
        ),
    ):
        out = cmd_ls(state)
    assert len(_rows(out, "FILE")) == 25
    assert "read files 1-50 of 120 (25 file(s) hidden by task scope)" in out
    assert "showing" not in out
    assert "--skip 50" in out


@pytest.mark.ai
def test_cli_ls_flags_reach_cmd_ls() -> None:
    """Purpose: The Click command forwards --skip, --limit and --all.
    Why this matters: The agent calls the one-shot CLI.
    Setup summary: cmd_ls is mocked; three invocations.
    """
    runner = CliRunner()
    with (
        patch("unique_sdk.cli.cli.cmd_ls", return_value="ok") as mock_ls,
        patch("unique_sdk.cli.cli.LazyState.get", return_value=_state()),
    ):
        assert runner.invoke(main, ["ls", "/A", "--skip", "50"]).exit_code == 0
        assert runner.invoke(main, ["ls", "/A", "-l", "20"]).exit_code == 0
        assert runner.invoke(main, ["ls", "/A", "--all"]).exit_code == 0
    kwargs = [c.kwargs for c in mock_ls.call_args_list]
    assert kwargs[0] == {
        "skip": 50,
        "limit": LS_DEFAULT_LIMIT,
        "all_items": False,
        "depth": 1,
    }
    assert kwargs[1] == {"skip": 0, "limit": 20, "all_items": False, "depth": 1}
    assert kwargs[2] == {
        "skip": 0,
        "limit": LS_DEFAULT_LIMIT,
        "all_items": True,
        "depth": 1,
    }


@pytest.mark.ai
def test_cli_ls_bad_limit_exits_non_zero() -> None:
    """Purpose: A bad --limit is an error exit, not a listing.
    Why this matters: Agents read the exit code.
    Setup summary: --limit 0 through the Click command.
    """
    with patch("unique_sdk.cli.cli.LazyState.get", return_value=_state()):
        result = CliRunner().invoke(main, ["ls", "--limit", "0"])
    assert result.exit_code != 0


@pytest.mark.ai
@pytest.mark.parametrize(
    ("arg", "expected"),
    [
        ("", {"target": None, "skip": 0, "limit": LS_DEFAULT_LIMIT, "all": False}),
        ("/A --skip 50", {"target": "/A", "skip": 50, "limit": 50, "all": False}),
        ("-l 20 /A", {"target": "/A", "skip": 0, "limit": 20, "all": False}),
        ("--all", {"target": None, "skip": 0, "limit": 50, "all": True}),
        ("/A --limit=20", {"target": "/A", "skip": 0, "limit": 20, "all": False}),
        ("--skip=50 /A", {"target": "/A", "skip": 50, "limit": 50, "all": False}),
    ],
)
def test_shell_do_ls_parses_flags(arg: str, expected: dict[str, Any]) -> None:
    """Purpose: The REPL ls accepts the same flags as the CLI.
    Why this matters: Shell and one-shot mode must not differ.
    Setup summary: cmd_ls is mocked; arguments vary.
    """
    shell = UniqueShell(_state())
    with patch("unique_sdk.cli.shell.cmd_ls", return_value="ok") as mock_ls:
        shell.do_ls(arg)
    call: MagicMock = mock_ls.call_args
    assert call.args[1] == expected["target"]
    assert call.kwargs == {
        "skip": expected["skip"],
        "limit": expected["limit"],
        "all_items": expected["all"],
        "depth": 1,
    }


@pytest.mark.ai
@pytest.mark.parametrize("arg", ["--limit", "--limit x", "--bogus"])
def test_shell_do_ls_rejects_bad_arguments(arg: str) -> None:
    """Purpose: Bad REPL arguments print an ls error and call nothing.
    Why this matters: A typo must not list the wrong folder.
    Setup summary: Missing value, non-number, unknown flag.
    """
    shell = UniqueShell(_state())
    with (
        patch("unique_sdk.cli.shell.cmd_ls") as mock_ls,
        patch.object(shell, "_print") as mock_print,
    ):
        shell.do_ls(arg)
    mock_ls.assert_not_called()
    assert mock_print.call_args.args[0].startswith("ls:")


@pytest.mark.ai
def test_cmd_ls_all_is_cut_by_the_output_limit() -> None:
    """Purpose: --all stops at the output limit and continues after the rows shown.
    Why this matters: Harnesses shorten long shell output and would drop rows silently.
    Setup summary: 1,150 files with the real 24,000-byte limit.
    """
    with _Backend(files=LS_MAX_LIMIT + 150) as backend:
        out = cmd_ls(_state(), all_items=True)
    shown = len(_rows(out, "FILE"))
    assert len(out.encode("utf-8")) <= 24_000
    assert 0 < shown < LS_MAX_LIMIT
    assert f"--skip {shown} --limit {LS_MAX_LIMIT}" in out
    assert "output limit 24000 bytes reached" in out
    assert backend.file_calls and len(backend.file_calls) < LS_MAX_LIMIT // 100
