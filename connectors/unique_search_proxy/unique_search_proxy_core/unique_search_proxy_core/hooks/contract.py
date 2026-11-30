"""Versioning of the hook wire format, so a release cannot change it unnoticed.

A contract is identified as ``<version>.<revision>``. A change that could break
a deployed hook service needs a new version; a compatible (additive) change
bumps the revision of the current version. Each version has a committed
snapshot in ``contract/v<version>.json`` holding the JSON Schemas and the
revision history. The models must match the snapshot of the current version:

    python -m unique_search_proxy_core.hooks.contract --check
    python -m unique_search_proxy_core.hooks.contract --changes "Add X to Y"
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from unique_search_proxy_core.hooks.models import (
    HOOK_REQUEST_ADAPTER,
    HookContractInfo,
    HookResponse,
)

CONTRACT_VERSION = 1
"""Version the models in ``models.py`` describe."""

CONTRACT_DIR = Path(__file__).parent / "contract"

_CONTRACT_ID_RE = re.compile(r"^(\d+)\.(\d+)$")
_SNAPSHOT_NAME_RE = re.compile(r"^v(\d+)\.json$")
# Keywords that describe a schema without changing what it accepts.
_ANNOTATION_KEYS = frozenset({"description", "title", "default", "examples"})
# Keywords whose value maps names (not keywords) to schemas.
_NAME_MAP_KEYS = frozenset({"properties", "$defs"})

Side = Literal["request", "response"]
_SIDES: dict[str, Side] = {
    "request": "request",
    "response": "response",
    "contractInfo": "response",
}


@dataclass(frozen=True)
class HookContract:
    """One version of the hook wire format at its latest revision."""

    version: int
    revision: int

    @property
    def id(self) -> str:
        return f"{self.version}.{self.revision}"


def parse_contract_id(value: str) -> tuple[int, int]:
    """Split ``"1.3"`` into ``(1, 3)``; raise ``ValueError`` for anything else."""
    match = _CONTRACT_ID_RE.match(value.strip())
    if match is None:
        msg = f'Hook contract must look like "1.1" (version.revision), got {value!r}'
        raise ValueError(msg)
    return int(match.group(1)), int(match.group(2))


def build_schemas() -> dict[str, Any]:
    """JSON Schemas of the wire format, generated from the models."""
    return {
        "request": HOOK_REQUEST_ADAPTER.json_schema(by_alias=True),
        "response": HookResponse.model_json_schema(by_alias=True),
        "contractInfo": HookContractInfo.model_json_schema(by_alias=True),
    }


def schema_fingerprint(schemas: dict[str, Any]) -> str:
    """Hash of what the schemas accept; descriptions and titles do not count."""
    canonical = json.dumps(
        _without_annotations(schemas),
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode()).hexdigest()


def snapshot_path(version: int) -> Path:
    """Where the snapshot of a contract version is stored.

    Args:
        version (int): The contract version.

    Returns:
        (Path): ``contract/v<version>.json``; the file may not exist.
    """
    return CONTRACT_DIR / f"v{version}.json"


def load_snapshot(version: int) -> dict[str, Any]:
    """Read the snapshot of a contract version.

    Args:
        version (int): The contract version.

    Returns:
        (dict[str, Any]): The version, its revision history and its schemas.

    Raises:
        OSError: The snapshot file does not exist or cannot be read.
        json.JSONDecodeError: The snapshot file is not valid JSON.
    """
    return json.loads(snapshot_path(version).read_text(encoding="utf-8"))


def snapshot_versions() -> list[int]:
    """Contract versions that have a snapshot file, in ascending order.

    Returns:
        (list[int]): The ``<n>`` of every ``contract/v<n>.json``.
    """
    versions = [
        int(match.group(1))
        for path in CONTRACT_DIR.glob("v*.json")
        if (match := _SNAPSHOT_NAME_RE.match(path.name)) is not None
    ]
    return sorted(versions)


def supported_contracts() -> dict[int, HookContract]:
    """Every contract version this release can send, at its latest revision.

    Returns:
        (dict[int, HookContract]): The contracts by version.

    Raises:
        ValueError: A snapshot has no revision history.
        OSError: A snapshot file cannot be read.
        json.JSONDecodeError: A snapshot file is not valid JSON.
    """
    contracts: dict[int, HookContract] = {}
    for version in snapshot_versions():
        revisions = load_snapshot(version).get("revisions") or []
        if not revisions:
            msg = f"v{version}: snapshot has no revision history"
            raise ValueError(msg)
        contracts[version] = HookContract(
            version=version,
            revision=revisions[-1]["revision"],
        )
    return contracts


def current_contract() -> HookContract:
    """The contract the models in ``models.py`` describe, at its latest revision.

    Returns:
        (HookContract): The contract of ``CONTRACT_VERSION``.

    Raises:
        KeyError: ``CONTRACT_VERSION`` has no snapshot file.
        ValueError: Its snapshot has no revision history.
    """
    return supported_contracts()[CONTRACT_VERSION]


def pinned_contract_problem(pinned: str | None) -> str | None:
    """Why a hook pinned to ``pinned`` cannot run on this release, if it cannot.

    A hook's operator pins the contract the hook service was built against. The
    pin must equal the contract this release sends for that version, so that any
    change to what the hook receives is acknowledged before it is deployed.
    """
    if pinned is None or not pinned.strip():
        return "no contract is pinned"
    try:
        version, revision = parse_contract_id(pinned)
    except ValueError as exc:
        return str(exc)
    supported = supported_contracts()
    contract = supported.get(version)
    if contract is None:
        versions = ", ".join(str(v) for v in sorted(supported))
        return (
            f"contract version {version} is not supported by this release "
            f"(supported: {versions}); upgrade the hook service"
        )
    if revision != contract.revision:
        return (
            f"contract {pinned} is pinned but this release sends {contract.id}; "
            "check the hook service against it, then pin the new contract"
        )
    return None


def _without_annotations(node: Any, *, names: bool = False) -> Any:
    if isinstance(node, dict):
        return {
            key: _without_annotations(value, names=key in _NAME_MAP_KEYS)
            for key, value in node.items()
            if names or key not in _ANNOTATION_KEYS
        }
    if isinstance(node, list):
        return [_without_annotations(item) for item in node]
    return node


def _definitions(schema: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {"(root)": schema, **schema.get("$defs", {})}


def _variant_refs(definition: dict[str, Any]) -> set[str]:
    return {
        str(variant.get("$ref"))
        for key in ("oneOf", "anyOf")
        for variant in definition.get(key, [])
        if isinstance(variant, dict) and "$ref" in variant
    }


def _definition_changes(
    name: str,
    old: dict[str, Any],
    new: dict[str, Any],
    *,
    side: Side,
) -> list[str]:
    problems: list[str] = []
    old_props = old.get("properties", {})
    new_props = new.get("properties", {})
    for prop, old_schema in old_props.items():
        if prop not in new_props:
            problems.append(f"{name}.{prop} was removed")
        elif _without_annotations(old_schema) != _without_annotations(
            new_props[prop],
        ):
            problems.append(f"{name}.{prop} changed type")

    old_required = set(old.get("required", []))
    new_required = set(new.get("required", []))
    if side == "request":
        # The proxy sends requests: a hook may rely on every field it always got.
        for prop in sorted(old_required - new_required):
            problems.append(f"{name}.{prop} is no longer always sent")
    else:
        # Hooks send responses: an existing hook does not know new required fields.
        for prop in sorted(new_required - old_required):
            problems.append(f"{name}.{prop} became required")

    if (
        side == "response"
        and new.get("additionalProperties") is False
        and old.get("additionalProperties") is not False
    ):
        # Hooks may send fields the proxy does not know; a closed object would
        # start rejecting answers that validated before.
        problems.append(f"{name} no longer accepts unknown fields")

    for value in old.get("enum", []):
        if value not in new.get("enum", []):
            problems.append(f"{name} lost the value {value!r}")
    for ref in sorted(_variant_refs(old) - _variant_refs(new)):
        problems.append(f"{name} lost the variant {ref}")
    return problems


def breaking_changes(old: dict[str, Any], new: dict[str, Any]) -> list[str]:
    """Changes from ``old`` to ``new`` schemas that could break a deployed hook."""
    problems: list[str] = []
    for key, side in _SIDES.items():
        old_defs = _definitions(old.get(key, {}))
        new_defs = _definitions(new.get(key, {}))
        for name, old_def in old_defs.items():
            new_def = new_defs.get(name)
            if new_def is None:
                problems.append(f"{key}: {name} was removed")
                continue
            problems.extend(
                f"{key}: {problem}"
                for problem in _definition_changes(name, old_def, new_def, side=side)
            )
    return problems


def snapshot_drift() -> list[str]:
    """Ways the committed snapshots disagree with the models or with themselves.

    Returns:
        (list[str]): One line per problem; empty when the snapshots are in order.

    Raises:
        OSError: A snapshot file cannot be read.
        json.JSONDecodeError: A snapshot file is not valid JSON.
    """
    problems: list[str] = []
    for version in snapshot_versions():
        snapshot = load_snapshot(version)
        revisions = snapshot.get("revisions") or []
        if not revisions:
            problems.append(f"v{version}: snapshot has no revision history")
            continue
        if [entry.get("revision") for entry in revisions] != list(
            range(1, len(revisions) + 1),
        ):
            problems.append(f"v{version}: revisions are not numbered 1..n")
        if any(not str(entry.get("changes", "")).strip() for entry in revisions):
            problems.append(f"v{version}: every revision needs a 'changes' note")
        stored = {key: snapshot[key] for key in _SIDES}
        if schema_fingerprint(stored) != revisions[-1].get("sha256"):
            problems.append(
                f"v{version}: schemas were edited without adding a revision",
            )

    if not snapshot_path(CONTRACT_VERSION).exists():
        problems.append(f"v{CONTRACT_VERSION}: snapshot is missing")
        return problems
    current = load_snapshot(CONTRACT_VERSION)
    stored = {key: current[key] for key in _SIDES}
    schemas = build_schemas()
    if schema_fingerprint(stored) != schema_fingerprint(schemas):
        problems.append(
            f"v{CONTRACT_VERSION}: models differ from the snapshot; run "
            "`python -m unique_search_proxy_core.hooks.contract --changes ...`",
        )
    elif stored != schemas:
        # Same contract, but hook authors read these descriptions.
        problems.append(
            f"v{CONTRACT_VERSION}: descriptions differ from the models; run "
            "`python -m unique_search_proxy_core.hooks.contract` to refresh them",
        )
    return problems


def _write_snapshot(revisions: list[dict[str, Any]], schemas: dict[str, Any]) -> None:
    snapshot_path(CONTRACT_VERSION).write_text(
        json.dumps(
            {"version": CONTRACT_VERSION, "revisions": revisions, **schemas},
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def update_snapshot(changes: str) -> HookContract:
    """Record the models' schemas as a new revision of the current version.

    Raises ``ValueError`` when the change is breaking; that needs a new version.
    """
    schemas = build_schemas()
    path = snapshot_path(CONTRACT_VERSION)
    revisions: list[dict[str, Any]] = []
    if path.exists():
        snapshot = load_snapshot(CONTRACT_VERSION)
        revisions = snapshot["revisions"]
        stored = {key: snapshot[key] for key in _SIDES}
        if schema_fingerprint(stored) == schema_fingerprint(schemas):
            if stored != schemas:
                # Only descriptions or titles changed: refresh the text, keep
                # the revision.
                _write_snapshot(revisions, schemas)
            return current_contract()
        problems = breaking_changes(stored, schemas)
        if problems:
            listed = "\n  - ".join(problems)
            msg = (
                f"Breaking change to hook contract v{CONTRACT_VERSION}:\n  - {listed}\n"
                "Deployed hook services could fail. Revert it, or introduce "
                f"contract version {CONTRACT_VERSION + 1}."
            )
            raise ValueError(msg)
    if not changes.strip():
        msg = "Describe the change with --changes; it is shown to hook operators."
        raise ValueError(msg)

    revisions.append(
        {
            "revision": len(revisions) + 1,
            "sha256": schema_fingerprint(schemas),
            "changes": changes.strip(),
        },
    )
    _write_snapshot(revisions, schemas)
    return current_contract()


def main(argv: list[str] | None = None) -> int:
    """Check the snapshots, or record the models as the current contract.

    Args:
        argv (list[str] | None): Command-line arguments; ``sys.argv`` when None.

    Returns:
        (int): 0 on success. 1 when ``--check`` finds drift, when a change is
            breaking, or when a compatible change comes without ``--changes``.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Exit 1 on drift.")
    parser.add_argument("--changes", default="", help="What changed, for operators.")
    args = parser.parse_args(argv)

    if args.check:
        problems = snapshot_drift()
        for problem in problems:
            print(problem, file=sys.stderr)
        return 1 if problems else 0
    try:
        contract = update_snapshot(args.changes)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 1
    print(f"Hook contract is {contract.id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
