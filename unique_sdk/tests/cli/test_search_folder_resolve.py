"""``search --folder`` resolution against a mocked synthetic folder tree."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

import unique_sdk
from unique_sdk.cli.commands._search_fit import SearchFailure
from unique_sdk.cli.commands.search import (
    SEARCH_ERROR_PREFIX,
    _normalize_folder,
    _resolve_folder_to_scope_id,
    cmd_search,
    search_knowledge_base,
)
from unique_sdk.cli.config import Config
from unique_sdk.cli.state import ShellState

_FOLDERS = {
    "/Reports": "scope_reports",
    "/Reports/Q1": "scope_q1",
    "/Speed benchmark": "scope_bench",
    "/Speed benchmark/Policy library": "scope_policy",
    "/Other team": "scope_other",
    "/Other team/Policy library": "scope_policy_other",
    "/Handbook": "scope_handbook_top",
    "/Speed benchmark/Handbook": "scope_handbook",
}
_PATHS = {scope_id: path for path, scope_id in _FOLDERS.items()}


def _state(
    path: str = "/",
    scope_id: str | None = None,
    workspace_scope_ids: list[str] | None = None,
) -> ShellState:
    s = ShellState(
        Config(
            user_id="u1",
            company_id="c1",
            api_key="key",
            app_id="app",
            api_base="https://example.com",
        )
    )
    s._path = path
    s._scope_id = scope_id
    s.workspace_scope_ids = workspace_scope_ids or []
    return s


def _info_returning_empty(**kw: Any) -> dict[str, Any]:
    """A missing folder comes back as an object without an ``id``."""
    scope_id = _FOLDERS.get(kw["folderPath"])
    return {"id": scope_id} if scope_id else {}


def _info_raising_not_found(**kw: Any) -> dict[str, Any]:
    """A missing folder raises ``InvalidRequestError``, as the backend does."""
    scope_id = _FOLDERS.get(kw["folderPath"])
    if scope_id is None:
        raise unique_sdk.InvalidRequestError(
            f"Folder with id or path {kw['folderPath']} not found", "folderPath"
        )
    return {"id": scope_id}


def _folder_path(**kw: Any) -> dict[str, Any]:
    return {"folderPath": _PATHS.get(kw["scope_id"], "")}


def _paths_asked(mock: MagicMock) -> list[str]:
    return [call.kwargs["folderPath"] for call in mock.call_args_list]


@pytest.fixture(autouse=True)
def _isolate_refs_manifest(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)


class TestNormalizeFolder:
    @pytest.mark.parametrize(
        ("given", "expected"),
        [
            ("Speed benchmark / Policy library", "Speed benchmark/Policy library"),
            ("/Speed benchmark // Policy library/", "/Speed benchmark/Policy library"),
            ("  Reports  ", "Reports"),
            ("/", "/"),
            (" scope_abc ", "scope_abc"),
        ],
    )
    def test_normalizes(self, given: str, expected: str) -> None:
        assert _normalize_folder(given) == expected


@pytest.mark.parametrize(
    "get_info",
    [_info_returning_empty, _info_raising_not_found],
    ids=["no-id", "raises"],
)
class TestResolveFolder:
    @patch("unique_sdk.Folder.get_info")
    def test_scope_id_makes_no_call(
        self, mock_info: MagicMock, get_info: Callable[..., Any]
    ) -> None:
        mock_info.side_effect = get_info
        assert _resolve_folder_to_scope_id(_state(), "scope_abc") == "scope_abc"
        mock_info.assert_not_called()

    @patch("unique_sdk.Folder.get_info")
    def test_absolute_path_makes_one_call(
        self, mock_info: MagicMock, get_info: Callable[..., Any]
    ) -> None:
        mock_info.side_effect = get_info
        assert _resolve_folder_to_scope_id(_state(), "/Reports") == "scope_reports"
        assert _paths_asked(mock_info) == ["/Reports"]

    @patch("unique_sdk.Folder.get_folder_path")
    @patch("unique_sdk.Folder.get_info")
    def test_top_level_name_makes_one_call(
        self,
        mock_info: MagicMock,
        mock_path: MagicMock,
        get_info: Callable[..., Any],
    ) -> None:
        """A name under the cwd that scopeIds lists costs one call, as before."""
        mock_info.side_effect = get_info
        mock_path.side_effect = _folder_path
        state = _state(workspace_scope_ids=["scope_bench"])
        assert _resolve_folder_to_scope_id(state, "Speed benchmark") == "scope_bench"
        assert _paths_asked(mock_info) == ["/Speed benchmark"]
        mock_path.assert_not_called()

    @patch("unique_sdk.Folder.get_folder_path")
    @patch("unique_sdk.Folder.get_info")
    def test_name_under_cwd_inside_scope_folder_has_no_fallback(
        self,
        mock_info: MagicMock,
        mock_path: MagicMock,
        get_info: Callable[..., Any],
    ) -> None:
        """Only the scope folder's path is asked, which the scope check needs anyway."""
        mock_info.side_effect = get_info
        mock_path.side_effect = _folder_path
        state = _state("/Speed benchmark", "scope_bench", ["scope_bench"])
        assert _resolve_folder_to_scope_id(state, "Policy library") == "scope_policy"
        assert _paths_asked(mock_info) == ["/Speed benchmark/Policy library"]
        assert [c.kwargs["scope_id"] for c in mock_path.call_args_list] == [
            "scope_bench"
        ]

    @patch("unique_sdk.Folder.get_folder_path")
    @patch("unique_sdk.Folder.get_info")
    def test_out_of_scope_top_level_name_yields_to_scope_folder(
        self,
        mock_info: MagicMock,
        mock_path: MagicMock,
        get_info: Callable[..., Any],
    ) -> None:
        """A top-level folder outside the scope does not hide one inside it."""
        mock_info.side_effect = get_info
        mock_path.side_effect = _folder_path
        state = _state(workspace_scope_ids=["scope_bench"])
        assert _resolve_folder_to_scope_id(state, "Handbook") == "scope_handbook"
        assert _paths_asked(mock_info) == ["/Handbook", "/Speed benchmark/Handbook"]

    @patch("unique_sdk.Folder.get_folder_path")
    @patch("unique_sdk.Folder.get_info")
    def test_out_of_scope_name_with_no_scope_match_is_returned(
        self,
        mock_info: MagicMock,
        mock_path: MagicMock,
        get_info: Callable[..., Any],
    ) -> None:
        """With no match inside the scope, the cwd match is returned for search to deny."""
        mock_info.side_effect = get_info
        mock_path.side_effect = _folder_path
        state = _state(workspace_scope_ids=["scope_bench"])
        assert _resolve_folder_to_scope_id(state, "Reports") == "scope_reports"
        assert _paths_asked(mock_info) == ["/Reports", "/Speed benchmark/Reports"]

    @patch("unique_sdk.Folder.get_folder_path")
    @patch("unique_sdk.Folder.get_info")
    def test_out_of_scope_name_without_static_scope_has_no_fallback(
        self,
        mock_info: MagicMock,
        mock_path: MagicMock,
        get_info: Callable[..., Any],
    ) -> None:
        """Without scopeIds every folder is in scope: the cwd match wins."""
        mock_info.side_effect = get_info
        mock_path.side_effect = _folder_path
        assert _resolve_folder_to_scope_id(_state(), "Handbook") == "scope_handbook_top"
        assert _paths_asked(mock_info) == ["/Handbook"]
        mock_path.assert_not_called()

    @patch("unique_sdk.Folder.get_info")
    def test_name_under_cwd(
        self, mock_info: MagicMock, get_info: Callable[..., Any]
    ) -> None:
        mock_info.side_effect = get_info
        state = _state("/Reports", "scope_reports")
        assert _resolve_folder_to_scope_id(state, "Q1") == "scope_q1"
        assert _paths_asked(mock_info) == ["/Reports/Q1"]

    @patch("unique_sdk.Folder.get_folder_path")
    @patch("unique_sdk.Folder.get_info")
    def test_nested_name_found_under_scope_folder(
        self,
        mock_info: MagicMock,
        mock_path: MagicMock,
        get_info: Callable[..., Any],
    ) -> None:
        mock_info.side_effect = get_info
        mock_path.side_effect = _folder_path
        state = _state(workspace_scope_ids=["scope_bench"])
        assert _resolve_folder_to_scope_id(state, "Policy library") == "scope_policy"
        assert _paths_asked(mock_info) == [
            "/Policy library",
            "/Speed benchmark/Policy library",
        ]

    @patch("unique_sdk.Folder.get_info")
    def test_display_path_with_spaced_slashes(
        self, mock_info: MagicMock, get_info: Callable[..., Any]
    ) -> None:
        mock_info.side_effect = get_info
        result = _resolve_folder_to_scope_id(
            _state(), "Speed benchmark / Policy library"
        )
        assert result == "scope_policy"
        assert _paths_asked(mock_info) == ["/Speed benchmark/Policy library"]

    @patch("unique_sdk.Folder.get_folder_path")
    @patch("unique_sdk.Folder.get_info")
    def test_name_in_two_scope_folders_lists_both(
        self,
        mock_info: MagicMock,
        mock_path: MagicMock,
        get_info: Callable[..., Any],
    ) -> None:
        mock_info.side_effect = get_info
        mock_path.side_effect = _folder_path
        state = _state(workspace_scope_ids=["scope_bench", "scope_other"])
        with pytest.raises(ValueError) as exc:
            _resolve_folder_to_scope_id(state, "Policy library")
        message = str(exc.value)
        assert "matches 2 folders" in message
        assert "/Speed benchmark/Policy library" in message
        assert "/Other team/Policy library" in message

    @patch("unique_sdk.Folder.get_folder_path")
    @patch("unique_sdk.Folder.get_info")
    def test_unknown_name_names_accepted_forms_and_scope(
        self,
        mock_info: MagicMock,
        mock_path: MagicMock,
        get_info: Callable[..., Any],
    ) -> None:
        mock_info.side_effect = get_info
        mock_path.side_effect = _folder_path
        state = _state(workspace_scope_ids=["scope_bench"])
        with pytest.raises(ValueError) as exc:
            _resolve_folder_to_scope_id(state, "Nope")
        assert str(exc.value) == (
            "Could not resolve folder: Nope (not found). Pass a scope id (scope_…) "
            'or an absolute path starting with "/". In scope: folders: /Speed benchmark.'
        )

    @patch("unique_sdk.Folder.get_info")
    def test_unknown_name_without_scope_omits_scope(
        self, mock_info: MagicMock, get_info: Callable[..., Any]
    ) -> None:
        mock_info.side_effect = get_info
        with pytest.raises(ValueError) as exc:
            _resolve_folder_to_scope_id(_state(), "Nope")
        assert "In scope" not in str(exc.value)
        assert _paths_asked(mock_info) == ["/Nope"]

    @patch("unique_sdk.Folder.get_folder_path")
    @patch("unique_sdk.Folder.get_info")
    def test_cwd_at_scope_folder_asks_each_path_once(
        self,
        mock_info: MagicMock,
        mock_path: MagicMock,
        get_info: Callable[..., Any],
    ) -> None:
        """The fallback skips the scope folder the cwd lookup already tried."""
        mock_info.side_effect = get_info
        mock_path.side_effect = _folder_path
        state = _state("/Speed benchmark", "scope_bench", ["scope_bench"])
        with pytest.raises(ValueError, match="Could not resolve folder: Nope"):
            _resolve_folder_to_scope_id(state, "Nope")
        assert _paths_asked(mock_info) == ["/Speed benchmark/Nope"]

    @patch("unique_sdk.Folder.get_info")
    def test_unknown_absolute_path_has_no_fallback(
        self, mock_info: MagicMock, get_info: Callable[..., Any]
    ) -> None:
        mock_info.side_effect = get_info
        state = _state(workspace_scope_ids=["scope_bench"])
        with patch("unique_sdk.Folder.get_folder_path", side_effect=_folder_path):
            with pytest.raises(ValueError, match="Could not resolve folder: /Nope"):
                _resolve_folder_to_scope_id(state, "/Nope")
        assert _paths_asked(mock_info) == ["/Nope"]


class TestResolveFolderErrors:
    @patch("unique_sdk.Folder.get_info")
    def test_connection_error_propagates(self, mock_info: MagicMock) -> None:
        """A failed connection is not reported as a missing folder."""
        mock_info.side_effect = unique_sdk.APIConnectionError("connection refused")
        with pytest.raises(unique_sdk.APIConnectionError):
            _resolve_folder_to_scope_id(_state(), "Reports")

    @patch("unique_sdk.Folder.get_folder_path")
    @patch("unique_sdk.Folder.get_info")
    def test_server_error_on_cwd_lookup_propagates(
        self, mock_info: MagicMock, mock_path: MagicMock
    ) -> None:
        """A 500 is not read as a missing folder, so no other folder is tried."""
        mock_info.side_effect = unique_sdk.APIError("server error", http_status=500)
        mock_path.side_effect = _folder_path
        state = _state(workspace_scope_ids=["scope_bench"])
        with pytest.raises(unique_sdk.APIError):
            _resolve_folder_to_scope_id(state, "Policy library")
        assert _paths_asked(mock_info) == ["/Policy library"]

    @patch("unique_sdk.Folder.get_folder_path")
    @patch("unique_sdk.Folder.get_info")
    def test_failed_scope_folder_lookup_raises_then_retries(
        self, mock_info: MagicMock, mock_path: MagicMock
    ) -> None:
        """No match is picked from a partial scope list, and the failure is not cached."""
        mock_info.side_effect = _info_raising_not_found

        def path_failing_for_other(**kw: Any) -> dict[str, Any]:
            if kw["scope_id"] == "scope_other":
                raise unique_sdk.APIConnectionError("connection reset")
            return _folder_path(**kw)

        mock_path.side_effect = path_failing_for_other
        state = _state(workspace_scope_ids=["scope_bench", "scope_other"])
        with pytest.raises(unique_sdk.APIConnectionError):
            _resolve_folder_to_scope_id(state, "Policy library")

        mock_path.side_effect = _folder_path
        with pytest.raises(ValueError, match="matches 2 folders"):
            _resolve_folder_to_scope_id(state, "Policy library")

    def test_empty_folder_is_rejected(self) -> None:
        with pytest.raises(ValueError, match="Folder is empty"):
            _resolve_folder_to_scope_id(_state(), "   ")


class TestResolveFolderWithMetadataFilter:
    @patch("unique_sdk.Folder.get_folder_path")
    @patch("unique_sdk.Folder.get_info")
    def test_name_found_under_navigable_folder(
        self, mock_info: MagicMock, mock_path: MagicMock
    ) -> None:
        """With a per-message filter, its navigable folders are the fallback roots."""
        mock_info.side_effect = _info_returning_empty
        mock_path.side_effect = _folder_path
        state = _state()
        state.workspace_metadata_filter = {
            "path": ["folderIdPath"],
            "operator": "contains",
            "value": "uniquepathid://scope_bench",
        }
        assert _resolve_folder_to_scope_id(state, "Policy library") == "scope_policy"

    @patch("unique_sdk.Folder.get_folder_path")
    @patch("unique_sdk.Folder.get_info")
    def test_folder_the_filter_excludes_is_not_a_match(
        self, mock_info: MagicMock, mock_path: MagicMock
    ) -> None:
        """A folder the filter excludes is neither used nor named in an error."""
        mock_info.side_effect = _info_returning_empty
        mock_path.side_effect = _folder_path
        state = _state()
        state.workspace_metadata_filter = {
            "or": [
                {
                    "path": ["folderIdPath"],
                    "operator": "contains",
                    "value": f"uniquepathid://{scope_id}",
                }
                for scope_id in ("scope_bench", "scope_other")
            ]
        }
        allowed = {"scope_policy_other": False}
        with patch.object(
            state,
            "folder_allowed_by_metadata_filter",
            side_effect=lambda scope_id: allowed.get(scope_id, True),
        ):
            result = _resolve_folder_to_scope_id(state, "Policy library")
        assert result == "scope_policy"


def _filter_on(*scope_ids: str) -> dict[str, Any]:
    leaves = [
        {
            "path": ["folderIdPath"],
            "operator": "contains",
            "value": f"uniquepathid://{scope_id}",
        }
        for scope_id in scope_ids
    ]
    return leaves[0] if len(leaves) == 1 else {"or": leaves}


class TestResolveFolderFilterChecks:
    @patch("unique_sdk.Folder.get_folder_path")
    @patch("unique_sdk.Folder.get_info")
    def test_cwd_match_the_filter_excludes_yields_to_navigable_folder(
        self, mock_info: MagicMock, mock_path: MagicMock
    ) -> None:
        mock_info.side_effect = _info_returning_empty
        mock_path.side_effect = _folder_path
        state = _state()
        state.workspace_metadata_filter = _filter_on("scope_bench")
        assert _resolve_folder_to_scope_id(state, "Handbook") == "scope_handbook"
        assert _paths_asked(mock_info) == ["/Handbook", "/Speed benchmark/Handbook"]

    @patch("unique_sdk.Folder.get_folder_path")
    @patch("unique_sdk.Folder.get_info")
    def test_cwd_match_the_filter_allows_is_used(
        self, mock_info: MagicMock, mock_path: MagicMock
    ) -> None:
        mock_info.side_effect = _info_returning_empty
        mock_path.side_effect = _folder_path
        state = _state("/Speed benchmark", "scope_bench")
        state.workspace_metadata_filter = _filter_on("scope_bench")
        assert _resolve_folder_to_scope_id(state, "Policy library") == "scope_policy"
        assert _paths_asked(mock_info) == ["/Speed benchmark/Policy library"]

    @patch("unique_sdk.Folder.get_folder_path")
    @patch("unique_sdk.Folder.get_info")
    def test_failed_path_lookup_of_cwd_match_raises(
        self, mock_info: MagicMock, mock_path: MagicMock
    ) -> None:
        """A failed path lookup is not read as "excluded" and does not send search elsewhere."""
        mock_info.side_effect = _info_returning_empty

        def path_failing_for_policy(**kw: Any) -> dict[str, Any]:
            if kw["scope_id"] == "scope_policy":
                raise unique_sdk.APIError("server error", http_status=500)
            return _folder_path(**kw)

        mock_path.side_effect = path_failing_for_policy
        state = _state("/Speed benchmark", "scope_bench")
        state.workspace_metadata_filter = _filter_on("scope_bench", "scope_other")
        with pytest.raises(unique_sdk.APIError):
            _resolve_folder_to_scope_id(state, "Policy library")

    @patch("unique_sdk.Folder.get_folder_path")
    @patch("unique_sdk.Folder.get_info")
    def test_failed_path_lookup_of_fallback_candidate_raises(
        self, mock_info: MagicMock, mock_path: MagicMock
    ) -> None:
        mock_info.side_effect = _info_returning_empty

        def path_failing_for_candidate(**kw: Any) -> dict[str, Any]:
            if kw["scope_id"] == "scope_policy_other":
                raise unique_sdk.APIError("server error", http_status=500)
            return _folder_path(**kw)

        mock_path.side_effect = path_failing_for_candidate
        state = _state()
        state.workspace_metadata_filter = _filter_on("scope_bench", "scope_other")
        with pytest.raises(unique_sdk.APIError):
            _resolve_folder_to_scope_id(state, "Policy library")

    @patch("unique_sdk.Folder.get_folder_path")
    @patch("unique_sdk.Folder.get_info")
    def test_allowed_cwd_match_asks_each_path_once(
        self, mock_info: MagicMock, mock_path: MagicMock
    ) -> None:
        """The checked path is cached, so the filter's own check does not ask again."""
        mock_info.side_effect = _info_returning_empty
        mock_path.side_effect = _folder_path
        state = _state("/Speed benchmark", "scope_bench")
        state.workspace_metadata_filter = _filter_on("scope_bench")
        _resolve_folder_to_scope_id(state, "Policy library")
        asked = [c.kwargs["scope_id"] for c in mock_path.call_args_list]
        assert sorted(asked) == sorted(set(asked))

    @patch("unique_sdk.Folder.get_folder_path")
    @patch("unique_sdk.Folder.get_info")
    def test_failed_lookup_of_space_scoped_folder_raises_then_retries(
        self, mock_info: MagicMock, mock_path: MagicMock
    ) -> None:
        """A space-scoped filter's folders are resolved strictly too, and a failure is not kept."""
        mock_info.side_effect = _info_raising_not_found

        def path_failing_for_other(**kw: Any) -> dict[str, Any]:
            if kw["scope_id"] == "scope_other":
                raise unique_sdk.APIError("server error", http_status=500)
            return _folder_path(**kw)

        mock_path.side_effect = path_failing_for_other
        state = _state()
        state.workspace_space_scoped = True
        state.workspace_metadata_filter = _filter_on("scope_bench", "scope_other")
        with pytest.raises(unique_sdk.APIError):
            _resolve_folder_to_scope_id(state, "Policy library")

        mock_path.side_effect = _folder_path
        with pytest.raises(ValueError, match="matches 2 folders"):
            _resolve_folder_to_scope_id(state, "Policy library")

    @patch("unique_sdk.Folder.get_folder_path")
    @patch("unique_sdk.Folder.get_info")
    def test_filter_folder_that_no_longer_exists_is_skipped(
        self, mock_info: MagicMock, mock_path: MagicMock
    ) -> None:
        mock_info.side_effect = _info_raising_not_found

        def path_missing_for_gone(**kw: Any) -> dict[str, Any]:
            if kw["scope_id"] == "scope_gone":
                raise unique_sdk.InvalidRequestError("Folder not found", "scopeId")
            return _folder_path(**kw)

        mock_path.side_effect = path_missing_for_gone
        state = _state()
        state.workspace_metadata_filter = _filter_on("scope_bench", "scope_gone")
        assert _resolve_folder_to_scope_id(state, "Policy library") == "scope_policy"

    @patch("unique_sdk.Folder.get_folder_path")
    @patch("unique_sdk.Folder.get_info")
    def test_failed_filter_folder_lookup_raises_then_retries(
        self, mock_info: MagicMock, mock_path: MagicMock
    ) -> None:
        """No match is picked when a filter folder's path failed, and the failure is not kept."""
        mock_info.side_effect = _info_raising_not_found

        def path_failing_for_other(**kw: Any) -> dict[str, Any]:
            if kw["scope_id"] == "scope_other":
                raise unique_sdk.APIError("server error", http_status=500)
            return _folder_path(**kw)

        mock_path.side_effect = path_failing_for_other
        state = _state()
        state.workspace_metadata_filter = _filter_on("scope_bench", "scope_other")
        with pytest.raises(unique_sdk.APIError):
            _resolve_folder_to_scope_id(state, "Policy library")

        mock_path.side_effect = _folder_path
        with pytest.raises(ValueError, match="matches 2 folders"):
            _resolve_folder_to_scope_id(state, "Policy library")

    @patch("unique_sdk.Folder.get_folder_path")
    def test_repeated_filter_checks_do_not_retry_a_failed_lookup(
        self, mock_path: MagicMock
    ) -> None:
        """The access checks keep a failed lookup, so 50 checks cost what one does."""
        mock_path.side_effect = unique_sdk.APIError("server error", http_status=500)
        state = _state()
        state.workspace_metadata_filter = _filter_on("scope_bench")
        assert not state.folder_allowed_by_metadata_filter("scope_policy")
        calls_for_one_check = mock_path.call_count
        for _ in range(49):
            assert not state.folder_allowed_by_metadata_filter("scope_policy")
        assert mock_path.call_count == calls_for_one_check

    @patch("unique_sdk.Folder.get_folder_path")
    @patch("unique_sdk.Folder.get_info")
    def test_name_lookup_retries_a_failure_an_access_check_cached(
        self, mock_info: MagicMock, mock_path: MagicMock
    ) -> None:
        mock_info.side_effect = _info_raising_not_found
        mock_path.side_effect = unique_sdk.APIError("server error", http_status=500)
        state = _state()
        state.workspace_metadata_filter = _filter_on("scope_bench")
        assert not state.folder_allowed_by_metadata_filter("scope_policy")

        mock_path.side_effect = _folder_path
        assert _resolve_folder_to_scope_id(state, "Policy library") == "scope_policy"

    @patch("unique_sdk.Folder.get_folder_path")
    @patch("unique_sdk.Folder.get_info")
    def test_failure_found_while_recomputing_raises(
        self, mock_info: MagicMock, mock_path: MagicMock
    ) -> None:
        """A lookup that first fails after the retry still raises, so no duplicate is hidden."""
        mock_info.side_effect = _info_raising_not_found
        failed_once: set[str] = set()

        def path(**kw: Any) -> dict[str, Any]:
            scope_id = kw["scope_id"]
            if scope_id == "scope_excl" and scope_id not in failed_once:
                failed_once.add(scope_id)
                raise unique_sdk.APIError("server error", http_status=500)
            if scope_id == "scope_other":
                raise unique_sdk.APIError("server error", http_status=500)
            if scope_id == "scope_excl":
                return {"folderPath": "/Excluded"}
            return _folder_path(**kw)

        mock_path.side_effect = path
        state = _state()
        state.workspace_space_scoped = True
        content_leaf = {"path": ["contentId"], "operator": "in", "value": ["cont_x"]}
        exclusion = {
            "path": ["folderIdPath"],
            "operator": "notContains",
            "value": "uniquepathid://scope_excl",
        }
        granted = _filter_on("scope_bench", "scope_other")
        state.workspace_metadata_filter = {
            "and": [{"or": [*granted["or"], content_leaf]}, exclusion]
        }
        with pytest.raises(unique_sdk.APIError):
            _resolve_folder_to_scope_id(state, "Policy library")

    def test_no_filter_has_no_navigable_folder_paths(self) -> None:
        assert _state().navigable_folder_paths_strict() == []

    @patch("unique_sdk.Folder.get_folder_path")
    @patch("unique_sdk.Folder.get_info")
    def test_failure_for_a_folder_outside_the_filter_is_not_retried(
        self, mock_info: MagicMock, mock_path: MagicMock
    ) -> None:
        """A failed lookup the active filter does not depend on does not block the name lookup."""
        mock_info.side_effect = _info_raising_not_found

        def path_failing_for_unrelated(**kw: Any) -> dict[str, Any]:
            if kw["scope_id"] == "scope_unrelated":
                raise unique_sdk.APIError("server error", http_status=500)
            return _folder_path(**kw)

        mock_path.side_effect = path_failing_for_unrelated
        state = _state()
        state.workspace_metadata_filter = _filter_on("scope_bench")
        assert state._resolve_scope_path("scope_unrelated") is None
        assert _resolve_folder_to_scope_id(state, "Policy library") == "scope_policy"
        asked = [c.kwargs["scope_id"] for c in mock_path.call_args_list]
        assert asked.count("scope_unrelated") == 1


class TestSearchWithFolderName:
    @patch("unique_sdk.Search.create")
    @patch("unique_sdk.Folder.get_folder_path")
    @patch("unique_sdk.Folder.get_info")
    def test_fallback_match_narrows_search(
        self, mock_info: MagicMock, mock_path: MagicMock, mock_search: MagicMock
    ) -> None:
        mock_info.side_effect = _info_raising_not_found
        mock_path.side_effect = _folder_path
        mock_search.return_value = []
        state = _state(workspace_scope_ids=["scope_bench"])
        cmd_search(state, "q", folder="Policy library")
        assert mock_search.call_args.kwargs["scopeIds"] == ["scope_policy"]

    @patch("unique_sdk.Search.create")
    @patch("unique_sdk.Folder.get_folder_path")
    @patch("unique_sdk.Folder.get_info")
    def test_fallback_match_still_passes_the_scope_check(
        self, mock_info: MagicMock, mock_path: MagicMock, mock_search: MagicMock
    ) -> None:
        """The scope check still runs: here the folder moved out between the lookups."""
        mock_info.side_effect = _info_returning_empty
        mock_path.side_effect = lambda **kw: {
            "scope_bench": {"folderPath": "/Speed benchmark"},
            "scope_policy": {"folderPath": "/Moved/Policy library"},
        }.get(kw["scope_id"], {"folderPath": ""})
        state = _state(workspace_scope_ids=["scope_bench"])
        out = cmd_search(state, "q", folder="Policy library")
        assert out.startswith(f"{SEARCH_ERROR_PREFIX} permission denied")
        mock_search.assert_not_called()

    @patch("unique_sdk.Search.create")
    @patch("unique_sdk.Folder.get_folder_path")
    @patch("unique_sdk.Folder.get_info")
    def test_unresolved_name_is_a_search_failure(
        self, mock_info: MagicMock, mock_path: MagicMock, mock_search: MagicMock
    ) -> None:
        mock_info.side_effect = _info_raising_not_found
        mock_path.side_effect = _folder_path
        state = _state(workspace_scope_ids=["scope_bench"])
        result = search_knowledge_base(
            state, ["q"], max_output_size=10_000, folder="Nope"
        )
        assert isinstance(result, SearchFailure)
        assert result.text.startswith(f"{SEARCH_ERROR_PREFIX} Could not resolve folder")
        assert "scope_…" in result.text
        assert 'starting with "/"' in result.text
        assert "/Speed benchmark" in result.text
        mock_search.assert_not_called()
