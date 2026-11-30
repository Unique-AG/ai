"""Write the signed-in user's memory profile through the context-memory API.

The profile is addressed by user and company, never by a knowledge-base
folder, so a space's folder scope does not apply to it. The text arrives on
stdin and is never written to disk.
"""

from __future__ import annotations

import os
import re
from datetime import datetime, timezone

import unique_sdk
from unique_sdk.cli.state import ShellState

MEMORY_ERROR_PREFIX = "memory:"
MEMORY_WRITE_ENV = "UNIQUE_USER_MEMORY_WRITE"
MAX_PROFILE_BYTES = 256 * 1024

_FRONTMATTER_RE = re.compile(r"^---\n.*?\n---\n", re.DOTALL)
_TURN_COUNT_RE = re.compile(r"^turn_count:\s*(\d+)\s*$", re.MULTILINE)


def is_error_output(output: str) -> bool:
    """Return True if `output` is a memory command error message."""
    return output.startswith(MEMORY_ERROR_PREFIX)


def memory_write_enabled() -> bool:
    """True when the platform turned memory writes on for this turn."""
    return os.environ.get(MEMORY_WRITE_ENV, "") == "1"


def profile_body(text: str) -> str:
    """The profile without its YAML frontmatter."""
    return _FRONTMATTER_RE.sub("", text, count=1).strip()


def stored_profile(*, body: str, previous: str, user_id: str) -> str:
    """The stored document: platform frontmatter plus the given body."""
    timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return (
        "---\n"
        f"user_id: {user_id}\n"
        "schema_version: 1\n"
        f"last_updated: {timestamp}\n"
        f"turn_count: {_turn_count(previous)}\n"
        "---\n\n"
        f"{body}\n"
    )


def _turn_count(profile: str) -> int:
    frontmatter = _FRONTMATTER_RE.match(profile)
    if frontmatter is None:
        return 0
    match = _TURN_COUNT_RE.search(frontmatter.group(0))
    return int(match.group(1)) if match else 0


def _current_document(state: ShellState) -> str:
    try:
        current = unique_sdk.ContextMemory.retrieve(
            user_id=state.config.user_id,
            company_id=state.config.company_id,
        )
    except unique_sdk.UniqueError as e:
        if e.http_status == 404:
            return ""
        raise
    return getattr(current, "document", "") or ""


def cmd_memory_write(state: ShellState, text: str) -> str:
    """Replace the user's memory profile body with `text`."""
    if not memory_write_enabled():
        return (
            f"{MEMORY_ERROR_PREFIX} permission denied: user memory cannot be "
            "changed in this space."
        )
    if len(text.encode("utf-8")) > MAX_PROFILE_BYTES:
        return (
            f"{MEMORY_ERROR_PREFIX} profile is larger than "
            f"{MAX_PROFILE_BYTES} bytes; nothing was saved."
        )
    body = profile_body(text)
    if not body:
        return f"{MEMORY_ERROR_PREFIX} empty profile on stdin; nothing was saved."
    try:
        previous = _current_document(state)
        if previous and profile_body(previous) == body:
            return "Memory unchanged; nothing was saved."
        document = stored_profile(
            body=body, previous=previous, user_id=state.config.user_id
        )
        _ = unique_sdk.ContextMemory.modify(
            user_id=state.config.user_id,
            company_id=state.config.company_id,
            document=document,
        )
    except unique_sdk.UniqueError as e:
        return f"{MEMORY_ERROR_PREFIX} save failed: {e}"
    return f"Memory saved ({len(document.encode('utf-8'))} bytes)."
