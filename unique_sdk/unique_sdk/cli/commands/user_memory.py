"""Read and write the signed-in user's memory profile through the context-memory API.

The profile is addressed by user and company, never by a knowledge-base
folder, so a space's folder scope does not apply to it. Text moves through
stdin and stdout and is never written to disk.
"""

from __future__ import annotations

import hashlib
import os
import re
from datetime import datetime, timezone

import unique_sdk
from unique_sdk.cli.state import ShellState

MEMORY_ERROR_PREFIX = "memory:"
MEMORY_ACCESS_ENV = "UNIQUE_USER_MEMORY_ACCESS"
MAX_PROFILE_BYTES = 256 * 1024
# The whole of stdin is bounded too. The 16 KiB on top of the body limit is
# room for frontmatter, which is dropped before the body limit applies.
MAX_STDIN_BYTES = MAX_PROFILE_BYTES + 16 * 1024
NO_PROFILE_VERSION = "none"

# The empty case comes first so `---\n---` never scans ahead to a later
# `---` horizontal rule in the body.
_FRONTMATTER_RE = re.compile(r"^---\n(?:---|.*?\n---)[ \t]*(?:\n|\Z)", re.DOTALL)
_TURN_COUNT_RE = re.compile(r"^turn_count:\s*(\d+)\s*$", re.MULTILINE)


class _StoredProfile:
    __slots__ = ("document", "version")

    def __init__(self, *, document: str, version: str) -> None:
        self.document = document
        self.version = version


def is_error_output(output: str) -> bool:
    """Return True if `output` is a memory command error message."""
    return output.startswith(MEMORY_ERROR_PREFIX)


def memory_access_enabled() -> bool:
    """True when the platform turned memory access on for this turn."""
    return os.environ.get(MEMORY_ACCESS_ENV, "") == "1"


def access_denied_output() -> str:
    return (
        f"{MEMORY_ERROR_PREFIX} permission denied: user memory cannot be "
        "read or changed in this space."
    )


def profile_body(text: str) -> str:
    """The profile without its YAML frontmatter, with LF line endings."""
    normalized = text.replace("\r\n", "\n")
    return _FRONTMATTER_RE.sub("", normalized, count=1).strip()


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


def _load(state: ShellState) -> _StoredProfile:
    try:
        current = unique_sdk.ContextMemory.retrieve(
            user_id=state.config.user_id,
            company_id=state.config.company_id,
        )
    except unique_sdk.UniqueError as e:
        if e.http_status == 404:
            return _StoredProfile(document="", version=NO_PROFILE_VERSION)
        raise
    document = getattr(current, "document", "") or ""
    if not profile_body(document):
        return _StoredProfile(document="", version=NO_PROFILE_VERSION)
    return _StoredProfile(document=document, version=content_version(document))


def content_version(document: str) -> str:
    """The version of a stored document.

    A hash of the content, not the API's `updatedAt`: the read that creates a
    user's first profile reports a different `updatedAt` than every later read
    of the same document, which would refuse that user's first save.
    """
    digest = hashlib.sha256(document.encode("utf-8")).hexdigest()
    return f"sha256:{digest[:16]}"


def cmd_memory_read(state: ShellState) -> str:
    """The stored profile body, preceded by its version line."""
    if not memory_access_enabled():
        return access_denied_output()
    try:
        stored = _load(state)
    except unique_sdk.UniqueError as e:
        return f"{MEMORY_ERROR_PREFIX} read failed: {e}"
    body = profile_body(stored.document)
    if not body:
        return f"version: {NO_PROFILE_VERSION}\n\n(no memory profile yet)"
    return f"version: {stored.version}\n\n{body}"


def cmd_memory_write(state: ShellState, text: str, *, expect_version: str) -> str:
    """Replace the profile body with `text` if the stored version still matches."""
    if not memory_access_enabled():
        return access_denied_output()
    body = profile_body(text)
    if not body:
        return f"{MEMORY_ERROR_PREFIX} empty profile on stdin; nothing was saved."
    if len(body.encode("utf-8")) > MAX_PROFILE_BYTES:
        return (
            f"{MEMORY_ERROR_PREFIX} profile is larger than "
            f"{MAX_PROFILE_BYTES} bytes; nothing was saved."
        )
    if not body.startswith("## "):
        return (
            f"{MEMORY_ERROR_PREFIX} the profile must start with its first "
            "`## ` section heading; nothing was saved."
        )
    try:
        stored = _load(state)
        if stored.version != expect_version.strip():
            return (
                f"{MEMORY_ERROR_PREFIX} the profile changed since it was read "
                f"(now version {stored.version}). Run `unique-cli memory read` "
                "again and reapply the change; nothing was saved."
            )
        if profile_body(stored.document) == body:
            return "Memory unchanged; nothing was saved."
        document = stored_profile(
            body=body, previous=stored.document, user_id=state.config.user_id
        )
        _ = unique_sdk.ContextMemory.modify(
            user_id=state.config.user_id,
            company_id=state.config.company_id,
            document=document,
        )
    except unique_sdk.UniqueError as e:
        return f"{MEMORY_ERROR_PREFIX} save failed: {e}"
    return f"Memory saved ({len(document.encode('utf-8'))} bytes)."
