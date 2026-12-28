"""Agents learn about ``find`` from the help text and the skills (UN-32275)."""

from __future__ import annotations

from pathlib import Path

import pytest
from click.testing import CliRunner

import unique_sdk
from unique_sdk.cli.cli import main

pytestmark = pytest.mark.ai

SKILLS = Path(unique_sdk.__file__).parent / "cli" / "skills"


def test_help_names_find_in_its_first_40_lines() -> None:
    """Agents often read only ``unique-cli --help | head -40``."""
    lines = CliRunner().invoke(main, ["--help"]).output.splitlines()
    assert any("unique-cli find" in line for line in lines[:40])


@pytest.mark.parametrize("skill", ["unique-cli-file-management", "unique-cli-search"])
def test_skill_body_names_find(skill: str) -> None:
    """The skill text tells agents to use ``find`` for a known name."""
    body = (SKILLS / skill / "SKILL.md").read_text().split("\n---\n", 1)[1]
    assert "unique-cli find" in body
