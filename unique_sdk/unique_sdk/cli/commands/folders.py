"""Folder commands: mkdir, rmdir, rename (mv for folders)."""

from __future__ import annotations

import os

import unique_sdk
from unique_sdk.cli.formatting import format_folder_info
from unique_sdk.cli.paths import canonical_folder_path, same_folder_path
from unique_sdk.cli.state import ShellState


def _resolve_folder_scope_id(state: ShellState, target: str) -> str | None:
    """Resolve a folder target (scope id or path) to its scope id, or None.

    Used to gate folder mutations against a per-message ``metaDataFilter``.
    Returns None when the target can't be resolved so callers fail closed.
    """
    if target.startswith("scope_"):
        return target
    try:
        _, scope_id = state.resolve_path(target)
    except Exception:
        return None
    return scope_id


def _metadata_filter_denies_folder(state: ShellState, scope_id: str | None) -> bool:
    """True if a per-message filter is active and *scope_id* is outside it.

    ``is_folder_target_within_workspace`` only enforces the static
    ``scopeIds`` (and treats "no scopeIds" as unrestricted), so folder
    mutations slip past a per-message ``metaDataFilter`` that read/cite/ls/
    search honour. Gate them against the filter too. Fails closed when the
    target can't be resolved. See UN-21780.
    """
    if state.workspace_metadata_filter is None:
        return False
    if not scope_id:
        return True
    return not state.folder_change_allowed_by_metadata_filter(scope_id)


def _existing_folder_id(state: ShellState, folder_path: str) -> str | None:
    """Return the scope id at *folder_path* when that exact folder exists."""
    try:
        info = unique_sdk.Folder.get_info(
            user_id=state.config.user_id,
            company_id=state.config.company_id,
            folderPath=folder_path,
        )
    except (ValueError, unique_sdk.UniqueError):
        return None
    folder_id = info.get("id")
    if not folder_id:
        return None
    try:
        actual = canonical_folder_path(
            state.config.user_id,
            state.config.company_id,
            folder_id,
        )
    except (ValueError, unique_sdk.UniqueError):
        return None
    if not same_folder_path(actual, folder_path):
        return None
    return folder_id


def _created_folder_error(
    state: ShellState,
    scope_id: str | None,
    folder_path: str,
) -> str | None:
    """Return an ``mkdir:`` error when *scope_id* is not exactly *folder_path*.

    ``create_paths`` can return the ``/home-<userId>`` id in place of the leaf.
    A failed lookup is a refusal: printing ``Created:`` would claim the folder
    exists.
    """
    if not scope_id:
        return f"mkdir: refused to create {folder_path}"
    try:
        actual = canonical_folder_path(
            state.config.user_id,
            state.config.company_id,
            scope_id,
        )
    except (ValueError, unique_sdk.UniqueError) as e:
        return f"mkdir: refused to create {folder_path}: {e}"
    if not same_folder_path(actual, folder_path):
        return f"mkdir: refused to create {folder_path}: resolved to {actual}"
    return None


def cmd_mkdir(state: ShellState, name: str) -> str:
    """Create a folder by relative name or absolute path."""
    # A per-message metaDataFilter *replaces* the static scopeIds, so the
    # static-scope check must not over-deny an in-filter destination; the
    # normalized path is gated against the filter below. See UN-21780.
    if (
        state.workspace_metadata_filter is None
        and not state.is_folder_target_within_workspace(name)
    ):
        return f"mkdir: permission denied: refused {name} (outside workspace scope)"
    # Resolve the destination (collapsing any `..`) and gate the *path*, not
    # just the current scope id: `mkdir ../../Other/X` would otherwise pass a
    # cwd-only check and create structure outside the per-message task scope.
    path = name if name.startswith("/") else f"{state.cwd.rstrip('/')}/{name}"
    full_path = os.path.normpath(path)
    if not state.folder_path_allowed_by_metadata_filter(full_path):
        return (
            "mkdir: permission denied: destination is outside your task scope "
            f"({state.scope_denial_hint()})."
        )
    try:
        result = unique_sdk.Folder.create_paths(
            user_id=state.config.user_id,
            company_id=state.config.company_id,
            paths=[full_path],
        )
        created = result.get("createdFolders", [])
        if created:
            last_id = created[-1].get("id")
            mismatch = _created_folder_error(state, last_id, full_path)
            if mismatch:
                return mismatch
            return f"Created: {full_path} ({last_id})"
        existing_id = _existing_folder_id(state, full_path)
        if existing_id:
            return f"Created: {full_path} ({existing_id})"
        return f"mkdir: refused to create {full_path}"
    except (ValueError, unique_sdk.UniqueError) as e:
        return f"mkdir: {e}"


def is_mkdir_error_output(output: str) -> bool:
    """Return True when *output* is a ``cmd_mkdir`` error.

    Success text is ``Created: ...``. Scope denials and API failures both
    start with ``mkdir:`` and must exit non-zero from the one-shot CLI.
    """
    return output.startswith("mkdir:")


def cmd_rmdir(state: ShellState, target: str, recursive: bool = False) -> str:
    """Delete a folder by path or scope ID."""
    # An active per-message filter replaces the static scopeIds, so skip the
    # static-scope check (it would over-deny an in-filter target); the filter
    # gate below is authoritative. See UN-21780.
    if (
        state.workspace_metadata_filter is None
        and not state.is_folder_target_within_workspace(target)
    ):
        return "rmdir: permission denied (outside workspace scope)"
    scope_id = _resolve_folder_scope_id(state, target)
    if _metadata_filter_denies_folder(state, scope_id):
        return (
            "rmdir: permission denied: target is outside your task scope "
            f"({state.scope_denial_hint()})."
        )
    try:
        if target.startswith("scope_") or (
            # Delete the folder the gate checked, not whatever the path resolves to later.
            state.workspace_metadata_filter is not None and scope_id
        ):
            unique_sdk.Folder.delete(
                user_id=state.config.user_id,
                company_id=state.config.company_id,
                scopeId=scope_id or target,
                recursive=recursive,
            )
            return f"Deleted folder: {target}"
        else:
            if not target.startswith("/"):
                target = f"{state.cwd.rstrip('/')}/{target}"
            unique_sdk.Folder.delete(
                user_id=state.config.user_id,
                company_id=state.config.company_id,
                folderPath=target,
                recursive=recursive,
            )
            return f"Deleted folder: {target}"
    except (ValueError, unique_sdk.UniqueError) as e:
        return f"rmdir: {e}"


def cmd_mvdir(state: ShellState, old_name: str, new_name: str) -> str:
    """Rename a folder."""
    # An active per-message filter replaces the static scopeIds, so skip the
    # static-scope check (it would over-deny an in-filter target); the filter
    # gate below is authoritative. See UN-21780.
    if (
        state.workspace_metadata_filter is None
        and not state.is_folder_target_within_workspace(old_name)
    ):
        return "mvdir: permission denied (outside workspace scope)"
    scope_id = _resolve_folder_scope_id(state, old_name)
    if _metadata_filter_denies_folder(state, scope_id):
        return (
            "mvdir: permission denied: target is outside your task scope "
            f"({state.scope_denial_hint()})."
        )
    try:
        if old_name.startswith("scope_") or (
            # Rename the folder the gate checked, not whatever the path resolves to later.
            state.workspace_metadata_filter is not None and scope_id
        ):
            result = unique_sdk.Folder.update(
                user_id=state.config.user_id,
                company_id=state.config.company_id,
                scopeId=scope_id or old_name,
                name=new_name,
            )
        else:
            if not old_name.startswith("/"):
                old_name = f"{state.cwd.rstrip('/')}/{old_name}"
            result = unique_sdk.Folder.update(
                user_id=state.config.user_id,
                company_id=state.config.company_id,
                folderPath=old_name,
                name=new_name,
            )
        return f"Renamed folder -> {result.get('name', new_name)}\n{format_folder_info(result)}"
    except (ValueError, unique_sdk.UniqueError) as e:
        return f"mvdir: {e}"
