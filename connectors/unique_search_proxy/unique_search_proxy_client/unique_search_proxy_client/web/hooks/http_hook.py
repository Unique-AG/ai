"""Hook backed by an HTTP service the operator deploys."""

from __future__ import annotations

import httpx
from pydantic import ValidationError
from unique_search_proxy_core.hooks import (
    HookRequest,
    HookResponse,
    HookUnavailableError,
)
from unique_search_proxy_core.hooks.errors import (
    HookContractMismatchError,
    HookInvalidResponseError,
    HookTimeoutError,
)
from unique_search_proxy_core.hooks.models import HookContractInfo

from unique_search_proxy_client.web.hooks.auth import HookAuthenticator, NoAuth
from unique_search_proxy_client.web.settings.hooks import HookServiceSettings

# Status a hook service answers when it does not implement the sent contract.
_UNSUPPORTED_CONTRACT_STATUS = 409
_CONTRACT_PATH_SUFFIX = "/contract"


class HttpHook:
    """Sends hook requests to a remote service in the hook wire format.

    Nothing the service answers is logged here: its reason and metadata are free
    text that may quote the request. The runner logs the decision and categories.
    """

    def __init__(
        self,
        name: str,
        settings: HookServiceSettings,
        *,
        authenticator: HookAuthenticator | None = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._name = name
        self._settings = settings
        self._authenticator = authenticator or NoAuth()
        self._client = http_client or httpx.AsyncClient()

    @property
    def name(self) -> str:
        return self._name

    async def aclose(self) -> None:
        await self._client.aclose()
        close_authenticator = getattr(self._authenticator, "aclose", None)
        if close_authenticator is not None:
            await close_authenticator()

    async def handle(self, request: HookRequest) -> HookResponse:
        response = await self._send(
            "POST",
            self._settings.api_url,
            json=request.model_dump(mode="json", by_alias=True),
        )
        if response.status_code == _UNSUPPORTED_CONTRACT_STATUS:
            raise HookContractMismatchError(
                f"Hook '{self._name}' does not implement contract "
                f"{request.contract_version}",
            )
        if not response.is_success:
            raise HookInvalidResponseError(
                f"Hook '{self._name}' answered with HTTP {response.status_code}",
            )
        try:
            return HookResponse.model_validate(response.json())
        except (ValueError, ValidationError) as exc:
            # Covers an action this release does not know: never read as allow.
            raise HookInvalidResponseError(
                f"Hook '{self._name}' response is not a valid decision",
            ) from exc

    async def fetch_contract_info(self) -> HookContractInfo:
        """Ask the service which contracts it implements."""
        url = self._settings.api_url.rstrip("/") + _CONTRACT_PATH_SUFFIX
        response = await self._send("GET", url)
        if not response.is_success:
            raise HookInvalidResponseError(
                f"Hook '{self._name}' contract route answered with HTTP "
                f"{response.status_code}",
            )
        try:
            return HookContractInfo.model_validate(response.json())
        except (ValueError, ValidationError) as exc:
            raise HookInvalidResponseError(
                f"Hook '{self._name}' contract route did not return contract info",
            ) from exc

    async def _send(
        self,
        method: str,
        url: str,
        *,
        json: dict[str, object] | None = None,
    ) -> httpx.Response:
        headers = await self._authenticator.headers()
        try:
            return await self._client.request(
                method,
                url,
                json=json,
                headers=headers,
                timeout=self._settings.timeout_seconds,
            )
        except httpx.TimeoutException as exc:
            raise HookTimeoutError(
                f"Hook '{self._name}' did not answer within "
                f"{self._settings.timeout_seconds}s",
            ) from exc
        except (httpx.HTTPError, httpx.InvalidURL) as exc:
            # Error class only: httpx messages can carry the hook URL.
            raise HookUnavailableError(
                f"Hook '{self._name}' could not be reached ({type(exc).__name__})",
            ) from exc
