"""Tests for unique-cli memory write."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

import unique_sdk
from unique_sdk.cli.cli import main
from unique_sdk.cli.commands.user_memory import (
    MAX_PROFILE_BYTES,
    MEMORY_WRITE_ENV,
    cmd_memory_write,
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


@pytest.fixture
def state() -> MagicMock:
    shell_state = MagicMock()
    shell_state.config.user_id = "user-1"
    shell_state.config.company_id = "company-1"
    return shell_state


@pytest.fixture
def enabled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(MEMORY_WRITE_ENV, "1")


def _patch_memory(*, document: str = _PREVIOUS, retrieve_exc: Exception | None = None):
    retrieve = (
        patch.object(unique_sdk.ContextMemory, "retrieve", side_effect=retrieve_exc)
        if retrieve_exc is not None
        else patch.object(
            unique_sdk.ContextMemory,
            "retrieve",
            return_value=SimpleNamespace(document=document),
        )
    )
    modify = patch.object(unique_sdk.ContextMemory, "modify")
    return retrieve, modify


@pytest.mark.ai
def test_write_is_denied_without_the_platform_switch(
    state: MagicMock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(MEMORY_WRITE_ENV, raising=False)
    retrieve, modify = _patch_memory()
    with retrieve as retrieved, modify as modified:
        output = cmd_memory_write(state, "## Identity\n- Bob\n")

    assert output.startswith("memory: permission denied")
    retrieved.assert_not_called()
    modified.assert_not_called()


@pytest.mark.ai
@pytest.mark.usefixtures("enabled")
def test_write_keeps_the_turn_count_and_replaces_frontmatter(
    state: MagicMock,
) -> None:
    retrieve, modify = _patch_memory()
    with retrieve, modify as modified:
        output = cmd_memory_write(
            state,
            "---\nuser_id: someone-else\nturn_count: 99\n---\n\n"
            "## Identity\n- Ada\n- Employer: Unique AG\n",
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
def test_unchanged_body_is_not_written(state: MagicMock) -> None:
    retrieve, modify = _patch_memory()
    with retrieve, modify as modified:
        output = cmd_memory_write(state, "## Identity\n- Ada\n")

    assert output == "Memory unchanged; nothing was saved."
    modified.assert_not_called()


@pytest.mark.ai
@pytest.mark.usefixtures("enabled")
def test_first_profile_starts_at_turn_count_zero(state: MagicMock) -> None:
    missing = unique_sdk.InvalidRequestError("not found", None, http_status=404)
    retrieve, modify = _patch_memory(retrieve_exc=missing)
    with retrieve, modify as modified:
        output = cmd_memory_write(state, "## Identity\n- Ada\n")

    assert output.startswith("Memory saved")
    assert "turn_count: 0\n" in modified.call_args.kwargs["document"]


@pytest.mark.ai
@pytest.mark.usefixtures("enabled")
@pytest.mark.parametrize("text", ["", "  \n", "---\nuser_id: u\n---\n"])
def test_empty_profile_is_refused(state: MagicMock, text: str) -> None:
    retrieve, modify = _patch_memory()
    with retrieve, modify as modified:
        output = cmd_memory_write(state, text)

    assert output.startswith("memory: empty profile")
    modified.assert_not_called()


@pytest.mark.ai
@pytest.mark.usefixtures("enabled")
def test_oversized_profile_is_refused(state: MagicMock) -> None:
    retrieve, modify = _patch_memory()
    with retrieve, modify as modified:
        output = cmd_memory_write(state, "x" * (MAX_PROFILE_BYTES + 1))

    assert output.startswith("memory: profile is larger")
    modified.assert_not_called()


@pytest.mark.ai
@pytest.mark.usefixtures("enabled")
def test_api_failure_is_reported_and_exits_non_zero(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("UNIQUE_USER_ID", "user-1")
    monkeypatch.setenv("UNIQUE_COMPANY_ID", "company-1")
    boom = unique_sdk.APIError("boom", None, http_status=500)
    with (
        patch.object(
            unique_sdk.ContextMemory,
            "retrieve",
            return_value=SimpleNamespace(document=_PREVIOUS),
        ),
        patch.object(unique_sdk.ContextMemory, "modify", side_effect=boom),
    ):
        result = CliRunner().invoke(
            main, ["memory", "write"], input="## Identity\n- Bob\n"
        )

    assert result.exit_code == 1
    assert "memory: save failed" in result.output


@pytest.mark.ai
@pytest.mark.usefixtures("enabled")
def test_cli_reads_the_profile_from_stdin(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("UNIQUE_USER_ID", "user-1")
    monkeypatch.setenv("UNIQUE_COMPANY_ID", "company-1")
    retrieve, modify = _patch_memory()
    with retrieve, modify as modified:
        result = CliRunner().invoke(
            main, ["memory", "write"], input="## Identity\n- Bob\n"
        )

    assert result.exit_code == 0, result.output
    assert modified.call_args.kwargs["document"].endswith("## Identity\n- Bob\n")
