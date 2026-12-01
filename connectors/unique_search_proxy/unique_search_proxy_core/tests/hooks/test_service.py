"""Tests for the FastAPI hook-service kit and the conformance check."""

from __future__ import annotations

from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from unique_search_proxy_core.hooks import HookPoint, HookResponse, SearchBeforeRequest
from unique_search_proxy_core.hooks.conformance import (
    check_hook_service,
    sample_requests,
)
from unique_search_proxy_core.hooks.contract import (
    current_contract,
    supported_contracts,
)
from unique_search_proxy_core.hooks.service import (
    UNSUPPORTED_CONTRACT_STATUS,
    HookHandler,
    HookService,
    create_hook_router,
)

pytestmark = pytest.mark.ai

_URL = "http://hook.test/hooks"
_SUPPORTED_IDS = [contract.id for contract in supported_contracts().values()]


async def _screen_search(request: SearchBeforeRequest) -> HookResponse:
    if "secret" in request.payload.query:
        return HookResponse.block("mentions a secret", categories=["confidential"])
    return HookResponse.allow()


async def _allow(_request: Any) -> HookResponse:
    return HookResponse.allow()


def _client(
    handlers: dict[HookPoint, HookHandler] | None = None,
    **router_kwargs: Any,
) -> httpx.AsyncClient:
    app = FastAPI()
    app.include_router(
        create_hook_router(
            handlers or {HookPoint.SEARCH_BEFORE_REQUEST: _screen_search},
            **router_kwargs,
        ),
    )
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app))


def _search_body(query: str = "hello", **overrides: Any) -> dict[str, Any]:
    body = sample_requests([HookPoint.SEARCH_BEFORE_REQUEST])[
        HookPoint.SEARCH_BEFORE_REQUEST
    ]
    body["payload"]["query"] = query
    return {**body, **overrides}


async def test_handler_receives_typed_request_and_its_decision_is_returned() -> None:
    async with _client() as client:
        allowed = await client.post(_URL, json=_search_body("hello"))
        blocked = await client.post(_URL, json=_search_body("a secret plan"))

    assert allowed.json() == {
        "action": "allow",
        "reason": None,
        "categories": [],
        "metadata": {},
    }
    assert blocked.json()["action"] == "block"
    assert blocked.json()["categories"] == ["confidential"]


async def test_unknown_request_fields_are_ignored() -> None:
    async with _client() as client:
        response = await client.post(_URL, json=_search_body(addedLater={"x": 1}))

    assert response.status_code == 200


async def test_other_revision_of_a_supported_version_is_accepted() -> None:
    newer = f"{current_contract().version}.{current_contract().revision + 5}"

    async with _client() as client:
        response = await client.post(_URL, json=_search_body(contractVersion=newer))

    assert response.status_code == 200


async def test_contract_version_is_read_by_field_name_as_validation_does() -> None:
    body = _search_body()
    body["contract_version"] = body.pop("contractVersion")

    async with _client() as client:
        supported = await client.post(_URL, json=body)
        unsupported = await client.post(_URL, json={**body, "contract_version": "99.1"})

    assert supported.status_code == 200
    assert unsupported.status_code == UNSUPPORTED_CONTRACT_STATUS


@pytest.mark.parametrize("contract_version", ["99.1", "latest", None])
async def test_unsupported_contract_is_refused_before_validation(
    contract_version: str | None,
) -> None:
    body = {"contractVersion": contract_version, "event": "something.new"}

    async with _client() as client:
        response = await client.post(_URL, json=body)

    assert response.status_code == UNSUPPORTED_CONTRACT_STATUS
    detail = response.json()["detail"]
    assert detail["code"] == "UNSUPPORTED_CONTRACT_VERSION"
    assert detail["supported"] == _SUPPORTED_IDS


async def test_invalid_body_is_a_422() -> None:
    body = _search_body()
    del body["payload"]["query"]

    async with _client() as client:
        response = await client.post(_URL, json=body)

    assert response.status_code == 422


async def test_hook_point_without_handler_is_a_404() -> None:
    body = sample_requests([HookPoint.CRAWL_BEFORE_REQUEST])[
        HookPoint.CRAWL_BEFORE_REQUEST
    ]

    async with _client() as client:
        response = await client.post(_URL, json=body)

    assert response.status_code == 404


async def test_contract_route_lists_contracts_and_handled_hook_points() -> None:
    async with _client() as client:
        response = await client.get(f"{_URL}/contract")

    assert response.json() == {
        "contracts": _SUPPORTED_IDS,
        "hookPoints": ["search.before_request"],
    }


async def test_api_key_is_required_on_both_routes_when_set() -> None:
    async with _client(api_key="s3cret") as client:
        missing = await client.post(_URL, json=_search_body())
        wrong = await client.get(
            f"{_URL}/contract",
            headers={"Authorization": "Bearer nope"},
        )
        right = await client.post(
            _URL,
            json=_search_body(),
            headers={"Authorization": "Bearer s3cret"},
        )

    assert (missing.status_code, wrong.status_code, right.status_code) == (
        401,
        401,
        200,
    )


async def test_request_schema_is_in_the_service_openapi_document() -> None:
    app = FastAPI()
    app.include_router(create_hook_router({HookPoint.SEARCH_BEFORE_REQUEST: _allow}))

    schemas = app.openapi()["components"]["schemas"]

    assert {"SearchBeforeRequest", "CrawlBeforeRequest", "HookResponse"} <= set(
        schemas,
    )


class TestConformance:
    async def test_service_handling_every_hook_point_conforms(self) -> None:
        async with _client({point: _allow for point in HookPoint}) as client:
            problems = await check_hook_service(_URL, http_client=client)

        assert problems == []

    async def test_only_listed_hook_points_are_checked(self) -> None:
        async with _client() as client:
            problems = await check_hook_service(
                _URL,
                hook_points=[HookPoint.SEARCH_BEFORE_REQUEST],
                http_client=client,
            )

        assert problems == []

    async def test_unhandled_hook_point_is_reported(self) -> None:
        async with _client() as client:
            problems = await check_hook_service(_URL, http_client=client)

        assert problems == [
            "agent_search.before_request: answered HTTP 404",
            "crawl.before_request: answered HTTP 404",
        ]

    async def test_answer_that_is_not_a_decision_is_reported(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            if request.method == "GET":
                return httpx.Response(200, json={"contracts": ["7.1"]})
            return httpx.Response(200, json={"verdict": "fine"})

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler),
        ) as client:
            problems = await check_hook_service(
                _URL,
                hook_points=[HookPoint.SEARCH_BEFORE_REQUEST],
                http_client=client,
            )

        assert len(problems) == 2
        assert problems[0].startswith(
            "search.before_request: answer is not a decision",
        )
        assert problems[1] == (
            f"contract: version {current_contract().version} is not among ['7.1']"
        )


class TestHookService:
    def _service(self, **kwargs: Any) -> HookService:
        service = HookService(**kwargs)

        @service.on(HookPoint.SEARCH_BEFORE_REQUEST)
        async def screen(request: SearchBeforeRequest) -> HookResponse:
            return await _screen_search(request)

        return service

    async def test_app_serves_decorated_handlers_contract_and_health(self) -> None:
        service = self._service()
        transport = httpx.ASGITransport(app=service.app())

        async with httpx.AsyncClient(transport=transport) as client:
            blocked = await client.post(_URL, json=_search_body("a secret plan"))
            contract = await client.get(f"{_URL}/contract")
            health = await client.get("http://hook.test/health")
            problems = await check_hook_service(
                _URL,
                hook_points=service.hook_points,
                http_client=client,
            )

        assert blocked.json()["action"] == "block"
        assert contract.json()["hookPoints"] == ["search.before_request"]
        assert health.json() == {"status": "ok"}
        assert problems == []

    async def test_api_key_protects_hook_routes_but_not_health(self) -> None:
        transport = httpx.ASGITransport(app=self._service(api_key="s3cret").app())

        async with httpx.AsyncClient(transport=transport) as client:
            hook = await client.post(_URL, json=_search_body())
            health = await client.get("http://hook.test/health")

        assert (hook.status_code, health.status_code) == (401, 200)

    def test_a_hook_point_takes_one_handler(self) -> None:
        service = self._service()

        with pytest.raises(ValueError, match="already has a handler"):
            service.on(HookPoint.SEARCH_BEFORE_REQUEST)(_allow)

    def test_decorator_returns_the_handler_unchanged(self) -> None:
        service = HookService()

        assert service.on(HookPoint.CRAWL_BEFORE_REQUEST)(_allow) is _allow

    async def test_api_key_can_be_expected_raw_in_a_custom_header(self) -> None:
        service = self._service(api_key="s3cret", api_key_header="X-Api-Key")
        transport = httpx.ASGITransport(app=service.app())

        async with httpx.AsyncClient(transport=transport) as client:
            bearer = await client.post(
                _URL,
                json=_search_body(),
                headers={"Authorization": "Bearer s3cret"},
            )
            custom = await client.post(
                _URL,
                json=_search_body(),
                headers={"X-Api-Key": "s3cret"},
            )
            problems = await check_hook_service(
                _URL,
                hook_points=service.hook_points,
                headers={"X-Api-Key": "s3cret"},
                http_client=client,
            )

        assert (bearer.status_code, custom.status_code) == (401, 200)
        assert problems == []

    @pytest.mark.parametrize("is_async", [False, True])
    async def test_authenticate_function_decides_who_is_served(
        self,
        is_async: bool,
    ) -> None:
        def allowed(headers: Any) -> bool:
            return headers.get("authorization") == "Bearer signed-token"

        async def allowed_async(headers: Any) -> bool:
            return allowed(headers)

        service = self._service(authenticate=allowed_async if is_async else allowed)
        transport = httpx.ASGITransport(app=service.app())

        async with httpx.AsyncClient(transport=transport) as client:
            refused = await client.post(_URL, json=_search_body())
            served = await client.post(
                _URL,
                json=_search_body(),
                headers={"Authorization": "Bearer signed-token"},
            )

        assert (refused.status_code, served.status_code) == (401, 200)

    def test_api_key_and_authenticate_cannot_be_combined(self) -> None:
        with pytest.raises(ValueError, match="either api_key or authenticate"):
            HookService(api_key="k", authenticate=lambda _headers: True)

    @pytest.mark.parametrize("api_key", ["", "   "])
    @pytest.mark.parametrize("header", [None, "X-Api-Key"])
    def test_empty_api_key_is_refused_instead_of_opening_the_service(
        self,
        api_key: str,
        header: str | None,
    ) -> None:
        """An empty key in a custom header would match a request with no key."""
        with pytest.raises(ValueError, match="api_key must not be empty"):
            HookService(api_key=api_key, api_key_header=header)

    def test_api_key_header_needs_an_api_key(self) -> None:
        with pytest.raises(ValueError, match="api_key_header needs an api_key"):
            HookService(api_key_header="X-Api-Key")


class TestConformanceTransportErrors:
    async def test_unreachable_service_is_reported_per_request(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            if "agent_search" in request.content.decode():
                raise httpx.ConnectTimeout("slow", request=request)
            if request.method == "GET":
                raise httpx.ConnectError("down", request=request)
            return httpx.Response(200, json={"action": "allow"})

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler),
        ) as client:
            problems = await check_hook_service(_URL, http_client=client)

        assert problems == [
            "agent_search.before_request: no answer (ConnectTimeout)",
            "contract: no answer (ConnectError)",
        ]
