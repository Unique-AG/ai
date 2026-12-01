"""Errors a hook raises, and the proxy returns, for hooked requests.

The hierarchy separates the two things a caller must tell apart: a hook looked
at the request and blocked it (``HookBlockedError``), or no decision could be
obtained (``HookUnavailableError`` and its subclasses). Both stop the request:
the proxy never serves a hooked request without every hook's decision.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Self

from unique_search_proxy_core.errors import ProxyError
from unique_search_proxy_core.schema import ProxyErrorCode

if TYPE_CHECKING:
    from unique_search_proxy_core.hooks.models import HookResponse


class HookError(ProxyError):
    """Base for every hook failure; subclass it for hook-specific errors."""

    code = ProxyErrorCode.HOOK_UNAVAILABLE
    status_code = 503

    @property
    def hook_name(self) -> str | None:
        """Name of the hook that failed, as carried in the error ``details``."""
        return next(iter(self._detail_values("hook")), None)

    def for_hook(self, name: str) -> Self:
        """Record which hook the error came from, unless already recorded."""
        if self.hook_name is None:
            self.details = [{"hook": name}, *(self.details or [])]
        return self

    def _detail_values(self, key: str) -> list[str]:
        return [
            str(item[key])
            for item in self.details or []
            if isinstance(item, dict) and key in item
        ]


class HookBlockedError(HookError):
    """A hook checked the request and blocked it."""

    code = ProxyErrorCode.HOOK_BLOCKED
    status_code = 403
    retryable = False

    @classmethod
    def from_response(cls, response: HookResponse, *, hook: str) -> HookBlockedError:
        """Turn a hook's block decision into the error returned to the caller.

        The reason is free text written by the hook and may quote the request.
        It goes in the error ``details`` for the caller, never in the message,
        because messages are logged.

        Args:
            response (HookResponse): The block decision.
            hook (str): Name of the hook that decided.

        Returns:
            (HookBlockedError): An error whose details carry the hook's name,
                its reason and its categories.
        """
        details: list[dict[str, Any]] = []
        if response.reason:
            details.append({"reason": response.reason})
        details.extend({"category": category} for category in response.categories)
        return cls(
            f"Request was blocked by the '{hook}' hook",
            details=details or None,
        ).for_hook(hook)

    @property
    def reason(self) -> str | None:
        """Why the hook blocked the request, as carried in the error ``details``."""
        return next(iter(self._detail_values("reason")), None)

    @property
    def categories(self) -> list[str]:
        """Hook categories that matched, as carried in the error ``details``."""
        return self._detail_values("category")


class HookUnavailableError(HookError):
    """No decision could be obtained; raise this (or a subclass) from a hook.

    The proxy then rejects the request.
    """

    code = ProxyErrorCode.HOOK_UNAVAILABLE
    status_code = 503
    retryable = True


class HookTimeoutError(HookUnavailableError):
    """The hook did not answer in time."""

    code = ProxyErrorCode.HOOK_TIMEOUT
    status_code = 504
    retryable = True


class HookInvalidResponseError(HookUnavailableError):
    """The hook answered with an error status or a body that is not a decision."""

    code = ProxyErrorCode.HOOK_UNAVAILABLE
    status_code = 502
    retryable = True


class HookContractMismatchError(HookUnavailableError):
    """The hook service does not implement the contract the proxy sent."""

    code = ProxyErrorCode.HOOK_CONTRACT_MISMATCH
    status_code = 502
    retryable = False
