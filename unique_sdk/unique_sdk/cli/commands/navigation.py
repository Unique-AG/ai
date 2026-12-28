"""Navigation commands: cd, pwd, ls."""

from __future__ import annotations

import shlex
from collections.abc import Callable, Mapping, Sequence
from typing import Any

import unique_sdk
from unique_sdk.cli.commands.ls_tree import (
    LS_MAX_DEPTH,
    LS_MAX_TARGETS,
    TREE_MAX_OUTPUT_BYTES,
    Refusal,
    Target,
    list_tree,
    list_trees,
)
from unique_sdk.cli.formatting import format_ls
from unique_sdk.cli.metadata_filter import (
    _collect_filter_targets,
    direct_children_filter,
)
from unique_sdk.cli.paths import canonical_folder_path, same_folder_path
from unique_sdk.cli.state import ShellState

# Server take is capped at 100 and defaults to 50; ls pages to reach --limit rows.
LS_PAGE_SIZE = 100
LS_DEFAULT_LIMIT = 50
LS_MAX_LIMIT = 1000
LS_DEPTH_PAGING_ERROR = "ls: --depth cannot be combined with --limit or --all"
LS_SEVERAL_PAGING_ERROR = (
    "ls: several folders are listed as one tree: --skip, --limit and --all "
    "take a single folder"
)
_ROOT_DEPTH_NOTE = (
    "\n--depth lists one level at the root; run it on a folder: "
    "unique-cli ls <folder> --depth N"
)


def cmd_pwd(state: ShellState) -> str:
    return state.cwd


def cmd_cd(state: ShellState, target: str) -> str:
    """Change directory and return status message."""
    try:
        new_path = state.cd(target)
        return new_path
    except (ValueError, unique_sdk.UniqueError) as e:
        return f"cd: {e}"


def _canonical_listing_error(
    state: ShellState,
    label: str,
    claimed_path: str,
    scope_id: str,
) -> str | None:
    """Return an ``ls:`` error when *scope_id* is not exactly *claimed_path*.

    ``get_info`` can hand back an ancestor for ``/home-<userId>/...``. The
    comparison runs before any rows are trusted, including when that ancestor
    has children. A failed lookup is an error: printing ``(empty)`` would hide
    it.
    """
    try:
        actual = canonical_folder_path(
            state.config.user_id,
            state.config.company_id,
            scope_id,
        )
    except (ValueError, unique_sdk.UniqueError) as e:
        return f"ls: cannot list {label}: {e}"
    if not same_folder_path(actual, claimed_path):
        return (
            f"ls: cannot list {label}: resolved to {actual} instead (not listable here)"
        )
    return None


def _counts_without_rows_error(
    label: str,
    total_folders: int,
    total_files: int,
) -> str | None:
    """Return an ``ls:`` error when the API reports rows it did not return."""
    if total_folders or total_files:
        return (
            f"ls: cannot list {label}: listing returned no entries "
            f"({total_folders} folder(s), {total_files} file(s) reported)"
        )
    return None


def _with_unlistable_marker(output: str, unlistable: list[str]) -> str:
    """Append folders that could not be listed, or fail when none could."""
    if not unlistable:
        return output
    if output.startswith("(empty)"):
        return "ls: cannot list " + ", ".join(unlistable) + " (not listable)"
    return output + "\nnot listable: " + ", ".join(unlistable)


def is_ls_error_output(output: str) -> bool:
    """Return True when *output* is a ``cmd_ls`` error.

    Success listings start with a table, ``(empty)``, or a count. Failures
    start with ``ls:`` and must exit non-zero from the one-shot CLI.
    """
    return output.startswith("ls:")


def _row_bytes(row: Mapping[str, Any]) -> int:
    """Lower bound of one ``ls`` row in bytes; columns are padded on top."""
    name = str(row.get("title") or row.get("name") or row.get("key") or "?")
    return len(name.encode("utf-8")) + len(str(row.get("id", "")).encode("utf-8")) + 30


def _fetch_window(
    fetch_page: Callable[[int, int], Mapping[str, Any]],
    rows_key: str,
    skip: int,
    limit: int,
) -> tuple[list[Any], int]:
    """Return up to *limit* rows starting at *skip*, and the API total; stop
    early once the rows alone exceed the output limit."""
    rows: list[Any] = []
    total: int | None = None
    offset = skip
    size = 0
    while len(rows) < limit and size <= TREE_MAX_OUTPUT_BYTES:
        take = min(LS_PAGE_SIZE, limit - len(rows))
        result = fetch_page(offset, take)
        page = result.get(rows_key, [])
        total = result.get("totalCount", total)
        rows.extend(page)
        size += sum(_row_bytes(row) for row in page)
        offset += len(page)
        if len(page) < take or (total is not None and offset >= total):
            break
    return rows, total if total is not None else skip + len(rows)


def _window_note(
    label: str,
    skip: int,
    limit: int,
    shown: dict[str, int],
    totals: dict[str, int],
    hidden_files: int = 0,
    size_cut: bool = False,
) -> str:
    """Say which rows this call read and how to list the rest; empty when complete.

    ``shown`` counts rows read from the server. ``hidden_files`` of them were
    dropped by the task scope and are not printed, so the wording says "read".
    *size_cut* means the output limit, not *limit*, ended this window.
    """
    parts: list[str] = []
    for kind in ("folders", "files"):
        total = totals[kind]
        count = shown[kind]
        if total == 0 or (skip == 0 and count >= total):
            continue
        if count == 0:
            parts.append(f"no {kind} after {skip} (of {total})")
        else:
            parts.append(f"{kind} {skip + 1}-{skip + count} of {total}")
    if not parts:
        return ""
    verb = "read" if hidden_files else "showing"
    note = f"\n{verb} " + ", ".join(parts)
    if hidden_files:
        note += f" ({hidden_files} file(s) hidden by task scope)"
    if size_cut:
        note += (
            f"\noutput limit {TREE_MAX_OUTPUT_BYTES} bytes reached: fewer rows shown"
        )
    unread = [shown[kind] for kind in shown if skip + shown[kind] < totals[kind]]
    if unread:
        quoted = shlex.quote(label)
        limit_arg = "" if limit == LS_DEFAULT_LIMIT else f" --limit {limit}"
        step = min((n for n in unread if n), default=limit)
        note += f"\nmore: unique-cli ls {quoted} --skip {skip + step}{limit_arg}"
        # --all restarts at row 0, so it only helps when it would show more
        # than this window already does; at the cap it would repeat rows.
        if skip == 0 and limit < LS_MAX_LIMIT and not size_cut:
            note += f" (or: unique-cli ls {quoted} --all)"
    return note


def _depth_hint(label: str) -> str:
    quoted = shlex.quote(label)
    # A name with a leading dash would be read as an option: options first, then `--`.
    command = (
        f"unique-cli ls --depth 2 -- {quoted}"
        if label.startswith("-")
        else f"unique-cli ls {quoted} --depth 2"
    )
    return f"\nsubfolders with their contents: {command}"


def _find_hint(scope_id: str) -> str:
    return f"\nfile by name: unique-cli find <part of name> --folder {scope_id}"


def _tree_target(state: ShellState, target: str) -> Target | Refusal:
    """Check one folder of a several-folder listing as ``cmd_ls`` checks its
    target; a refusal carries the text of that check without its ``ls:``."""
    try:
        resolved_path, scope_id = state.resolve_path(target)
        if scope_id is None:
            return Refusal("the root is listed on its own: unique-cli ls /")
        if not state.folder_navigable(scope_id):
            return Refusal(
                "permission denied: target is outside your task scope",
                hint=state.scope_denial_hint(),
            )
        # A scope id resolves through the stored path itself: a second lookup
        # would compare that path with its own copy.
        if target.startswith("scope_"):
            if not resolved_path:
                return Refusal(f"cannot list {target}: folder {scope_id} has no path")
        else:
            path_error = _canonical_listing_error(
                state, target, resolved_path, scope_id
            )
            if path_error:
                return Refusal(path_error.removeprefix("ls: "))
    except (ValueError, unique_sdk.UniqueError) as e:
        return Refusal(str(e))
    return Target(scope_id, resolved_path.rstrip("/").rsplit("/", 1)[-1])


def cmd_ls(
    state: ShellState,
    target: str | None = None,
    *,
    skip: int = 0,
    limit: int = LS_DEFAULT_LIMIT,
    all_items: bool = False,
    depth: int = 1,
    more_targets: Sequence[str] = (),
) -> str:
    """List folders and files at the given (or current) path.

    Shows up to *limit* folders and *limit* files starting at *skip*
    (``all_items`` raises *limit* to ``LS_MAX_LIMIT``). When more exist, the
    output says which rows are shown and ends with the ``ls`` call for the rest.
    A *depth* above 1 lists that many folder levels as one tree (``ls_tree``).
    With *more_targets*, *target* and each of them is listed *depth* levels
    deep in one tree, every folder checked as a single target is.
    """
    if not 1 <= depth <= LS_MAX_DEPTH:
        return f"ls: --depth must be between 1 and {LS_MAX_DEPTH}"
    if more_targets and target is not None:
        if skip or all_items or limit != LS_DEFAULT_LIMIT:
            return LS_SEVERAL_PAGING_ERROR
        targets = list(dict.fromkeys([target, *more_targets]))
        if len(targets) > LS_MAX_TARGETS:
            return f"ls: at most {LS_MAX_TARGETS} folders in one call"
        if len(targets) > 1:
            return list_trees(
                state,
                targets,
                depth=depth,
                resolve=lambda name: _tree_target(state, name),
            )
    if depth > 1 and (all_items or limit != LS_DEFAULT_LIMIT):
        return LS_DEPTH_PAGING_ERROR
    if all_items and limit != LS_DEFAULT_LIMIT:
        return "ls: --all and --limit cannot be combined"
    if all_items:
        limit = LS_MAX_LIMIT
    if skip < 0:
        return "ls: --skip must be 0 or more"
    if not 1 <= limit <= LS_MAX_LIMIT:
        return f"ls: --limit must be between 1 and {LS_MAX_LIMIT}"
    try:
        if target is not None:
            resolved_path, scope_id = state.resolve_path(target)
        else:
            resolved_path, scope_id = state.cwd, state.scope_id

        # A non-root target must lie inside the task scope: without this,
        # `ls <path>` would enumerate out-of-scope folders/files that
        # read/cite correctly deny. See UN-21780 and UN-28458.
        if scope_id is not None and not state.folder_navigable(scope_id):
            return (
                f"ls: permission denied: target is outside your task scope "
                f"({state.scope_denial_hint()})."
            )

        if depth > 1 and scope_id is None:
            return cmd_ls(state, target, skip=skip) + _ROOT_DEPTH_NOTE

        # The scoped root lists a fixed set of folders; there is nothing to page.
        if (
            scope_id is None
            and skip
            and (
                state.workspace_metadata_filter is not None or state.workspace_scope_ids
            )
        ):
            return "ls: paging is not supported at the scoped root"

        # At root with a per-message KB scope (e.g. an Agentic Table column's
        # scope_rules), show only the in-scope folders and explicitly-scoped
        # documents so the agent explores within the boundary rather than the
        # full company tree or the broader static scope. See UN-21780.
        if scope_id is None and state.workspace_metadata_filter is not None:
            _, content_ids = _collect_filter_targets(state.workspace_metadata_filter)
            # Only show folders that are actually browsable: a folder reachable
            # solely as an OR-alternative to a contentId allowlist is not a
            # standalone scope, so listing it would leak inventory. See
            # UN-21780.
            folder_ids = state.navigable_folder_ids()
            scoped_folders: list[Any] = []
            unlistable_folders: list[str] = []
            for sid in folder_ids:
                try:
                    scoped_folders.append(
                        unique_sdk.Folder.get_info(
                            user_id=state.config.user_id,
                            company_id=state.config.company_id,
                            scopeId=sid,
                        )
                    )
                except unique_sdk.UniqueError:
                    unlistable_folders.append(sid)
            scoped_files: list[Any] = []
            for cid in content_ids:
                # A contentId mentioned in the filter is not necessarily in
                # scope on its own: an AND branch (e.g. contentId IN [x] AND
                # folderIdPath A) can exclude it. Verify against the full
                # filter so root ls never shows a title that read/cite and
                # in-folder ls deny. Cached, so no extra API cost. See
                # UN-21780.
                if not state.is_content_within_workspace(cid):
                    continue
                try:
                    info = unique_sdk.Content.get_info(
                        user_id=state.config.user_id,
                        company_id=state.config.company_id,
                        contentId=cid,
                    )
                    items = info.get("contentInfo", [])
                    if items:
                        scoped_files.append(items[0])
                except unique_sdk.UniqueError:
                    pass
            output = format_ls(scoped_folders, scoped_files)
            summary = (
                f"\n{len(scoped_folders)} folder(s), {len(scoped_files)} "
                "file(s) in task scope"
            )
            return _with_unlistable_marker(output + summary, unlistable_folders)

        # When at root with a workspace restriction, show only the allowed scope
        # folders — the agent must not see the full company folder tree.
        if scope_id is None and state.workspace_scope_ids:
            folders: list[Any] = []
            unlistable_folders = []
            for ws_id in state.workspace_scope_ids:
                try:
                    info = unique_sdk.Folder.get_info(
                        user_id=state.config.user_id,
                        company_id=state.config.company_id,
                        scopeId=ws_id,
                    )
                    folders.append(info)
                except unique_sdk.UniqueError:
                    unlistable_folders.append(ws_id)
            output = format_ls(folders, [])
            summary = f"\n{len(folders)} folder(s), 0 file(s)"
            return _with_unlistable_marker(output + summary, unlistable_folders)

        if scope_id:
            label = target if target is not None else resolved_path
            path_error = _canonical_listing_error(
                state,
                label,
                resolved_path,
                scope_id,
            )
            if path_error:
                return path_error
            if depth > 1:
                return list_tree(
                    state, label=label, scope_id=scope_id, depth=depth, skip=skip
                )

        folder_params: dict[str, Any] = {}
        if scope_id:
            folder_params["parentId"] = scope_id

        folders, total_folders = _fetch_window(
            lambda offset, take: unique_sdk.Folder.get_infos(
                user_id=state.config.user_id,
                company_id=state.config.company_id,
                skip=offset,
                take=take,
                **folder_params,
            ),
            "folderInfos",
            skip,
            limit,
        )
        # Files past the folders read cannot be shown: ``--skip`` moves both kinds.
        file_limit = limit
        if len(folders) < limit and skip + len(folders) < total_folders:
            file_limit = max(len(folders), 1)
        # Every file lives in a folder, so the root has no files of its own.
        files: list[Any] = []
        total_files = 0
        if scope_id:
            files, total_files = _fetch_window(
                lambda offset, take: unique_sdk.Content.get_infos(
                    user_id=state.config.user_id,
                    company_id=state.config.company_id,
                    metadataFilter=direct_children_filter(scope_id),
                    skip=offset,
                    take=take,
                ),
                "contentInfos",
                skip,
                file_limit,
            )

        if scope_id and not folders and not files and skip == 0:
            label = target if target is not None else resolved_path
            counts_error = _counts_without_rows_error(
                label,
                total_folders,
                total_files,
            )
            if counts_error:
                return counts_error

        # With a per-message filter, listing inside an allowed folder must not
        # reveal files the filter excludes (e.g. a combined folder + contentId
        # allowlist): read/cite would deny them, so ls must hide them too.
        # Folder-only filters keep every file (each passes the folderIdPath
        # leaf); the verdict is cached per content id. See UN-21780.
        # The paging note counts rows read from the server, before the scope filter.
        scoped = state.workspace_metadata_filter is not None
        folder_ok = [
            not scoped
            or state.folder_allowed_by_metadata_filter(str(folder.get("id", "")))
            for folder in folders
        ]
        file_ok = [
            not scoped or state.is_content_within_workspace(f.get("id", ""))
            for f in files
        ]
        label = target if target is not None else resolved_path
        first_default_window = skip == 0 and limit == LS_DEFAULT_LIMIT

        def render(rows: int) -> str:
            kept_folders = [f for f, ok in zip(folders[:rows], folder_ok) if ok]
            kept_files = [f for f, ok in zip(files[:rows], file_ok) if ok]
            read_folders = min(len(folders), rows)
            read_files = min(len(files), rows)
            note = _window_note(
                label,
                skip,
                limit,
                {"folders": read_folders, "files": read_files},
                {"folders": total_folders, "files": total_files},
                hidden_files=read_files - len(kept_files),
                size_cut=rows < max(len(folders), len(files)),
            )
            output = format_ls(kept_folders, kept_files)
            if scope_id and kept_folders and first_default_window:
                note += _depth_hint(label) + _find_hint(scope_id)
            if scoped:
                # ``files`` is only the current API page, so the in-scope count is
                # per-page, not the folder total. Report it as the shown-in-scope
                # count and keep the API ``totalCount`` as the folder's real size,
                # rather than overwriting total_files with the page length (which
                # would silently undercount paginated folders). See UN-21780.
                summary = (
                    f"\n{total_folders} folder(s), {len(kept_files)} file(s) in task "
                    f"scope (of {total_files} in folder)"
                )
                hidden_folders = read_folders - len(kept_folders)
                if hidden_folders:
                    summary += f" ({hidden_folders} folder(s) hidden by task scope)"
                return output + summary + note
            summary = f"\n{total_folders} folder(s), {total_files} file(s)"
            return output + summary + note

        rows = max(len(folders), len(files))
        result = render(rows)
        if len(result.encode("utf-8")) <= TREE_MAX_OUTPUT_BYTES or rows <= 1:
            return result
        low, high = 1, rows - 1
        while low < high:
            middle = (low + high + 1) // 2
            if len(render(middle).encode("utf-8")) <= TREE_MAX_OUTPUT_BYTES:
                low = middle
            else:
                high = middle - 1
        return render(low)

    except (ValueError, unique_sdk.UniqueError) as e:
        return f"ls: {e}"
