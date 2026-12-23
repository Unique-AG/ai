"""Sync a local folder into a knowledge-base scope."""

from __future__ import annotations

import glob
import mimetypes
import sys
from pathlib import Path

import typer
from unique_sdk import Content, Folder, InvalidRequestError
from unique_sdk.cli.config import Config
from unique_sdk.utils.file_io import upload_file

from uqadm.core.auth_debug import echo_credential_debug_if_auth_failure
from uqadm.kb._paths import join_path_segments

_PAGE_SIZE = 100

# Stored as uploaded: no text extraction, no chunks in the vector store. Code
# and markup-heavy files would otherwise be ingested, and a file with little
# readable text ends FAILED_TOO_LESS_CONTENT and cannot be downloaded.
SKIP_INGESTION: Content.IngestionConfig = {"uniqueIngestionMode": "SKIP_INGESTION"}

# Extensions that mimetypes commonly fails to resolve on macOS/minimal systems.
# Registered with the stdlib registry so mimetypes.guess_type resolves them.
for _ext, _type in {
    ".md": "text/markdown",
    ".markdown": "text/markdown",
    ".xsd": "application/xml",
    ".xml": "application/xml",
    ".yaml": "application/yaml",
    ".yml": "application/yaml",
    ".toml": "application/toml",
    ".jsonl": "application/jsonl",
}.items():
    mimetypes.add_type(_type, _ext)


def _collect_files(folder: Path, recursive: bool) -> list[Path]:
    if recursive:
        walker = (Path(p) for p in glob.glob(f"{folder}/**", recursive=True))
    else:
        walker = folder.iterdir()
    return sorted(p for p in walker if p.is_file())


def _create_folder(cfg: Config, folder_path: str, *, inherit_access: bool) -> str:
    """Create ``folder_path`` (and missing parents) and return the leaf scope id."""
    result = Folder.create_paths(
        cfg.user_id,
        cfg.company_id,
        paths=[folder_path],
        inheritAccess=inherit_access,
    )
    created = result.get("createdFolders") or []
    if not created:
        raise ValueError(f"Failed to create folder with folderPath: {folder_path}")
    return created[-1]["id"]


def _resolve_scope(
    cfg: Config,
    folder_path: str,
    *,
    create: bool,
    inherit_access: bool = True,
) -> str | None:
    """Resolve a folder path to its scope id, creating it when ``create`` is set.

    Only an HTTP 404 from the folder lookup means "not found". Other errors,
    including 400 validation errors (also ``InvalidRequestError``), propagate.
    ``inherit_access`` only affects folders created by this call.
    """
    if create and not folder_path:
        # The KB root (empty path) is never created.
        return None
    try:
        existing = Folder.resolve_scope_id_from_folder_path(
            cfg.user_id, cfg.company_id, folder_path=folder_path
        )
    except InvalidRequestError as exc:
        if exc.http_status != 404:
            raise
        existing = None
    if existing or not create:
        return existing
    return _create_folder(cfg, folder_path, inherit_access=inherit_access)


def _remote_keys(cfg: Config, scope_id: str) -> set[str]:
    """Return the content keys already present in a folder scope."""
    keys: set[str] = set()
    skip = 0
    while True:
        page = Content.get_infos(
            cfg.user_id,
            cfg.company_id,
            parentId=scope_id,
            skip=skip,
            take=_PAGE_SIZE,
        )
        infos = page.get("contentInfos") or []
        keys.update(info["key"] for info in infos)
        skip += len(infos)
        if not infos or skip >= page.get("totalCount", 0):
            break
    return keys


def cmd_sync(
    cfg: Config,
    *,
    local_dir: Path,
    folder_path: str | None,
    scope_id: str | None,
    recursive: bool,
    dry_run: bool,
    versioning: bool = True,
    inherit_access: bool = True,
    skip_ingestion: bool = False,
) -> None:
    """Upload the files in *local_dir* to a knowledge-base folder.
    A file that resolves outside *local_dir* is not uploaded and counts as failed."""
    if bool(folder_path) == bool(scope_id):
        typer.echo("Specify exactly one of --folder-path or --scope-id.", err=True)
        sys.exit(2)

    if folder_path and not folder_path.startswith("/"):
        typer.echo(
            f"--folder-path must be an absolute path (start with '/'): {folder_path}",
            err=True,
        )
        sys.exit(2)

    # Reduce both --folder-path and --scope-id to a base folder path so the rest
    # of the command is path-based and identical for either entry point.
    if folder_path:
        base_path = folder_path
    else:
        assert scope_id is not None
        try:
            base_path = Folder.get_folder_path(cfg.user_id, cfg.company_id, scope_id)[
                "folderPath"
            ]
        except Exception as exc:
            typer.echo(f"failed to resolve scope {scope_id!r}: {exc}", err=True)
            echo_credential_debug_if_auth_failure(cfg, exc, label="kb sync")
            sys.exit(1)

    files = _collect_files(local_dir, recursive)
    if len(files) == 0:
        typer.echo("No files to sync.")
        return

    # Group files by their target folder path, relative to local_dir. An empty
    # relative parent means the base target folder itself.
    groups: dict[str, list[Path]] = {}
    counts = {"new": 0, "replaced": 0, "failed": 0}
    source_root = local_dir.resolve()
    for path in files:
        # A symlink must not pull in files from outside the folder being synced.
        if not path.resolve().is_relative_to(source_root):
            display = path.relative_to(local_dir).as_posix()
            typer.echo(f"failed: {display}: resolves outside {local_dir}", err=True)
            counts["failed"] += 1
            continue
        rel_parent = path.parent.relative_to(local_dir).as_posix()
        groups.setdefault("" if rel_parent == "." else rel_parent, []).append(path)

    for rel_parent, paths in sorted(groups.items()):
        target_path = join_path_segments(base_path, rel_parent)
        try:
            target_scope = _resolve_scope(
                cfg,
                target_path,
                create=not dry_run,
                inherit_access=inherit_access,
            )
        except Exception as exc:
            typer.echo(f"failed to resolve folder {target_path!r}: {exc}", err=True)
            echo_credential_debug_if_auth_failure(cfg, exc, label="kb sync")
            counts["failed"] += len(paths)
            continue

        existing = _remote_keys(cfg, target_scope) if target_scope else set()

        for path in paths:
            display = path.relative_to(local_dir).as_posix()
            mime, _ = mimetypes.guess_type(path.name)
            if mime is None:
                typer.echo(
                    f"failed: {display}: could not determine MIME type", err=True
                )
                counts["failed"] += 1
                continue
            action = "replaced" if path.name in existing else "new"
            version_label = "(versioned)" if versioning else "(no-version)"
            if dry_run:
                typer.echo(f"[dry-run] {action}: {display} {version_label}")
                counts[action] += 1
                continue
            try:
                upload_file(
                    cfg.user_id,
                    cfg.company_id,
                    str(path),
                    path.name,
                    mime,
                    scope_or_unique_path=target_scope,
                    ingestion_config=SKIP_INGESTION if skip_ingestion else None,
                    versioning_enabled=versioning,
                )
            except Exception as exc:
                typer.echo(f"failed: {display}: {exc}", err=True)
                echo_credential_debug_if_auth_failure(cfg, exc, label="kb sync")
                counts["failed"] += 1
                continue
            typer.echo(f"{action}: {display} {version_label}")
            counts[action] += 1

    typer.echo(
        f"Done: {counts['new']} new, {counts['replaced']} replaced, "
        f"{counts['failed']} failed."
    )
    if counts["failed"]:
        sys.exit(1)
