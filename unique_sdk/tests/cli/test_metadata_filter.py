"""Tests for unique_sdk.cli.metadata_filter.

These exercise the UniqueQL filter-tree evaluator in isolation: the two
API-backed lookups (scope_id -> path, content_id -> owner path) are replaced
with in-memory stubs, so no ShellState/unique_sdk mocking is needed. See
UN-21780.
"""

from __future__ import annotations

from typing import Any

import pytest

from unique_sdk.cli.metadata_filter import MetadataFilter


def _make_filter(
    tree: dict[str, Any],
    *,
    scope_paths: dict[str, str] | None = None,
    owner_paths: dict[str, str] | None = None,
    space_scoped: bool = False,
) -> tuple[MetadataFilter, dict[str, int]]:
    """Build a MetadataFilter over in-memory stubs.

    Returns the filter and a ``{"scope": n, "owner": n}`` call counter so tests
    can assert the per-content verdict cache avoids repeated owner lookups.
    """
    scope_paths = scope_paths or {}
    owner_paths = owner_paths or {}
    calls = {"scope": 0, "owner": 0}

    def resolve_scope_path(scope_id: str) -> str | None:
        calls["scope"] += 1
        return scope_paths.get(scope_id)

    def resolve_content_owner_path(content_id: str) -> str | None:
        calls["owner"] += 1
        return owner_paths.get(content_id)

    mf = MetadataFilter(
        tree,
        resolve_scope_path=resolve_scope_path,
        resolve_content_owner_path=resolve_content_owner_path,
        space_scoped=space_scoped,
    )
    return mf, calls


class TestAllowsContent:
    def test_contentid_membership_allows_and_denies(self) -> None:
        mf, _ = _make_filter(
            {"path": ["contentId"], "operator": "in", "value": ["cont_a", "cont_b"]}
        )
        assert mf.allows_content("cont_a")
        assert mf.allows_content("cont_b")
        assert not mf.allows_content("cont_c")

    def test_negated_contentid_inverts(self) -> None:
        mf, _ = _make_filter(
            {"path": ["contentId"], "operator": "notIn", "value": ["cont_x"]}
        )
        assert not mf.allows_content("cont_x")
        assert mf.allows_content("cont_other")

    def test_negated_overlaps_contentid_inverts(self) -> None:
        mf, _ = _make_filter(
            {"path": ["contentId"], "operator": "notOverlaps", "value": ["cont_x"]}
        )
        assert not mf.allows_content("cont_x")
        assert mf.allows_content("cont_other")

    def test_folder_containment(self) -> None:
        mf, _ = _make_filter(
            {"path": ["folderIdPath"], "operator": "contains", "value": "scope_fund_a"},
            scope_paths={"scope_fund_a": "/Funds/Fund A"},
            owner_paths={
                "cont_in": "/Funds/Fund A/Sub",
                "cont_out": "/Funds/Fund B",
            },
        )
        assert mf.allows_content("cont_in")
        assert not mf.allows_content("cont_out")

    def test_unknown_owner_fails_closed(self) -> None:
        mf, _ = _make_filter(
            {"path": ["folderIdPath"], "operator": "contains", "value": "scope_a"},
            scope_paths={"scope_a": "/A"},
        )
        assert not mf.allows_content("cont_unresolved")

    def test_non_boundary_leaf_fails_closed(self) -> None:
        mf, _ = _make_filter(
            {"path": ["mimeType"], "operator": "equals", "value": "application/pdf"}
        )
        assert not mf.allows_content("cont_a")

    def test_or_short_circuits_to_contentid_without_owner_lookup(self) -> None:
        mf, calls = _make_filter(
            {
                "or": [
                    {
                        "path": ["folderIdPath"],
                        "operator": "contains",
                        "value": "scope_a",
                    },
                    {"path": ["contentId"], "operator": "in", "value": ["cont_a"]},
                ]
            },
            scope_paths={"scope_a": "/A"},
        )
        assert mf.allows_content("cont_a")
        # contentId leaf is sorted first and short-circuits, so the folder
        # branch never resolves the owner path.
        assert calls["owner"] == 0

    def test_and_excludes_contentid_outside_required_folder(self) -> None:
        mf, _ = _make_filter(
            {
                "and": [
                    {
                        "path": ["folderIdPath"],
                        "operator": "contains",
                        "value": "scope_a",
                    },
                    {"path": ["contentId"], "operator": "in", "value": ["cont_a"]},
                ]
            },
            scope_paths={"scope_a": "/A"},
            owner_paths={"cont_a": "/B"},  # listed but lives outside /A
        )
        assert not mf.allows_content("cont_a")

    def test_verdict_is_cached(self) -> None:
        mf, calls = _make_filter(
            {"path": ["folderIdPath"], "operator": "contains", "value": "scope_a"},
            scope_paths={"scope_a": "/A"},
            owner_paths={"cont_a": "/A/x"},
        )
        assert mf.allows_content("cont_a")
        assert mf.allows_content("cont_a")
        assert calls["owner"] == 1  # second call served from the verdict cache

    def test_empty_and_or_fail_closed(self) -> None:
        assert not _make_filter({"and": []})[0].allows_content("cont_a")
        assert not _make_filter({"or": []})[0].allows_content("cont_a")

    def test_non_dict_node_fails_closed(self) -> None:
        mf, _ = _make_filter({"and": ["not-a-dict"]})
        assert not mf.allows_content("cont_a")


class TestFolderNavigation:
    def test_navigable_ids_exclude_or_with_contentid(self) -> None:
        mf, _ = _make_filter(
            {
                "and": [
                    {
                        "path": ["folderIdPath"],
                        "operator": "contains",
                        "value": "scope_a",
                    },
                    {
                        "or": [
                            {
                                "path": ["folderIdPath"],
                                "operator": "contains",
                                "value": "scope_b",
                            },
                            {
                                "path": ["contentId"],
                                "operator": "in",
                                "value": ["cont_x"],
                            },
                        ]
                    },
                ]
            }
        )
        # scope_a is on the conjunctive spine; scope_b is only an OR-alternative
        # to a contentId allowlist, so it is not standalone-navigable.
        assert mf.navigable_folder_ids() == ["scope_a"]

    def test_allows_folder_scope_containment(self) -> None:
        mf, _ = _make_filter(
            {"path": ["folderIdPath"], "operator": "contains", "value": "scope_a"},
            scope_paths={"scope_a": "/A", "scope_sub": "/A/Sub", "scope_x": "/X"},
        )
        assert mf.allows_folder_scope("scope_sub")
        assert not mf.allows_folder_scope("scope_x")

    @pytest.mark.ai
    def test_notcontains_child_is_not_navigable(self) -> None:
        """Purpose: A folder excluded under a selected folder cannot be opened.
        Why this matters: CID in that folder was reachable with ls and cd.
        Setup summary: Grant /KB and exclude /KB/Excluded.
        """
        mf, _ = _make_filter(
            {
                "and": [
                    {
                        "path": ["folderIdPath"],
                        "operator": "contains",
                        "value": "scope_parent",
                    },
                    {
                        "path": ["folderIdPath"],
                        "operator": "notContains",
                        "value": "scope_excluded",
                    },
                ]
            },
            scope_paths={
                "scope_parent": "/KB",
                "scope_excluded": "/KB/Excluded",
                "scope_nested": "/KB/Excluded/Nested",
                "scope_sibling": "/KB/Allowed",
                "scope_lookalike": "/KB/Excluded Extra",
            },
        )
        assert mf.allows_folder_scope("scope_parent")
        assert mf.allows_folder_scope("scope_sibling")
        assert mf.allows_folder_scope("scope_lookalike")
        assert not mf.allows_folder_scope("scope_excluded")
        assert not mf.allows_folder_scope("scope_nested")
        assert mf.allows_folder_path("/KB/Allowed")
        assert not mf.allows_folder_path("/KB/Excluded/Nested")

    @pytest.mark.ai
    def test_exclusion_inside_mixed_or_still_blocks_navigation(self) -> None:
        """Purpose: A re-include under an exclusion stays closed to ls and cd.
        Why this matters: ANDing a root grant used to drop the notContains.
        Setup summary: Frontend re-include shape plus a contains-root clause.
        """
        contains_a = {
            "path": ["folderIdPath"],
            "operator": "contains",
            "value": "scope_a",
        }
        excludes_x = {
            "path": ["folderIdPath"],
            "operator": "notContains",
            "value": "scope_x",
        }
        contains_y = {
            "path": ["folderIdPath"],
            "operator": "contains",
            "value": "scope_y",
        }
        message = {
            "and": [{"or": [{"and": [{"or": [contains_a]}, excludes_x]}, contains_y]}]
        }
        combined = {
            "and": [
                message,
                {
                    "path": ["folderIdPath"],
                    "operator": "contains",
                    "value": "scope_root",
                },
            ]
        }
        mf, _ = _make_filter(
            combined,
            scope_paths={
                "scope_root": "/KB",
                "scope_a": "/KB/A",
                "scope_x": "/KB/A/X",
                "scope_y": "/KB/A/X/Y",
                "scope_z": "/KB/A/X/Z",
            },
        )
        assert mf.navigable_folder_ids() == ["scope_root"]
        assert mf.allows_folder_scope("scope_root")
        assert mf.allows_folder_scope("scope_a")
        assert not mf.allows_folder_scope("scope_x")
        assert not mf.allows_folder_scope("scope_y")
        assert not mf.allows_folder_scope("scope_z")

    @pytest.mark.ai
    def test_unresolved_exclusion_denies_navigation(self) -> None:
        """Purpose: A missing exclusion path closes navigation for the turn.
        Why this matters: A child whose path does resolve was still reachable.
        Setup summary: Grant /KB/A; the excluded folder's path lookup fails.
        """
        mf, _ = _make_filter(
            {
                "and": [
                    {
                        "path": ["folderIdPath"],
                        "operator": "contains",
                        "value": "scope_parent",
                    },
                    {
                        "path": ["folderIdPath"],
                        "operator": "notContains",
                        "value": "scope_x",
                    },
                ]
            },
            scope_paths={
                "scope_parent": "/KB/A",
                "scope_z": "/KB/A/X/Z",
            },
        )
        assert not mf.allows_folder_scope("scope_x")
        assert not mf.allows_folder_scope("scope_z")
        assert not mf.allows_folder_scope("scope_parent")
        assert not mf.allows_folder_path("/KB/A")
        assert not mf.allows_folder_path("/KB/A/X/Z")

    def test_allows_folder_path_blocks_dotdot_escape(self) -> None:
        mf, _ = _make_filter(
            {"path": ["folderIdPath"], "operator": "contains", "value": "scope_a"},
            scope_paths={"scope_a": "/A"},
        )
        assert mf.allows_folder_path("/A/new")
        assert not mf.allows_folder_path("/A/../Other")

    def test_scope_resolves_paths_and_returns_content_ids(self) -> None:
        mf, _ = _make_filter(
            {
                "and": [
                    {
                        "path": ["folderIdPath"],
                        "operator": "contains",
                        "value": "scope_a",
                    },
                    {"path": ["contentId"], "operator": "in", "value": ["cont_x"]},
                ]
            },
            scope_paths={"scope_a": "/A"},
        )
        folders, content_ids = mf.scope()
        assert folders == ["/A"]
        assert content_ids == ["cont_x"]


class TestDescribeNavigableScope:
    """``describe_navigable_scope`` classifies content ids as folder-restricted
    vs free for precise denial hints (UN-21780)."""

    def test_pure_content_ids_are_free(self) -> None:
        mf, _ = _make_filter(
            {"path": ["contentId"], "operator": "in", "value": ["cont_x", "cont_y"]}
        )
        folders, free, restricted = mf.describe_navigable_scope()
        assert folders == []
        assert free == ["cont_x", "cont_y"]
        assert restricted == []

    def test_and_combined_content_ids_are_folder_restricted(self) -> None:
        mf, _ = _make_filter(
            {
                "and": [
                    {
                        "path": ["folderIdPath"],
                        "operator": "contains",
                        "value": "scope_a",
                    },
                    {
                        "path": ["contentId"],
                        "operator": "in",
                        "value": ["cont_x", "cont_y"],
                    },
                ]
            },
            scope_paths={"scope_a": "/A"},
        )
        folders, free, restricted = mf.describe_navigable_scope()
        assert folders == ["/A"]
        assert free == []
        # Reachable only *within* /A — must not be advertised as freely readable.
        assert restricted == ["cont_x", "cont_y"]

    def test_or_alternative_content_id_is_free(self) -> None:
        mf, _ = _make_filter(
            {
                "or": [
                    {
                        "path": ["folderIdPath"],
                        "operator": "contains",
                        "value": "scope_a",
                    },
                    {"path": ["contentId"], "operator": "in", "value": ["cont_x"]},
                ]
            },
            scope_paths={"scope_a": "/A"},
        )
        folders, free, restricted = mf.describe_navigable_scope()
        # The OR mixes a folder grant with a contentId allowlist, so the folder
        # is not standalone-navigable; the content id is reachable on its own.
        assert folders == []
        assert free == ["cont_x"]
        assert restricted == []

    def test_nested_or_under_and_is_folder_restricted(self) -> None:
        mf, _ = _make_filter(
            {
                "and": [
                    {
                        "path": ["folderIdPath"],
                        "operator": "contains",
                        "value": "scope_a",
                    },
                    {
                        "or": [
                            {
                                "path": ["folderIdPath"],
                                "operator": "contains",
                                "value": "scope_b",
                            },
                            {
                                "path": ["contentId"],
                                "operator": "in",
                                "value": ["cont_x"],
                            },
                        ]
                    },
                ]
            },
            scope_paths={"scope_a": "/A", "scope_b": "/B"},
        )
        folders, free, restricted = mf.describe_navigable_scope()
        # /A is on the conjunctive spine; /B is only an OR alternative.
        assert folders == ["/A"]
        assert free == []
        # cont_x must additionally live under /A, so it is folder-restricted.
        assert restricted == ["cont_x"]


_SCOPE_PATHS = {
    "scope_a": "/KB/A",
    "scope_a_sub": "/KB/A/Sub",
    "scope_b": "/KB/B",
    "scope_x": "/KB/A/X",
    "scope_y": "/KB/A/X/Y",
    "scope_templates": "/templates-conduct",
    "scope_other": "/Other",
}


def _folder(scope_id: str) -> dict[str, Any]:
    return {
        "path": ["folderIdPath"],
        "operator": "contains",
        "value": f"uniquepathid://{scope_id}",
    }


def _not_folder(scope_id: str) -> dict[str, Any]:
    return {
        "path": ["folderIdPath"],
        "operator": "notContains",
        "value": f"uniquepathid://{scope_id}",
    }


def _content_in(*content_ids: str) -> dict[str, Any]:
    return {"path": ["contentId"], "operator": "in", "value": list(content_ids)}


def _content_not_in(*content_ids: str) -> dict[str, Any]:
    return {"path": ["contentId"], "operator": "notIn", "value": list(content_ids)}


_SPACE_FOLDERS = {"or": [_folder("scope_a"), _folder("scope_b")]}
# The shape the knowledge picker saves for one folder and one single file.
_FOLDER_AND_FILE = {"and": [{"or": [_folder("scope_a"), _content_in("cont_file")]}]}


def _open_folders(mf: MetadataFilter) -> list[str]:
    return [sid for sid in _SCOPE_PATHS if mf.allows_folder_scope(sid)]


@pytest.mark.ai
class TestSpaceScopedNavigation:
    def test_folder_selected_next_to_a_single_file_opens(self) -> None:
        """Purpose: A folder selected with single files opens for ls and cd.
        Why this matters: The agent could search the folder but not list it.
        Setup summary: Picker shape or(folder A, one file), space scope.
        """
        mf, _ = _make_filter(
            _FOLDER_AND_FILE, scope_paths=_SCOPE_PATHS, space_scoped=True
        )
        assert mf.navigable_folder_ids() == ["scope_a"]
        assert _open_folders(mf) == ["scope_a", "scope_a_sub", "scope_x", "scope_y"]
        assert mf.allows_folder_path("/KB/A/new")
        assert not mf.allows_folder_path("/Other")

    def test_templates_folder_added_as_alternative_opens(self) -> None:
        """Purpose: The templates folder opens next to a mixed selection.
        Why this matters: Templates could be listed but not opened by path.
        Setup summary: or(picker selection with a file, templates folder).
        """
        mf, _ = _make_filter(
            {"or": [_FOLDER_AND_FILE, _folder("scope_templates")]},
            scope_paths=_SCOPE_PATHS,
            space_scoped=True,
        )
        assert mf.navigable_folder_ids() == ["scope_a", "scope_templates"]
        assert mf.allows_folder_scope("scope_templates")
        assert not mf.allows_folder_scope("scope_other")

    def test_folder_outside_a_required_folder_stays_closed(self) -> None:
        """Purpose: A folder that is only partly in scope stays closed.
        Why this matters: Listing it would show files the scope leaves out.
        Setup summary: and(folder A, or(folder B, one file)), B outside A.
        """
        mf, _ = _make_filter(
            {
                "and": [
                    _folder("scope_a"),
                    {"or": [_folder("scope_b"), _content_in("cont_x")]},
                ]
            },
            scope_paths=_SCOPE_PATHS,
            space_scoped=True,
        )
        assert mf.navigable_folder_ids() == ["scope_a"]
        assert not mf.allows_folder_scope("scope_b")

    def test_folder_below_a_granted_folder_is_not_listed_twice(self) -> None:
        """Purpose: The scoped root lists each open folder tree once.
        Why this matters: A subfolder would repeat next to its parent.
        Setup summary: and(folder A, or(subfolder of A, one file)).
        """
        mf, _ = _make_filter(
            {
                "and": [
                    _folder("scope_a"),
                    {"or": [_folder("scope_a_sub"), _content_in("cont_x")]},
                ]
            },
            scope_paths=_SCOPE_PATHS,
            space_scoped=True,
        )
        assert mf.navigable_folder_ids() == ["scope_a"]
        assert mf.allows_folder_scope("scope_a_sub")

    def test_excluded_subfolder_and_its_reinclude_stay_closed(self) -> None:
        """Purpose: An exclusion keeps its whole subtree closed.
        Why this matters: A re-included child must not reopen ls and cd.
        Setup summary: Picker shape: A without X, plus Y below X.
        """
        mf, _ = _make_filter(
            {
                "and": [
                    {
                        "or": [
                            {
                                "and": [
                                    {"or": [_folder("scope_a")]},
                                    _not_folder("scope_x"),
                                ]
                            },
                            _folder("scope_y"),
                        ]
                    }
                ]
            },
            scope_paths=_SCOPE_PATHS,
            space_scoped=True,
        )
        assert mf.navigable_folder_ids() == ["scope_a"]
        assert _open_folders(mf) == ["scope_a", "scope_a_sub"]

    def test_unresolved_folder_is_not_opened(self) -> None:
        """Purpose: A folder without a known path grants nothing.
        Why this matters: Containment cannot be checked without the path.
        Setup summary: Mixed selection whose folder path lookup fails.
        """
        mf, _ = _make_filter(_FOLDER_AND_FILE, scope_paths={}, space_scoped=True)
        assert mf.navigable_folder_ids() == []

    @pytest.mark.parametrize(
        ("tree", "restricted"),
        [
            (_FOLDER_AND_FILE, False),
            (_SPACE_FOLDERS, True),
            (_content_in("cont_file"), False),
        ],
        ids=["folder-and-free-file", "folders-only", "files-only"],
    )
    def test_file_paths_follow_folders_unless_a_file_is_free(
        self, tree: dict[str, Any], restricted: bool
    ) -> None:
        """Purpose: A selected single file stays reachable by its path.
        Why this matters: It may live outside every selected folder.
        Setup summary: Space scope with and without a free single file.
        """
        mf, _ = _make_filter(tree, scope_paths=_SCOPE_PATHS, space_scoped=True)
        assert mf.restricts_file_paths_to_navigable_folders() is restricted

    def test_subfolder_selected_next_to_its_parent_is_listed_once(self) -> None:
        """Purpose: The scoped root lists a parent folder without its selected subfolder.
        Why this matters: Both entries open the same tree and repeat it.
        Setup summary: or(folder A, subfolder of A, one file), space scope.
        """
        mf, _ = _make_filter(
            {
                "or": [
                    _folder("scope_a"),
                    _folder("scope_a_sub"),
                    _content_in("cont_file"),
                ]
            },
            scope_paths=_SCOPE_PATHS,
            space_scoped=True,
        )
        assert mf.navigable_folder_ids() == ["scope_a"]
        assert mf.allows_folder_scope("scope_a_sub")

    @pytest.mark.parametrize(
        ("tree", "restricted"),
        [
            (
                {
                    "or": [
                        _folder("scope_a"),
                        {"and": [_folder("scope_b"), _content_in("cont_x")]},
                    ]
                },
                False,
            ),
            ({"and": [_folder("scope_a"), _content_in("cont_x")]}, True),
            (
                {"or": [_folder("scope_a"), _content_not_in("cont_x")]},
                False,
            ),
        ],
        ids=[
            "file-bound-to-a-closed-folder",
            "file-bound-to-an-open-folder",
            "unnamed-file-outside-the-open-folder",
        ],
    )
    def test_file_bound_to_a_folder_follows_whether_that_folder_is_open(
        self, tree: dict[str, Any], restricted: bool
    ) -> None:
        """Purpose: A file admitted through a closed folder stays reachable by path.
        Why this matters: The path gate denied a file that the filter allows.
        Setup summary: A file and-bound to a folder that is closed or open.
        """
        mf, _ = _make_filter(tree, scope_paths=_SCOPE_PATHS, space_scoped=True)
        assert mf.restricts_file_paths_to_navigable_folders() is restricted

    @pytest.mark.parametrize(
        ("tree", "changeable"),
        [
            (_FOLDER_AND_FILE, False),
            ({"and": [_FOLDER_AND_FILE, _content_not_in("cont_question")]}, False),
            (_SPACE_FOLDERS, True),
        ],
        ids=["folder-and-file", "folder-and-file-with-exclusion", "folders-only"],
    )
    def test_space_grant_opens_a_folder_but_never_its_delete_or_rename(
        self, tree: dict[str, Any], changeable: bool
    ) -> None:
        """Purpose: Delete and rename keep the conjunctive-spine rule in a space scope.
        Why this matters: rmdir -r of a space-granted folder reaches excluded files.
        Setup summary: Space scopes whose folder is opened by either rule.
        """
        mf, _ = _make_filter(tree, scope_paths=_SCOPE_PATHS, space_scoped=True)
        assert mf.allows_folder_scope("scope_a")
        assert mf.allows_folder_change("scope_a") is changeable
        assert mf.allows_folder_change("scope_a_sub") is changeable


@pytest.mark.ai
class TestMessageScopedNavigationIsUnchanged:
    """Scopes an Agentic Table turn sends, alone and on top of a space scope."""

    @pytest.mark.parametrize(
        ("tree", "navigable"),
        [
            (_content_in("cont_source"), []),
            (_content_not_in("cont_question"), []),
            (
                {"and": [_content_in("cont_source"), _SPACE_FOLDERS]},
                ["scope_a", "scope_b"],
            ),
            (
                {"and": [_content_not_in("cont_question"), _SPACE_FOLDERS]},
                ["scope_a", "scope_b"],
            ),
            ({"and": [_FOLDER_AND_FILE, _content_in("cont_source")]}, []),
            ({"and": [_FOLDER_AND_FILE, _content_not_in("cont_question")]}, []),
            (_FOLDER_AND_FILE, []),
        ],
        ids=[
            "source-files",
            "question-exclusion",
            "source-files-and-space-folders",
            "question-exclusion-and-space-folders",
            "source-files-and-mixed-space-selection",
            "question-exclusion-and-mixed-space-selection",
            "mixed-selection-as-message-scope",
        ],
    )
    def test_navigable_folders_without_space_scope(
        self, tree: dict[str, Any], navigable: list[str]
    ) -> None:
        """Purpose: A per-message scope keeps the conjunctive-spine rule.
        Why this matters: Agentic Table turns must browse exactly as before.
        Setup summary: Agentic Table scope shapes, space_scoped left off.
        """
        mf, _ = _make_filter(tree, scope_paths=_SCOPE_PATHS)
        assert mf.navigable_folder_ids() == navigable
        assert mf.restricts_file_paths_to_navigable_folders() is bool(navigable)

    def test_source_files_never_open_a_folder_even_in_space_scope(self) -> None:
        """Purpose: A folder bound to single files is not in scope as a whole.
        Why this matters: Only the named files of the folder may be listed.
        Setup summary: and(mixed selection, source files), space scope on.
        """
        mf, _ = _make_filter(
            {"and": [_FOLDER_AND_FILE, _content_in("cont_source")]},
            scope_paths=_SCOPE_PATHS,
            space_scoped=True,
        )
        assert mf.navigable_folder_ids() == []
