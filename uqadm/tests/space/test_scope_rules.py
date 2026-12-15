"""Tests for scope rule handling in space upsert and migrate."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from uqadm.space.migrate import (
    build_update_kwargs,
    cmd_migrate,
    scope_rule_params_from_source,
)
from uqadm.space.upsert import cmd_upsert

_RULES = [
    {"id": "r1", "title": "knowledge-base", "rule": {"or": []}, "companyId": "c"},
    {"id": "r2", "title": "advanced-filter", "rule": {"and": []}, "isAdvanced": True},
]


def _space(**extra: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": "space_src",
        "name": "Space",
        "fallbackModule": "fallback",
        "modules": [{"id": "m_src", "name": "alpha"}],
        "scopeRules": list(_RULES),
    }
    base.update(extra)
    return base


def _cfg(base: str = "https://api.example/public") -> MagicMock:
    return MagicMock(user_id="u", company_id="c", api_base=base)


def _write_snapshot(tmp_path: Path, payload: dict[str, Any]) -> Path:
    path = tmp_path / "snap.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_scope_rule_params_drop_source_only_fields() -> None:
    assert scope_rule_params_from_source(_RULES) == [
        {"title": "knowledge-base", "rule": {"or": []}, "isAdvanced": False},
        {"title": "advanced-filter", "rule": {"and": []}, "isAdvanced": True},
    ]
    assert scope_rule_params_from_source(None) == []


def test_build_update_kwargs_keeps_rules_for_null_and_clears_for_empty() -> None:
    assert "scopeRules" not in build_update_kwargs(_space(scopeRules=None))
    assert build_update_kwargs(_space(scopeRules=[]))["scopeRules"] == []


@patch("uqadm.space.upsert.config_for_slot")
def test_upsert_rejects_non_list_scope_rules(
    mock_cfg: MagicMock, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    mock_cfg.return_value = _cfg()
    path = _write_snapshot(tmp_path, _space(scopeRules={}))
    with (
        patch("uqadm.space.upsert.Space.create_space") as mock_create,
        pytest.raises(SystemExit) as exc_info,
    ):
        cmd_upsert(
            path,
            "qa",
            target_space_id=None,
            dry_run=False,
            cwd=None,
            no_access=True,
            with_scope_rules=True,
        )
    assert exc_info.value.code == 2
    mock_create.assert_not_called()
    assert "'scopeRules' must be a list or null" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("rules", "expected_note"),
    [
        (_RULES, "these replace the destination's scope rules"),
        ([], "the destination's scope rules will be cleared"),
    ],
)
@patch("uqadm.space.upsert.config_for_slot")
def test_upsert_with_scope_rules_sends_rules_and_reports_them(
    mock_cfg: MagicMock,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    rules: list[dict[str, Any]],
    expected_note: str,
) -> None:
    mock_cfg.return_value = _cfg()
    path = _write_snapshot(tmp_path, _space(scopeRules=rules))
    with (
        patch(
            "uqadm.space.upsert.Space.get_space",
            return_value={"modules": [{"id": "m_dst", "name": "alpha"}]},
        ),
        patch("uqadm.space.upsert.Space.update_space") as mock_update,
    ):
        cmd_upsert(
            path,
            "qa",
            target_space_id="space_dst",
            dry_run=False,
            cwd=None,
            no_access=True,
            with_scope_rules=True,
        )
    assert mock_update.call_args.kwargs["scopeRules"] == scope_rule_params_from_source(
        rules
    )
    assert expected_note in capsys.readouterr().err


@pytest.mark.parametrize(
    ("dst_base", "expect_rules"),
    [("https://api.example/public", True), ("https://other.example/public", False)],
)
def test_migrate_create_sends_rules_only_within_one_environment(
    dst_base: str, expect_rules: bool
) -> None:
    src_cfg, dst_cfg = _cfg(), _cfg(dst_base)
    with (
        patch(
            "uqadm.space.migrate.config_for_slot",
            side_effect=lambda slot, cwd=None: src_cfg if slot == "a" else dst_cfg,
        ),
        patch("uqadm.space.migrate.Space.get_space", return_value=_space()),
        patch(
            "uqadm.space.migrate.Space.create_space", return_value={"id": "new"}
        ) as mock_create,
    ):
        cmd_migrate(
            "a:space_src",
            "b:",
            dry_run=False,
            with_knowledge=False,
            no_access=True,
        )
    sent = mock_create.call_args.kwargs
    assert ("scopeRules" in sent) is expect_rules
