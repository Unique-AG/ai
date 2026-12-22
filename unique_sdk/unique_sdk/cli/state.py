"""Shell state tracking the current working directory (path + scope_id)."""

from __future__ import annotations

import json
import os
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import unique_sdk
from unique_sdk.cli.config import Config
from unique_sdk.cli.metadata_filter import MetadataFilter
from unique_sdk.cli.paths import canonical_folder_path, same_folder_path
from unique_sdk.cli.workspace import manifest_path as workspace_manifest_path
from unique_sdk.cli.workspace import workspace_root

_SEARCH_CONFIG_FILENAME = ".unique-search.json"
_UPLOADED_CONFIG_FILENAME = ".unique-uploaded.json"
_MCP_TOOLS_CONFIG_FILENAME = ".unique-mcp-tools.json"
_CHAT_FILES_MANIFEST_PATH = Path(".unique") / "chat-files.json"


def _load_search_config(*, workspace_dir: Path | None = None) -> dict[str, Any]:
    """Load ``.unique-search.json`` from ``workspace_dir``, or the workspace root."""
    root = workspace_root() if workspace_dir is None else workspace_dir
    config_path = root / _SEARCH_CONFIG_FILENAME
    if not config_path.is_file():
        return {}
    try:
        data = json.loads(config_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def _load_uploaded_config() -> dict[str, Any]:
    """Load ``.unique-uploaded.json`` from the workspace root, or ``{}`` when absent or invalid.

    Written by the Conduct runner when the current message selects uploaded
    documents (chat uploads, or an Agentic Table row's documents). It holds the
    chat that owns those uploads and their content ids so
    ``unique-cli uploaded-search`` can reach them: uploaded files live outside
    the knowledge-base folder scopes, so the scope-bound ``unique-cli search``
    structurally cannot return them. See UN-21780.
    """
    config_path = workspace_root() / _UPLOADED_CONFIG_FILENAME
    if not config_path.is_file():
        return {}
    try:
        data = json.loads(config_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def _load_mcp_tool_configs() -> dict[str, dict[str, Any]]:
    """Load per-MCP-tool reference mappings from ``.unique-mcp-tools.json``.

    Written by the Swappable Intelligence runner from each configured tool's
    ``referenceMapping`` (a Unique admin override describing how to destructure
    a list-returning result into individual citations). Shape:
    ``{"toolConfigs": {<toolName>: {listPath, titlePath, titleTemplate, ...}}}``.
    Keyed by the same namespaced tool name the agent passes to ``unique-cli
    mcp``. Returns ``{}`` when absent or invalid.
    """
    config_path = workspace_root() / _MCP_TOOLS_CONFIG_FILENAME
    if not config_path.is_file():
        return {}
    try:
        data = json.loads(config_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    configs = data.get("toolConfigs") if isinstance(data, dict) else None
    if not isinstance(configs, dict):
        return {}
    return {
        name: mapping
        for name, mapping in configs.items()
        if isinstance(name, str) and isinstance(mapping, dict)
    }


def _load_uploaded_content_ids(data: dict[str, Any]) -> list[str]:
    content_ids = data.get("contentIds")
    if isinstance(content_ids, list) and all(isinstance(c, str) for c in content_ids):
        return content_ids
    return []


def _load_uploaded_chat_id(data: dict[str, Any]) -> str | None:
    chat_id = data.get("chatId")
    return chat_id if isinstance(chat_id, str) and chat_id else None


def _load_workspace_scope_ids(data: dict[str, Any]) -> list[str]:
    scope_ids = data.get("scopeIds")
    if isinstance(scope_ids, list) and all(isinstance(s, str) for s in scope_ids):
        return scope_ids
    return []


def _load_workspace_metadata_filter(data: dict[str, Any]) -> dict[str, Any] | None:
    """Per-message UniqueQL scope written by the Swappable Intelligence runner.

    When present (e.g. from an Agentic Table column's ``scope_rules``), it
    expresses scopes a flat ``scopeIds`` list cannot — recursive folder
    CONTAINS, contentId IN, boolean trees — and takes precedence over the
    static ``scopeIds``. See UN-21780.
    """
    metadata_filter = data.get("metaDataFilter")
    return (
        metadata_filter
        if isinstance(metadata_filter, dict) and metadata_filter
        else None
    )


def _load_space_scoped(data: dict[str, Any]) -> bool:
    """True only for a boolean ``spaceScoped: true``; a missing key counts as message scope."""
    return data.get("spaceScoped") is True


def _load_chat_file_content_ids() -> set[str]:
    """Content IDs of files attached to this chat, from ``.unique/chat-files.json``.

    The Swappable Intelligence runner downloads chat-attached files into the
    workspace and writes a ``{filename: contentId}`` manifest. These are turn
    *inputs* (e.g. an Agentic Table row's question file), not knowledge-base
    documents, so they must stay readable regardless of the per-message KB
    scope filter. Returns an empty set when the manifest is absent or invalid.
    """
    path = workspace_manifest_path(_CHAT_FILES_MANIFEST_PATH)
    if not path.is_file():
        return set()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return set()
    if not isinstance(data, dict):
        return set()
    return {v for v in data.values() if isinstance(v, str) and v.startswith("cont_")}


class ShellState:
    """Tracks the virtual working directory within the Unique folder hierarchy."""

    def __init__(self, config: Config, *, workspace_dir: Path | None = None) -> None:
        """``workspace_dir`` selects ``.unique-search.json`` only.

        Uploaded files, MCP tool config, and chat-file ids still come from
        ``workspace_root()``.
        """
        self.config = config
        self._path = "/"
        self._scope_id: str | None = None
        self._workspace_scope_paths: list[str] | None = None
        self._workspace_scope_paths_incomplete = False
        # Per-turn caches for per-message metadata-filter content gating. Keyed
        # by id; populated lazily so repeated reads/cites of the same document
        # cost at most one resolution per turn. Initialised before the filter
        # below because the setter wires these cached lookups into it.
        # See UN-21780.
        self._scope_path_cache: dict[str, str | None] = {}
        # Scope ids whose cached ``None`` comes from a failed lookup, not a missing folder.
        self._scope_path_failed: set[str] = set()
        self._content_owner_path_cache: dict[str, str | None] = {}
        self._chat_file_content_ids_cache: set[str] | None = None
        # Raw ``Content.get_info`` item per content id, shared by the scope
        # gate (owner path) and citation title resolution so a read+cite of
        # the same document costs one info call per turn. See UN-21780.
        self._content_info_cache: dict[str, unique_sdk.Content.ContentInfo | None] = {}
        _search_config = _load_search_config(workspace_dir=workspace_dir)
        self.workspace_scope_ids: list[str] = _load_workspace_scope_ids(_search_config)
        # The MetadataFilter (when present) is rebuilt by the property setter,
        # which injects this state's cached path/owner resolvers. Both backing
        # attributes are seeded here so the assignment below is a plain setter
        # call (the property getter never sees an unset attribute).
        self._workspace_metadata_filter: dict[str, Any] | None = None
        self._metadata_filter: MetadataFilter | None = None
        # Read before the filter is assigned: the setter hands it to the evaluator.
        self.workspace_space_scoped: bool = _load_space_scoped(_search_config)
        self.workspace_metadata_filter = _load_workspace_metadata_filter(_search_config)
        # The documents the current message selects for ``unique-cli
        # uploaded-search``. Loaded from ``.unique-uploaded.json`` (written by
        # the runner per message). The chat id is the chat that *owns* them —
        # the parent chat for an Agentic Table row, or for a sub-agent chat
        # searching its parent's documents — and is required for the
        # chat-scoped uploaded search. See UN-21780.
        _uploaded_config = _load_uploaded_config()
        self.uploaded_search_chat_id: str | None = _load_uploaded_chat_id(
            _uploaded_config
        )
        self.uploaded_search_content_ids: list[str] = _load_uploaded_content_ids(
            _uploaded_config
        )
        # Per-MCP-tool reference mappings (``.unique-mcp-tools.json``), keyed by
        # the namespaced tool name the agent passes to ``unique-cli mcp``. Used
        # by ``cmd_mcp`` to destructure list results into individual citations.
        self.mcp_tool_reference_mappings: dict[str, dict[str, Any]] = (
            _load_mcp_tool_configs()
        )

    @property
    def uploaded_search_available(self) -> bool:
        """True when the current message selects uploaded documents to search.

        Requires *both* a non-empty selected content-id set and the owning
        chat id. The owning chat id alone is not enough: ``cmd_uploaded_search``
        would then issue a ``chatOnly`` ``Search.create`` with no ``contentIds``
        filter, silently widening scope from the message's selected files to *every*
        upload in the chat. That degenerate state arises when the runner wrote
        a ``.unique-uploaded.json`` whose ``contentIds`` were absent or
        malformed (e.g. mixed types, rejected wholesale by
        ``_load_uploaded_content_ids``) while the ``chatId`` still parsed — so
        we treat it as "no uploaded scope" rather than "all chat uploads".
        See UN-21780.
        """
        return bool(self.uploaded_search_content_ids and self.uploaded_search_chat_id)

    @property
    def workspace_metadata_filter(self) -> dict[str, Any] | None:
        return self._workspace_metadata_filter

    @workspace_metadata_filter.setter
    def workspace_metadata_filter(self, value: dict[str, Any] | None) -> None:
        # Keep the raw tree (read by command code) and the compiled evaluator in
        # lock-step, so tests/callers that reassign the filter after construction
        # get a matching MetadataFilter. The resolvers are this state's cached,
        # API-backed lookups, so the evaluator stays free of unique_sdk/caching.
        self._workspace_metadata_filter = value
        self._metadata_filter = (
            MetadataFilter(
                value,
                resolve_scope_path=self._resolve_scope_path,
                resolve_content_owner_path=self._resolve_content_owner_path,
                space_scoped=self.workspace_space_scoped,
            )
            if value
            else None
        )

    @property
    def workspace_restricted(self) -> bool:
        return bool(self.workspace_scope_ids)

    def _resolve_workspace_scope_paths(self, *, strict: bool = False) -> list[str]:
        """Workspace scope ids as folder paths (one API call per scope, cached).

        A scope folder that no longer exists is skipped. After any other failure the
        partial list is cached; ``strict`` retries it and raises the failure.
        """
        if self._workspace_scope_paths is not None and not (
            strict and self._workspace_scope_paths_incomplete
        ):
            return self._workspace_scope_paths
        paths: list[str] = []
        failure: Exception | None = None
        for scope_id in self.workspace_scope_ids:
            try:
                resp = unique_sdk.Folder.get_folder_path(
                    user_id=self.config.user_id,
                    company_id=self.config.company_id,
                    scope_id=scope_id,
                )
            except unique_sdk.InvalidRequestError:
                continue
            except Exception as exc:
                failure = failure or exc
                continue
            p = resp.get("folderPath", "").rstrip("/")
            if p:  # empty after rstrip means the API returned "/" (root) — skip
                paths.append(p)
        self._workspace_scope_paths = paths
        self._workspace_scope_paths_incomplete = failure is not None
        if failure is not None and strict:
            raise failure
        return paths

    def is_within_workspace(self) -> bool:
        """Return True if the current path is inside (or is) a workspace scope root.

        Always returns True when no workspace restriction is configured.
        """
        if not self.workspace_scope_ids:
            return True
        if self._scope_id in self.workspace_scope_ids:
            return True
        paths = self._resolve_workspace_scope_paths()
        if not paths:
            return False
        current = self._path
        return any(current == p or current.startswith(p + "/") for p in paths)

    def is_content_within_workspace(
        self, content_id: str, *, allow_chat_files: bool = True
    ) -> bool:
        """Return True if *content_id* is in the current workspace scope.

        Precedence (UN-21780):
        0. Documents the current message selects (``.unique-uploaded.json``)
           for ``unique-cli uploaded-search`` are message inputs that live
           *outside* the KB scope boundary by design, so neither the metadata
           filter nor the static ``scopeIds`` path below would admit them.
           Exempt them for non-destructive access so the agent can
           ``read``/``ls``/``cite`` a doc it just found via uploaded-search —
           mirroring the chat-file exemption. Mutating ops (``rm``/``mv``)
           pass ``allow_chat_files=False`` and stay denied, so an uploaded
           input can't be deleted or renamed this way.
        1. A per-message UniqueQL ``metaDataFilter`` (e.g. an Agentic Table
           column's ``scope_rules``) is the authority for this turn and
           *replaces* the static ``scopeIds`` for content access. Files the
           caller attached to the chat are turn inputs and stay readable —
           but only for non-destructive access: pass ``allow_chat_files=False``
           from mutating ops (``rm``/``mv``) so a chat attachment outside the
           task scope can't be deleted or renamed via the exemption.
        2. Otherwise the static ``scopeIds`` boundary applies (one API call to
           resolve the content's parent scope, then
           ``is_folder_target_within_workspace``).
        3. With neither configured, everything is in scope.
        """
        if allow_chat_files and content_id in self.uploaded_search_content_ids:
            return True
        if self.workspace_metadata_filter is not None:
            if allow_chat_files and content_id in self._chat_file_content_ids():
                return True
            return self.content_allowed_by_metadata_filter(content_id)
        if not self.workspace_scope_ids:
            return True
        try:
            result = unique_sdk.Content.get_info(
                user_id=self.config.user_id,
                company_id=self.config.company_id,
                contentId=content_id,
            )
            items = result.get("contentInfo", [])
            if not items:
                return False
            owner_id = items[0].get("ownerId", "")
            return self.is_folder_target_within_workspace(owner_id)
        except Exception:
            return False

    def is_folder_target_within_workspace(self, target: str) -> bool:
        """Check whether a folder target is within the workspace.

        For scope IDs and absolute paths the *target itself* is validated,
        not the current working directory.  Relative names fall back to the
        CWD check because they always resolve under the current directory.

        Always returns True when no workspace restriction is configured.
        """
        if not self.workspace_scope_ids:
            return True

        if target.startswith("scope_"):
            if target in self.workspace_scope_ids:
                return True
            paths = self._resolve_workspace_scope_paths()
            if not paths:
                return False
            try:
                resp = unique_sdk.Folder.get_folder_path(
                    user_id=self.config.user_id,
                    company_id=self.config.company_id,
                    scope_id=target,
                )
                p = resp.get("folderPath", "")
                return any(p == wp or p.startswith(wp + "/") for wp in paths)
            except Exception:
                return False

        if target.startswith("/"):
            # Normalize to collapse any `..` components before prefix-checking.
            # Without this, "/Workspace/../Evil" would pass a startswith("/Workspace/") check.
            normalized = os.path.normpath(target)
            paths = self._resolve_workspace_scope_paths()
            if not paths:
                return False
            return any(normalized == p or normalized.startswith(p + "/") for p in paths)

        # Relative path — resolve against CWD so that `../../outside` style
        # traversals are caught rather than delegating blindly to the CWD check.
        resolved = os.path.normpath(self._path.rstrip("/") + "/" + target)
        paths = self._resolve_workspace_scope_paths()
        if not paths:
            return self._scope_id in self.workspace_scope_ids
        return any(resolved == p or resolved.startswith(p + "/") for p in paths)

    # ── Per-message metadata-filter content gating (UN-21780) ──────────────

    def _chat_file_content_ids(self) -> set[str]:
        """Content IDs attached to this chat (turn inputs), cached per turn."""
        if self._chat_file_content_ids_cache is None:
            self._chat_file_content_ids_cache = _load_chat_file_content_ids()
        return self._chat_file_content_ids_cache

    def _resolve_scope_path(self, scope_id: str, *, strict: bool = False) -> str | None:
        """Resolve a folder scope id to its absolute folder path (cached).

        A failed lookup is cached as ``None`` (denied). ``strict`` retries a
        cached failure and raises a new one; a missing folder is ``None`` either way.
        """
        if scope_id in self._scope_path_cache and not (
            strict and scope_id in self._scope_path_failed
        ):
            return self._scope_path_cache[scope_id]
        path: str | None = None
        try:
            resp = unique_sdk.Folder.get_folder_path(
                user_id=self.config.user_id,
                company_id=self.config.company_id,
                scope_id=scope_id,
            )
            stripped = (resp.get("folderPath") or "").rstrip("/")
            path = stripped or None
            self._scope_path_failed.discard(scope_id)
        except unique_sdk.InvalidRequestError:
            path = None
            self._scope_path_failed.discard(scope_id)
        except Exception:
            if strict:
                raise
            path = None
            self._scope_path_failed.add(scope_id)
        self._scope_path_cache[scope_id] = path
        return path

    def prefetch_scope_paths(self, scope_ids: Iterable[str], *, workers: int) -> None:
        """Resolve uncached folder paths concurrently so later scope checks hit the cache.

        Each id is resolved by exactly one thread, so the cache ends up as a
        sequential ``_resolve_scope_path`` run would leave it.
        """
        missing = list(
            dict.fromkeys(s for s in scope_ids if s and s not in self._scope_path_cache)
        )
        if len(missing) < 2:
            return
        with ThreadPoolExecutor(max_workers=workers) as pool:
            list(pool.map(self._resolve_scope_path, missing))

    def _resolve_content_owner_path(self, content_id: str) -> str | None:
        """Resolve a content's owning folder path (cached).

        One ``Content.get_info`` (owner scope) plus one
        ``Folder.get_folder_path`` (owner → path), both memoised on this
        ``ShellState`` so repeated reads/cites of the same document within a
        turn cost nothing after the first.
        """
        if content_id in self._content_owner_path_cache:
            return self._content_owner_path_cache[content_id]
        owner_path: str | None = None
        info = self._get_content_info(content_id)
        owner_id = info.get("ownerId", "") if info else ""
        if owner_id:
            owner_path = self._resolve_scope_path(owner_id)
        self._content_owner_path_cache[content_id] = owner_path
        return owner_path

    def _get_content_info(
        self, content_id: str
    ) -> unique_sdk.Content.ContentInfo | None:
        """Return the cached ``Content.get_info`` item for *content_id*.

        One API call per content id per turn, memoised on this ``ShellState``
        and shared between owner-path scope checks and citation title lookup.
        """
        if content_id in self._content_info_cache:
            return self._content_info_cache[content_id]
        info: unique_sdk.Content.ContentInfo | None = None
        try:
            result = unique_sdk.Content.get_info(
                user_id=self.config.user_id,
                company_id=self.config.company_id,
                contentId=content_id,
            )
            items = result.get("contentInfo", [])
            info = items[0] if items else None
        except Exception:
            info = None
        self._content_info_cache[content_id] = info
        return info

    def remember_content_infos(
        self, rows: Iterable[unique_sdk.Content.ContentInfo]
    ) -> None:
        """Seed the content-info cache with rows the API just returned.

        ``ls --depth`` reads a whole subtree in one query; without this, the
        task-scope check would refetch each row by id.
        """
        for row in rows:
            content_id = row.get("id")
            if content_id and content_id not in self._content_info_cache:
                self._content_info_cache[content_id] = row

    def resolve_content_title(self, content_id: str) -> str:
        """Human-readable title for a content id, falling back to the id.

        Mirrors the ``title or key`` convention used by ``read`` and ``ls`` so
        citations made by bare ``cont_*`` id still render with the document's
        filename instead of the opaque id. See UN-21780.
        """
        info = self._get_content_info(content_id)
        if not info:
            return content_id
        return info.get("title") or info.get("key") or content_id

    def content_allowed_by_metadata_filter(self, content_id: str) -> bool:
        """Return True if *content_id* satisfies the per-message scope filter.

        Delegates to the compiled :class:`MetadataFilter` so file reads/cites
        honour the same per-turn scope as ``unique-cli search``. Returns True
        when no filter is configured. See UN-21780 and ``MetadataFilter`` for
        the conservative-subset evaluation semantics.
        """
        if self._metadata_filter is None:
            return True
        return self._metadata_filter.allows_content(content_id)

    def navigable_folder_ids(self) -> list[str]:
        """Folder scope ids the per-message filter grants for navigation.

        See ``MetadataFilter.navigable_folder_ids``. Empty when no filter is set.
        """
        if self._metadata_filter is None:
            return []
        return self._metadata_filter.navigable_folder_ids()

    def navigable_folder_paths_strict(self) -> list[str]:
        """Paths of the filter's navigable folders; a failed lookup raises, a vanished folder is skipped."""
        if self._metadata_filter is None:
            return []
        folder_ids = self.navigable_folder_ids()
        # The filter may have dropped a folder whose lookup failed: retry the
        # failures among its own folders and recompute, until none is left. A
        # strict retry succeeds or raises, and each folder fails at most once
        # non-strictly (it is cached after), so this ends.
        referenced = self._metadata_filter.referenced_folder_ids()
        while failed := self._scope_path_failed & referenced:
            for scope_id in sorted(failed):
                self._resolve_scope_path(scope_id, strict=True)
            folder_ids = self.navigable_folder_ids()
        paths = (self._resolve_scope_path(sid, strict=True) for sid in folder_ids)
        return [p for p in paths if p]

    def folder_allowed_by_metadata_filter(self, scope_id: str) -> bool:
        """True if *scope_id* is inside one of the filter's navigable scopes.

        Gates explicit folder targets (e.g. ``ls <path>``) so navigation
        cannot enumerate folders outside the per-message scope. Returns True
        when no per-message filter is configured.
        """
        if self._metadata_filter is None:
            return True
        return self._metadata_filter.allows_folder_scope(scope_id)

    def folder_change_allowed_by_metadata_filter(self, scope_id: str) -> bool:
        """True if *scope_id* may be deleted or renamed under the filter; True without one."""
        if self._metadata_filter is None:
            return True
        return self._metadata_filter.allows_folder_change(scope_id)

    def folder_navigable(self, scope_id: str) -> bool:
        """True if ``ls``/``cd`` may open *scope_id* under the active scope.

        The per-message filter decides when present; otherwise a non-empty
        ``scopeIds`` list admits only those folders and their descendants.
        """
        if self._metadata_filter is not None:
            return self.folder_allowed_by_metadata_filter(scope_id)
        return self.is_folder_target_within_workspace(scope_id)

    def folder_path_allowed_by_metadata_filter(self, folder_path: str) -> bool:
        """True if an absolute folder *path* lies within a navigable scope.

        Path-based counterpart to ``folder_allowed_by_metadata_filter`` for
        targets that don't yet have a scope id (e.g. a ``mkdir`` destination),
        so a ``..`` traversal can't create structure outside the per-message
        task scope. Returns True when no per-message filter is configured.
        """
        if self._metadata_filter is None:
            return True
        return self._metadata_filter.allows_folder_path(folder_path)

    def file_paths_restricted_to_navigable_folders(self) -> bool:
        """See ``MetadataFilter.restricts_file_paths_to_navigable_folders``.

        False without a filter.
        """
        if self._metadata_filter is None:
            return False
        return self._metadata_filter.restricts_file_paths_to_navigable_folders()

    def metadata_filter_scope(self) -> tuple[list[str], list[str]]:
        """Return ``(folder_paths, content_ids)`` referenced by the filter.

        Folder scope ids are resolved to absolute paths (cached); content ids
        are returned verbatim. Used to *describe* the active scope to the agent
        (``ls`` at root) without enumerating folder contents. Returns empty
        lists when no per-message filter is configured.
        """
        if self._metadata_filter is None:
            return [], []
        return self._metadata_filter.scope()

    def metadata_filter_navigable_scope(
        self,
    ) -> tuple[list[str], list[str], list[str]]:
        """``(navigable_folder_paths, free_content_ids,
        folder_restricted_content_ids)`` for denial hints.

        Like :meth:`metadata_filter_scope` but restricts folders to those the
        agent can actually browse and splits content ids by whether they are
        folder-restricted, so a hint never names a folder ``ls``/``cd`` would
        deny and can describe folder-bound documents precisely. See UN-21780.
        Returns empty lists when no per-message filter is configured.
        """
        if self._metadata_filter is None:
            return [], [], []
        return self._metadata_filter.describe_navigable_scope()

    @staticmethod
    def _format_hint_ids(ids: list[str]) -> str:
        """Comma-joined id list, truncated to keep the denial hint one line."""
        shown = ", ".join(ids[:5])
        return shown if len(ids) <= 5 else f"{shown} (+{len(ids) - 5} more)"

    def scope_denial_hint(self) -> str:
        """One-line description of the active scope, for denial messages.

        Steers the agent back to in-scope folders/documents instead of
        prompting blind retries on out-of-scope content. Folder-restricted
        documents are described as living *within* the named folders, so the
        agent is never told a document is freely reachable when it is actually
        gated behind a folder constraint ``read``/``cite`` would enforce. See
        UN-21780.
        """
        if self.workspace_metadata_filter is not None:
            folders, free_ids, restricted_ids = self.metadata_filter_navigable_scope()
            parts: list[str] = []
            if folders:
                parts.append("folders: " + ", ".join(folders))
            if restricted_ids:
                # Folder-restricted ids are anchored to the named folders when
                # there are any. Without a folder to anchor them (e.g. a
                # contentId AND-ed with an unevaluable leaf such as mimeType,
                # which allows_content fails closed on) they must NOT be promoted
                # into the freely-reachable list — the hint would then claim a
                # document is directly citeable when the filter still denies it.
                # Describe them as scope-restricted instead.
                anchor = (
                    "documents within those folders: "
                    if folders
                    else "scope-restricted documents: "
                )
                parts.append(anchor + self._format_hint_ids(restricted_ids))
            if free_ids:
                parts.append("documents: " + self._format_hint_ids(free_ids))
            return "; ".join(parts) if parts else "the task's configured scope"
        paths = self._resolve_workspace_scope_paths()
        if paths:
            return "folders: " + ", ".join(paths)
        return "the workspace scope"

    @property
    def cwd(self) -> str:
        return self._path

    @property
    def scope_id(self) -> str | None:
        return self._scope_id

    @property
    def prompt(self) -> str:
        return f"{self._path}> "

    def _require_navigable_folder(self, scope_id: str) -> None:
        """Refuse a folder outside the active scope. See UN-28458."""
        if self.folder_navigable(scope_id):
            return
        raise ValueError(
            "permission denied: target is outside your task scope "
            f"({self.scope_denial_hint()})."
        )

    def _enter_folder(self, scope_id: str, folder_path: str) -> str:
        """Store *folder_path* only when *scope_id* is that exact folder."""
        actual = canonical_folder_path(
            self.config.user_id,
            self.config.company_id,
            scope_id,
        )
        if not same_folder_path(actual, folder_path):
            raise ValueError(f"cannot change to {folder_path}: resolved to {actual}")
        self._require_navigable_folder(scope_id)
        self._scope_id = scope_id
        self._path = folder_path
        return self._path

    def cd(self, target: str) -> str:
        """Change directory. Returns the new path.

        Supports:
          - Absolute paths:  /Company/Reports
          - Relative names:  Reports
          - Parent:          ..
          - Root:            /
          - Scope IDs:       scope_abc123
        """
        if target == "/":
            self._path = "/"
            self._scope_id = None
            return self._path

        if target == "..":
            if self._path == "/":
                return self._path
            parts = self._path.rstrip("/").rsplit("/", 1)
            parent = parts[0] if parts[0] else "/"
            if parent == "/":
                self._path = "/"
                self._scope_id = None
            else:
                info = unique_sdk.Folder.get_info(
                    user_id=self.config.user_id,
                    company_id=self.config.company_id,
                    folderPath=parent,
                )
                return self._enter_folder(info["id"], parent)
            return self._path

        if target.startswith("scope_"):
            info = unique_sdk.Folder.get_info(
                user_id=self.config.user_id,
                company_id=self.config.company_id,
                scopeId=target,
            )
            path_resp = unique_sdk.Folder.get_folder_path(
                user_id=self.config.user_id,
                company_id=self.config.company_id,
                scope_id=target,
            )
            self._require_navigable_folder(info["id"])
            self._scope_id = info["id"]
            self._path = path_resp["folderPath"]
            return self._path

        if target.startswith("/"):
            resolved_path = target
        else:
            resolved_path = f"{self._path.rstrip('/')}/{target}"

        info = unique_sdk.Folder.get_info(
            user_id=self.config.user_id,
            company_id=self.config.company_id,
            folderPath=resolved_path,
        )
        return self._enter_folder(info["id"], resolved_path)

    def resolve_path(self, target: str | None) -> tuple[str, str | None]:
        """Resolve a target to (path, scope_id) without changing state.

        Returns the current directory if target is None.
        """
        if target is None:
            return self._path, self._scope_id

        if target == "/":
            return "/", None

        if target.startswith("scope_"):
            path_resp = unique_sdk.Folder.get_folder_path(
                user_id=self.config.user_id,
                company_id=self.config.company_id,
                scope_id=target,
            )
            return path_resp["folderPath"], target

        if target.startswith("/"):
            resolved_path = target
        else:
            resolved_path = f"{self._path.rstrip('/')}/{target}"

        info = unique_sdk.Folder.get_info(
            user_id=self.config.user_id,
            company_id=self.config.company_id,
            folderPath=resolved_path,
        )
        return resolved_path, info["id"]
