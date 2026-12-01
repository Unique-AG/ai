"""Hooks: settings, authentication, remote hook, registry, staged runner, routes."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import Generator
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from unique_search_proxy_core.context import RequestContext
from unique_search_proxy_core.hooks import (
    HookBlockedError,
    HookPoint,
    HookRequest,
    HookResponse,
    HookUnavailableError,
    SearchBeforeRequest,
)
from unique_search_proxy_core.hooks.contract import current_contract
from unique_search_proxy_core.hooks.errors import (
    HookContractMismatchError,
    HookInvalidResponseError,
    HookTimeoutError,
)
from unique_search_proxy_core.hooks.models import (
    CrawlHookPayload,
    HookContractInfo,
    SearchHookPayload,
    build_hook_request,
)
from unique_search_proxy_core.hooks.service import HookService
from unique_search_proxy_core.schema import (
    ProxyErrorCode,
    SearchEngineRaw,
    WebSearchResult,
    WebSearchResults,
)
from unique_toolkit.monitoring.registry import REGISTRY

from unique_search_proxy_client.web.app import create_app
from unique_search_proxy_client.web.hooks import (
    HookRegistration,
    HookRegistry,
    HookRunner,
    build_hook_registry,
    in_process_hook,
)
from unique_search_proxy_client.web.hooks.auth import (
    ApiKeyAuth,
    NoAuth,
    TokenAuth,
    build_authenticator,
)
from unique_search_proxy_client.web.hooks.contract_check import verify_hook_contracts
from unique_search_proxy_client.web.hooks.http_hook import HttpHook
from unique_search_proxy_client.web.hooks.registry import HookConfigurationError
from unique_search_proxy_client.web.settings.hooks import (
    HookServiceSettings,
    HooksSettings,
    api_key_env_var,
    get_hooks_settings,
)

pytestmark = pytest.mark.ai

_HOOK_URL = "https://guard.example.com/hooks"
_CONTEXT = RequestContext(company_id="1", user_id="2", chat_id="chat-1")
_SEARCH = HookPoint.SEARCH_BEFORE_REQUEST
_CRAWL = HookPoint.CRAWL_BEFORE_REQUEST
_PAYLOAD = SearchHookPayload(query="very secret query", engine="google")
_SEARCH_BODY = {"engine": "google", "query": "very secret query", "fetchSize": 1}


@pytest.fixture(autouse=True)
def propagate_app_logs(monkeypatch: pytest.MonkeyPatch) -> None:
    """Let caplog see the application's log records."""
    monkeypatch.setattr(
        logging.getLogger("unique_search_proxy_client"), "propagate", True
    )


def _service(**overrides: Any) -> HookServiceSettings:
    return HookServiceSettings.model_validate(
        {
            "api_url": _HOOK_URL,
            "contract": current_contract().id,
            "auth": {"type": "none"},
            "hook_points": [_SEARCH],
            **overrides,
        },
    )


def _hooks(
    services: dict[str, HookServiceSettings] | None = None,
    *,
    require: list[HookPoint] | None = None,
) -> HooksSettings:
    return HooksSettings(require=require or [], services=services or {})


def _http_hook(
    handler: Any,
    *,
    authenticator: Any = None,
    **settings_overrides: Any,
) -> HttpHook:
    return HttpHook(
        "guard",
        _service(**settings_overrides),
        authenticator=authenticator,
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )


def _request() -> HookRequest:
    return build_hook_request(
        _SEARCH,
        _PAYLOAD,
        context=_CONTEXT,
        contract_version=current_contract().id,
    )


class _StubHook:
    """Hook that returns a fixed response or raises a fixed error, after a delay."""

    def __init__(
        self,
        name: str,
        outcome: HookResponse | BaseException | None = None,
        *,
        delay: float = 0.0,
        events: list[str] | None = None,
    ) -> None:
        self.name = name
        self._outcome = outcome or HookResponse.allow()
        self._delay = delay
        self._events = events if events is not None else []
        self.requests: list[HookRequest] = []

    async def handle(self, request: HookRequest) -> HookResponse:
        self.requests.append(request)
        self._events.append(f"{self.name}:start")
        try:
            await asyncio.sleep(self._delay)
        except asyncio.CancelledError:
            self._events.append(f"{self.name}:cancelled")
            raise
        self._events.append(f"{self.name}:end")
        if isinstance(self._outcome, BaseException):
            raise self._outcome
        return self._outcome


def _registration(hook: Any, **overrides: Any) -> HookRegistration:
    return HookRegistration(
        hook=hook,
        **{"hook_points": frozenset({_SEARCH}), **overrides},
    )


def _runner(*registrations: HookRegistration) -> HookRunner:
    return HookRunner(HookRegistry(registrations))


def _runs(hook: str, outcome: str) -> float:
    return (
        REGISTRY.get_sample_value(
            "unique_search_proxy_hook_runs_total",
            {"hook": hook, "hook_point": _SEARCH.value, "outcome": outcome},
        )
        or 0.0
    )


class TestHooksSettings:
    def test_services_and_require_load_from_json_env_vars(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setenv("HOOKS_REQUIRE", '["search.before_request"]')
        monkeypatch.setenv(
            "HOOKS_SERVICES",
            json.dumps(
                {
                    "crawl-policy": {
                        "apiUrl": "https://policy.example.com/hooks",
                        "contract": "1.1",
                        "auth": {"type": "apiKey", "header": "X-Api-Key"},
                        "hookPoints": ["crawl.before_request"],
                        "stage": 2,
                        "timeoutSeconds": 1.5,
                    },
                },
            ),
        )

        settings = get_hooks_settings()

        service = settings.services["crawl-policy"]
        assert settings.require == [_SEARCH]
        assert service.api_url == "https://policy.example.com/hooks"
        assert service.hook_points == [_CRAWL]
        assert (service.stage, service.timeout_seconds) == (2, 1.5)
        assert service.auth.type == "apiKey"
        assert service.auth.header == "X-Api-Key"
        assert (service.enabled, service.verify_contract) == (True, True)

    def test_no_hooks_by_default(self) -> None:
        settings = get_hooks_settings()

        assert settings.require == []
        assert settings.services == {}

    @pytest.mark.parametrize(
        ("overrides", "expected"),
        [
            ({"auth": None}, "auth"),
            ({"auth": {"type": "basic"}}, "auth"),
            ({"auth": {"type": "azureWorkloadIdentity"}}, "scope"),
            ({"auth": {"type": "gcpWorkloadIdentity"}}, "audience"),
            ({"hook_points": []}, "hook_points"),
            ({"hook_points": ["search.after_response"]}, "hook_points"),
            ({"onFailure": "allow"}, "onFailure"),
            ({"stage": 0}, "stage"),
        ],
    )
    def test_incomplete_or_unknown_service_settings_are_rejected(
        self,
        overrides: dict[str, Any],
        expected: str,
    ) -> None:
        with pytest.raises(ValidationError, match=expected):
            _service(**overrides)

    @pytest.mark.parametrize(
        "api_url",
        [
            "guard.example.com/hooks",
            "ftp://guard.example.com",
            "http://",
            "http://host:abc/hooks",
        ],
    )
    def test_api_url_must_be_an_http_url_with_a_host(self, api_url: str) -> None:
        with pytest.raises(ValidationError, match="apiUrl"):
            _service(api_url=api_url)

    @pytest.mark.parametrize(
        "api_url",
        [
            "http://user:secret@guard.example.com/hooks",
            "https://user:secret@guard.example.com/hooks",
            "https://token@guard.example.com/hooks",
        ],
    )
    @pytest.mark.parametrize("allow_insecure_http", [False, True])
    def test_api_url_must_not_carry_credentials(
        self,
        api_url: str,
        allow_insecure_http: bool,
    ) -> None:
        """httpx would send them as Basic auth, past the auth setting and https rule."""
        with pytest.raises(ValidationError, match="must not contain credentials"):
            _service(api_url=api_url, allow_insecure_http=allow_insecure_http)

    def test_api_url_scheme_is_not_case_sensitive(self) -> None:
        assert _service(api_url="HTTPS://guard.example.com/hooks").api_url

    @pytest.mark.parametrize(
        "auth",
        [
            {"type": "apiKey"},
            {"type": "azureWorkloadIdentity", "scope": "api://x/.default"},
            {"type": "gcpWorkloadIdentity", "audience": "https://x"},
        ],
    )
    def test_credentials_are_not_sent_over_http_unless_the_service_opts_in(
        self,
        auth: dict[str, str],
    ) -> None:
        url = "http://guard.internal:8080/hooks"

        with pytest.raises(ValidationError, match="must use https"):
            _service(api_url=url, auth=auth)

        assert _service(api_url=url, auth=auth, allow_insecure_http=True).api_url == url
        assert _service(api_url=url, auth={"type": "none"}).api_url == url

    def test_api_key_env_var_is_derived_from_the_service_name(self) -> None:
        assert api_key_env_var("guard") == "HOOKS_API_KEY_GUARD"
        assert api_key_env_var("crawl-policy") == "HOOKS_API_KEY_CRAWL_POLICY"


class TestAuthenticators:
    async def test_no_auth_sends_no_credentials(self) -> None:
        assert await NoAuth().headers() == {}

    async def test_api_key_is_a_bearer_token_or_raw_in_a_custom_header(self) -> None:
        assert await ApiKeyAuth("s3cret").headers() == {
            "Authorization": "Bearer s3cret",
        }
        assert await ApiKeyAuth("s3cret", header="X-Api-Key").headers() == {
            "X-Api-Key": "s3cret",
        }

    async def test_token_is_fetched_once_and_reused_until_near_expiry(self) -> None:
        tokens = iter([("first", time.time() + 3600), ("second", time.time() + 3600)])
        calls = 0

        async def fetch() -> tuple[str, float]:
            nonlocal calls
            calls += 1
            return next(tokens)

        auth = TokenAuth(fetch, platform="Azure")

        assert await auth.headers() == {"Authorization": "Bearer first"}
        assert await auth.headers() == {"Authorization": "Bearer first"}
        assert calls == 1

    async def test_token_about_to_expire_is_renewed(self) -> None:
        tokens = iter([("old", time.time() + 5), ("new", time.time() + 3600)])

        async def fetch() -> tuple[str, float]:
            return next(tokens)

        auth = TokenAuth(fetch, platform="Google")

        assert await auth.headers() == {"Authorization": "Bearer old"}
        assert await auth.headers() == {"Authorization": "Bearer new"}

    async def test_token_that_cannot_be_fetched_is_a_missing_decision(self) -> None:
        async def fetch() -> tuple[str, float]:
            raise RuntimeError("tenant 1234 said no")

        with pytest.raises(HookUnavailableError) as excinfo:
            await TokenAuth(fetch, platform="Azure").headers()

        assert "the Azure token" in excinfo.value.message
        assert "1234" not in excinfo.value.message

    async def test_closing_the_hook_closes_its_token_source(self) -> None:
        closed: list[bool] = []

        class Fetcher:
            async def __call__(self) -> tuple[str, float]:
                return "t", time.time() + 3600

            async def aclose(self) -> None:
                closed.append(True)

        hook = _http_hook(
            lambda _request: httpx.Response(200, json={"action": "allow"}),
            authenticator=TokenAuth(Fetcher(), platform="Azure"),
        )
        await hook.handle(_request())

        await hook.aclose()

        assert closed == [True]

    def test_build_authenticator_by_type(self) -> None:
        environ = {"HOOKS_API_KEY_GUARD": "s3cret"}

        def build(auth: dict[str, Any]) -> Any:
            return build_authenticator(
                "guard",
                _service(auth=auth).auth,
                environ=environ,
            )

        assert isinstance(build({"type": "none"}), NoAuth)
        assert isinstance(build({"type": "apiKey"}), ApiKeyAuth)
        assert isinstance(
            build({"type": "azureWorkloadIdentity", "scope": "api://x/.default"}),
            TokenAuth,
        )
        assert isinstance(
            build({"type": "gcpWorkloadIdentity", "audience": "https://x"}),
            TokenAuth,
        )

    @pytest.mark.parametrize("environ", [{}, {"HOOKS_API_KEY_GUARD": "  "}])
    def test_api_key_auth_needs_its_env_var(self, environ: dict[str, str]) -> None:
        with pytest.raises(ValueError, match="HOOKS_API_KEY_GUARD is not set"):
            build_authenticator(
                "guard",
                _service(auth={"type": "apiKey"}).auth,
                environ=environ,
            )


class TestHttpHook:
    async def test_posts_the_wire_request_and_returns_the_decision(self) -> None:
        seen: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(request)
            return httpx.Response(200, json={"action": "allow"})

        response = await _http_hook(handler).handle(_request())

        assert response.allowed is True
        assert str(seen[0].url) == _HOOK_URL
        assert json.loads(seen[0].content) == {
            "contractVersion": current_contract().id,
            "event": "search.before_request",
            "context": {"companyId": "1", "userId": "2", "chatId": "chat-1"},
            "payload": {"query": "very secret query", "engine": "google"},
        }
        assert "authorization" not in seen[0].headers

    async def test_sends_the_authenticator_headers_on_every_call(self) -> None:
        seen: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(request)
            if request.method == "GET":
                return httpx.Response(200, json={"contracts": ["1.1"]})
            return httpx.Response(200, json={"action": "allow"})

        hook = _http_hook(handler, authenticator=ApiKeyAuth("s3cret"))
        await hook.handle(_request())
        await hook.fetch_contract_info()

        assert [r.headers["authorization"] for r in seen] == ["Bearer s3cret"] * 2

    async def test_failing_authenticator_is_a_missing_decision(self) -> None:
        async def fetch() -> tuple[str, float]:
            raise RuntimeError("no identity")

        hook = _http_hook(
            lambda _request: httpx.Response(200, json={"action": "allow"}),
            authenticator=TokenAuth(fetch, platform="Azure"),
        )

        with pytest.raises(HookUnavailableError):
            await hook.handle(_request())

    async def test_block_keeps_reason_and_categories(self) -> None:
        body = {"action": "block", "reason": "pii", "categories": ["pii"], "new": 1}

        response = await _http_hook(
            lambda _request: httpx.Response(200, json=body),
        ).handle(_request())

        assert response.allowed is False
        assert response.reason == "pii"
        assert response.categories == ["pii"]

    async def test_timeout_raises_timeout_error(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ReadTimeout("slow", request=request)

        with pytest.raises(HookTimeoutError):
            await _http_hook(handler).handle(_request())

    async def test_connection_failure_raises_unavailable_without_url(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError(f"cannot reach {_HOOK_URL}", request=request)

        with pytest.raises(HookUnavailableError) as excinfo:
            await _http_hook(handler).handle(_request())

        assert "guard.example.com" not in excinfo.value.message

    async def test_unsupported_contract_status_raises_contract_mismatch(self) -> None:
        with pytest.raises(HookContractMismatchError):
            await _http_hook(lambda _request: httpx.Response(409)).handle(_request())

    @pytest.mark.parametrize(
        "response",
        [
            httpx.Response(500, json={"action": "allow"}),
            httpx.Response(200, text="not json"),
            httpx.Response(200, json={"allowed": True}),
            httpx.Response(200, json={"action": "rewrite"}),
            httpx.Response(200, json=["allow"]),
        ],
        ids=["error-status", "not-json", "no-action", "unknown-action", "not-object"],
    )
    async def test_unusable_response_is_never_read_as_allow(
        self,
        response: httpx.Response,
    ) -> None:
        with pytest.raises(HookInvalidResponseError):
            await _http_hook(lambda _request: response).handle(_request())

    async def test_nothing_the_service_answers_is_logged(
        self,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        body = {
            "action": "block",
            "reason": "mentions ACME Holding",
            "categories": ["confidential"],
            "metadata": {"matched": "ACME Holding"},
        }

        with caplog.at_level(logging.DEBUG):
            await _http_hook(lambda _request: httpx.Response(200, json=body)).handle(
                _request(),
            )
            with pytest.raises(HookInvalidResponseError):
                await _http_hook(
                    lambda _request: httpx.Response(500, text="ACME Holding failed"),
                ).handle(_request())

        assert "ACME" not in caplog.text

    async def test_fetch_contract_info_reads_the_contract_route(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            assert str(request.url) == f"{_HOOK_URL}/contract"
            return httpx.Response(200, json={"contracts": ["1.4"]})

        info = await _http_hook(handler).fetch_contract_info()

        assert info.contracts == ["1.4"]

    async def test_round_trip_with_a_service_built_on_the_hook_kit(self) -> None:
        service = HookService(api_key="s3cret", api_key_header="X-Api-Key")

        @service.on(_SEARCH)
        async def screen(request: SearchBeforeRequest) -> HookResponse:
            if "secret" in request.payload.query:
                return HookResponse.block("secret", categories=["confidential"])
            return HookResponse.allow()

        def hook(authenticator: Any) -> HttpHook:
            return HttpHook(
                "guard",
                _service(),
                authenticator=authenticator,
                http_client=httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=service.app()),
                ),
            )

        authenticated = hook(ApiKeyAuth("s3cret", header="X-Api-Key"))
        response = await authenticated.handle(_request())
        info = await authenticated.fetch_contract_info()

        assert response.allowed is False
        assert response.categories == ["confidential"]
        assert info.contracts == [current_contract().id]
        with pytest.raises(HookInvalidResponseError, match="HTTP 401"):
            await hook(NoAuth()).handle(_request())


class TestBuildHookRegistry:
    def test_no_services_and_nothing_required_is_an_empty_registry(self) -> None:
        assert build_hook_registry(_hooks()).registrations == ()

    async def test_service_becomes_an_http_hook_registration(self) -> None:
        registry = build_hook_registry(
            _hooks({"guard": _service(stage=2, timeout_seconds=2.0)}),
        )

        [registration] = registry.registrations
        assert isinstance(registration.hook, HttpHook)
        assert registration.hook.name == "guard"
        assert registration.hook_points == frozenset({_SEARCH})
        assert (registration.stage, registration.timeout_seconds) == (2, 2.0)
        assert registration.contract == current_contract().id
        assert registry.for_point(_CRAWL) == ()
        await registry.aclose()

    def test_disabled_service_is_left_out_even_when_incomplete(self) -> None:
        registry = build_hook_registry(
            _hooks({"old": _service(enabled=False, contract="0.1")}),
        )

        assert registry.registrations == ()

    async def test_in_process_hooks_are_registered_with_services(self) -> None:
        local = _StubHook("local")

        registry = build_hook_registry(
            _hooks({"guard": _service()}),
            [in_process_hook(local, at=[_SEARCH])],
        )

        assert [r.hook.name for r in registry.for_point(_SEARCH)] == ["local", "guard"]
        await registry.aclose()

    @pytest.mark.parametrize(
        ("contract", "expected"),
        [
            ("latest", "version.revision"),
            ("1.999", "this release sends"),
            ("99.1", "not supported by this release"),
        ],
    )
    def test_service_must_pin_the_contract_this_release_sends(
        self,
        contract: str,
        expected: str,
    ) -> None:
        with pytest.raises(HookConfigurationError, match=expected) as excinfo:
            build_hook_registry(_hooks({"guard": _service(contract=contract)}))

        assert "hook service 'guard'" in str(excinfo.value)

    def test_api_key_service_needs_its_key(self) -> None:
        settings = _hooks({"guard": _service(auth={"type": "apiKey"})})

        with pytest.raises(HookConfigurationError, match="HOOKS_API_KEY_GUARD"):
            build_hook_registry(settings, environ={})

    async def test_api_key_service_with_its_key_is_registered(self) -> None:
        settings = _hooks({"guard": _service(auth={"type": "apiKey"})})

        registry = build_hook_registry(
            settings,
            environ={"HOOKS_API_KEY_GUARD": "s3cret"},
        )

        assert len(registry.registrations) == 1
        await registry.aclose()

    @pytest.mark.parametrize("name", ["Guard", "pii_scan", "-guard", "a--b"])
    def test_service_name_must_be_lowercase_words(self, name: str) -> None:
        with pytest.raises(HookConfigurationError, match="lowercase words"):
            build_hook_registry(_hooks({name: _service()}))

    @pytest.mark.parametrize(
        "services",
        [
            {},
            {"guard": _service(enabled=False)},
            {"crawl-policy": _service(hook_points=[_CRAWL])},
        ],
        ids=["no-services", "service-disabled", "covers-another-point"],
    )
    def test_required_hook_point_must_be_covered_by_an_enabled_service(
        self,
        services: dict[str, HookServiceSettings],
    ) -> None:
        with pytest.raises(HookConfigurationError) as excinfo:
            build_hook_registry(_hooks(services, require=[_SEARCH]))

        assert (
            "hook point 'search.before_request' is required but no enabled hook "
            "service covers it"
        ) in str(excinfo.value)

    def test_in_process_hooks_do_not_count_as_coverage(self) -> None:
        with pytest.raises(HookConfigurationError, match="is required"):
            build_hook_registry(
                _hooks(require=[_SEARCH]),
                [in_process_hook(_StubHook("local"), at=[_SEARCH])],
            )

    async def test_required_hook_points_covered_by_different_services(self) -> None:
        registry = build_hook_registry(
            _hooks(
                {
                    "guard": _service(),
                    "crawl-policy": _service(hook_points=[_CRAWL]),
                },
                require=[_SEARCH, _CRAWL],
            ),
        )

        assert len(registry.registrations) == 2
        await registry.aclose()

    def test_every_problem_is_reported_at_once(self) -> None:
        settings = _hooks(
            {
                "guard": _service(contract="1.999"),
                "audit": _service(auth={"type": "apiKey"}),
            },
            require=[_CRAWL],
        )

        with pytest.raises(HookConfigurationError) as excinfo:
            build_hook_registry(settings, environ={})

        message = str(excinfo.value)
        assert "hook service 'guard'" in message
        assert "hook service 'audit'" in message
        assert "hook point 'crawl.before_request' is required" in message


class TestHookRunner:
    async def test_no_hooks_for_the_point_is_a_no_op(self) -> None:
        hook = _StubHook("crawl-only")
        runner = _runner(
            _registration(
                hook,
                hook_points=frozenset({HookPoint.CRAWL_BEFORE_REQUEST}),
            ),
        )

        await runner.run(_SEARCH, _PAYLOAD, context=_CONTEXT)

        assert hook.requests == []

    async def test_hook_receives_the_request_in_the_current_contract(self) -> None:
        hook = _StubHook("guard")
        before = _runs("guard", "allowed")

        await _runner(_registration(hook)).run(_SEARCH, _PAYLOAD, context=_CONTEXT)

        [request] = hook.requests
        assert isinstance(request, SearchBeforeRequest)
        assert request.contract_version == current_contract().id
        assert request.payload == _PAYLOAD
        assert request.context.company_id == "1"
        assert _runs("guard", "allowed") == before + 1

    async def test_block_raises_with_hook_name_and_is_counted(self) -> None:
        hook = _StubHook("guard", HookResponse.block("pii", categories=["pii"]))
        before = _runs("guard", "blocked")

        with pytest.raises(HookBlockedError) as excinfo:
            await _runner(_registration(hook)).run(
                _SEARCH,
                _PAYLOAD,
                context=_CONTEXT,
            )

        assert excinfo.value.hook_name == "guard"
        assert excinfo.value.reason == "pii"
        assert excinfo.value.categories == ["pii"]
        assert _runs("guard", "blocked") == before + 1

    async def test_hooks_of_one_stage_run_together(self) -> None:
        events: list[str] = []
        runner = _runner(
            _registration(_StubHook("a", delay=0.02, events=events)),
            _registration(_StubHook("b", delay=0.02, events=events)),
        )

        await runner.run(_SEARCH, _PAYLOAD, context=_CONTEXT)

        assert events[:2] == ["a:start", "b:start"]

    async def test_stages_run_in_ascending_order_whatever_the_registration_order(
        self,
    ) -> None:
        events: list[str] = []
        runner = _runner(
            _registration(_StubHook("late", events=events), stage=3),
            _registration(_StubHook("a", delay=0.02, events=events), stage=2),
            _registration(_StubHook("first", delay=0.01, events=events), stage=1),
            _registration(_StubHook("b", delay=0.01, events=events), stage=2),
        )

        await runner.run(_SEARCH, _PAYLOAD, context=_CONTEXT)

        assert events == [
            "first:start",
            "first:end",
            "a:start",
            "b:start",
            "b:end",
            "a:end",
            "late:start",
            "late:end",
        ]

    async def test_each_hook_gets_its_own_copy_of_the_request(self) -> None:
        """A hook that edits its request must not change what another hook checks."""
        urls = ["https://a.example", "https://restricted.example"]

        class DropsRestrictedUrls(_StubHook):
            async def handle(self, request: HookRequest) -> HookResponse:
                request.payload.urls.remove("https://restricted.example")  # type: ignore[union-attr]
                return await super().handle(request)

        editing = DropsRestrictedUrls("editing")
        same_stage = _StubHook("same-stage", delay=0.01)
        later_stage = _StubHook("later-stage")
        crawl = frozenset({_CRAWL})
        runner = _runner(
            _registration(editing, hook_points=crawl),
            _registration(same_stage, hook_points=crawl),
            _registration(later_stage, hook_points=crawl, stage=2),
        )
        payload = CrawlHookPayload(urls=list(urls), crawler="Basic")

        await runner.run(_CRAWL, payload, context=_CONTEXT)

        assert same_stage.requests[0].payload.urls == urls  # type: ignore[union-attr]
        assert later_stage.requests[0].payload.urls == urls  # type: ignore[union-attr]
        assert payload.urls == urls

    @pytest.mark.parametrize("alone", [True, False])
    async def test_hook_that_is_cancelled_on_its_own_rejects_the_request(
        self,
        alone: bool,
    ) -> None:
        """A cancelled hook gave no decision; an allowing sibling must not carry it."""
        before = _runs("flaky", "failed")
        registrations = [
            _registration(_StubHook("flaky", asyncio.CancelledError())),
        ]
        if not alone:
            registrations.append(_registration(_StubHook("allows", delay=0.01)))

        with pytest.raises(HookUnavailableError, match="cancelled") as excinfo:
            await _runner(*registrations).run(_SEARCH, _PAYLOAD, context=_CONTEXT)

        assert excinfo.value.hook_name == "flaky"
        assert _runs("flaky", "failed") == before + 1

    @pytest.mark.parametrize("alone", [True, False])
    async def test_hook_that_cancels_its_own_task_rejects_only_the_request_decision(
        self,
        alone: bool,
    ) -> None:
        """The hook's task is cancelled, not the request: the caller gets a hook error."""

        class CancelsItself(_StubHook):
            async def handle(self, request: HookRequest) -> HookResponse:
                task = asyncio.current_task()
                assert task is not None
                task.cancel()
                await asyncio.sleep(0)
                return HookResponse.allow()

        before = _runs("selfish", "failed")
        registrations = [_registration(CancelsItself("selfish"))]
        if not alone:
            registrations.append(_registration(_StubHook("allows", delay=0.01)))

        with pytest.raises(HookUnavailableError, match="cancelled") as excinfo:
            await _runner(*registrations).run(_SEARCH, _PAYLOAD, context=_CONTEXT)

        assert excinfo.value.hook_name == "selfish"
        assert _runs("selfish", "failed") == before + 1

    async def test_cancelling_the_request_is_not_turned_into_a_hook_failure(
        self,
    ) -> None:
        runner = _runner(_registration(_StubHook("slow", delay=5.0)))
        task = asyncio.create_task(
            runner.run(_SEARCH, _PAYLOAD, context=_CONTEXT),
        )
        await asyncio.sleep(0.01)
        task.cancel()

        with pytest.raises(asyncio.CancelledError):
            await task

    async def test_block_skips_later_stages(self) -> None:
        later = _StubHook("later")
        runner = _runner(
            _registration(later, stage=2),
            _registration(_StubHook("first", HookResponse.block()), stage=1),
        )

        with pytest.raises(HookBlockedError):
            await runner.run(_SEARCH, _PAYLOAD, context=_CONTEXT)

        assert later.requests == []

    async def test_block_cancels_hooks_still_running_in_the_same_stage(self) -> None:
        events: list[str] = []
        runner = _runner(
            _registration(_StubHook("slow", delay=5.0, events=events)),
            _registration(_StubHook("fast", HookResponse.block(), events=events)),
        )

        with pytest.raises(HookBlockedError) as excinfo:
            await runner.run(_SEARCH, _PAYLOAD, context=_CONTEXT)

        assert excinfo.value.hook_name == "fast"
        assert "slow:cancelled" in events

    @pytest.mark.parametrize(
        "error",
        [
            HookTimeoutError("slow"),
            HookInvalidResponseError("bad"),
            HookUnavailableError("down"),
            HookContractMismatchError("old"),
        ],
    )
    async def test_missing_decision_always_rejects_the_request(
        self,
        error: HookUnavailableError,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        before = _runs("guard", "failed")
        later = _StubHook("later")
        runner = _runner(
            _registration(_StubHook("guard", error)),
            _registration(later, stage=2),
        )

        with caplog.at_level(logging.WARNING), pytest.raises(type(error)) as excinfo:
            await runner.run(_SEARCH, _PAYLOAD, context=_CONTEXT)

        assert excinfo.value.hook_name == "guard"
        assert _runs("guard", "failed") == before + 1
        assert later.requests == []
        assert "request rejected hook=guard" in caplog.text

    async def test_hook_slower_than_its_timeout_is_a_timeout(self) -> None:
        runner = _runner(
            _registration(_StubHook("guard", delay=5.0), timeout_seconds=0.01),
        )

        with pytest.raises(HookTimeoutError, match="0.01s"):
            await runner.run(_SEARCH, _PAYLOAD, context=_CONTEXT)

    @pytest.mark.parametrize("other_stage", [1, 2])
    async def test_unexpected_hook_exception_is_not_swallowed(
        self,
        other_stage: int,
    ) -> None:
        runner = _runner(
            _registration(_StubHook("buggy", RuntimeError("bug"))),
            _registration(_StubHook("other"), stage=other_stage),
        )

        with pytest.raises(RuntimeError, match="bug"):
            await runner.run(_SEARCH, _PAYLOAD, context=_CONTEXT)

    async def test_request_content_is_never_logged(
        self,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        with caplog.at_level(logging.DEBUG):
            await _runner(_registration(_StubHook("ok"))).run(
                _SEARCH,
                _PAYLOAD,
                context=_CONTEXT,
            )
            with pytest.raises(HookBlockedError):
                await _runner(
                    _registration(_StubHook("no", HookResponse.block())),
                ).run(_SEARCH, _PAYLOAD, context=_CONTEXT)

        assert "hook allowed request" in caplog.text
        assert "very secret query" not in caplog.text

    async def test_block_logs_the_categories_but_never_the_reason(
        self,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        hook = _StubHook(
            "guard",
            HookResponse.block("query mentions ACME Holding", categories=["pii"]),
        )

        with caplog.at_level(logging.DEBUG), pytest.raises(HookBlockedError):
            await _runner(_registration(hook)).run(_SEARCH, _PAYLOAD, context=_CONTEXT)

        assert "hook blocked request hook=guard" in caplog.text
        assert "categories=pii" in caplog.text
        assert "ACME" not in caplog.text


class _ContractHook(_StubHook):
    def __init__(self, name: str, info: HookContractInfo | Exception) -> None:
        super().__init__(name)
        self._info = info

    async def fetch_contract_info(self) -> HookContractInfo:
        if isinstance(self._info, Exception):
            raise self._info
        return self._info


class TestVerifyHookContracts:
    def _compatible_gauge(self, hook: str) -> float | None:
        return REGISTRY.get_sample_value(
            "unique_search_proxy_hook_contract_compatible",
            {"hook": hook},
        )

    def _registry(self, hook: Any, **overrides: Any) -> HookRegistry:
        return HookRegistry(
            [
                _registration(
                    hook,
                    **{
                        "contract": current_contract().id,
                        "verify_contract": True,
                        **overrides,
                    },
                ),
            ],
        )

    async def test_service_implementing_the_pinned_version_is_compatible(self) -> None:
        version = current_contract().version
        hook = _ContractHook("ok", HookContractInfo(contracts=[f"{version}.9"]))

        results = await verify_hook_contracts(self._registry(hook))

        assert results == {"ok": True}
        assert self._compatible_gauge("ok") == 1.0

    async def test_service_on_another_version_is_flagged(
        self,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        hook = _ContractHook("old", HookContractInfo(contracts=["0.3"]))

        with caplog.at_level(logging.WARNING):
            results = await verify_hook_contracts(self._registry(hook))

        assert results == {"old": False}
        assert self._compatible_gauge("old") == 0.0
        assert "may be incompatible and need an upgrade hook=old" in caplog.text

    async def test_service_on_a_newer_revision_is_compatible_but_logged(
        self,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        current = current_contract()
        newer = f"{current.version}.{current.revision + 1}"
        hook = _ContractHook("ahead", HookContractInfo(contracts=[newer]))

        with caplog.at_level(logging.WARNING):
            results = await verify_hook_contracts(self._registry(hook))

        assert results == {"ahead": True}
        assert "newer contract revision than this proxy sends" in caplog.text
        assert f"service_implements={newer}" in caplog.text

    async def test_unreachable_service_is_flagged_without_raising(self) -> None:
        hook = _ContractHook("down", HookUnavailableError("down"))

        results = await verify_hook_contracts(self._registry(hook))

        assert results == {"down": False}
        assert self._compatible_gauge("down") == 0.0

    async def test_hooks_that_opt_out_or_cannot_report_are_skipped(self) -> None:
        info = HookContractInfo(contracts=["0.3"])
        registry = HookRegistry(
            [
                *self._registry(
                    _ContractHook("opted-out", info),
                    verify_contract=False,
                ).registrations,
                *self._registry(_StubHook("in-process")).registrations,
            ],
        )

        assert await verify_hook_contracts(registry) == {}


class TestRoutes:
    @pytest.fixture
    def engine_calls(self, monkeypatch: pytest.MonkeyPatch) -> list[object]:
        monkeypatch.setenv("GOOGLE_SEARCH_API_KEY", "test-key")
        monkeypatch.setenv("GOOGLE_SEARCH_ENGINE_ID", "test-cx")
        calls: list[object] = []

        async def fake_search(
            self: object,
            request: object,
        ) -> tuple[SearchEngineRaw, WebSearchResults]:
            calls.append(request)
            return SearchEngineRaw(pages=[]), WebSearchResults(
                results=[
                    WebSearchResult(url="https://example.com", title="t", snippet="s")
                ],
            )

        monkeypatch.setattr(
            "unique_search_proxy_client.web.core.search_engines.google.service.GoogleSearchService.search",
            fake_search,
        )
        return calls

    @pytest.fixture
    def client(self) -> Generator[TestClient, None, None]:
        with TestClient(create_app()) as test_client:
            yield test_client

    def _register(
        self,
        client: TestClient,
        hook: Any,
        point: HookPoint,
        **overrides: Any,
    ) -> None:
        client.app.state.hook_runner = _runner(  # type: ignore[attr-defined]
            _registration(hook, hook_points=frozenset({point}), **overrides),
        )

    def test_no_hooks_are_registered_by_default(
        self,
        client: TestClient,
        engine_calls: list[object],
    ) -> None:
        runner: HookRunner = client.app.state.hook_runner  # type: ignore[attr-defined]

        response = client.post("/v1/search", json=_SEARCH_BODY)

        assert runner.registry.registrations == ()
        assert response.status_code == 200
        assert len(engine_calls) == 1

    def test_search_passes_query_and_engine_to_its_hooks(
        self,
        client: TestClient,
        engine_calls: list[object],
    ) -> None:
        hook = _StubHook("guard")
        self._register(client, hook, HookPoint.SEARCH_BEFORE_REQUEST)

        response = client.post("/v1/search", json=_SEARCH_BODY)

        assert response.status_code == 200
        assert hook.requests[0].payload == _PAYLOAD
        assert len(engine_calls) == 1

    def test_blocked_search_returns_403_and_never_reaches_the_engine(
        self,
        client: TestClient,
        engine_calls: list[object],
    ) -> None:
        self._register(
            client,
            _StubHook("guard", HookResponse.block("pii", categories=["pii"])),
            HookPoint.SEARCH_BEFORE_REQUEST,
        )

        response = client.post("/v1/search", json=_SEARCH_BODY)

        assert response.status_code == 403
        error = response.json()["error"]
        assert error["code"] == ProxyErrorCode.HOOK_BLOCKED.value
        assert error["request"] == "search"
        assert error["provider"] == "google"
        assert error["message"] == "Request was blocked by the 'guard' hook"
        assert error["details"] == [
            {"hook": "guard"},
            {"reason": "pii"},
            {"category": "pii"},
        ]
        assert engine_calls == []

    def test_blocked_search_logs_no_query_and_no_hook_reason(
        self,
        client: TestClient,
        engine_calls: list[object],
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        self._register(
            client,
            _StubHook(
                "guard",
                HookResponse.block("mentions ACME Holding", categories=["pii"]),
            ),
            HookPoint.SEARCH_BEFORE_REQUEST,
        )

        with caplog.at_level(logging.DEBUG):
            response = client.post("/v1/search", json=_SEARCH_BODY)

        assert response.status_code == 403
        assert "HOOK_BLOCKED" in caplog.text
        assert "categories=pii" in caplog.text
        assert "ACME" not in caplog.text
        assert "very secret query" not in caplog.text

    def test_search_hook_that_times_out_returns_504(
        self,
        client: TestClient,
        engine_calls: list[object],
    ) -> None:
        self._register(
            client,
            _StubHook("guard", HookTimeoutError("slow")),
            HookPoint.SEARCH_BEFORE_REQUEST,
        )

        response = client.post("/v1/search", json=_SEARCH_BODY)

        assert response.status_code == 504
        error = response.json()["error"]
        assert error["code"] == ProxyErrorCode.HOOK_TIMEOUT.value
        assert error["details"] == [{"hook": "guard"}]
        assert engine_calls == []

    def test_search_hook_that_cannot_be_reached_returns_503(
        self,
        client: TestClient,
        engine_calls: list[object],
    ) -> None:
        self._register(
            client,
            _StubHook("guard", HookUnavailableError("down")),
            HookPoint.SEARCH_BEFORE_REQUEST,
        )

        response = client.post("/v1/search", json=_SEARCH_BODY)

        assert response.status_code == 503
        assert response.json()["error"]["code"] == ProxyErrorCode.HOOK_UNAVAILABLE.value
        assert engine_calls == []

    @pytest.mark.parametrize("path", ["/v1/agent-search", "/v1/agent-search/stream"])
    def test_blocked_agent_search_returns_403(
        self,
        client: TestClient,
        path: str,
    ) -> None:
        hook = _StubHook("guard", HookResponse.block("pii"))
        self._register(client, hook, HookPoint.AGENT_SEARCH_BEFORE_REQUEST)

        response = client.post(
            path,
            json={"engine": "bing", "query": "q", "fetchSize": 5, "timeout": 120},
        )

        assert response.status_code == 403
        assert response.json()["error"]["code"] == ProxyErrorCode.HOOK_BLOCKED.value
        assert hook.requests[0].payload.model_dump() == {
            "query": "q",
            "engine": "bing",
        }

    def test_blocked_crawl_returns_403(self, client: TestClient) -> None:
        hook = _StubHook("guard", HookResponse.block("internal url"))
        self._register(client, hook, HookPoint.CRAWL_BEFORE_REQUEST)

        response = client.post(
            "/v1/crawl",
            json={"urls": ["https://example.com/a"], "crawler": "Basic", "timeout": 10},
        )

        assert response.status_code == 403
        assert response.json()["error"]["code"] == ProxyErrorCode.HOOK_BLOCKED.value
        assert hook.requests[0].payload.model_dump() == {
            "urls": ["https://example.com/a"],
            "crawler": "Basic",
        }

    def test_hooks_of_other_endpoints_are_not_called(
        self,
        client: TestClient,
        engine_calls: list[object],
    ) -> None:
        hook = _StubHook("crawl-guard", HookResponse.block())
        self._register(client, hook, HookPoint.CRAWL_BEFORE_REQUEST)

        response = client.post("/v1/search", json=_SEARCH_BODY)

        assert response.status_code == 200
        assert hook.requests == []


class TestStartup:
    def _start(self, monkeypatch: pytest.MonkeyPatch, settings: HooksSettings) -> None:
        monkeypatch.setattr(
            "unique_search_proxy_client.web.app.hooks_settings",
            settings,
        )
        with TestClient(create_app()):
            pass

    def test_app_refuses_to_start_with_a_service_on_another_contract(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        with pytest.raises(HookConfigurationError, match="this release sends"):
            self._start(monkeypatch, _hooks({"guard": _service(contract="1.999")}))

    def test_app_refuses_to_start_when_a_required_hook_point_is_not_covered(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        with pytest.raises(HookConfigurationError, match="is required but no enabled"):
            self._start(monkeypatch, _hooks(require=[_SEARCH]))

    def test_app_starts_with_a_complete_hook_configuration(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        self._start(
            monkeypatch,
            _hooks({"guard": _service(verify_contract=False)}, require=[_SEARCH]),
        )
