"""Tests for hook contract versioning: snapshot drift and compatibility rules."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from unique_search_proxy_core.hooks import contract as contract_module
from unique_search_proxy_core.hooks.contract import (
    CONTRACT_VERSION,
    HookContract,
    breaking_changes,
    build_schemas,
    current_contract,
    load_snapshot,
    parse_contract_id,
    pinned_contract_problem,
    schema_fingerprint,
    snapshot_drift,
    supported_contracts,
    update_snapshot,
)

pytestmark = pytest.mark.ai


@pytest.fixture
def schemas() -> dict[str, Any]:
    return copy.deepcopy(build_schemas())


@pytest.fixture
def scratch_contract_dir(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Path:
    """Point the contract module at a copy of the committed snapshots."""
    for path in contract_module.CONTRACT_DIR.glob("v*.json"):
        (tmp_path / path.name).write_text(path.read_text())
    monkeypatch.setattr(contract_module, "CONTRACT_DIR", tmp_path)
    return tmp_path


def test_committed_snapshot_matches_the_models() -> None:
    """Fails when a wire model changed without recording a contract revision.

    Fix with `python -m unique_search_proxy_core.hooks.contract --changes "<what changed>"`;
    a breaking change is refused and needs a new contract version.
    """
    assert snapshot_drift() == []


def test_current_contract_is_the_latest_revision_of_the_model_version() -> None:
    snapshot = load_snapshot(CONTRACT_VERSION)

    assert current_contract() == HookContract(
        version=CONTRACT_VERSION,
        revision=len(snapshot["revisions"]),
    )
    assert supported_contracts()[CONTRACT_VERSION] == current_contract()


def test_parse_contract_id() -> None:
    assert parse_contract_id("1.3") == (1, 3)
    assert parse_contract_id(" 2.10 ") == (2, 10)
    for bad in ("1", "v1.3", "1.3.0", "one.two", ""):
        with pytest.raises(ValueError, match="version.revision"):
            parse_contract_id(bad)


class TestPinnedContractProblem:
    def test_current_contract_has_no_problem(self) -> None:
        assert pinned_contract_problem(current_contract().id) is None

    @pytest.mark.parametrize("pinned", [None, "", "  "])
    def test_missing_pin(self, pinned: str | None) -> None:
        assert pinned_contract_problem(pinned) == "no contract is pinned"

    def test_malformed_pin(self) -> None:
        assert "version.revision" in str(pinned_contract_problem("latest"))

    def test_other_revision_must_be_acknowledged(self) -> None:
        current = current_contract()
        older = f"{current.version}.{current.revision + 1}"

        problem = pinned_contract_problem(older)

        assert problem is not None
        assert f"this release sends {current.id}" in problem

    def test_unsupported_version_requires_a_hook_upgrade(self) -> None:
        problem = pinned_contract_problem("99.1")

        assert problem is not None
        assert "not supported by this release" in problem
        assert "upgrade the hook service" in problem


class TestBreakingChanges:
    def test_identical_schemas_are_compatible(self, schemas: dict[str, Any]) -> None:
        assert breaking_changes(schemas, copy.deepcopy(schemas)) == []

    def test_description_and_title_edits_are_compatible(
        self,
        schemas: dict[str, Any],
    ) -> None:
        new = copy.deepcopy(schemas)
        new["response"]["properties"]["reason"]["description"] = "reworded"
        new["response"]["title"] = "Renamed"

        assert breaking_changes(schemas, new) == []
        assert schema_fingerprint(schemas) == schema_fingerprint(new)

    def test_new_optional_request_field_is_compatible(
        self,
        schemas: dict[str, Any],
    ) -> None:
        new = copy.deepcopy(schemas)
        new["request"]["$defs"]["SearchHookPayload"]["properties"]["market"] = {
            "type": "string",
        }

        assert breaking_changes(schemas, new) == []
        assert schema_fingerprint(schemas) != schema_fingerprint(new)

    def test_new_hook_point_is_compatible(self, schemas: dict[str, Any]) -> None:
        new = copy.deepcopy(schemas)
        new["request"]["$defs"]["SearchAfterResponse"] = {"type": "object"}
        new["request"]["oneOf"].append({"$ref": "#/$defs/SearchAfterResponse"})

        assert breaking_changes(schemas, new) == []

    def test_new_response_action_is_compatible(self, schemas: dict[str, Any]) -> None:
        new = copy.deepcopy(schemas)
        new["response"]["$defs"]["HookAction"]["enum"].append("modify")

        assert breaking_changes(schemas, new) == []

    def test_removed_request_field_is_breaking(self, schemas: dict[str, Any]) -> None:
        new = copy.deepcopy(schemas)
        payload = new["request"]["$defs"]["SearchHookPayload"]
        del payload["properties"]["engine"]
        payload["required"].remove("engine")

        assert breaking_changes(schemas, new) == [
            "request: SearchHookPayload.engine was removed",
            "request: SearchHookPayload.engine is no longer always sent",
        ]

    def test_changed_field_type_is_breaking(self, schemas: dict[str, Any]) -> None:
        new = copy.deepcopy(schemas)
        new["request"]["$defs"]["CrawlHookPayload"]["properties"]["urls"] = {
            "type": "string",
        }

        assert breaking_changes(schemas, new) == [
            "request: CrawlHookPayload.urls changed type",
        ]

    def test_request_field_that_becomes_optional_is_breaking(
        self,
        schemas: dict[str, Any],
    ) -> None:
        new = copy.deepcopy(schemas)
        new["request"]["$defs"]["HookContext"]["required"].remove("userId")

        assert breaking_changes(schemas, new) == [
            "request: HookContext.userId is no longer always sent",
        ]

    def test_new_required_response_field_is_breaking(
        self,
        schemas: dict[str, Any],
    ) -> None:
        new = copy.deepcopy(schemas)
        new["response"]["properties"]["score"] = {"type": "number"}
        new["response"]["required"].append("score")

        assert breaking_changes(schemas, new) == [
            "response: (root).score became required",
        ]

    def test_response_that_stops_accepting_unknown_fields_is_breaking(
        self,
        schemas: dict[str, Any],
    ) -> None:
        new = copy.deepcopy(schemas)
        new["response"]["additionalProperties"] = False

        assert breaking_changes(schemas, new) == [
            "response: (root) no longer accepts unknown fields",
        ]
        assert breaking_changes(new, copy.deepcopy(new)) == []

    def test_removed_hook_point_is_breaking(self, schemas: dict[str, Any]) -> None:
        new = copy.deepcopy(schemas)
        new["request"]["oneOf"] = [
            variant
            for variant in new["request"]["oneOf"]
            if variant["$ref"] != "#/$defs/CrawlBeforeRequest"
        ]

        assert breaking_changes(schemas, new) == [
            "request: (root) lost the variant #/$defs/CrawlBeforeRequest",
        ]

    def test_removed_response_action_is_breaking(
        self,
        schemas: dict[str, Any],
    ) -> None:
        new = copy.deepcopy(schemas)
        new["response"]["$defs"]["HookAction"]["enum"].remove("block")

        assert breaking_changes(schemas, new) == [
            "response: HookAction lost the value 'block'",
        ]


class TestUpdateSnapshot:
    def test_unchanged_models_keep_the_revision(
        self,
        scratch_contract_dir: Path,
    ) -> None:
        before = current_contract()

        assert update_snapshot("") == before

    def test_compatible_change_adds_a_revision_with_its_note(
        self,
        scratch_contract_dir: Path,
        schemas: dict[str, Any],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        before = current_contract()
        schemas["request"]["$defs"]["SearchHookPayload"]["properties"]["market"] = {
            "type": "string",
        }
        monkeypatch.setattr(contract_module, "build_schemas", lambda: schemas)

        after = update_snapshot("Add market to the search payload")

        assert after == HookContract(before.version, before.revision + 1)
        assert load_snapshot(after.version)["revisions"][-1]["changes"] == (
            "Add market to the search payload"
        )
        assert snapshot_drift() == []
        assert pinned_contract_problem(before.id) is not None

    def test_compatible_change_needs_a_note(
        self,
        scratch_contract_dir: Path,
        schemas: dict[str, Any],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        schemas["response"]["properties"]["score"] = {"type": "number"}
        monkeypatch.setattr(contract_module, "build_schemas", lambda: schemas)

        with pytest.raises(ValueError, match="--changes"):
            update_snapshot("  ")

    def test_breaking_change_is_refused(
        self,
        scratch_contract_dir: Path,
        schemas: dict[str, Any],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        before = current_contract()
        del schemas["request"]["$defs"]["SearchHookPayload"]["properties"]["query"]
        monkeypatch.setattr(contract_module, "build_schemas", lambda: schemas)

        with pytest.raises(ValueError, match="introduce contract version"):
            update_snapshot("Drop query")

        assert current_contract() == before

    def test_model_change_without_revision_is_reported_as_drift(
        self,
        scratch_contract_dir: Path,
        schemas: dict[str, Any],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        schemas["response"]["properties"]["score"] = {"type": "number"}
        monkeypatch.setattr(contract_module, "build_schemas", lambda: schemas)

        assert any("models differ" in problem for problem in snapshot_drift())

    def test_hand_edited_snapshot_is_reported_as_drift(
        self,
        scratch_contract_dir: Path,
    ) -> None:
        path = scratch_contract_dir / f"v{CONTRACT_VERSION}.json"
        path.write_text(path.read_text().replace('"query"', '"q"'))

        assert any(
            "edited without adding a revision" in problem
            for problem in snapshot_drift()
        )

    def test_description_change_refreshes_the_snapshot_without_a_revision(
        self,
        scratch_contract_dir: Path,
        schemas: dict[str, Any],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        before = current_contract()
        schemas["response"]["properties"]["reason"]["description"] = "reworded"
        monkeypatch.setattr(contract_module, "build_schemas", lambda: schemas)

        assert any("descriptions differ" in problem for problem in snapshot_drift())

        assert update_snapshot("") == before
        stored = load_snapshot(before.version)
        assert stored["response"]["properties"]["reason"]["description"] == "reworded"
        assert snapshot_drift() == []

    def test_snapshot_without_revisions_is_reported_not_raised(
        self,
        scratch_contract_dir: Path,
    ) -> None:
        path = scratch_contract_dir / f"v{CONTRACT_VERSION}.json"
        snapshot = json.loads(path.read_text())
        snapshot["revisions"] = []
        path.write_text(json.dumps(snapshot))

        assert snapshot_drift() == [
            f"v{CONTRACT_VERSION}: snapshot has no revision history",
        ]
        assert contract_module.main(["--check"]) == 1
        with pytest.raises(ValueError, match="no revision history"):
            supported_contracts()
