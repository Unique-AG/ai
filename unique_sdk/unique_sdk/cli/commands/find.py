"""``find``: locate files by part of their name without browsing folder by folder."""

from __future__ import annotations

import re
import shlex
import threading
import unicodedata
from typing import Any

import unique_sdk
from unique_sdk.cli.commands.ls_tree import TREE_MAX_OUTPUT_BYTES, TREE_WORKERS
from unique_sdk.cli.formatting import _pad_columns
from unique_sdk.cli.paths import canonical_folder_path, same_folder_path
from unique_sdk.cli.state import ShellState

FIND_DEFAULT_LIMIT = 25
FIND_MAX_LIMIT = 100
FIND_MAX_SKIP = 100_000
FIND_MAX_QUERY_CHARS = 100
FIND_MAX_WORDS = 6
FIND_TIME_LIMIT_S = 20.0
_NOTE_RESERVE_BYTES = 800
_NO_MATCH = (
    "no file name matches {query!r}. Folders are not searched by name: "
    "list folders with unique-cli ls."
)
_CELL_MAX_CHARS = 300
_IN_ANY_FOLDER = "scope_"
_TOO_SLOW = (
    "find: no result after {seconds:.0f} s, search stopped. Use a longer word or "
    "name a smaller folder with --folder."
)
_SHORT_WORDS = (
    "find: use a word of at least 3 letters or digits, or name a folder with --folder"
)
_THREE_LETTERS_OR_DIGITS = re.compile(r"[^\W_]{3}")
_REGEX_METACHARACTERS = frozenset(".^$*+?()[]{}|\\")
# Letters that str.lower() and str.upper() do not pair one to one: "ß" becomes
# "SS", and "Σ" is "σ" inside a word and "ς" at its end.
_CASE_FORMS = {char: forms for forms in ("ßẞ", "σςΣ") for char in forms}


def _char_pattern(char: str) -> str:
    if char in _REGEX_METACHARACTERS:
        return f"\\{char}"
    if char in _CASE_FORMS:
        return f"[{_CASE_FORMS[char]}]"
    lower, upper = char.lower(), char.upper()
    if lower != upper and len(lower) == 1 and len(upper) == 1:
        return f"[{lower}{upper}]"
    return char


def _word_pattern(word: str) -> str:
    """Case-insensitive literal pattern for the server's case-sensitive regex match.

    A letter such as "ü" matches as one character and as "u" plus a combining mark.
    """
    parts: list[str] = []
    for char in unicodedata.normalize("NFC", word):
        pattern = _char_pattern(char)
        decomposed = unicodedata.normalize("NFD", char)
        if decomposed != char:
            pattern = f"({pattern}|{''.join(map(_char_pattern, decomposed))})"
        parts.append(pattern)
    return "".join(parts)


class _SearchTimeout(Exception):
    """The server did not answer the name search within the time limit."""


def _get_infos_within(seconds: float, **params: Any) -> Any:
    """Run the content query on a daemon thread, so the command returns after
    *seconds* and the process can exit; raise ``_SearchTimeout`` at the limit."""
    outcome: dict[str, Any] = {}

    def run() -> None:
        try:
            outcome["result"] = unique_sdk.Content.get_infos(**params)
        except Exception as e:
            outcome["error"] = e

    worker = threading.Thread(target=run, daemon=True)
    worker.start()
    worker.join(seconds)
    if worker.is_alive():
        raise _SearchTimeout
    if "error" in outcome:
        raise outcome["error"]
    return outcome["result"]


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


def _has_long_word(words: list[str]) -> bool:
    # A combining mark is no letter and would break the run in a decomposed word.
    return any(
        _THREE_LETTERS_OR_DIGITS.search(unicodedata.normalize("NFC", word))
        for word in words
    )


def _search_roots(state: ShellState) -> list[str]:
    """Folder ids a search without ``--folder`` may cover; empty means everywhere."""
    if state.workspace_metadata_filter is not None:
        return state.navigable_folder_ids()
    return list(state.workspace_scope_ids)


def _owner_navigable(state: ShellState, owner: str) -> bool:
    """``state.folder_navigable`` for the folder of a hit, on its cached path."""
    if (
        state.workspace_metadata_filter is not None
        or not state.workspace_scope_ids
        or owner in state.workspace_scope_ids
    ):
        return state.folder_navigable(owner)
    path = state._resolve_scope_path(owner)
    if path is None:
        return False
    # Without a leading slash the path would be read relative to the current folder.
    target = path if path.startswith("/") else owner
    return state.is_folder_target_within_workspace(target)


def _row_visible(
    state: ShellState,
    row: unique_sdk.Content.ContentInfo,
    navigable: dict[str, bool],
) -> bool:
    """Apply the gates ``ls`` applies before it shows a file in a folder."""
    owner = str(row.get("ownerId") or "")
    if not owner or not navigable.get(owner, False):
        return False
    if state.workspace_metadata_filter is not None:
        return state.is_content_within_workspace(str(row.get("id", "")))
    return True


def _clip(text: str) -> str:
    """Keep one row far below the output limit, so a page always shows a row."""
    if len(text) <= _CELL_MAX_CHARS:
        return text
    return text[: _CELL_MAX_CHARS - 1] + "…"


def _more_line(query: str, folder: str | None, skip: int, limit: int) -> str:
    """The continuation command, or a note when ``--skip`` cannot go that far."""
    if skip > FIND_MAX_SKIP:
        return f"rows after {FIND_MAX_SKIP} cannot be read: use more words or --folder"
    return f"more: {_next_command(query, folder, skip, limit)}"


def _next_command(query: str, folder: str | None, skip: int, limit: int) -> str:
    options: list[str] = []
    if folder is not None:
        options.append(f"--folder {shlex.quote(folder)}")
    options.append(f"--skip {skip}")
    if limit != FIND_DEFAULT_LIMIT:
        options.append(f"--limit {limit}")
    if any(word.startswith("-") for word in query.split()):
        # A word with a leading dash would be read as an option: options first, then `--`.
        return " ".join(["unique-cli find", *options, "--", shlex.quote(query)])
    return " ".join(["unique-cli find", shlex.quote(query), *options])


def is_find_error_output(output: str) -> bool:
    """True for an error of ``find``: one line that starts with ``find:``. A listing
    has more lines, so a file titled ``find: ...`` is not read as an error."""
    return output.startswith("find:") and "\n" not in output


def cmd_find(
    state: ShellState,
    query: str,
    *,
    folder: str | None = None,
    skip: int = 0,
    limit: int = FIND_DEFAULT_LIMIT,
) -> str:
    """List files whose title or file name contains every word of *query*, ignoring
    case; a file is shown only when ``ls`` would list it in its folder."""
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
    filtered = state.workspace_metadata_filter is not None
    try:
        roots: list[str] = []
        next_folder = folder
        if folder is not None:
            resolved_path, scope_id = state.resolve_path(folder)
            if scope_id is not None:
                if not state.folder_navigable(scope_id):
                    return (
                        f"find: permission denied: folder is outside your task scope "
                        f"({state.scope_denial_hint()})."
                    )
                # The lookup by path can hand back an ancestor of the folder named.
                if not folder.startswith("scope_"):
                    actual = canonical_folder_path(
                        state.config.user_id, state.config.company_id, scope_id
                    )
                    if not same_folder_path(actual, resolved_path):
                        return (
                            f"find: cannot search {_clip(folder)}: "
                            f"resolved to {_clip(actual)} instead"
                        )
                roots = [scope_id]
                # A long path repeated in the next command could pass the output limit.
                next_folder = scope_id
            elif not filtered:
                roots = _search_roots(state)
        elif not filtered:
            roots = _search_roots(state)
        # Over the whole knowledge base only a word of three letters or digits
        # is answered fast; shorter words make the server check most files.
        if not roots and not filtered and not _has_long_word(words):
            return _SHORT_WORDS

        clauses: list[dict[str, Any]] = [_name_filter(words)]
        if state.workspace_metadata_filter is not None:
            clauses.append(state.workspace_metadata_filter)
        if roots:
            clauses.append({"or": [_leaf("folderIdPath", root) for root in roots]})
        elif not filtered:
            # Files attached to a chat have no folder; filtering them here, on the
            # server, keeps them from filling whole pages.
            clauses.append(_leaf("folderIdPath", _IN_ANY_FOLDER))
        metadata_filter = clauses[0] if len(clauses) == 1 else {"and": clauses}
        result = _get_infos_within(
            FIND_TIME_LIMIT_S,
            user_id=state.config.user_id,
            company_id=state.config.company_id,
            metadataFilter=metadata_filter,
            skip=skip,
            take=limit,
        )
        rows = list(result.get("contentInfos", []))
        total = int(result.get("totalCount", skip + len(rows)))

        state.remember_content_infos(rows)
        owners = list(dict.fromkeys(str(row.get("ownerId") or "") for row in rows))
        owners = [owner for owner in owners if owner]
        state.prefetch_scope_paths(owners, workers=TREE_WORKERS)
        navigable = {owner: _owner_navigable(state, owner) for owner in owners}
        visible: list[tuple[int, list[str]]] = []
        for index, row in enumerate(rows):
            if not _row_visible(state, row, navigable):
                continue
            owner = str(row["ownerId"])
            path = state._resolve_scope_path(owner) or "(path unavailable)"
            name = str(row.get("title") or row.get("key") or "?")
            visible.append((index, [_clip(name), str(row.get("id", "?")), _clip(path)]))
    except _SearchTimeout:
        return _TOO_SLOW.format(seconds=FIND_TIME_LIMIT_S)
    except (ValueError, unique_sdk.UniqueError) as e:
        return f"find: {' '.join(str(e).splitlines())}"

    budget = TREE_MAX_OUTPUT_BYTES - _NOTE_RESERVE_BYTES
    kept = visible
    while (
        len(kept) > 1
        and len("\n".join(_pad_columns([r for _, r in kept])).encode()) > budget
    ):
        kept = kept[:-1]
    cut_at = visible[len(kept)][0] if len(kept) < len(visible) else None

    if filtered and not kept:
        text = (
            f"no further file name matches {query!r}."
            if skip
            else _NO_MATCH.format(query=query)
        )
        if len(rows) == limit:
            text += "\n" + _more_line(query, next_folder, skip + len(rows), limit)
        return text
    if not filtered and not rows and skip == 0:
        return _NO_MATCH.format(query=query)
    lines = list(_pad_columns([r for _, r in kept])) if kept else []
    rows_read = cut_at if cut_at is not None else len(rows)
    read_to = skip + rows_read
    if filtered:
        lines.append(f"{len(kept)} file(s) shown")
        more = cut_at is not None or len(rows) == limit
    else:
        lines.append(
            f"{len(kept)} file(s) shown; rows {skip + 1}-{read_to} of {total} read"
            if rows
            else f"no rows after {skip} (of {total})"
        )
        more = read_to < total
    if cut_at is not None:
        lines.append(f"output limit {TREE_MAX_OUTPUT_BYTES} bytes reached")
    if more:
        lines.append(_more_line(query, next_folder, read_to, limit))
    return "\n".join(lines)
