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
    if api_key is not None and not api_key.strip():
        # An empty key would match a request that sends no key at all.
        msg = "api_key must not be empty; pass None to serve without authentication"
        raise ValueError(msg)
    if api_key_header is not None and api_key is None:
        msg = "api_key_header needs an api_key"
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
    the service implements.

    Args:
        handlers (Mapping[HookPoint, HookHandler]): One async handler per hook
            point the service handles.
        path (str): Path of the hook route.
        api_key (str | None): Key callers must send, as a bearer token or in
            ``api_key_header``.
        api_key_header (str | None): Header the key is expected in, as is.
        authenticate (Authenticator | None): Function deciding from the request
            headers whether to serve the caller.

    Returns:
        (APIRouter): The router with the hook and contract routes.

    Raises:
        ValueError: ``api_key`` is empty, is combined with ``authenticate``, or
            ``api_key_header`` is given without a key.
    """
    authenticator = _resolve_authenticator(
        api_key=api_key,
        api_key_header=api_key_header,
        authenticate=authenticate,
    )
    # Read once: the snapshots ship with the package and do not change at runtime.
    contracts = supported_contracts()
    contract_ids = [contract.id for contract in contracts.values()]

    def is_supported(contract_version: object) -> bool:
        try:
            version, _revision = parse_contract_id(str(contract_version))
        except ValueError:
            return False
        # The revision is not compared: revisions of one version are compatible.
        return version in contracts

    async def require_supported_contract(request: Request) -> None:
        """Reject a contract this service does not implement.

        Runs as a dependency, so it is checked before the body is validated and
        a newer contract is reported as such instead of as a list of field errors.
        """
        try:
            body = await request.json()
        except ValueError:
            return
        # Validation accepts the field by alias and by name; so does this check.
        sent = (
            body.get("contractVersion", body.get("contract_version"))
            if isinstance(body, dict)
            else None
        )
        if not is_supported(sent):
            raise HTTPException(
                status_code=UNSUPPORTED_CONTRACT_STATUS,
                detail={
                    "code": "UNSUPPORTED_CONTRACT_VERSION",
                    "message": f"Contract {sent!r} is not implemented by this service",
                    "supported": contract_ids,
                },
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
        dependencies=[Depends(require_supported_contract)],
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
            contracts=contract_ids,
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
        """Create a service with no handlers yet.

        Args:
            path (str): Path of the hook route.
            api_key (str | None): Key callers must send, as a bearer token or in
                ``api_key_header``.
            api_key_header (str | None): Header the key is expected in, as is.
            authenticate (Authenticator | None): Function deciding from the
                request headers whether to serve the caller.

        Raises:
            ValueError: ``api_key`` is empty, is combined with ``authenticate``,
                or ``api_key_header`` is given without a key.
        """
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
        """Register the decorated async function as the handler of a hook point.

        Args:
            point (HookPoint): The hook point the function decides on.

        Returns:
            (Callable[[HandlerT], HandlerT]): A decorator that registers the
                function and returns it unchanged.

        Raises:
            ValueError: ``point`` already has a handler; raised when decorating.
        """

        def register(handler: HandlerT) -> HandlerT:
            if point in self._handlers:
                msg = f"Hook point {point.value!r} already has a handler"
                raise ValueError(msg)
            self._handlers[point] = handler
            return handler

        return register

    def router(self) -> APIRouter:
        """Build the hook routes for the handlers registered so far.

        Returns:
            (APIRouter): The hook and contract routes, to mount in an application.
        """
        return create_hook_router(
            self._handlers,
            path=self._path,
            authenticate=self._authenticator,
        )

    def app(self, *, title: str = "Search proxy hook") -> FastAPI:
        """Build a complete application for the handlers registered so far.

        Args:
            title (str): Title of the application, shown in its API docs.

        Returns:
            (FastAPI): An application serving the hook routes and an
                unauthenticated ``GET /health``.
        """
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
