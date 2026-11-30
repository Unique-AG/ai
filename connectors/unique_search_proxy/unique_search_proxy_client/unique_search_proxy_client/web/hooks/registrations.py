"""Hooks that run inside the proxy process. Add one here.

Hook *services* are not declared in code: operators configure them by name
under ``hooks.services`` (``HOOKS_SERVICES``). See the Hooks section of the
system README.

    IN_PROCESS_HOOKS = (
        in_process_hook(DenyListHook(), at=[HookPoint.SEARCH_BEFORE_REQUEST]),
    )
"""

from __future__ import annotations

from unique_search_proxy_client.web.hooks.registry import HookRegistration

IN_PROCESS_HOOKS: tuple[HookRegistration, ...] = ()
