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
    def name(self) -> str:
        """Identify the hook.

        The proxy uses it in log lines, as the ``hook`` metric label and in the
        error returned to the caller, so it must be stable and hold no secrets.
        """
        ...

    async def handle(self, request: HookRequest) -> HookResponse:
        """Decide on one request.

        Args:
            request (HookRequest): What the endpoint is about to do, with the
                caller's identity. Its type depends on the hook point; each hook
                gets its own copy.

        Returns:
            (HookResponse): ``allow`` to let the request continue, or ``block``
                with an optional reason and categories to refuse it.

        Raises:
            HookUnavailableError: No decision could be reached, for example
                because a dependency of the hook failed. The proxy rejects the
                request.
        """
        ...
