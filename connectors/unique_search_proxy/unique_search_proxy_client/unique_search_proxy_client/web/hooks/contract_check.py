"""Flags hook services that do not implement the contract their hook is pinned to.

The pinned contract is the operator's statement; this asks the service itself.
A mismatch is reported (log line and gauge) and never stops the proxy: the hook
keeps being asked, and its answers decide requests as usual.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Protocol, runtime_checkable

from unique_search_proxy_core.hooks import HookError
from unique_search_proxy_core.hooks.contract import parse_contract_id
from unique_search_proxy_core.hooks.models import HookContractInfo

from unique_search_proxy_client.web.hooks.registry import (
    HookRegistration,
    HookRegistry,
)
from unique_search_proxy_client.web.monitoring.metrics import (
    set_hook_contract_compatible,
)

_LOGGER = logging.getLogger(__name__)

CONTRACT_CHECK_INTERVAL_SECONDS = 300.0


@runtime_checkable
class ReportsContract(Protocol):
    """A hook whose service can say which contracts it implements."""

    async def fetch_contract_info(self) -> HookContractInfo: ...


def _versions(contracts: list[str]) -> set[int]:
    versions: set[int] = set()
    for contract in contracts:
        try:
            versions.add(parse_contract_id(contract)[0])
        except ValueError:
            continue
    return versions


def _is_newer_revision(contract: str, version: int, revision: int) -> bool:
    try:
        other_version, other_revision = parse_contract_id(contract)
    except ValueError:
        return False
    return other_version == version and other_revision > revision


def _checked(registry: HookRegistry) -> list[HookRegistration]:
    return [
        registration
        for registration in registry.registrations
        if registration.verify_contract
        and registration.contract is not None
        and isinstance(registration.hook, ReportsContract)
    ]


async def _check_one(registration: HookRegistration) -> bool:
    hook = registration.hook
    assert isinstance(hook, ReportsContract)
    assert registration.contract is not None
    pinned_version = parse_contract_id(registration.contract)[0]
    try:
        info = await hook.fetch_contract_info()
    except HookError as exc:
        _LOGGER.warning(
            "hook contract could not be verified hook=%s pinned=%s: %s",
            registration.hook.name,
            registration.contract,
            exc.message,
        )
        return False
    pinned_revision = parse_contract_id(registration.contract)[1]
    newer = [
        contract
        for contract in info.contracts
        if _is_newer_revision(contract, pinned_version, pinned_revision)
    ]
    if newer:
        # Still compatible, but the service may use what this proxy does not
        # know yet, such as a response action added in the newer revision.
        _LOGGER.warning(
            "hook service implements a newer contract revision than this proxy "
            "sends; upgrade the proxy before relying on what it added hook=%s "
            "pinned=%s service_implements=%s",
            registration.hook.name,
            registration.contract,
            ",".join(newer),
        )
    if pinned_version not in _versions(info.contracts):
        _LOGGER.warning(
            "hook service may be incompatible and need an upgrade hook=%s "
            "pinned=%s service_implements=%s",
            registration.hook.name,
            registration.contract,
            ",".join(info.contracts) or "-",
        )
        return False
    return True


async def verify_hook_contracts(registry: HookRegistry) -> dict[str, bool]:
    """Ask each checked hook service for its contracts; return compatibility by hook."""
    results: dict[str, bool] = {}
    for registration in _checked(registry):
        compatible = await _check_one(registration)
        set_hook_contract_compatible(registration.hook.name, compatible)
        results[registration.hook.name] = compatible
    return results


async def watch_hook_contracts(
    registry: HookRegistry,
    *,
    interval_seconds: float = CONTRACT_CHECK_INTERVAL_SECONDS,
) -> None:
    """Verify hook contracts now and then every ``interval_seconds``, until cancelled."""
    if not _checked(registry):
        return
    while True:
        try:
            await verify_hook_contracts(registry)
        except Exception:
            _LOGGER.exception("hook contract check failed")
        await asyncio.sleep(interval_seconds)
