"""The interface every hook implements, in-process or remote."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from unique_search_proxy_core.hooks.models import HookRequest, HookResponse


@runtime_checkable
class Hook(Protocol):
    """Decides whether a request may continue.

    Return a ``HookResponse`` whenever the hook reached a decision, including a
    block. Raise ``HookUnavailableError`` (or a subclass) when no decision could
    be reached; the proxy then rejects the request. Any other exception is
    treated as a bug and also fails the request.
    """

    @property
    def name(self) -> str: ...

    async def handle(self, request: HookRequest) -> HookResponse: ...
