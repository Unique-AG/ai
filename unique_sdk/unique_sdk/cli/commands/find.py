"""``find``: locate files by part of their name without browsing folder by folder."""

from __future__ import annotations

import shlex
from typing import Any

import unique_sdk
from unique_sdk.cli.commands.ls_tree import TREE_MAX_OUTPUT_BYTES
from unique_sdk.cli.formatting import _pad_columns
from unique_sdk.cli.paths import canonical_folder_path
from unique_sdk.cli.state import ShellState

FIND_DEFAULT_LIMIT = 25
FIND_MAX_LIMIT = 100
FIND_MAX_SKIP = 100_000
FIND_MAX_QUERY_CHARS = 100
FIND_MAX_WORDS = 6
_NOTE_RESERVE_BYTES = 800
_REGEX_METACHARACTERS = frozenset(".^$*+?()[]{}|\\")


def _word_pattern(word: str) -> str:
    """Case-insensitive literal pattern for the server's case-sensitive regex match."""
    parts: list[str] = []
    for char in word:
        if char in _REGEX_METACHARACTERS:
            parts.append(f"\\{char}")
        elif char.lower() != char.upper():
            parts.append(f"[{char.lower()}{char.upper()}]")
        else:
            parts.append(char)
    return "".join(parts)


def _leaf(field: str, value: str) -> dict[str, Any]:
    return {"path": [field], "operator": "contains", "value": value}


def _name_filter(words: list[str]) -> dict[str, Any]:
    patterns = [_word_pattern(word) for word in words]
    return {
        "or": [
            {"and": [_leaf(field, pattern) for pattern in patterns]}
            for field in ("title", "key")
        ]
    }


def _search_roots(state: ShellState) -> list[str]:
    """Folder ids a search without ``--folder`` may cover; empty means everywhere."""
    if state.workspace_metadata_filter is not None:
        return state.navigable_folder_ids()
    return list(state.workspace_scope_ids)


def _scoped(state: ShellState) -> bool:
    return state.workspace_metadata_filter is not None or bool(
        state.workspace_scope_ids
    )


def _row_visible(state: ShellState, row: unique_sdk.Content.ContentInfo) -> bool:
    """Apply the gates ``ls`` applies before it shows a file in a folder."""
    owner = str(row.get("ownerId") or "")
    if not owner or not state.folder_navigable(owner):
        return False
    if state.workspace_metadata_filter is not None:
        return state.is_content_within_workspace(str(row.get("id", "")))
    return True


def _next_command(query: str, folder: str | None, skip: int, limit: int) -> str:
    parts = ["unique-cli find", shlex.quote(query)]
    if folder is not None:
        parts.append(f"--folder {shlex.quote(folder)}")
    parts.append(f"--skip {skip}")
    if limit != FIND_DEFAULT_LIMIT:
        parts.append(f"--limit {limit}")
    return " ".join(parts)


def is_find_error_output(output: str) -> bool:
    return output.startswith("find:")


def cmd_find(
    state: ShellState,
    query: str,
    *,
    folder: str | None = None,
    skip: int = 0,
    limit: int = FIND_DEFAULT_LIMIT,
) -> str:
    """List files whose name contains every word of *query*, in one call.

    Matching ignores case and looks at the title and the file name. Folders are
    not matched by name. Results obey the same task-scope gates as ``ls``: a
    file is shown only when ``ls`` would list it in its folder.
    """
    words = query.split()
    if not words:
        return "find: give part of a file name"
    if len(query) > FIND_MAX_QUERY_CHARS or len(words) > FIND_MAX_WORDS:
        return (
            f"find: use at most {FIND_MAX_WORDS} words and "
            f"{FIND_MAX_QUERY_CHARS} characters"
        )
    if not 1 <= limit <= FIND_MAX_LIMIT:
        return f"find: --limit must be between 1 and {FIND_MAX_LIMIT}"
    if not 0 <= skip <= FIND_MAX_SKIP:
        return f"find: --skip must be between 0 and {FIND_MAX_SKIP}"
    try:
        roots: list[str]
        if folder is not None:
            _, scope_id = state.resolve_path(folder)
            if scope_id is None:
                roots = _search_roots(state)
            elif not state.folder_navigable(scope_id):
                return (
                    f"find: permission denied: folder is outside your task scope "
                    f"({state.scope_denial_hint()})."
                )
            else:
                roots = [scope_id]
        else:
            roots = _search_roots(state)
        if _scoped(state) and not roots:
            return "find: no folder in your task scope can be searched by name"

        name_filter = _name_filter(words)
        metadata_filter: dict[str, Any] = name_filter
        if roots:
            folder_filter: dict[str, Any] = {
                "or": [_leaf("folderIdPath", root) for root in roots]
            }
            metadata_filter = {"and": [name_filter, folder_filter]}
        result = unique_sdk.Content.get_infos(
            user_id=state.config.user_id,
            company_id=state.config.company_id,
            metadataFilter=metadata_filter,
            skip=skip,
            take=limit,
        )
        rows = list(result.get("contentInfos", []))
        total = int(result.get("totalCount", skip + len(rows)))

        paths: dict[str, str] = {}
        visible: list[tuple[int, list[str]]] = []
        for index, row in enumerate(rows):
            if not _row_visible(state, row):
                continue
            owner = str(row["ownerId"])
            if owner not in paths:
                try:
                    paths[owner] = canonical_folder_path(
                        state.config.user_id, state.config.company_id, owner
                    )
                except (ValueError, unique_sdk.UniqueError):
                    paths[owner] = "(path unavailable)"
            name = str(row.get("title") or row.get("key") or "?")
            visible.append((index, [name, str(row.get("id", "?")), paths[owner]]))
    except (ValueError, unique_sdk.UniqueError) as e:
        return f"find: {e}"

    budget = TREE_MAX_OUTPUT_BYTES - _NOTE_RESERVE_BYTES
    kept = visible
    while kept and len("\n".join(_pad_columns([r for _, r in kept])).encode()) > budget:
        kept = kept[:-1]
    cut_at = visible[len(kept)][0] if len(kept) < len(visible) else None

    if not rows and skip == 0:
        return (
            f"no file name matches {query!r}. Folders are not searched by name: "
            "list folders with unique-cli ls."
        )
    lines = list(_pad_columns([r for _, r in kept])) if kept else []
    rows_read = cut_at if cut_at is not None else len(rows)
    read_to = skip + rows_read
    hidden = rows_read - len(kept)
    lines.append(
        f"{len(kept)} file(s) shown; rows {skip + 1}-{read_to} of {total} read"
        if rows
        else f"no rows after {skip} (of {total})"
    )
    if hidden:
        lines.append(f"{hidden} file(s) hidden by task scope")
    if cut_at is not None:
        lines.append(f"output limit {TREE_MAX_OUTPUT_BYTES} bytes reached")
    if read_to < total:
        lines.append(f"more: {_next_command(query, folder, read_to, limit)}")
    return "\n".join(lines)
