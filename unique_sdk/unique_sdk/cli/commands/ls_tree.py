"""``ls --depth N``: several folder levels in one listing (UN-32275)."""

from __future__ import annotations

import shlex
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any

import unique_sdk
from unique_sdk import Content, Folder
from unique_sdk.cli.formatting import _pad_columns
from unique_sdk.cli.metadata_filter import direct_children_filter
from unique_sdk.cli.state import ShellState

LS_MAX_DEPTH = 5
TREE_MAX_FOLDERS = 200
TREE_MAX_FILES = 500
TREE_WORKERS = 8
_PAGE = 100


@dataclass
class _Folder:
    id: str
    name: str
    level: int
    children: list[str] = field(default_factory=list)
    files: list[Content.ContentInfo] = field(default_factory=list)
    expanded: bool = False
    capped: bool = False
    files_below: int = 0


@dataclass
class _Walk:
    folders: dict[str, _Folder]
    unlistable: list[str]
    folder_limit_hit: bool


def _child_folders(state: ShellState, parent_id: str) -> list[Folder.FolderInfo]:
    rows: list[Folder.FolderInfo] = []
    while len(rows) <= TREE_MAX_FOLDERS:
        result = unique_sdk.Folder.get_infos(
            user_id=state.config.user_id,
            company_id=state.config.company_id,
            parentId=parent_id,
            skip=len(rows),
            take=_PAGE,
        )
        page = result.get("folderInfos", [])
        rows.extend(page)
        if len(page) < _PAGE:
            break
    return rows


def _list_or_error(
    state: ShellState, parent_id: str
) -> list[Folder.FolderInfo] | unique_sdk.UniqueError:
    try:
        return _child_folders(state, parent_id)
    except unique_sdk.UniqueError as e:
        return e


def _walk(state: ShellState, root_id: str, depth: int) -> _Walk:
    """Breadth-first folder walk; scope checks stay on the calling thread."""
    folders = {root_id: _Folder(id=root_id, name="", level=0)}
    unlistable: list[str] = []
    frontier = [root_id]
    limit_hit = False
    with ThreadPoolExecutor(max_workers=TREE_WORKERS) as pool:
        for level in range(1, depth + 1):
            if not frontier or limit_hit:
                break
            listings = list(pool.map(lambda fid: _list_or_error(state, fid), frontier))
            if state.workspace_metadata_filter is not None:
                state.prefetch_scope_paths(
                    (
                        str(info.get("id", ""))
                        for listing in listings
                        if not isinstance(listing, unique_sdk.UniqueError)
                        for info in listing
                    ),
                    workers=TREE_WORKERS,
                )
            next_frontier: list[str] = []
            for parent_id, listing in zip(frontier, listings):
                parent = folders[parent_id]
                if isinstance(listing, unique_sdk.UniqueError):
                    unlistable.append(parent_id)
                    continue
                parent.expanded = True
                for info in listing:
                    child_id = str(info.get("id", ""))
                    if not child_id or child_id in folders:
                        continue
                    if not state.folder_allowed_by_metadata_filter(child_id):
                        continue
                    if len(folders) - 1 >= TREE_MAX_FOLDERS:
                        parent.capped = True
                        limit_hit = True
                        continue
                    folders[child_id] = _Folder(
                        id=child_id, name=str(info.get("name", "?")), level=level
                    )
                    parent.children.append(child_id)
                    next_frontier.append(child_id)
            frontier = next_frontier
    return _Walk(folders, unlistable, limit_hit)


def _subtree_filter(scope_id: str) -> dict[str, Any]:
    return {"path": ["folderIdPath"], "operator": "contains", "value": scope_id}


def _query_files(
    state: ShellState, metadata_filter: dict[str, Any], *, stop_above: int | None
) -> tuple[list[Content.ContentInfo], int]:
    """Rows of *metadata_filter* and the API total; none when the total exceeds *stop_above*."""
    rows: list[Content.ContentInfo] = []
    total: int | None = None
    while True:
        result = unique_sdk.Content.get_infos(
            user_id=state.config.user_id,
            company_id=state.config.company_id,
            metadataFilter=metadata_filter,
            skip=len(rows),
            take=_PAGE,
        )
        page = result.get("contentInfos", [])
        if total is None:
            total = int(result.get("totalCount", len(page)))
            if stop_above is not None and total > stop_above:
                return [], total
        rows.extend(page)
        if len(page) < _PAGE or len(rows) >= total or len(rows) > TREE_MAX_FILES:
            return rows, max(total, len(rows))


def _files_per_folder(
    state: ShellState, folder_ids: list[str]
) -> tuple[list[Content.ContentInfo], bool]:
    """Files directly in each folder, shallow folders first; stops at the file cap."""
    rows: list[Content.ContentInfo] = []
    pool = ThreadPoolExecutor(max_workers=TREE_WORKERS)
    try:
        pages = pool.map(
            lambda fid: _query_files(
                state, direct_children_filter(fid), stop_above=None
            )[0],
            folder_ids,
        )
        for page in pages:
            rows.extend(page)
            if len(rows) > TREE_MAX_FILES:
                return rows[:TREE_MAX_FILES], True
        return rows, False
    finally:
        pool.shutdown(wait=True, cancel_futures=True)


def _path_ids(row: Content.ContentInfo) -> list[str]:
    metadata = row.get("metadata")
    raw = metadata.get("folderIdPath", "") if isinstance(metadata, dict) else ""
    return [p for p in str(raw).removeprefix("uniquepathid://").split("/") if p]


def _anchor(
    row: Content.ContentInfo, root_id: str, folders: dict[str, _Folder]
) -> str | None:
    """Deepest shown folder a deeper file sits under, or None if unreachable.

    A file is reachable only along folders the walk listed. When the chain
    breaks below a folder that was fully listed, the file sits in a folder a
    one-level ``ls`` would not show either, so it is left out.
    """
    ids = _path_ids(row)
    if root_id not in ids:
        return None
    last = root_id
    for folder_id in ids[ids.index(root_id) + 1 :]:
        if folder_id not in folders or folder_id not in folders[last].children:
            break
        last = folder_id
    folder = folders[last]
    return last if (not folder.expanded or folder.capped) else None


def _place_files(
    rows: Iterable[Content.ContentInfo], root_id: str, folders: dict[str, _Folder]
) -> None:
    for row in rows:
        owner = folders.get(str(row.get("ownerId", "")))
        if owner is not None and owner.expanded:
            owner.files.append(row)
            continue
        anchor = _anchor(row, root_id, folders)
        if anchor is not None:
            folders[anchor].files_below += 1


def _render(folders: dict[str, _Folder], root_id: str) -> list[list[str]]:
    rows: list[list[str]] = []

    def visit(folder_id: str, indent: str) -> None:
        folder = folders[folder_id]
        for child_id in sorted(folder.children, key=lambda c: folders[c].name.lower()):
            child = folders[child_id]
            label = f"{indent}{child.name}/"
            if child.files_below:
                label += f" (+{child.files_below} files below)"
            rows.append([label, child_id])
            visit(child_id, indent + "  ")
        for row in sorted(
            folder.files,
            key=lambda r: str(r.get("title") or r.get("key") or "").lower(),
        ):
            title = row.get("title") or row.get("key") or "?"
            rows.append([f"{indent}{title}", str(row.get("id", "?"))])

    visit(root_id, "")
    return rows


def list_tree(state: ShellState, *, label: str, scope_id: str, depth: int) -> str:
    """List *scope_id* and the folders below it, *depth* levels deep."""
    walk = _walk(state, scope_id, depth)
    if scope_id in walk.unlistable:
        return f"ls: cannot list {label} (not listable)"
    rows, total_files = _query_files(
        state, _subtree_filter(scope_id), stop_above=TREE_MAX_FILES
    )
    per_folder = total_files > TREE_MAX_FILES
    file_limit_hit = False
    if per_folder:
        opened = [f.id for f in walk.folders.values() if f.expanded]
        rows, file_limit_hit = _files_per_folder(state, opened)
    hidden = 0
    if state.workspace_metadata_filter is not None and rows:
        state.remember_content_infos(rows)
        state.prefetch_scope_paths(
            (str(r.get("ownerId", "")) for r in rows), workers=TREE_WORKERS
        )
        kept = [
            r for r in rows if state.is_content_within_workspace(str(r.get("id", "")))
        ]
        hidden = len(rows) - len(kept)
        rows = kept
    _place_files(rows, scope_id, walk.folders)

    table = _render(walk.folders, scope_id)
    output = "\n".join(_pad_columns(table)) if table else "(empty)"
    shown_folders = len(walk.folders) - 1
    shown_files = sum(len(f.files) for f in walk.folders.values())
    below = sum(f.files_below for f in walk.folders.values())
    lines = [
        f"\n{shown_folders} folder(s), {shown_files} file(s) shown, up to {depth} level(s) deep"
    ]
    if hidden:
        lines.append(f"({hidden} file(s) hidden by task scope)")
    quoted = shlex.quote(label)
    if per_folder:
        lines.append(
            f"{total_files} files in this tree: files deeper than {depth} level(s) "
            "are not counted."
        )
    if file_limit_hit:
        lines.append(
            f"file limit {TREE_MAX_FILES} reached: some files not shown. "
            f"List one subfolder (unique-cli ls <id> --depth {depth}) or use unique-cli search."
        )
    if below:
        lines.append(
            f"(+N files below) marks folders with files deeper than {depth} level(s): "
            f"unique-cli ls <id> --depth {min(depth + 1, LS_MAX_DEPTH)}"
        )
    if walk.folder_limit_hit:
        lines.append(
            f"folder limit {TREE_MAX_FOLDERS} reached: some folders not shown. "
            f"Run: unique-cli ls {quoted} --depth {max(depth - 1, 1)}, or list a subfolder."
        )
    if walk.unlistable:
        lines.append("not listable: " + ", ".join(walk.unlistable))
    return output + "\n".join(lines)
