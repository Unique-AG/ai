"""Hooks: services asked before an endpoint serves a request.

A route calls ``run_hooks`` with its hook point. Which hooks run there is
declared in ``registrations.py``.
"""

from unique_search_proxy_client.web.hooks.registry import (
    HookRegistration,
    HookRegistry,
    build_hook_registry,
    in_process_hook,
)
from unique_search_proxy_client.web.hooks.runner import HookRunner, run_hooks

__all__ = [
    "HookRegistration",
    "HookRegistry",
    "HookRunner",
    "build_hook_registry",
    "in_process_hook",
    "run_hooks",
]
