"""Hooks: services the search proxy asks before it serves a request.

What a hook author needs is importable from here. The FastAPI service kit is in
``hooks.service``, contract versioning in ``hooks.contract``, the remaining
error types in ``hooks.errors`` and payload types in ``hooks.models``.
"""

from unique_search_proxy_core.hooks.errors import (
    HookBlockedError,
    HookError,
    HookUnavailableError,
)
from unique_search_proxy_core.hooks.events import HookPoint
from unique_search_proxy_core.hooks.models import (
    AgentSearchBeforeRequest,
    CrawlBeforeRequest,
    HookRequest,
    HookResponse,
    SearchBeforeRequest,
)
from unique_search_proxy_core.hooks.protocol import Hook

__all__ = [
    "AgentSearchBeforeRequest",
    "CrawlBeforeRequest",
    "Hook",
    "HookBlockedError",
    "HookError",
    "HookPoint",
    "HookRequest",
    "HookResponse",
    "HookUnavailableError",
    "SearchBeforeRequest",
]
