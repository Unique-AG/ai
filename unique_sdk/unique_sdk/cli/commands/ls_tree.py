"""``ls --depth N``: several folder levels in one listing; what a cut listing
leaves out is named in a ``Continue with:`` block of exact commands."""

from __future__ import annotations

import shlex
from collections.abc import Callable, Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any

import unique_sdk
from unique_sdk import Content, Folder
from unique_sdk.cli.metadata_filter import direct_children_filter
from unique_sdk.cli.state import ShellState

LS_MAX_DEPTH = 5
LS_MAX_TARGETS = 50
TREE_MAX_FOLDERS = 200
TREE_MAX_FOLDER_ROWS = 2 * TREE_MAX_FOLDERS
TREE_MAX_FILES = 500
TREE_WORKERS = 8
TREE_MAX_SCANNED = 2000
CONTINUE_LIMIT = 200
TREE_MAX_OUTPUT_BYTES = 24_000
_PAGE = 100
_NOTES_BYTES = 2_000
_OPEN_MARK_BYTES = 13
_UNLISTED_MARK_BYTES = 22
_STATE_MARK_BYTES = 16
_COMMAND_BYTES = 44
_GROUP_COMMANDS = 12
_GROUP_COMMAND_BYTES = 28
_GUESS_BYTES = 1_000
_GUESS_SHARE = 0.85
_STALLED_BATCHES = 2
_REFUSAL_BYTES = 300
_HINT_BYTES = 2_000
_SWEEPS = 4


@dataclass(frozen=True)
class Target:
    """One folder of a several-folder listing, checked the way ``ls`` checks a target."""

    scope_id: str
    name: str


@dataclass(frozen=True)
class Refusal:
    """Why one folder of a several-folder listing is not listed; *hint*
    describes the task scope and is printed once per call."""

    text: str
    hint: str = ""


@dataclass
class _Folder:
    id: str
    name: str
    level: int
    children: list[str] = field(default_factory=list)
    files: list[Content.ContentInfo] = field(default_factory=list)
    opened: bool = False
    capped: bool = False
    first_row: int = 0
    folders_read: int = 0
    files_complete: bool = False
    files_failed: bool = False
    files_read: int = 0
    files_below: int = 0
    covered: bool = False
    marked: bool = False
    paged: bool = False
    windowed: bool = False
    hidden: bool = False
    target: str = ""
    held: int = 0
    guess: int | None = None
    file_guess: int = 0


def _size(text: str) -> int:
    return len(text.encode("utf-8"))


def _row_bytes(label: str, row_id: str) -> int:
    return _size(label) + 2 + _size(row_id) + 1


def _command_bytes(folder_id: str) -> int:
    return _COMMAND_BYTES + _size(folder_id)


def _partial_bytes(folder_id: str) -> int:
    """Bytes a partly listed folder prints on top of its row: the marker, a tree
    and a one-level continuation command, and its id among the unlistable ones."""
    return _STATE_MARK_BYTES + 2 * _command_bytes(folder_id) + _size(folder_id) + 2


def _one_line(text: object) -> str:
    return " ".join(str(text).splitlines())


def _clip(text: str, limit: int) -> str:
    """*text* on one line, cut to *limit* bytes."""
    line = _one_line(text)
    if _size(line) <= limit:
        return line
    return line.encode("utf-8")[:limit].decode("utf-8", "ignore") + "..."


def _file_bytes(row: Content.ContentInfo, level: int) -> int:
    title = _one_line(row.get("title") or row.get("key") or "?")
    return _row_bytes("  " * level + title, str(row.get("id", "?")))


def _path_ids(row: Content.ContentInfo) -> list[str]:
    metadata = row.get("metadata")
    raw = metadata.get("folderIdPath", "") if isinstance(metadata, dict) else ""
    return [p for p in str(raw).removeprefix("uniquepathid://").split("/") if p]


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


def _scan_take(scanned: int) -> int:
    return max(1, min(_PAGE, TREE_MAX_SCANNED - scanned))


@dataclass
class _Files:
    """In-scope files read by the walk: each folder's own rows, and per folder
    the number of files under it and their bytes by levels below it."""

    own: dict[str, list[Content.ContentInfo]] = field(default_factory=dict)
    below: dict[str, int] = field(default_factory=dict)
    below_bytes: dict[str, list[int]] = field(default_factory=dict)
    units: list[tuple[str, list[Content.ContentInfo]]] = field(default_factory=list)
    seen: set[str] = field(default_factory=set)
    hidden: int = 0
    scanned: int = 0

    def _keep(
        self, state: ShellState, rows: list[Content.ContentInfo]
    ) -> list[Content.ContentInfo]:
        self.scanned += len(rows)
        kept: list[Content.ContentInfo] = []
        for row, ok in zip(rows, _scope_mask(state, rows)):
            row_id = str(row.get("id", ""))
            if not ok:
                self.hidden += 1
            elif row_id not in self.seen:
                self.seen.add(row_id)
                kept.append(row)
        return kept

    def add_subtree(
        self, state: ShellState, unit_id: str, rows: list[Content.ContentInfo]
    ) -> None:
        kept = self._keep(state, rows)
        self.units.append((unit_id, kept))
        for row in kept:
            owner = str(row.get("ownerId", ""))
            self.own.setdefault(owner, []).append(row)
            size = _file_bytes(row, 0)
            chain = [p for p in _path_ids(row) if p != owner] + [owner]
            for distance, folder_id in enumerate(reversed(chain)):
                self.below[folder_id] = self.below.get(folder_id, 0) + 1
                sizes = self.below_bytes.setdefault(folder_id, [0] * LS_MAX_DEPTH)
                if distance < LS_MAX_DEPTH:
                    sizes[distance] += size

    def add_direct(
        self, state: ShellState, folder_id: str, rows: list[Content.ContentInfo]
    ) -> None:
        self.own[folder_id] = self._keep(state, rows)

    def size(self, folder_id: str, level: int) -> tuple[int, int]:
        """Number and bytes of the file rows directly in *folder_id*, a folder at *level*."""
        rows = self.own.get(folder_id, [])
        return len(rows), sum(_file_bytes(row, level) for row in rows)

    def mark(self, folder_id: str) -> int:
        """Bytes of ``(+N files below)`` on *folder_id*; N is at most the files under it."""
        count = self.below.get(folder_id, 0)
        return _size(f" (+{count} files below)") if count else 0

    def listed_below(self, folder_id: str, levels: int) -> int:
        """Bytes of the files a listing of *folder_id*, *levels* deep, shows
        in the folders below it."""
        return sum(self.below_bytes.get(folder_id, [])[1:levels])


@dataclass
class _Fetched:
    folders: tuple[list[Folder.FolderInfo], int] | unique_sdk.UniqueError
    subtree: list[Content.ContentInfo] | None = None
    subtree_total: int | None = None
    files: tuple[list[Content.ContentInfo], int] | unique_sdk.UniqueError | None = None


def _fetch(
    state: ShellState,
    folder_id: str,
    *,
    first_row: int,
    take: int,
    covered: bool,
    query: bool,
    file_take: int,
) -> _Fetched:
    """Subfolders of *folder_id* and, unless a folder above it brought them, its
    files: every file under it when they are few, else its own first page."""
    out = _Fetched(_folder_page(state, folder_id, first_row, take))
    if covered or isinstance(out.folders, unique_sdk.UniqueError):
        return out
    if query:
        total: int | None
        try:
            rows, total = _query_files(
                state, _subtree_filter(folder_id), stop_above=TREE_MAX_FILES
            )
        except unique_sdk.UniqueError:
            rows, total = [], None
        if total is not None and total <= TREE_MAX_FILES:
            if len(rows) >= total:
                out.subtree = rows
                return out
            total = None
        out.subtree_total = total
    out.files = _file_page(state, folder_id, first_row, file_take)
    return out


@dataclass
class _Walk:
    """Breadth-first walk that opens a folder only when its subfolder rows and
    its own files fit in what is left of the output; only the target, or the
    first folder of a several-folder call, is listed in part."""

    state: ShellState
    root_id: str
    depth: int
    skip: int
    room: int
    pending: list[str] = field(default_factory=list)
    resolve: Callable[[str], Target | Refusal] | None = None
    folders: dict[str, _Folder] = field(default_factory=dict)
    files: _Files = field(default_factory=_Files)
    unlistable: list[str] = field(default_factory=list)
    unopened: list[str] = field(default_factory=list)
    deferred: list[str] = field(default_factory=list)
    refused: list[str] = field(default_factory=list)
    hint: str = ""
    used: int = 0
    shown: int = 0
    rows_read: int = 0
    files_shown: int = 0
    root_rows: int = 0
    root_total: int = 0
    root_files_total: int | None = None
    root_cut_by_size: bool = False
    unopened_by_size: int = 0
    unopened_by_files: int = 0
    window_bytes: int = 0
    target_opened: bool = False
    kept: dict[str, tuple[list[Folder.FolderInfo], int, bool]] = field(
        default_factory=dict
    )

    def __post_init__(self) -> None:
        root = _Folder(id=self.root_id, name="", level=0)
        self.folders[self.root_id] = root
        self.used = _GROUP_COMMANDS * _GROUP_COMMAND_BYTES
        if self.resolve is None:
            self.used += _partial_bytes(self.root_id)
            return
        root.opened = root.files_complete = True
        self.used += sum(_size(shlex.quote(t)) + 1 for t in self.pending)

    def run(self) -> None:
        """Open folders level by level, then give the folders left for lack of
        room another turn while opening deeper folders has freed some."""
        several = self.resolve is not None
        frontiers: dict[int, list[str]] = {1: [] if several else [self.root_id]}
        with ThreadPoolExecutor(max_workers=TREE_WORKERS) as pool:
            for _ in range(_SWEEPS):
                opened = self._sweep(pool, frontiers)
                again = [
                    f
                    for f in self.folders.values()
                    if f.id in self.kept and not f.opened
                ]
                if not opened or not (again or self.pending):
                    break
                waiting = {f.id for f in again}
                self.unopened = [u for u in self.unopened if u not in waiting]
                self.unopened_by_size -= sum(1 for f in again if not f.hidden)
                retried = {f.target for f in again if f.hidden}
                self.deferred = [t for t in self.deferred if t not in retried]
                frontiers = {}
                for folder in again:
                    frontiers.setdefault(folder.level + 1, []).append(folder.id)
        self.deferred.extend(self.pending)

    def _sweep(self, pool: ThreadPoolExecutor, frontiers: dict[int, list[str]]) -> int:
        several = self.resolve is not None
        opened_total = 0
        for level in range(1, self.depth + 1):
            frontier = frontiers.get(level, [])
            targets = several and level == 2
            next_frontier = frontiers.setdefault(level + 1, [])
            done = stalled = 0
            while done < len(frontier) or (targets and self.pending):
                row_room = TREE_MAX_FOLDER_ROWS - self.rows_read
                scan_room = TREE_MAX_SCANNED - self.files.scanned
                if row_room <= 0 or scan_room <= 0 or stalled >= _STALLED_BATCHES:
                    left = [self.folders[fid] for fid in frontier[done:]]
                    for folder in left:
                        self._leave(folder)
                    shown = sum(1 for f in left if not f.hidden)
                    if row_room > 0 and scan_room <= 0:
                        self.unopened_by_files += shown
                    elif row_room > 0:
                        self.unopened_by_size += shown
                    break
                count = min(TREE_WORKERS, row_room)
                if done < len(frontier):
                    batch = frontier[done : done + count]
                    done += len(batch)
                else:
                    names = self.pending[:count]
                    del self.pending[:count]
                    batch = self._resolve(pool, names)
                if not batch:
                    continue
                costly = any(
                    not self.folders[fid].covered and fid not in self.kept
                    for fid in batch
                )
                opened, refused = self._open(pool, batch, level, next_frontier)
                opened_total += opened
                stalled = stalled + 1 if costly and refused and not opened else 0
        return opened_total

    def _resolve(self, pool: ThreadPoolExecutor, names: list[str]) -> list[str]:
        """Check each named folder and return the ids of those that may be listed."""
        assert self.resolve is not None
        batch: list[str] = []
        for name, result in zip(names, pool.map(self.resolve, names)):
            held = _size(shlex.quote(name)) + 1
            if isinstance(result, Refusal):
                if not self._refuse(name, held, result):
                    self.deferred.append(name)
                continue
            known = self.folders.get(result.scope_id)
            if known is not None and known.target:
                self.used -= held
                continue
            if known is not None:
                # Shown above as a subfolder, with one level less than asked:
                # the next call lists it as a folder named on its own.
                self.deferred.append(name)
                continue
            self.folders[result.scope_id] = _Folder(
                id=result.scope_id,
                name=result.name,
                level=1,
                hidden=True,
                target=name,
                held=held,
            )
            batch.append(result.scope_id)
        return batch

    def _first_row(self, folder_id: str) -> int:
        return self.skip if folder_id == self.root_id else 0

    def _child_bytes(self, info: Folder.FolderInfo, level: int, covered: bool) -> int:
        """A folder row with what it prints while it is not opened: above the last
        level the marker, its file count and its id in a continuation command."""
        child_id = str(info.get("id", ""))
        label = "  " * (level - 1) + _one_line(info.get("name", "?")) + "/"
        row = _row_bytes(label, child_id)
        mark = self.files.mark(child_id) if covered else 0
        if level < self.depth:
            return row + _OPEN_MARK_BYTES + mark + _size(child_id) + 1
        return row + (mark if covered else _UNLISTED_MARK_BYTES)

    def _leave(self, parent: _Folder) -> None:
        if parent.hidden:
            self.deferred.append(parent.target)
        else:
            self.unopened.append(parent.id)

    def _refuse(self, name: str, held: int, refusal: Refusal) -> bool:
        """Record why the folder typed as *name* is not listed; False when the
        line no longer fits this call, so the folder goes to the next one."""
        line = f"{name}: {_clip(refusal.text, _REFUSAL_BYTES)}"
        cost = _size(line) + 3 - held
        if not self.refused:
            cost += _size("not listed:") + 1
        hint = ""
        if refusal.hint and not self.hint:
            hint = f"task scope: {_clip(refusal.hint, _HINT_BYTES)}"
            cost += _size(hint) + 1
        if self.used + cost > self.room and (self.refused or self.target_opened):
            return False
        self.refused.append(line)
        self.hint = self.hint or hint
        self.used += cost
        return True

    def _fail(self, parent: _Folder) -> None:
        if not parent.hidden:
            self.unlistable.append(parent.id)
        elif not self._refuse(
            parent.target, parent.held, Refusal("cannot list (not listable)")
        ):
            self.deferred.append(parent.target)

    def _learn(self, parent: _Folder, got: _Fetched) -> bool:
        """Take in the files read for *parent*; True when its own files are paged."""
        if parent.id == self.root_id:
            self.root_files_total = got.subtree_total
        if got.subtree is not None:
            self.files.add_subtree(self.state, parent.id, got.subtree)
            parent.covered = True
            if parent.id == self.root_id:
                self.root_files_total = len(got.subtree)
            return False
        if got.files is None:
            return False
        if isinstance(got.files, unique_sdk.UniqueError):
            return True
        page, total = got.files
        left = total - self._first_row(parent.id)
        if left > len(page):
            size = sum(_file_bytes(row, parent.level) for row in page)
            parent.file_guess = size * left // max(len(page), 1)
            return True
        self.files.add_direct(self.state, parent.id, page)
        return False

    def _open(
        self,
        pool: ThreadPoolExecutor,
        batch: list[str],
        level: int,
        next_frontier: list[str],
    ) -> tuple[int, int]:
        """Read one batch of folders and open those that fit; returns how many
        were opened and how many were left for lack of output room."""
        state = self.state
        row_room = TREE_MAX_FOLDER_ROWS - self.rows_read
        room = min(TREE_MAX_FOLDERS - self.shown, row_room)
        take = max(1, min(_PAGE, room // len(batch))) if room > 0 else 1
        file_take = _scan_take(self.files.scanned)
        fresh = [fid for fid in batch if fid not in self.kept]
        fetched = dict(
            zip(
                fresh,
                pool.map(
                    lambda fid: _fetch(
                        state,
                        fid,
                        first_row=self._first_row(fid),
                        take=take,
                        covered=self.folders[fid].covered,
                        query=not (fid == self.root_id and self.skip),
                        file_take=file_take,
                    ),
                    fresh,
                ),
            )
        )
        self.rows_read += sum(
            len(f.folders[0])
            for f in fetched.values()
            if not isinstance(f.folders, unique_sdk.UniqueError)
        )
        reserved = reserved_bytes = reserved_files = refused = 0
        opened: list[tuple[_Folder, list[Folder.FolderInfo], list[int], int]] = []
        for parent_id in batch:
            parent = self.folders[parent_id]
            is_root = parent_id == self.root_id
            forced = is_root or (parent.hidden and not self.target_opened)
            header = 1 if parent.hidden else 0
            first_row = self._first_row(parent_id)
            folder_room = TREE_MAX_FOLDERS - self.shown - reserved - header
            if parent_id in self.kept:
                rows, total, paged = self.kept.pop(parent_id)
                if total > folder_room and not forced:
                    self._leave(parent)
                    continue
            else:
                got = fetched[parent_id]
                if isinstance(got.folders, unique_sdk.UniqueError):
                    self._fail(parent)
                    continue
                page, total = got.folders
                if is_root:
                    self.root_rows, self.root_total = len(page), total
                paged = self._learn(parent, got)
                budget = min(
                    folder_room, TREE_MAX_FOLDER_ROWS - self.rows_read + len(page)
                )
                if total > budget and not forced:
                    self._leave(parent)
                    continue
                rows, error = _read_folders(
                    state,
                    parent_id,
                    page,
                    start=first_row,
                    upto=min(max(total - first_row, 0), TREE_MAX_FOLDERS),
                )
                self.rows_read += len(rows) - len(page)
                if error is not None:
                    self._fail(parent)
                    continue
            count, file_bytes = self.files.size(parent_id, parent.level)
            if forced and file_bytes > self.room // 2:
                paged = True
            if not paged and self.files_shown + reserved_files + count > TREE_MAX_FILES:
                if not forced:
                    self._leave(parent)
                    self.unopened_by_files += 0 if parent.hidden else 1
                    continue
                paged = True
            prepaid = 0
            if forced and paged:
                prepaid = min(self.room // 2, max(file_bytes, parent.file_guess))
            costs = [self._child_bytes(i, level, parent.covered) for i in rows]
            partial = 0 if is_root else _partial_bytes(parent_id)
            if parent.marked:
                partial += self.files.mark(parent_id)
            own = (prepaid if paged else file_bytes) - parent.held
            if parent.hidden:
                own += _row_bytes(_one_line(parent.name) + "/", parent_id)
            cut = paged or total > first_row + len(rows)
            if cut:
                own += partial
            limited = len(rows) >= TREE_MAX_FOLDERS
            free = self.room - self.used - reserved_bytes
            if sum(costs) + own > free:
                parent.guess = sum(costs) + file_bytes
                if not forced:
                    self.kept[parent_id] = (rows, total, paged)
                    self._leave(parent)
                    self.unopened_by_size += 0 if parent.hidden else 1
                    refused += 1
                    continue
                if not cut:
                    own += partial
                free -= own
                fit = 0
                while fit < len(rows) and costs[fit] <= free:
                    free -= costs[fit]
                    fit += 1
                rows = rows[: max(fit, 1)]
                costs = costs[: len(rows)]
                limited = True
                if is_root:
                    self.root_cut_by_size = True
            parent.opened = True
            parent.first_row = first_row
            parent.folders_read = first_row + len(rows)
            parent.capped = total > parent.folders_read
            self.window_bytes += prepaid
            if parent.capped and limited and not paged:
                paged = True
                self.window_bytes += file_bytes
            parent.paged = paged
            parent.windowed = parent.capped and limited
            parent.held = partial if paged or parent.capped else 0
            if not paged:
                reserved_files += count
            if parent.hidden:
                parent.hidden = False
                self.target_opened = True
            reserved_bytes += sum(costs) + own
            reserved += len(rows) + header
            opened.append((parent, rows, costs, own))
        if state.workspace_metadata_filter is not None:
            state.prefetch_scope_paths(
                (str(i.get("id", "")) for _, rows, _, _ in opened for i in rows),
                workers=TREE_WORKERS,
            )
        for parent, rows, costs, own in opened:
            self.used += own
            if parent.level == 1 and self.resolve is not None:
                self.shown += 1
                self.folders[self.root_id].children.append(parent.id)
            for info, cost in zip(rows, costs):
                child_id = str(info.get("id", ""))
                if not child_id or child_id in self.folders:
                    continue
                if not state.folder_allowed_by_metadata_filter(child_id):
                    continue
                child = _Folder(
                    id=child_id,
                    name=str(info.get("name", "?")),
                    level=level,
                    covered=parent.covered,
                    marked=parent.covered,
                )
                if level < self.depth:
                    child.held = cost - _row_bytes(
                        "  " * (level - 1) + _one_line(child.name) + "/", child_id
                    )
                self.folders[child_id] = child
                self.used += cost
                self.shown += 1
                parent.children.append(child_id)
                next_frontier.append(child_id)
        self.files_shown += reserved_files
        return len(opened), refused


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


def _files_per_folder(
    state: ShellState,
    folder_ids: list[str],
    starts: dict[str, int],
    *,
    levels: dict[str, int],
    byte_room: int,
    stops: dict[str, int] | None = None,
    max_files: int | None = None,
    scanned: int = 0,
) -> _PerFolder:
    """In-scope files directly in each folder, shallow first, up to the caps;
    ``files_read`` counts rows read, shown or hidden by the task scope. Reading
    ends at a folder's *stops* row, and *scanned* rows count as read before."""
    out = _PerFolder()
    file_room = TREE_MAX_FILES if max_files is None else max_files
    scan_room = TREE_MAX_SCANNED - scanned
    with ThreadPoolExecutor(max_workers=TREE_WORKERS) as pool:
        for start in range(0, len(folder_ids), TREE_WORKERS):
            batch = folder_ids[start : start + TREE_WORKERS]
            take = _scan_take(scanned + out.scanned)
            firsts = list(
                pool.map(
                    lambda fid: _file_page(state, fid, starts.get(fid, 0), take), batch
                )
            )
            for folder_id, result in zip(batch, firsts):
                if out.scanned >= scan_room:
                    out.scan_limit_hit = True
                    return out
                offset = starts.get(folder_id, 0)
                stop = (stops or {}).get(folder_id)
                while True:
                    if isinstance(result, unique_sdk.UniqueError):
                        out.failed.append(folder_id)
                        out.files_read[folder_id] = offset
                        break
                    page, total = result
                    for row, ok in zip(page, _scope_mask(state, page)):
                        if stop is not None and offset >= stop:
                            break
                        if ok and len(out.rows) >= file_room:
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
                        break
                    if stop is not None and offset >= stop:
                        break
                    if not page:
                        out.failed.append(folder_id)
                        break
                    if out.scanned >= scan_room:
                        out.scan_limit_hit = True
                        return out
                    result = _file_page(
                        state, folder_id, offset, _scan_take(scanned + out.scanned)
                    )
    return out


def _anchor(
    row: Content.ContentInfo, unit_id: str, folders: dict[str, _Folder]
) -> str | None:
    """Deepest listed folder a deeper file sits under; None when the folder chain
    breaks below a fully listed folder, as one-level ``ls`` would not show it."""
    ids = _path_ids(row)
    if unit_id not in ids:
        return None
    last = unit_id
    for folder_id in ids[ids.index(unit_id) + 1 :]:
        if folder_id not in folders or folder_id not in folders[last].children:
            break
        last = folder_id
    folder = folders[last]
    return last if (not folder.opened or folder.capped) else None


def _place_files(walk: _Walk, paged_rows: Iterable[Content.ContentInfo]) -> None:
    folders = walk.folders
    for folder in folders.values():
        if folder.opened and not folder.paged:
            folder.files = list(walk.files.own.get(folder.id, []))
    for row in paged_rows:
        owner = folders.get(str(row.get("ownerId", "")))
        if owner is not None and owner.opened:
            owner.files.append(row)
    for unit_id, rows in walk.files.units:
        if unit_id not in folders:
            continue
        for row in rows:
            owner = folders.get(str(row.get("ownerId", "")))
            if owner is not None and owner.opened:
                continue
            anchor = _anchor(row, unit_id, folders)
            if anchor is not None:
                folders[anchor].files_below += 1


def _one_level(folder_id: str, skip: int) -> str:
    skip_arg = f" --skip {skip}" if skip else ""
    return f"unique-cli ls {folder_id}{skip_arg} --limit {CONTINUE_LIMIT}"


def _continue_commands(folder: _Folder, depth: int) -> list[str]:
    """Commands listing what was left out of an opened *folder*; ``--skip`` takes
    the smaller of rows read per kind, since ``ls`` skips folders and files alike."""
    if not folder.opened:
        return []
    files_left = not folder.files_complete
    if not folder.capped:
        return [_one_level(folder.id, folder.files_read)] if files_left else []
    # A command must start past the row this call started at. Without a new
    # subfolder row there is no tree command; without a new file row the files
    # continue on their own, from where they stand.
    moved = folder.folders_read > folder.first_row
    apart = files_left and (
        folder.files_failed or not moved or folder.files_read <= folder.first_row
    )
    skip = folder.folders_read
    if files_left and not apart:
        skip = min(skip, folder.files_read)
    commands: list[str] = []
    if moved:
        levels = depth - folder.level
        commands.append(f"unique-cli ls {folder.id} --depth {levels} --skip {skip}")
    if apart:
        commands.append(_one_level(folder.id, folder.files_read))
    return commands


def _group_commands(
    groups: dict[int, list[tuple[str, int | None]]], room: int
) -> list[str]:
    """One command per run of unopened folders that share the levels left to
    list: as many folders as their known sizes say one call can show."""

    def chunks(by_size: bool) -> list[tuple[int, list[str]]]:
        out: list[tuple[int, list[str]]] = []
        for levels in sorted(groups, reverse=True):
            current: list[str] = []
            size = 0
            for arg, guess in groups[levels]:
                need = _GUESS_BYTES if guess is None else guess
                full = len(current) == LS_MAX_TARGETS
                if current and (full or (by_size and size + need > room)):
                    out.append((levels, current))
                    current, size = [], 0
                current.append(arg)
                size += need
            if current:
                out.append((levels, current))
        return out

    parts = chunks(True)
    if len(parts) > _GROUP_COMMANDS:
        parts = chunks(False)
    return [
        _one_level(ids[0], 0)
        if n == 1 and len(ids) == 1
        else f"unique-cli ls {' '.join(ids)} --depth {n}"
        for n, ids in parts
    ]


def _guess(walk: _Walk, folder: _Folder) -> int | None:
    """Bytes a call needs to list an unopened *folder*, as far as they are known:
    its subfolder rows and own files when it was read, and the files below it
    when a folder above it brought them."""
    if folder.guess is None and not folder.covered:
        return None
    guess = folder.guess
    if guess is None:
        guess = walk.files.size(folder.id, folder.level)[1]
    deeper = walk.files.listed_below(folder.id, walk.depth - folder.level)
    return guess + deeper + _command_bytes(folder.id)


def _tree_lines(table: list[list[str]]) -> list[str]:
    return [f"{label}  {row_id}" for label, row_id in table]


def _render(walk: _Walk) -> tuple[list[list[str]], list[str]]:
    folders, depth = walk.folders, walk.depth
    unopened = set(walk.unopened)
    rows: list[list[str]] = []
    commands = _continue_commands(folders[walk.root_id], depth)
    groups: dict[int, list[tuple[str, int | None]]] = {}

    def visit(folder_id: str, indent: str) -> None:
        folder = folders[folder_id]
        shown = [c for c in folder.children if not folders[c].hidden]
        for child_id in sorted(shown, key=lambda c: folders[c].name.lower()):
            child = folders[child_id]
            more = _continue_commands(child, depth)
            label = f"{indent}{_one_line(child.name)}/"
            if child_id in unopened:
                label += " (not opened)"
                groups.setdefault(depth - child.level, []).append(
                    (child_id, _guess(walk, child))
                )
            elif more:
                label += " (partly listed)"
            elif child.level == depth and not child.marked:
                label += " (contents not listed)"
            if child.files_below and child.marked:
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

    visit(walk.root_id, "")
    if walk.deferred:
        waiting = groups.setdefault(depth - 1, [])
        for target in walk.deferred:
            folder = next(
                (f for f in folders.values() if f.hidden and f.target == target), None
            )
            guess = _guess(walk, folder) if folder is not None else None
            waiting.append((shlex.quote(target), guess))
    commands.extend(_group_commands(groups, int(walk.room * _GUESS_SHARE)))
    return rows, commands


def _read_paged_files(walk: _Walk) -> _PerFolder:
    """Files of the folders whose own files are paged: those too many to list
    whole, and the rows of a folder cut by its subfolders up to that cut."""
    folders = walk.folders
    paged = [f.id for f in folders.values() if f.opened and f.paged]
    if not paged:
        return _PerFolder()
    found = _files_per_folder(
        walk.state,
        paged,
        {walk.root_id: walk.skip},
        levels={fid: folders[fid].level for fid in paged},
        byte_room=walk.room - walk.used + walk.window_bytes,
        stops={
            fid: folders[fid].folders_read for fid in paged if folders[fid].windowed
        },
        max_files=TREE_MAX_FILES - walk.files_shown,
        scanned=walk.files.scanned,
    )
    for fid in paged:
        folder = folders[fid]
        folder.files_read = found.files_read.get(fid, walk._first_row(fid))
        folder.files_complete = fid in found.complete
        folder.files_failed = fid in found.failed
    return found


def _hint(walk: _Walk) -> list[str]:
    return [walk.hint] if walk.hint else []


def _report(walk: _Walk, label: str) -> str:
    state, folders, depth, skip = walk.state, walk.folders, walk.depth, walk.skip
    root = folders[walk.root_id]
    several = walk.resolve is not None
    found = _read_paged_files(walk)
    for folder in folders.values():
        if folder.opened and not folder.paged:
            folder.files_complete = True
    files_returned = walk.files.scanned + found.scanned
    hidden = walk.files.hidden + found.scanned - len(found.rows)
    reported_files = walk.root_files_total or 0
    if (
        not several
        and not skip
        and not walk.root_rows
        and not files_returned
        and (walk.root_total or reported_files)
    ):
        return (
            f"ls: cannot list {label}: listing returned no entries "
            f"({walk.root_total} folder(s), {reported_files} file(s) reported)"
        )
    _place_files(walk, found.rows)
    table, commands = _render(walk)
    listed = [f for f in folders.values() if f is not root and not f.hidden]
    if several and not listed and not walk.deferred:
        return "\n".join(["ls: no folder listed", *walk.refused, *_hint(walk)])
    last = [f for f in listed if f.level == depth and not f.opened]
    output = "\n".join(_tree_lines(table)) if table else "(empty)"
    shown_files = sum(len(f.files) for f in folders.values())
    below = sum(f.files_below for f in listed if f.marked)
    levels = depth - 1 if several else depth
    lines = [
        f"\n{len(listed)} folder(s), {shown_files} file(s) shown, up to {levels} level(s) deep"
    ]
    if several:
        named = sum(1 for f in listed if f.level == 1)
        lines[0] += f" in {named} of the folders named"
    if hidden:
        lines.append(f"({hidden} file(s) hidden by task scope)")
    if root.files_below:
        lines.append(f"(+{root.files_below} files below folders not shown)")
    per_folder = not several and not root.covered
    if per_folder:
        if skip:
            size = "Continued listing"
        elif walk.root_files_total is None:
            size = "Could not count the files in this tree"
        elif state.workspace_metadata_filter is not None:
            size = "Many files in this tree"
        else:
            size = f"{walk.root_files_total} files in this tree (all levels)"
        counts = (
            "; (+N files below) is shown where the files under a folder were counted"
            if below or any(f.marked for f in last)
            else ", without counts of deeper files"
        )
        lines.append(
            f"{size}: files are listed folder by folder in opened folders{counts}."
        )
    if found.scan_limit_hit:
        lines.append(
            f"stopped after reading {files_returned} files: some folders' files "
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
    if last:
        counted = ""
        if all(f.marked for f in last):
            counted = "; (+N files below) counts the files under them"
        lines.append(
            f"Folders at level {levels} are shown without their contents{counted}. "
            f"To open one: unique-cli ls <id> --depth {levels}"
        )
    elif below:
        lines.append("(+N files below) counts files in folders not opened.")
    if not several and (root.capped or skip):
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
    if walk.unopened:
        limits: list[str] = []
        by_cap = len(walk.unopened) - walk.unopened_by_size - walk.unopened_by_files
        if by_cap > 0:
            limits.append(
                f"folder limit ({TREE_MAX_FOLDERS} folders shown and "
                f"{TREE_MAX_FOLDER_ROWS} folder rows read per call, rows hidden by "
                "task scope included)"
            )
        if walk.unopened_by_size:
            limits.append(f"output limit ({TREE_MAX_OUTPUT_BYTES} bytes per call)")
        if walk.unopened_by_files:
            limits.append(
                f"file limit ({TREE_MAX_FILES} files shown and "
                f"{TREE_MAX_SCANNED} read per call)"
            )
        lines.append(
            f"{' and '.join(limits)} reached: {len(walk.unopened)} folder(s) not "
            "opened, they may hold more folders."
        )
    if walk.deferred:
        lines.append(
            f"{len(walk.deferred)} of the folders named are not listed in this "
            "call (see Continue with)."
        )
    unlistable = walk.unlistable + found.failed
    if unlistable:
        lines.append("not listable: " + ", ".join(unlistable))
    if walk.refused:
        lines.append("not listed:")
        lines.extend(f"  {line}" for line in walk.refused)
        lines.extend(_hint(walk))
    if commands:
        lines.append("Continue with:")
        lines.extend(f"  {command}" for command in commands)
    return output + "\n".join(lines)


def list_tree(
    state: ShellState, *, label: str, scope_id: str, depth: int, skip: int = 0
) -> str:
    """List *scope_id* and the folders below it, *depth* levels deep; *skip*
    starts the target's own subfolders and files at that row, as in one-level ``ls``."""
    room = TREE_MAX_OUTPUT_BYTES - _NOTES_BYTES
    walk = _Walk(state, scope_id, depth, skip, room)
    walk.run()
    if scope_id in walk.unlistable:
        return f"ls: cannot list {label} (not listable)"
    return _report(walk, label)


def list_trees(
    state: ShellState,
    targets: Sequence[str],
    *,
    depth: int,
    resolve: Callable[[str], Target | Refusal],
) -> str:
    """List each of *targets* with the folders below it, *depth* levels deep, as
    one tree with a row per folder named; *resolve* checks a target as ``ls``
    does and says why when it may not be listed. Folders that do not fit are
    named in one command for the next call."""
    room = TREE_MAX_OUTPUT_BYTES - _NOTES_BYTES
    walk = _Walk(
        state, "", depth + 1, 0, room, list(dict.fromkeys(targets)), resolve=resolve
    )
    walk.run()
    return _report(walk, "")
