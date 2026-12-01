"""Tests for unique-cli memory read and memory write."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

import unique_sdk
from unique_sdk.cli.cli import main
from unique_sdk.cli.commands.user_memory import (
    MAX_PROFILE_BYTES,
    MAX_STDIN_BYTES,
    MEMORY_ACCESS_ENV,
    cmd_memory_read,
    cmd_memory_write,
    content_version,
    profile_body,
)

_PREVIOUS = (
    "---\n"
    "user_id: user-1\n"
    "schema_version: 1\n"
    "last_updated: 2026-11-01T00:00:00+00:00\n"
    "turn_count: 7\n"
    "---\n\n"
    "## Identity\n- Ada\n"
)
_VERSION = content_version(_PREVIOUS)


@pytest.fixture
def state() -> MagicMock:
    shell_state = MagicMock()
    shell_state.config.user_id = "user-1"
    shell_state.config.company_id = "company-1"
    return shell_state


@pytest.fixture
def enabled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(MEMORY_ACCESS_ENV, "1")


@pytest.fixture
def cli_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UNIQUE_USER_ID", "user-1")
    monkeypatch.setenv("UNIQUE_COMPANY_ID", "company-1")


@contextmanager
def _memory_api(
    *,
    document: str = _PREVIOUS,
    version: str = "2026-11-30T12:00:00.000Z",
    retrieve_exc: Exception | None = None,
    modify_exc: Exception | None = None,
) -> Iterator[tuple[MagicMock, MagicMock]]:
    retrieve_kwargs: dict[str, object] = (
        {"side_effect": retrieve_exc}
        if retrieve_exc is not None
        else {"return_value": SimpleNamespace(document=document, updatedAt=version)}
    )
    modify_kwargs: dict[str, object] = (
        {"side_effect": modify_exc} if modify_exc is not None else {}
    )
    with (
        patch.object(
            unique_sdk.ContextMemory, "retrieve", **retrieve_kwargs
        ) as retrieved,
        patch.object(unique_sdk.ContextMemory, "modify", **modify_kwargs) as modified,
    ):
        yield retrieved, modified


@pytest.mark.ai
def test_read_and_write_are_denied_without_the_platform_switch(
    state: MagicMock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(MEMORY_ACCESS_ENV, raising=False)
    with _memory_api() as (retrieved, modified):
        read = cmd_memory_read(state)
        write = cmd_memory_write(state, "## Identity\n- Bob\n", expect_version=_VERSION)

    assert read.startswith("memory: permission denied")
    assert write.startswith("memory: permission denied")
    retrieved.assert_not_called()
    modified.assert_not_called()


@pytest.mark.ai
@pytest.mark.usefixtures("enabled")
def test_read_prints_the_version_and_the_body_without_frontmatter(
    state: MagicMock,
) -> None:
    with _memory_api():
        output = cmd_memory_read(state)

    assert output == f"version: {_VERSION}\n\n## Identity\n- Ada"


@pytest.mark.ai
@pytest.mark.usefixtures("enabled")
def test_read_without_a_profile_reports_version_none(state: MagicMock) -> None:
    missing = unique_sdk.InvalidRequestError("not found", None, http_status=404)
    with _memory_api(retrieve_exc=missing):
        output = cmd_memory_read(state)

    assert output.startswith("version: none\n")


@pytest.mark.ai
@pytest.mark.usefixtures("enabled")
def test_the_version_follows_the_content_not_updated_at(state: MagicMock) -> None:
    with _memory_api(version="2026-12-01T14:50:51.214Z"):
        first = cmd_memory_read(state).splitlines()[0]
    with _memory_api(version="2026-12-01T14:50:51.164Z") as (_, modified):
        second = cmd_memory_read(state).splitlines()[0]
        saved = cmd_memory_write(
            state,
            "## Identity\n- Bob\n",
            expect_version=first.removeprefix("version: "),
        )

    assert first == second == f"version: {_VERSION}"
    assert saved.startswith("Memory saved")
    assert modified.call_count == 1


@pytest.mark.ai
@pytest.mark.usefixtures("enabled")
def test_a_failed_read_is_an_error_not_an_empty_profile(state: MagicMock) -> None:
    boom = unique_sdk.APIError("boom", None, http_status=500)
    with _memory_api(retrieve_exc=boom):
        output = cmd_memory_read(state)

    assert output.startswith("memory: read failed")


@pytest.mark.ai
@pytest.mark.usefixtures("enabled")
def test_write_keeps_the_turn_count_and_replaces_frontmatter(
    state: MagicMock,
) -> None:
    with _memory_api() as (_, modified):
        output = cmd_memory_write(
            state,
            "---\nuser_id: someone-else\nturn_count: 99\n---\n\n"
            "## Identity\n- Ada\n- Employer: Unique AG\n",
            expect_version=_VERSION,
        )

    assert output.startswith("Memory saved")
    document = modified.call_args.kwargs["document"]
    assert modified.call_args.kwargs["user_id"] == "user-1"
    assert document.startswith("---\nuser_id: user-1\nschema_version: 1\n")
    assert "turn_count: 7\n" in document
    assert "someone-else" not in document
    assert document.endswith("## Identity\n- Ada\n- Employer: Unique AG\n")


@pytest.mark.ai
@pytest.mark.usefixtures("enabled")
def test_write_is_refused_when_the_profile_changed_since_it_was_read(
    state: MagicMock,
) -> None:
    changed = _PREVIOUS + "- Employer: Unique AG\n"
    with _memory_api(document=changed) as (_, modified):
        output = cmd_memory_write(
            state, "## Identity\n- Bob\n", expect_version=_VERSION
        )

    assert output.startswith("memory: the profile changed since it was read")
    modified.assert_not_called()


@pytest.mark.ai
@pytest.mark.usefixtures("enabled")
def test_unchanged_body_is_not_written(state: MagicMock) -> None:
    with _memory_api() as (_, modified):
        output = cmd_memory_write(
            state, "## Identity\n- Ada\n", expect_version=_VERSION
        )

    assert output == "Memory unchanged; nothing was saved."
    modified.assert_not_called()


@pytest.mark.ai
@pytest.mark.usefixtures("enabled")
def test_first_profile_needs_version_none_and_starts_at_turn_count_zero(
    state: MagicMock,
) -> None:
    missing = unique_sdk.InvalidRequestError("not found", None, http_status=404)
    with _memory_api(retrieve_exc=missing) as (_, modified):
        output = cmd_memory_write(state, "## Identity\n- Ada\n", expect_version="none")

    assert output.startswith("Memory saved")
    assert "turn_count: 0\n" in modified.call_args.kwargs["document"]


@pytest.mark.ai
@pytest.mark.usefixtures("enabled")
@pytest.mark.parametrize(
    "text",
    ["", "  \n", "---\nuser_id: u\n---\n", "---\nuser_id: u\n---"],
)
def test_empty_profile_is_refused(state: MagicMock, text: str) -> None:
    with _memory_api() as (_, modified):
        output = cmd_memory_write(state, text, expect_version=_VERSION)

    assert output.startswith("memory: empty profile")
    modified.assert_not_called()


@pytest.mark.ai
@pytest.mark.usefixtures("enabled")
def test_a_body_without_a_section_heading_is_refused(state: MagicMock) -> None:
    with _memory_api() as (_, modified):
        output = cmd_memory_write(
            state,
            f"version: {_VERSION}\n\n## Identity\n- Ada\n",
            expect_version=_VERSION,
        )

    assert output.startswith("memory: the profile must start")
    modified.assert_not_called()


@pytest.mark.ai
@pytest.mark.parametrize(
    "text",
    [
        "---\r\nuser_id: u\r\n---\r\n\r\n## Identity\r\n- Ada\r\n",
        "---\n---\n## Identity\n- Ada\n",
        "---\nuser_id: u\nturn_count: 1\n---\n\n## Identity\n- Ada\n",
        "## Identity\r\n- Ada\r\n",
    ],
)
def test_frontmatter_and_line_endings_are_normalised(text: str) -> None:
    assert profile_body(text) == "## Identity\n- Ada"


@pytest.mark.ai
def test_empty_frontmatter_keeps_a_body_with_horizontal_rules() -> None:
    text = "---\n---\n## Identity\n- Ada\n---\n## Preferences\n- Tea\n"

    assert profile_body(text) == "## Identity\n- Ada\n---\n## Preferences\n- Tea"


@pytest.mark.ai
def test_frontmatter_closed_at_end_of_input_is_removed() -> None:
    assert profile_body("---\nuser_id: other\n---") == ""
    assert profile_body("---\nuser_id: other\n---\n\n## Identity\n") == "## Identity"


@pytest.mark.ai
@pytest.mark.usefixtures("enabled")
def test_the_size_limit_applies_to_the_body_not_the_frontmatter(
    state: MagicMock,
) -> None:
    body = "## Identity\n" + "x" * (MAX_PROFILE_BYTES - len("## Identity\n"))
    with _memory_api() as (_, modified):
        fits = cmd_memory_write(
            state, f"---\nuser_id: u\n---\n{body}", expect_version=_VERSION
        )
        too_big = cmd_memory_write(state, body + "x", expect_version=_VERSION)

    assert fits.startswith("Memory saved")
    assert too_big.startswith("memory: profile is larger")
    assert modified.call_count == 1


@pytest.mark.ai
@pytest.mark.usefixtures("cli_env")
def test_cli_refuses_before_reading_stdin_when_switched_off(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(MEMORY_ACCESS_ENV, raising=False)
    stdin = MagicMock()
    with (
        patch("unique_sdk.cli.cli.click.get_binary_stream", return_value=stdin),
        _memory_api(),
    ):
        result = CliRunner().invoke(
            main, ["memory", "write", "--expect-version", _VERSION]
        )

    assert result.exit_code == 1
    assert "memory: permission denied" in result.output
    stdin.read.assert_not_called()


@pytest.mark.ai
@pytest.mark.usefixtures("enabled", "cli_env")
def test_cli_refuses_oversized_stdin_without_reading_all_of_it() -> None:
    with _memory_api() as (_, modified):
        result = CliRunner().invoke(
            main,
            ["memory", "write", "--expect-version", _VERSION],
            input=b"## Identity\n" + b"x" * MAX_STDIN_BYTES,
        )

    assert result.exit_code == 1
    assert "memory: input is larger" in result.output
    modified.assert_not_called()


@pytest.mark.ai
@pytest.mark.usefixtures("enabled", "cli_env")
def test_cli_accepts_a_full_size_body_behind_frontmatter() -> None:
    body = b"## Identity\n" + b"x" * (MAX_PROFILE_BYTES - len(b"## Identity\n"))
    frontmatter = b"---\nuser_id: u\nturn_count: 3\n---\n"
    with _memory_api() as (_, modified):
        result = CliRunner().invoke(
            main,
            ["memory", "write", "--expect-version", _VERSION],
            input=frontmatter + body,
        )

    assert result.exit_code == 0, result.output
    assert modified.call_count == 1


@pytest.mark.ai
@pytest.mark.usefixtures("enabled", "cli_env")
def test_api_failure_is_reported_and_exits_non_zero() -> None:
    boom = unique_sdk.APIError("boom", None, http_status=500)
    with _memory_api(modify_exc=boom):
        result = CliRunner().invoke(
            main,
            ["memory", "write", "--expect-version", _VERSION],
            input="## Identity\n- Bob\n",
        )

    assert result.exit_code == 1
    assert "memory: save failed" in result.output


@pytest.mark.ai
@pytest.mark.usefixtures("enabled", "cli_env")
def test_cli_reads_the_profile_from_stdin() -> None:
    with _memory_api() as (_, modified):
        result = CliRunner().invoke(
            main,
            ["memory", "write", "--expect-version", _VERSION],
            input="## Identity\n- Bob\n",
        )

    assert result.exit_code == 0, result.output
    assert modified.call_args.kwargs["document"].endswith("## Identity\n- Bob\n")


@pytest.mark.ai
@pytest.mark.usefixtures("enabled", "cli_env")
def test_cli_read_prints_version_and_body() -> None:
    with _memory_api():
        result = CliRunner().invoke(main, ["memory", "read"])

    assert result.exit_code == 0, result.output
    assert result.output.startswith(f"version: {_VERSION}\n")


@pytest.mark.ai
@pytest.mark.usefixtures("enabled", "cli_env")
def test_cli_refuses_stdin_that_is_not_utf8() -> None:
    with _memory_api() as (_, modified):
        result = CliRunner().invoke(
            main,
            ["memory", "write", "--expect-version", _VERSION],
            input=b"## Identity\n- Caf\xe9\n",
        )

    assert result.exit_code == 1
    assert "memory: input is not valid UTF-8" in result.output
    modified.assert_not_called()
