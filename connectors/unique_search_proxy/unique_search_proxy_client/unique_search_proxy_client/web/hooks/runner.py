"""Runs the hooks of a hook point and turns their decisions into an outcome."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Iterator, Sequence
from itertools import groupby
from typing import TYPE_CHECKING

from unique_search_proxy_core.context import RequestContext
from unique_search_proxy_core.hooks import (
    HookBlockedError,
    HookError,
    HookPoint,
    HookRequest,
    HookUnavailableError,
)
from unique_search_proxy_core.hooks.contract import current_contract
from unique_search_proxy_core.hooks.errors import HookTimeoutError
from unique_search_proxy_core.hooks.models import HookPayload, build_hook_request

from unique_search_proxy_client.web.context import get_request_context
from unique_search_proxy_client.web.hooks.registry import (
    HookRegistration,
    HookRegistry,
)
from unique_search_proxy_client.web.monitoring.metrics import record_hook_run

if TYPE_CHECKING:
    from fastapi import FastAPI

_LOGGER = logging.getLogger(__name__)


async def run_hooks(app: FastAPI, point: HookPoint, payload: HookPayload) -> None:
    """Run the hooks of ``point`` for the current request; the call a route makes.

    Raises a ``HookError`` when a hook blocks the request or gives no decision.
    """
    runner: HookRunner | None = getattr(app.state, "hook_runner", None)
    if runner is None:
        return
    await runner.run(point, payload, context=get_request_context())


def _stages(
    registrations: Sequence[HookRegistration],
) -> Iterator[list[HookRegistration]]:
    """Group hooks, already ordered by stage, into the stages they run in."""
    for _stage, group in groupby(registrations, key=lambda r: r.stage):
        yield list(group)


def _own_copy(request: HookRequest) -> HookRequest:
    """Copy the request for one hook.

    Hooks run in the proxy's process share nothing mutable, so a hook that edits
    its request (say, drops URLs from a crawl) cannot change what another hook
    checks.
    """
    return request.model_copy(deep=True)


def _flatten(group: BaseExceptionGroup) -> Iterator[BaseException]:
    for exc in group.exceptions:
        if isinstance(exc, BaseExceptionGroup):
            yield from _flatten(exc)
        else:
            yield exc


def _stage_failure(group: BaseExceptionGroup) -> BaseException:
    """Pick the one error a failed parallel stage is reported as."""
    failures = list(_flatten(group))

    # A bug outranks a hook's decision; a block outranks a missing decision.
    def rank(failure: BaseException) -> int:
        if not isinstance(failure, HookError):
            return 0
        return 1 if isinstance(failure, HookBlockedError) else 2

    return min(failures, key=rank)


class HookRunner:
    """Calls every hook registered for a hook point, stage by stage.

    Stages run one after the other. The first hook that blocks, or that gives no
    decision, ends the run with a ``HookError``: later stages are skipped and
    hooks still running in the same stage are cancelled.
    """

    def __init__(self, registry: HookRegistry) -> None:
        self._registry = registry
        self._contract_id = current_contract().id

    @property
    def registry(self) -> HookRegistry:
        return self._registry

    async def run(
        self,
        point: HookPoint,
        payload: HookPayload,
        *,
        context: RequestContext,
    ) -> None:
        """Raise a ``HookError`` unless the request may continue."""
        registrations = self._registry.for_point(point)
        if not registrations:
            return
        request = build_hook_request(
            point,
            payload,
            context=context,
            contract_version=self._contract_id,
        )
        for stage in _stages(registrations):
            await self._run_stage(stage, request)

    async def _run_stage(
        self,
        stage: Sequence[HookRegistration],
        request: HookRequest,
    ) -> None:
        tasks: list[asyncio.Task[None]] = []
        try:
            async with asyncio.TaskGroup() as group:
                tasks = [
                    group.create_task(
                        self._run_hook(registration, _own_copy(request)),
                    )
                    for registration in stage
                ]
        except BaseExceptionGroup as failures:
            raise _stage_failure(failures) from None
        # A task group ends normally when a child was cancelled on its own, for
        # example a hook that cancels its own task. That hook gave no decision,
        # so the request must not continue. Every stage runs in child tasks,
        # even one with a single hook, so that this cannot cancel the request.
        for registration, task in zip(stage, tasks, strict=True):
            if task.cancelled():
                name = registration.hook.name
                record_hook_run(name, request.event.value, "failed", 0.0)
                raise HookUnavailableError(
                    f"Hook '{name}' was cancelled before it decided",
                ).for_hook(name)

    async def _run_hook(
        self,
        registration: HookRegistration,
        request: HookRequest,
    ) -> None:
        name = registration.hook.name
        point = request.event.value
        started = time.perf_counter()
        failure: HookUnavailableError | None = None
        response = None
        try:
            async with asyncio.timeout(registration.timeout_seconds):
                response = await registration.hook.handle(request)
        except TimeoutError:
            failure = HookTimeoutError(
                f"Hook '{name}' did not answer within {registration.timeout_seconds}s",
            )
        except HookUnavailableError as exc:
            failure = exc
        except asyncio.CancelledError:
            task = asyncio.current_task()
            if task is not None and task.cancelling():
                # The request, or the stage after another hook decided, is
                # being cancelled: let it propagate.
                raise
            # The hook cancelled itself, e.g. by awaiting a cancelled future.
            failure = HookUnavailableError(
                f"Hook '{name}' was cancelled before it decided",
            )
        duration = time.perf_counter() - started

        if failure is not None:
            record_hook_run(name, point, "failed", duration)
            _LOGGER.warning(
                "hook gave no decision, request rejected hook=%s hook_point=%s "
                "code=%s duration=%.0fms: %s",
                name,
                point,
                failure.code.value,
                duration * 1000,
                failure.message,
            )
            raise failure.for_hook(name)

        assert response is not None
        if not response.allowed:
            record_hook_run(name, point, "blocked", duration)
            # Categories say which kind of rule matched. The hook's reason and
            # the request itself are never logged: both can hold client data.
            _LOGGER.warning(
                "hook blocked request hook=%s hook_point=%s categories=%s "
                "duration=%.0fms",
                name,
                point,
                ",".join(response.categories) or "-",
                duration * 1000,
            )
            raise HookBlockedError.from_response(response, hook=name)

        record_hook_run(name, point, "allowed", duration)
        _LOGGER.info(
            "hook allowed request hook=%s hook_point=%s duration=%.0fms",
            name,
            point,
            duration * 1000,
        )
