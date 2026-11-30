"""Build a hook service with FastAPI.

Needs the ``hooks`` extra: ``pip install "unique-search-proxy-core[hooks]"``.

    from unique_search_proxy_core.hooks import HookPoint, HookResponse, SearchBeforeRequest
    from unique_search_proxy_core.hooks.service import HookService

    service = HookService()

    @service.on(HookPoint.SEARCH_BEFORE_REQUEST)
    async def screen_search(request: SearchBeforeRequest) -> HookResponse:
        if "secret" in request.payload.query:
            return HookResponse.block("mentions a secret", categories=["confidential"])
        return HookResponse.allow()

    app = service.app()   # uvicorn my_hook:app

The proxy's hook URL is then ``https://<host>/hooks``.
"""

import inspect
import secrets
from collections.abc import Awaitable, Callable, Mapping
from typing import Annotated, Any, TypeVar

from fastapi import APIRouter, Body, Depends, FastAPI, HTTPException, Request

from unique_search_proxy_core.hooks.contract import (
    parse_contract_id,
    supported_contracts,
)
from unique_search_proxy_core.hooks.events import HookPoint
from unique_search_proxy_core.hooks.models import (
    HookContractInfo,
    HookRequest,
    HookResponse,
)

HookHandler = Callable[[Any], Awaitable[HookResponse]]
"""An async function taking the request of its hook point, returning a decision."""

HandlerT = TypeVar("HandlerT", bound=HookHandler)

Authenticator = Callable[[Mapping[str, str]], Awaitable[bool] | bool]
"""Takes the request headers (lower-case names); returns whether to serve the caller."""

CONTRACT_PATH_SUFFIX = "/contract"

UNSUPPORTED_CONTRACT_STATUS = 409
"""Status a hook service answers when it does not implement the sent contract."""


def _contract_ids() -> list[str]:
    return [contract.id for contract in supported_contracts().values()]


def _is_supported(contract_version: object) -> bool:
    try:
        version, _revision = parse_contract_id(str(contract_version))
    except ValueError:
        return False
    # The revision is not compared: revisions of one version are compatible.
    return version in supported_contracts()


async def _require_supported_contract(request: Request) -> None:
    """Reject a contract this service does not implement.

    Runs as a dependency, so it is checked before the body is validated and a
    newer contract is reported as such instead of as a list of field errors.
    """
    try:
        body = await request.json()
    except ValueError:
        return
    sent = body.get("contractVersion") if isinstance(body, dict) else None
    if not _is_supported(sent):
        raise HTTPException(
            status_code=UNSUPPORTED_CONTRACT_STATUS,
            detail={
                "code": "UNSUPPORTED_CONTRACT_VERSION",
                "message": f"Contract {sent!r} is not implemented by this service",
                "supported": _contract_ids(),
            },
        )


def _api_key_authenticator(api_key: str, header: str | None) -> Authenticator:
    """Accept requests carrying ``api_key`` as a bearer token, or raw in ``header``."""
    header_name = (header or "authorization").lower()
    expected = api_key if header else f"Bearer {api_key}"

    def authenticate(headers: Mapping[str, str]) -> bool:
        sent = headers.get(header_name, "")
        return secrets.compare_digest(sent.encode(), expected.encode())

    return authenticate


def _resolve_authenticator(
    *,
    api_key: str | None,
    api_key_header: str | None,
    authenticate: Authenticator | None,
) -> Authenticator | None:
    if authenticate is not None and api_key is not None:
        msg = "Pass either api_key or authenticate, not both"
        raise ValueError(msg)
    if api_key is not None:
        return _api_key_authenticator(api_key, api_key_header)
    return authenticate


def create_hook_router(
    handlers: Mapping[HookPoint, HookHandler],
    *,
    path: str = "/hooks",
    api_key: str | None = None,
    api_key_header: str | None = None,
    authenticate: Authenticator | None = None,
) -> APIRouter:
    """Return a router that serves ``handlers`` in the hook wire format.

    ``POST {path}`` receives every hook request and calls the handler registered
    for its hook point. ``GET {path}/contract`` tells the proxy which contracts
    the service implements. See ``HookService`` for the authentication options.
    """
    authenticator = _resolve_authenticator(
        api_key=api_key,
        api_key_header=api_key_header,
        authenticate=authenticate,
    )

    async def require_authentication(request: Request) -> None:
        if authenticator is None:
            return
        allowed = authenticator(request.headers)
        if inspect.isawaitable(allowed):
            allowed = await allowed
        if not allowed:
            raise HTTPException(status_code=401, detail="Missing or wrong credentials")

    router = APIRouter(tags=["hooks"], dependencies=[Depends(require_authentication)])

    @router.post(
        path,
        summary="Decide on one hook request",
        dependencies=[Depends(_require_supported_contract)],
    )
    async def handle_hook(
        hook_request: Annotated[HookRequest, Body(discriminator="event")],
    ) -> HookResponse:
        handler = handlers.get(HookPoint(hook_request.event))
        if handler is None:
            raise HTTPException(
                status_code=404,
                detail=f"No handler for hook point {hook_request.event.value!r}",
            )
        return await handler(hook_request)

    @router.get(
        path + CONTRACT_PATH_SUFFIX,
        summary="Contracts and hook points this service implements",
    )
    async def contract() -> HookContractInfo:
        return HookContractInfo(
            contracts=_contract_ids(),
            hook_points=[point.value for point in handlers],
        )

    return router


class HookService:
    """A hook service: register one handler per hook point, then serve it.

    ``app()`` returns a complete FastAPI application (hook routes plus
    ``GET /health`` for probes). Use ``router()`` instead to mount the hook
    routes in an application you already have.

    Who may call the hook routes, matching the proxy's ``auth`` setting for the
    service:

    - nothing passed: anyone who can reach the service (proxy ``auth.type: none``).
    - ``api_key``: callers sending it as ``Authorization: Bearer <key>``, or raw
      in ``api_key_header`` when given (proxy ``auth.type: apiKey``).
    - ``authenticate``: a function taking the request headers and returning
      whether the caller is allowed, sync or async. Use it to verify the signed
      token the proxy sends with workload identity.
    """

    def __init__(
        self,
        *,
        path: str = "/hooks",
        api_key: str | None = None,
        api_key_header: str | None = None,
        authenticate: Authenticator | None = None,
    ) -> None:
        self._path = path
        self._authenticator = _resolve_authenticator(
            api_key=api_key,
            api_key_header=api_key_header,
            authenticate=authenticate,
        )
        self._handlers: dict[HookPoint, HookHandler] = {}

    @property
    def hook_points(self) -> list[HookPoint]:
        """Hook points that have a handler."""
        return list(self._handlers)

    def on(self, point: HookPoint) -> Callable[[HandlerT], HandlerT]:
        """Register the decorated async function as the handler of ``point``."""

        def register(handler: HandlerT) -> HandlerT:
            if point in self._handlers:
                msg = f"Hook point {point.value!r} already has a handler"
                raise ValueError(msg)
            self._handlers[point] = handler
            return handler

        return register

    def router(self) -> APIRouter:
        """Hook routes for the handlers registered so far."""
        return create_hook_router(
            self._handlers,
            path=self._path,
            authenticate=self._authenticator,
        )

    def app(self, *, title: str = "Search proxy hook") -> FastAPI:
        """A FastAPI application serving the hook routes and ``GET /health``."""
        application = FastAPI(title=title)
        application.include_router(self.router())

        @application.get("/health", tags=["health"])
        async def health() -> dict[str, str]:
            return {"status": "ok"}

        return application


__all__ = [
    "Authenticator",
    "CONTRACT_PATH_SUFFIX",
    "UNSUPPORTED_CONTRACT_STATUS",
    "HookHandler",
    "HookService",
    "create_hook_router",
]
