"""``ls --depth N``: several folder levels in one listing."""

from __future__ import annotations

import shlex
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from itertools import islice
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
TREE_MAX_SCANNED = 2000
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
    root_rows: int
    root_total: int


@dataclass
class _Listing:
    rows: list[Folder.FolderInfo]
    total: int
    truncated: bool


def _child_folders(state: ShellState, parent_id: str) -> _Listing:
    rows: list[Folder.FolderInfo] = []
    while True:
        result = unique_sdk.Folder.get_infos(
            user_id=state.config.user_id,
            company_id=state.config.company_id,
            parentId=parent_id,
            skip=len(rows),
            take=_PAGE,
        )
        page = result.get("folderInfos", [])
        rows.extend(page)
        total = int(result.get("totalCount", len(rows)))
        if len(page) < _PAGE or len(rows) >= total:
            return _Listing(rows, total, False)
        if len(rows) > TREE_MAX_FOLDERS:
            return _Listing(rows, total, True)


def _list_or_error(
    state: ShellState, parent_id: str
) -> _Listing | unique_sdk.UniqueError:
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
    root_rows = root_total = 0
    with ThreadPoolExecutor(max_workers=TREE_WORKERS) as pool:
        for level in range(1, depth + 1):
            if not frontier or limit_hit:
                break
            budget = TREE_MAX_FOLDERS - (len(folders) - 1)
            if budget <= 0:
                limit_hit = True
                break
            listings = list(pool.map(lambda fid: _list_or_error(state, fid), frontier))
            if state.workspace_metadata_filter is not None:
                child_ids = (
                    str(info.get("id", ""))
                    for listing in listings
                    if not isinstance(listing, unique_sdk.UniqueError)
                    for info in listing.rows
                )
                state.prefetch_scope_paths(
                    islice(child_ids, budget), workers=TREE_WORKERS
                )
            next_frontier: list[str] = []
            for parent_id, listing in zip(frontier, listings):
                parent = folders[parent_id]
                if isinstance(listing, unique_sdk.UniqueError):
                    unlistable.append(parent_id)
                    continue
                if parent_id == root_id:
                    root_rows, root_total = len(listing.rows), listing.total
                parent.expanded = True
                if listing.truncated:
                    parent.capped = True
                    limit_hit = True
                for info in listing.rows:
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
    return _Walk(folders, unlistable, limit_hit, root_rows, root_total)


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


def _in_scope(
    state: ShellState, rows: list[Content.ContentInfo]
) -> list[Content.ContentInfo]:
    if state.workspace_metadata_filter is None or not rows:
        return rows
    state.remember_content_infos(rows)
    state.prefetch_scope_paths(
        (str(r.get("ownerId", "")) for r in rows), workers=TREE_WORKERS
    )
    return [r for r in rows if state.is_content_within_workspace(str(r.get("id", "")))]


def _folder_page(
    state: ShellState, folder_id: str, skip: int, take: int
) -> tuple[list[Content.ContentInfo], int] | unique_sdk.UniqueError:
    try:
        result = unique_sdk.Content.get_infos(
            user_id=state.config.user_id,
            company_id=state.config.company_id,
            metadataFilter=direct_children_filter(folder_id),
            skip=skip,
            take=take,
        )
    except unique_sdk.UniqueError as e:
        return e
    page = result.get("contentInfos", [])
    return page, int(result.get("totalCount", skip + len(page)))


@dataclass
class _PerFolder:
    rows: list[Content.ContentInfo]
    scanned: int
    hidden: int
    limit_hit: bool
    scan_limit_hit: bool
    failed: list[str]


def _scan_take(scanned: int) -> int:
    return max(1, min(_PAGE, TREE_MAX_SCANNED + 1 - scanned))


def _files_per_folder(state: ShellState, folder_ids: list[str]) -> _PerFolder:
    """In-scope files directly in each folder, shallow folders first, up to the cap.

    First pages are fetched one batch of workers at a time, sized to the scan budget."""
    kept: list[Content.ContentInfo] = []
    scanned = 0
    failed: list[str] = []
    with ThreadPoolExecutor(max_workers=TREE_WORKERS) as pool:
        for start in range(0, len(folder_ids), TREE_WORKERS):
            batch = folder_ids[start : start + TREE_WORKERS]
            take = _scan_take(scanned)
            firsts = list(
                pool.map(lambda fid: _folder_page(state, fid, 0, take), batch)
            )
            for folder_id, result in zip(batch, firsts):
                offset = 0
                while True:
                    if isinstance(result, unique_sdk.UniqueError):
                        failed.append(folder_id)
                        break
                    page, total = result
                    offset += len(page)
                    scanned += len(page)
                    kept.extend(_in_scope(state, page))
                    if len(kept) > TREE_MAX_FILES or scanned > TREE_MAX_SCANNED:
                        capped = len(kept) > TREE_MAX_FILES
                        return _PerFolder(
                            kept[:TREE_MAX_FILES],
                            scanned,
                            scanned - len(kept),
                            capped,
                            not capped,
                            failed,
                        )
                    if offset >= total:
                        break
                    if not page:
                        failed.append(folder_id)
                        break
                    result = _folder_page(state, folder_id, offset, _scan_take(scanned))
    return _PerFolder(kept, scanned, scanned - len(kept), False, False, failed)


def _path_ids(row: Content.ContentInfo) -> list[str]:
    metadata = row.get("metadata")
    raw = metadata.get("folderIdPath", "") if isinstance(metadata, dict) else ""
    return [p for p in str(raw).removeprefix("uniquepathid://").split("/") if p]


def _anchor(
    row: Content.ContentInfo, root_id: str, folders: dict[str, _Folder]
) -> str | None:
    """Deepest listed folder a deeper file sits under; None when the folder chain
    breaks below a fully listed folder, as one-level ``ls`` would not show it."""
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
    total_files: int | None
    try:
        rows, total_files = _query_files(
            state, _subtree_filter(scope_id), stop_above=TREE_MAX_FILES
        )
    except unique_sdk.UniqueError:
        rows, total_files = [], None
    per_folder = total_files is None or total_files > TREE_MAX_FILES
    file_limit_hit = False
    scan_limit_hit = False
    failed: list[str] = []
    if per_folder:
        opened = [f.id for f in walk.folders.values() if f.expanded]
        found = _files_per_folder(state, opened)
        files_returned = found.scanned
        rows, hidden = found.rows, found.hidden
        file_limit_hit, failed = found.limit_hit, found.failed
        scan_limit_hit = found.scan_limit_hit
    else:
        files_returned = len(rows)
        kept = _in_scope(state, rows)
        hidden = len(rows) - len(kept)
        rows = kept
    reported_files = total_files or 0
    if (
        not walk.root_rows
        and not files_returned
        and (walk.root_total or reported_files)
    ):
        return (
            f"ls: cannot list {label}: listing returned no entries "
            f"({walk.root_total} folder(s), {reported_files} file(s) reported)"
        )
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
        if total_files is None:
            size = "Could not count the files in this tree"
        elif state.workspace_metadata_filter is not None:
            size = "Many files in this tree"
        else:
            size = f"{total_files} files in this tree (all levels)"
        lines.append(
            f"{size}: listed only the files within {depth} level(s), "
            "without counts of deeper files."
        )
    if scan_limit_hit:
        lines.append(
            f"stopped after reading {TREE_MAX_SCANNED} files: some files not shown. "
            f"List one subfolder (unique-cli ls <id> --depth {depth}) or use unique-cli search."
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
            f"folder limit {TREE_MAX_FOLDERS} reached: the tree is not fully listed. "
            f"Run: unique-cli ls {quoted} --depth {max(depth - 1, 1)}, or list a subfolder."
        )
    unlistable = walk.unlistable + failed
    if unlistable:
        lines.append("not listable: " + ", ".join(unlistable))
    return output + "\n".join(lines)
