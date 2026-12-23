"""``ls --depth N``: several folder levels in one listing; what a cut listing
leaves out is named in a ``Continue with:`` block of exact commands."""

from __future__ import annotations

from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any

import unique_sdk
from unique_sdk import Content, Folder
from unique_sdk.cli.metadata_filter import direct_children_filter
from unique_sdk.cli.state import ShellState

LS_MAX_DEPTH = 5
TREE_MAX_FOLDERS = 200
TREE_MAX_FOLDER_ROWS = 2 * TREE_MAX_FOLDERS
TREE_MAX_FILES = 500
TREE_WORKERS = 8
TREE_MAX_SCANNED = 2000
CONTINUE_LIMIT = 200
TREE_MAX_OUTPUT_BYTES = 24_000
_PAGE = 100
_NOTES_BYTES = 2_000
_MARK_BYTES = 41
_STATE_MARK_BYTES = 16
_COMMAND_BYTES = 44


@dataclass
class _Folder:
    id: str
    name: str
    level: int
    children: list[str] = field(default_factory=list)
    files: list[Content.ContentInfo] = field(default_factory=list)
    opened: bool = False
    capped: bool = False
    folders_read: int = 0
    files_complete: bool = False
    files_failed: bool = False
    files_read: int = 0
    files_below: int = 0


@dataclass
class _Walk:
    folders: dict[str, _Folder]
    unlistable: list[str]
    unopened: list[str]
    root_rows: int
    root_total: int
    used_bytes: int
    root_cut_by_size: bool
    unopened_by_size: int


def _size(text: str) -> int:
    return len(text.encode("utf-8"))


def _row_bytes(label: str, row_id: str) -> int:
    return _size(label) + 2 + _size(row_id) + 1


def _command_bytes(folder_id: str) -> int:
    return _COMMAND_BYTES + _size(folder_id)


@dataclass(frozen=True)
class _Known:
    """Every file of a tree read whole, so the walk charges a folder what it prints."""

    own: dict[str, tuple[int, int]]
    below: dict[str, int]
    hold_limit: int

    def files(self, folder_id: str, level: int) -> int:
        """Bytes of the file rows directly in *folder_id*, a folder at *level*."""
        count, size = self.own.get(folder_id, (0, 0))
        return size + 2 * level * count

    def mark(self, folder_id: str) -> int:
        """Bytes of ``(+N files below)`` on *folder_id*; N is at most the files under it."""
        count = self.below.get(folder_id, 0)
        return _size(f" (+{count} files below)") if count else 0

    def unopened(self, folder_id: str) -> int:
        """Bytes a folder above the last level prints only while it is not fully
        listed: a state marker, its file count and one continuation command."""
        return _STATE_MARK_BYTES + self.mark(folder_id) + _command_bytes(folder_id)

    def hold(self, folder_id: str, level: int) -> int:
        """Bytes kept for a folder above the last level until it is opened: enough
        for it to stay unopened, and for its own files unless they pass *hold_limit*;
        such a folder is opened only when room is left for it."""
        files = self.files(folder_id, level)
        return max(self.unopened(folder_id), files if files <= self.hold_limit else 0)


def _folder_bytes(
    name: object, folder_id: str, level: int, depth: int, known: _Known | None = None
) -> int:
    """A folder row with its longest markers, plus a continuation command when the
    folder is above the last level; with *known* files, only the markers it can get."""
    label = "  " * (level - 1) + _one_line(name) + "/"
    row = _row_bytes(label, folder_id)
    if known is not None:
        return row + (
            known.hold(folder_id, level) if level < depth else known.mark(folder_id)
        )
    command = _command_bytes(folder_id) if level < depth else 0
    return row + _MARK_BYTES + command


def _folder_page(
    state: ShellState, parent_id: str, skip: int, take: int
) -> tuple[list[Folder.FolderInfo], int] | unique_sdk.UniqueError:
    try:
        result = unique_sdk.Folder.get_infos(
            user_id=state.config.user_id,
            company_id=state.config.company_id,
            parentId=parent_id,
            skip=skip,
            take=take,
        )
    except unique_sdk.UniqueError as e:
        return e
    page = result.get("folderInfos", [])
    return page, int(result.get("totalCount", skip + len(page)))


def _read_folders(
    state: ShellState,
    parent_id: str,
    first: list[Folder.FolderInfo],
    *,
    start: int,
    upto: int,
) -> tuple[list[Folder.FolderInfo], unique_sdk.UniqueError | None]:
    rows = list(first)
    while len(rows) < upto:
        take = min(_PAGE, upto - len(rows))
        result = _folder_page(state, parent_id, start + len(rows), take)
        if isinstance(result, unique_sdk.UniqueError):
            return rows, result
        if not result[0]:
            break
        rows.extend(result[0])
    return rows, None


def _walk(
    state: ShellState,
    root_id: str,
    depth: int,
    skip: int,
    byte_room: int,
    known: _Known | None = None,
) -> _Walk:
    """Breadth-first walk that opens a folder only when all its subfolders fit;
    *skip* applies to the target's own subfolders only. With *known* files a folder
    must also fit its own files, and opening it frees what it held as unopened."""
    folders = {root_id: _Folder(id=root_id, name="", level=0)}
    unlistable: list[str] = []
    unopened: list[str] = []
    frontier = [root_id]
    root_rows = root_total = rows_read = 0
    root_cut_by_size = False
    unopened_by_size = 0
    used = 2 * _command_bytes(root_id)
    if known is not None:
        used += known.files(root_id, 0)
    with ThreadPoolExecutor(max_workers=TREE_WORKERS) as pool:
        for level in range(1, depth + 1):
            next_frontier: list[str] = []
            done = 0
            while done < len(frontier):
                row_room = TREE_MAX_FOLDER_ROWS - rows_read
                if row_room <= 0:
                    unopened.extend(frontier[done:])
                    break
                batch = frontier[done : done + min(TREE_WORKERS, row_room)]
                done += len(batch)
                room = min(TREE_MAX_FOLDERS - (len(folders) - 1), row_room)
                take = max(1, min(_PAGE, room // len(batch))) if room > 0 else 1
                firsts = list(
                    pool.map(
                        lambda fid: _folder_page(
                            state, fid, skip if fid == root_id else 0, take
                        ),
                        batch,
                    )
                )
                rows_read += sum(
                    len(f[0])
                    for f in firsts
                    if not isinstance(f, unique_sdk.UniqueError)
                )
                reserved = reserved_bytes = 0
                opened: list[tuple[_Folder, list[Folder.FolderInfo], int]] = []
                for parent_id, first in zip(batch, firsts):
                    parent = folders[parent_id]
                    if isinstance(first, unique_sdk.UniqueError):
                        unlistable.append(parent_id)
                        continue
                    page, total = first
                    if parent_id == root_id:
                        root_rows, root_total = len(page), total
                    budget = min(
                        TREE_MAX_FOLDERS - (len(folders) - 1) - reserved,
                        TREE_MAX_FOLDER_ROWS - rows_read + len(page),
                    )
                    if total > budget and parent_id != root_id:
                        unopened.append(parent_id)
                        continue
                    first_row = skip if parent_id == root_id else 0
                    rows, error = _read_folders(
                        state,
                        parent_id,
                        page,
                        start=first_row,
                        upto=min(max(total - first_row, 0), TREE_MAX_FOLDERS),
                    )
                    rows_read += len(rows) - len(page)
                    if error is not None:
                        unlistable.append(parent_id)
                        continue
                    costs = [
                        _folder_bytes(
                            i.get("name", "?"),
                            str(i.get("id", "")),
                            level,
                            depth,
                            known,
                        )
                        for i in rows
                    ]
                    own = 0
                    if known is not None and parent_id != root_id:
                        own = known.files(parent_id, parent.level)
                        own -= known.hold(parent_id, parent.level)
                        if total > len(rows):
                            own += known.unopened(parent_id)
                    free = byte_room - used - reserved_bytes
                    if sum(costs) + own > free:
                        if parent_id != root_id:
                            unopened.append(parent_id)
                            unopened_by_size += 1
                            continue
                        fit = 0
                        while fit < len(rows) and costs[fit] <= free:
                            free -= costs[fit]
                            fit += 1
                        rows = rows[: max(fit, 1)]
                        root_cut_by_size = True
                    reserved_bytes += sum(costs[: len(rows)]) + own
                    parent.opened = True
                    parent.folders_read = first_row + len(rows)
                    parent.capped = total > parent.folders_read
                    reserved += len(rows)
                    opened.append((parent, rows, own))
                if state.workspace_metadata_filter is not None:
                    state.prefetch_scope_paths(
                        (str(i.get("id", "")) for _, rows, _ in opened for i in rows),
                        workers=TREE_WORKERS,
                    )
                for parent, rows, own in opened:
                    used += own
                    for info in rows:
                        child_id = str(info.get("id", ""))
                        if not child_id or child_id in folders:
                            continue
                        if not state.folder_allowed_by_metadata_filter(child_id):
                            continue
                        folders[child_id] = _Folder(
                            id=child_id, name=str(info.get("name", "?")), level=level
                        )
                        used += _folder_bytes(
                            folders[child_id].name, child_id, level, depth, known
                        )
                        parent.children.append(child_id)
                        next_frontier.append(child_id)
            frontier = next_frontier
    return _Walk(
        folders,
        unlistable,
        unopened,
        root_rows,
        root_total,
        used,
        root_cut_by_size,
        unopened_by_size,
    )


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


def _scope_mask(state: ShellState, rows: list[Content.ContentInfo]) -> list[bool]:
    if state.workspace_metadata_filter is None or not rows:
        return [True] * len(rows)
    state.remember_content_infos(rows)
    state.prefetch_scope_paths(
        (str(r.get("ownerId", "")) for r in rows), workers=TREE_WORKERS
    )
    return [state.is_content_within_workspace(str(r.get("id", ""))) for r in rows]


def _file_page(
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
    rows: list[Content.ContentInfo] = field(default_factory=list)
    scanned: int = 0
    limit_hit: bool = False
    size_limit_hit: bool = False
    scan_limit_hit: bool = False
    used_bytes: int = 0
    failed: list[str] = field(default_factory=list)
    files_read: dict[str, int] = field(default_factory=dict)
    complete: set[str] = field(default_factory=set)


def _scan_take(scanned: int) -> int:
    return max(1, min(_PAGE, TREE_MAX_SCANNED - scanned))


def _file_bytes(row: Content.ContentInfo, level: int) -> int:
    title = _one_line(row.get("title") or row.get("key") or "?")
    return _row_bytes("  " * level + title, str(row.get("id", "?")))


def _files_per_folder(
    state: ShellState,
    folder_ids: list[str],
    starts: dict[str, int],
    *,
    levels: dict[str, int],
    byte_room: int,
    refund: dict[str, int],
) -> _PerFolder:
    """In-scope files directly in each folder, shallow first, up to the caps;
    ``files_read`` counts rows read, shown or hidden by the task scope. A folder
    whose files are all read gives back the *refund* bytes the walk held for it."""
    out = _PerFolder()
    with ThreadPoolExecutor(max_workers=TREE_WORKERS) as pool:
        for start in range(0, len(folder_ids), TREE_WORKERS):
            batch = folder_ids[start : start + TREE_WORKERS]
            take = _scan_take(out.scanned)
            firsts = list(
                pool.map(
                    lambda fid: _file_page(state, fid, starts.get(fid, 0), take), batch
                )
            )
            for folder_id, result in zip(batch, firsts):
                if out.scanned >= TREE_MAX_SCANNED:
                    out.scan_limit_hit = True
                    return out
                offset = starts.get(folder_id, 0)
                while True:
                    if isinstance(result, unique_sdk.UniqueError):
                        out.failed.append(folder_id)
                        out.files_read[folder_id] = offset
                        break
                    page, total = result
                    for row, ok in zip(page, _scope_mask(state, page)):
                        if ok and len(out.rows) == TREE_MAX_FILES:
                            out.limit_hit = True
                            out.files_read[folder_id] = offset
                            return out
                        cost = _file_bytes(row, levels[folder_id]) if ok else 0
                        if out.used_bytes + cost > byte_room:
                            out.size_limit_hit = True
                            out.files_read[folder_id] = offset
                            return out
                        out.used_bytes += cost
                        offset += 1
                        out.scanned += 1
                        if ok:
                            out.rows.append(row)
                    out.files_read[folder_id] = offset
                    if offset >= total:
                        out.complete.add(folder_id)
                        byte_room += refund.get(folder_id, 0)
                        break
                    if not page:
                        out.failed.append(folder_id)
                        break
                    if out.scanned >= TREE_MAX_SCANNED:
                        out.scan_limit_hit = True
                        return out
                    result = _file_page(
                        state, folder_id, offset, _scan_take(out.scanned)
                    )
    return out


def _path_ids(row: Content.ContentInfo) -> list[str]:
    metadata = row.get("metadata")
    raw = metadata.get("folderIdPath", "") if isinstance(metadata, dict) else ""
    return [p for p in str(raw).removeprefix("uniquepathid://").split("/") if p]


def _known(rows: list[Content.ContentInfo], hold_limit: int) -> _Known:
    own: dict[str, tuple[int, int]] = {}
    below: dict[str, int] = {}
    for row in rows:
        owner = str(row.get("ownerId", ""))
        count, size = own.get(owner, (0, 0))
        own[owner] = (count + 1, size + _file_bytes(row, 0))
        for folder_id in {owner, *_path_ids(row)}:
            below[folder_id] = below.get(folder_id, 0) + 1
    return _Known(own, below, hold_limit)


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
    return last if (not folder.opened or folder.capped) else None


def _place_files(
    rows: Iterable[Content.ContentInfo], root_id: str, folders: dict[str, _Folder]
) -> None:
    for row in rows:
        owner = folders.get(str(row.get("ownerId", "")))
        if owner is not None and owner.opened:
            owner.files.append(row)
            continue
        anchor = _anchor(row, root_id, folders)
        if anchor is not None:
            folders[anchor].files_below += 1


def _one_level(folder_id: str, skip: int) -> str:
    skip_arg = f" --skip {skip}" if skip else ""
    return f"unique-cli ls {folder_id}{skip_arg} --limit {CONTINUE_LIMIT}"


def _continue_commands(
    folder: _Folder, depth: int, unopened: set[str], *, is_root: bool = False
) -> list[str]:
    """Commands listing what was left out of *folder*; ``--skip`` takes the
    smaller of rows read per kind, since ``ls`` skips folders and files alike."""
    if folder.id in unopened:
        return [f"unique-cli ls {folder.id} --depth {depth - folder.level}"]
    if not folder.opened:
        return []
    files_left = not folder.files_complete
    if folder.capped:
        skip = folder.folders_read
        if files_left and not folder.files_failed:
            skip = min(skip, folder.files_read)
        levels = depth - folder.level
        commands = [f"unique-cli ls {folder.id} --depth {levels} --skip {skip}"]
        if folder.files_failed:
            commands.append(_one_level(folder.id, folder.files_read))
        return commands
    return [_one_level(folder.id, folder.files_read)] if files_left else []


def _one_line(text: object) -> str:
    return " ".join(str(text).splitlines())


def _tree_lines(table: list[list[str]]) -> list[str]:
    return [f"{label}  {row_id}" for label, row_id in table]


def _render(
    folders: dict[str, _Folder],
    root_id: str,
    depth: int,
    unopened: set[str],
    *,
    mark_unlisted: bool,
) -> tuple[list[list[str]], list[str]]:
    rows: list[list[str]] = []
    commands = _continue_commands(folders[root_id], depth, unopened, is_root=True)

    def visit(folder_id: str, indent: str) -> None:
        folder = folders[folder_id]
        for child_id in sorted(folder.children, key=lambda c: folders[c].name.lower()):
            child = folders[child_id]
            more = _continue_commands(child, depth, unopened)
            label = f"{indent}{_one_line(child.name)}/"
            if child_id in unopened:
                label += " (not opened)"
            elif more:
                label += " (partly listed)"
            elif mark_unlisted and not child.opened:
                label += " (contents not listed)"
            if child.files_below:
                label += f" (+{child.files_below} files below)"
            rows.append([label, child_id])
            commands.extend(more)
            visit(child_id, indent + "  ")
        for row in sorted(
            folder.files,
            key=lambda r: str(r.get("title") or r.get("key") or "").lower(),
        ):
            title = _one_line(row.get("title") or row.get("key") or "?")
            rows.append([f"{indent}{title}", str(row.get("id", "?"))])

    visit(root_id, "")
    return rows, commands


def list_tree(
    state: ShellState, *, label: str, scope_id: str, depth: int, skip: int = 0
) -> str:
    """List *scope_id* and the folders below it, *depth* levels deep; *skip*
    starts the target's own subfolders and files at that row, as in one-level ``ls``."""
    total_files: int | None = None
    rows: list[Content.ContentInfo] = []
    if not skip:
        try:
            rows, total_files = _query_files(
                state, _subtree_filter(scope_id), stop_above=TREE_MAX_FILES
            )
        except unique_sdk.UniqueError:
            rows, total_files = [], None
    if total_files is not None and len(rows) < total_files <= TREE_MAX_FILES:
        rows, total_files = [], None
    room = TREE_MAX_OUTPUT_BYTES - _NOTES_BYTES
    counted = total_files is not None and total_files <= TREE_MAX_FILES
    files_need = room // 2
    known = _known(rows, files_need) if counted else None
    if known is not None and known.files(scope_id, 0) > files_need:
        known = None
    if known is not None:
        files_need = 0
    elif counted:
        files_need = min(files_need, sum(_file_bytes(r, depth) for r in rows))
    walk = _walk(state, scope_id, depth, skip, room - files_need, known)
    if scope_id in walk.unlistable:
        return f"ls: cannot list {label} (not listable)"
    folders = walk.folders
    root = folders[scope_id]
    opened = [f.id for f in folders.values() if f.opened]
    per_folder = bool(skip) or not counted
    byte_room = room - walk.used_bytes
    mask: list[bool] = []
    if not per_folder:
        mask = _scope_mask(state, rows)
    if not per_folder and known is None:
        shown_bytes = 0
        for row, ok in zip(rows, mask):
            owner = folders.get(str(row.get("ownerId", "")))
            if ok and owner is not None and owner.opened:
                shown_bytes += _file_bytes(row, owner.level)
        per_folder = shown_bytes > byte_room
    found = _PerFolder()
    if per_folder:
        found = _files_per_folder(
            state,
            opened,
            {scope_id: skip},
            levels={fid: folders[fid].level for fid in opened},
            byte_room=byte_room,
            refund={
                fid: _MARK_BYTES + _command_bytes(fid)
                for fid in opened
                if fid != scope_id and not folders[fid].capped
            },
        )
        files_returned = found.scanned
        rows = found.rows
        hidden = found.scanned - len(found.rows)
        for fid in opened:
            start = skip if fid == scope_id else 0
            folders[fid].files_read = found.files_read.get(fid, start)
            folders[fid].files_complete = fid in found.complete
            folders[fid].files_failed = fid in found.failed
    else:
        files_returned = len(rows)
        hidden = mask.count(False)
        rows = [r for r, ok in zip(rows, mask) if ok]
        for fid in opened:
            folders[fid].files_complete = True
    reported_files = total_files or 0
    if (
        not skip
        and not walk.root_rows
        and not files_returned
        and (walk.root_total or reported_files)
    ):
        return (
            f"ls: cannot list {label}: listing returned no entries "
            f"({walk.root_total} folder(s), {reported_files} file(s) reported)"
        )
    _place_files(rows, scope_id, folders)

    unopened = set(walk.unopened)
    table, commands = _render(
        folders, scope_id, depth, unopened, mark_unlisted=per_folder
    )
    last_level = any(f.level == depth and not f.opened for f in folders.values())
    output = "\n".join(_tree_lines(table)) if table else "(empty)"
    shown_folders = len(folders) - 1
    shown_files = sum(len(f.files) for f in folders.values())
    below = sum(f.files_below for f in folders.values() if f is not root)
    lines = [
        f"\n{shown_folders} folder(s), {shown_files} file(s) shown, up to {depth} level(s) deep"
    ]
    if hidden:
        lines.append(f"({hidden} file(s) hidden by task scope)")
    if root.files_below:
        lines.append(f"(+{root.files_below} files below folders not shown)")
    if per_folder:
        if skip:
            size = "Continued listing"
        elif total_files is None:
            size = "Could not count the files in this tree"
        elif state.workspace_metadata_filter is not None:
            size = "Many files in this tree"
        else:
            size = f"{total_files} files in this tree (all levels)"
        lines.append(
            f"{size}: files are listed folder by folder in opened folders, "
            "without counts of deeper files."
        )
    if found.scan_limit_hit:
        lines.append(
            f"stopped after reading {found.scanned} files: some folders' files "
            "are not listed (see Continue with)."
        )
    if found.size_limit_hit:
        lines.append(
            f"output limit {TREE_MAX_OUTPUT_BYTES} bytes reached: some folders' "
            "files are not listed (see Continue with)."
        )
    if found.limit_hit:
        lines.append(
            f"file limit {TREE_MAX_FILES} reached: some folders' files are not "
            "listed (see Continue with)."
        )
    if last_level:
        counted = "" if per_folder else "; (+N files below) counts the files under them"
        lines.append(
            f"Folders at level {depth} are shown without their contents{counted}. "
            f"To open one: unique-cli ls <id> --depth {depth}"
        )
    elif below:
        lines.append("(+N files below) counts files in folders not opened.")
    if root.capped or skip:
        limit_note = ""
        if walk.root_cut_by_size:
            limit_note = f"output limit {TREE_MAX_OUTPUT_BYTES} bytes reached: "
        elif root.capped:
            limit_note = f"folder limit {TREE_MAX_FOLDERS} reached: "
        window = (
            f"showing subfolders {skip + 1}-{root.folders_read}"
            if root.folders_read > skip
            else f"no subfolders after {skip}"
        )
        lines.append(f"{limit_note}{window} of {walk.root_total}.")
    if unopened:
        limits: list[str] = []
        if walk.unopened_by_size < len(unopened):
            limits.append(
                f"folder limit ({TREE_MAX_FOLDERS} folders shown and "
                f"{TREE_MAX_FOLDER_ROWS} folder rows read per call, rows hidden by "
                "task scope included)"
            )
        if walk.unopened_by_size:
            limits.append(f"output limit ({TREE_MAX_OUTPUT_BYTES} bytes per call)")
        lines.append(
            f"{' and '.join(limits)} reached: {len(unopened)} folder(s) not opened, "
            "they may hold more folders."
        )
    unlistable = walk.unlistable + found.failed
    if unlistable:
        lines.append("not listable: " + ", ".join(unlistable))
    if commands:
        lines.append("Continue with:")
        lines.extend(f"  {command}" for command in commands)
    return output + "\n".join(lines)
