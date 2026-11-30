"""Which hooks run at which hook point, and in which stage."""

from __future__ import annotations

import logging
import os
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from unique_search_proxy_core.hooks import Hook, HookPoint
from unique_search_proxy_core.hooks.contract import pinned_contract_problem

from unique_search_proxy_client.web.hooks.auth import build_authenticator
from unique_search_proxy_client.web.hooks.http_hook import HttpHook
from unique_search_proxy_client.web.settings.hooks import (
    HookServiceSettings,
    HooksSettings,
    is_valid_service_name,
)

_LOGGER = logging.getLogger(__name__)


class HookConfigurationError(RuntimeError):
    """The hook configuration is one the proxy refuses to start with."""


@dataclass(frozen=True)
class HookRegistration:
    """One hook bound to its hook points, with when it runs.

    Hooks of the same ``stage`` run together; stages run in ascending order.
    """

    hook: Hook
    hook_points: frozenset[HookPoint]
    stage: int = 1
    timeout_seconds: float = 5.0
    # Contract the service's operator pinned; None for in-process hooks.
    contract: str | None = None
    verify_contract: bool = False


class HookRegistry:
    """Hooks per hook point, ordered by stage."""

    def __init__(self, registrations: Iterable[HookRegistration] = ()) -> None:
        self._registrations = tuple(registrations)

    @property
    def registrations(self) -> tuple[HookRegistration, ...]:
        return self._registrations

    def for_point(self, point: HookPoint) -> tuple[HookRegistration, ...]:
        """Hooks of ``point`` by ascending stage, registration order within one."""
        return tuple(
            sorted(
                (
                    registration
                    for registration in self._registrations
                    if point in registration.hook_points
                ),
                key=lambda registration: registration.stage,
            ),
        )

    async def aclose(self) -> None:
        for registration in self._registrations:
            close = getattr(registration.hook, "aclose", None)
            if close is not None:
                await close()


def in_process_hook(
    hook: Hook,
    *,
    at: Iterable[HookPoint],
    stage: int = 1,
    timeout_seconds: float = 5.0,
) -> HookRegistration:
    """Register a hook that runs inside the proxy, at the hook points in ``at``."""
    return HookRegistration(
        hook=hook,
        hook_points=frozenset(at),
        stage=stage,
        timeout_seconds=timeout_seconds,
    )


def _service_registration(
    name: str,
    service: HookServiceSettings,
    *,
    environ: Mapping[str, str],
) -> HookRegistration:
    """Build a service's registration; raise ``ValueError`` when it cannot run."""
    if not is_valid_service_name(name):
        msg = "name must be lowercase words joined by '-'"
        raise ValueError(msg)
    problem = pinned_contract_problem(service.contract)
    if problem is not None:
        raise ValueError(problem)
    authenticator = build_authenticator(name, service.auth, environ=environ)
    return HookRegistration(
        hook=HttpHook(name, service, authenticator=authenticator),
        hook_points=frozenset(service.hook_points),
        stage=service.stage,
        timeout_seconds=service.timeout_seconds,
        contract=service.contract,
        verify_contract=service.verify_contract,
    )


def build_hook_registry(
    settings: HooksSettings,
    in_process_hooks: Sequence[HookRegistration] = (),
    *,
    environ: Mapping[str, str] | None = None,
) -> HookRegistry:
    """Build the registry from the hook settings and the in-process hooks.

    Args:
        settings (HooksSettings): The hook services and required hook points.
        in_process_hooks (Sequence[HookRegistration]): Hooks that run inside the
            proxy; registered before the services.
        environ (Mapping[str, str] | None): Where API keys are read from; the
            process environment when None.

    Returns:
        (HookRegistry): The in-process hooks and every enabled service.

    Raises:
        HookConfigurationError: Names every problem at once: a service that
            cannot run (invalid name, contract other than the one this release
            sends, missing credentials) or a required hook point that no enabled
            service covers.
    """
    environ = os.environ if environ is None else environ
    problems: list[str] = []
    services: list[HookRegistration] = []
    for name, service in settings.services.items():
        if not service.enabled:
            continue
        try:
            services.append(_service_registration(name, service, environ=environ))
        except ValueError as exc:
            problems.append(f"hook service '{name}': {exc}")

    covered = {point for registration in services for point in registration.hook_points}
    for point in settings.require:
        if point not in covered:
            problems.append(
                f"hook point '{point.value}' is required but no enabled hook "
                "service covers it",
            )
    if problems:
        listed = "\n  - ".join(problems)
        msg = f"Hook configuration is invalid:\n  - {listed}"
        raise HookConfigurationError(msg)

    registry = HookRegistry([*in_process_hooks, *services])
    for registration in registry.registrations:
        _LOGGER.info(
            "hook registered hook=%s hook_points=%s stage=%d contract=%s",
            registration.hook.name,
            ",".join(sorted(registration.hook_points)),
            registration.stage,
            registration.contract or "-",
        )
    return registry
