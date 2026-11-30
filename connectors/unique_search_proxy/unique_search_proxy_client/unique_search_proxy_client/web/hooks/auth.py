"""How the proxy proves who it is to a hook service."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable, Mapping
from datetime import UTC
from typing import TYPE_CHECKING, Protocol

from unique_search_proxy_core.hooks import HookUnavailableError

from unique_search_proxy_client.web.settings.hooks import (
    ApiKeyHookAuth,
    AzureWorkloadIdentityHookAuth,
    GcpWorkloadIdentityHookAuth,
    HookAuth,
    NoHookAuth,
    api_key_env_var,
)

if TYPE_CHECKING:
    from azure.core.credentials_async import AsyncTokenCredential

# A token is renewed this long before it expires, so one in flight stays valid.
_TOKEN_RENEWAL_MARGIN_SECONDS = 60.0

TokenFetcher = Callable[[], Awaitable[tuple[str, float]]]
"""Returns a fresh token and the epoch second it expires at."""


class HookAuthenticator(Protocol):
    """Produces the credential headers of one hook request."""

    async def headers(self) -> dict[str, str]: ...


class NoAuth:
    """Sends no credentials; the network decides who reaches the hook."""

    async def headers(self) -> dict[str, str]:
        return {}


class ApiKeyAuth:
    """Sends a static key as a bearer token, or as is in a custom header."""

    def __init__(self, api_key: str, *, header: str | None = None) -> None:
        self._headers = (
            {header: api_key} if header else {"Authorization": f"Bearer {api_key}"}
        )

    async def headers(self) -> dict[str, str]:
        return dict(self._headers)


class TokenAuth:
    """Sends a short-lived token as a bearer token, fetching a new one near expiry."""

    def __init__(self, fetch_token: TokenFetcher, *, platform: str) -> None:
        self._fetch_token = fetch_token
        self._platform = platform
        self._token: str | None = None
        self._expires_at = 0.0
        self._lock = asyncio.Lock()

    async def headers(self) -> dict[str, str]:
        async with self._lock:
            if (
                self._token is None
                or time.time() >= self._expires_at - _TOKEN_RENEWAL_MARGIN_SECONDS
            ):
                try:
                    self._token, self._expires_at = await self._fetch_token()
                except Exception as exc:
                    # Error class only: identity errors can carry tenant details.
                    raise HookUnavailableError(
                        f"Could not get the {self._platform} token for the hook "
                        f"({type(exc).__name__})",
                    ) from exc
            return {"Authorization": f"Bearer {self._token}"}

    async def aclose(self) -> None:
        close = getattr(self._fetch_token, "aclose", None)
        if close is not None:
            await close()


class _AzureTokenFetcher:
    """Fetches tokens of the pod's Azure identity; the credential is made on first use."""

    def __init__(self, scope: str) -> None:
        self._scope = scope
        self._credential: AsyncTokenCredential | None = None

    async def __call__(self) -> tuple[str, float]:
        if self._credential is None:
            from azure.identity.aio import DefaultAzureCredential

            self._credential = DefaultAzureCredential()
        token = await self._credential.get_token(self._scope)
        return token.token, float(token.expires_on)

    async def aclose(self) -> None:
        if self._credential is not None:
            await self._credential.close()
            self._credential = None


def _gcp_token_fetcher(audience: str) -> TokenFetcher:
    def fetch_sync() -> tuple[str, float]:
        from google.auth.transport.requests import Request
        from google.oauth2 import id_token

        request = Request()
        credentials = id_token.fetch_id_token_credentials(audience, request=request)
        credentials.refresh(request)
        expiry = credentials.expiry
        # google-auth reports expiry as a naive UTC datetime.
        expires_at = (
            expiry.replace(tzinfo=expiry.tzinfo or UTC).timestamp()
            if expiry is not None
            else time.time()
        )
        return str(credentials.token), expires_at

    async def fetch() -> tuple[str, float]:
        return await asyncio.to_thread(fetch_sync)

    return fetch


def build_authenticator(
    service_name: str,
    auth: HookAuth,
    *,
    environ: Mapping[str, str],
) -> HookAuthenticator:
    """Build the authenticator for a hook service's ``auth`` setting.

    Args:
        service_name (str): The service's name; its API key env var is derived
            from it.
        auth (HookAuth): The service's ``auth`` setting.
        environ (Mapping[str, str]): Where the API key is read from.

    Returns:
        (HookAuthenticator): Produces the credential headers of each request.

    Raises:
        ValueError: The type is ``apiKey`` and the key's env var is not set.
    """
    match auth:
        case NoHookAuth():
            return NoAuth()
        case ApiKeyHookAuth():
            env_var = api_key_env_var(service_name)
            api_key = environ.get(env_var, "").strip()
            if not api_key:
                msg = f"auth.type is apiKey but {env_var} is not set"
                raise ValueError(msg)
            return ApiKeyAuth(api_key, header=auth.header)
        case AzureWorkloadIdentityHookAuth():
            return TokenAuth(_AzureTokenFetcher(auth.scope), platform="Azure")
        case GcpWorkloadIdentityHookAuth():
            return TokenAuth(_gcp_token_fetcher(auth.audience), platform="Google")
