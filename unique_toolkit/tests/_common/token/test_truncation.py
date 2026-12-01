"""Tests for :func:`unique_toolkit._common.token.truncate_to_token_limit`."""

from __future__ import annotations

import pytest

from unique_toolkit._common.token import count_tokens, truncate_to_token_limit

MARKER = "\n\n<!-- truncated -->"


@pytest.mark.ai
def test_text_within_the_limit_is_returned_unchanged() -> None:
    text = "- one\n- two"

    assert truncate_to_token_limit(text, 1000, marker=MARKER) == text


@pytest.mark.ai
def test_long_text_is_cut_at_a_line_with_the_marker_within_the_limit() -> None:
    text = "\n".join(f"- Decision {i}: ship wave {i} after review." for i in range(200))

    result = truncate_to_token_limit(text, 120, marker=MARKER)

    assert count_tokens(result) <= 120
    assert result.endswith(MARKER)
    assert result.startswith("- Decision 0:")
    body = result.removesuffix(MARKER)
    # Whole lines only: every kept line is one of the original lines.
    assert all(line in text.split("\n") for line in body.split("\n"))


@pytest.mark.ai
def test_a_single_long_line_falls_back_to_a_token_cut() -> None:
    text = "word " * 2000

    result = truncate_to_token_limit(text, 50, marker=MARKER)

    assert count_tokens(result) <= 50
    assert result.endswith(MARKER)


@pytest.mark.ai
def test_empty_text_stays_empty() -> None:
    assert truncate_to_token_limit("", 10, marker=MARKER) == ""


@pytest.mark.ai
def test_a_cut_never_leaves_a_broken_character() -> None:
    text = "我非常渴望与人工智能一起工作" * 20

    for limit in range(1, 30):
        result = truncate_to_token_limit(text, limit)
        assert "\ufffd" not in result
        assert count_tokens(result) <= limit
