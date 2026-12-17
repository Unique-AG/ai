from __future__ import annotations

import asyncio
import base64
import json
import logging
import os
import socket
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import httpx
import pytest
from botocore.credentials import Credentials
from botocore.exceptions import ClientError, MissingDependencyException
from pydantic import SecretStr
from unique_search_proxy_core.errors import (
    EmptySearchResultsError,
    EngineNotConfiguredError,
    RateLimitedError,
    UpstreamError,
    UpstreamTimeoutError,
    ValidationProxyError,
)
from unique_search_proxy_core.search_engines.aws.schema import (
    AwsConfig,
    AwsSearchRequest,
)

from unique_search_proxy_client.web.core.search_engines.aws import service
from unique_search_proxy_client.web.core.search_engines.aws.service import (
    AwsSearchService,
    resolve_aws_credentials,
)
from unique_search_proxy_client.web.settings.client import HttpClientSettings
from unique_search_proxy_client.web.settings.secret_str import NOT_PROVIDED

_REAL_GETADDRINFO = socket.getaddrinfo


@pytest.fixture(autouse=True)
def _fresh_aws_session(monkeypatch: pytest.MonkeyPatch) -> None:
    service._aws_session.cache_clear()
    monkeypatch.setattr(service, "_credentials_lookup", None)


def _request(**fields: Any) -> AwsSearchRequest:
    return AwsSearchRequest.model_validate(
        {
            "query": "Swiss National Bank",
            "fetch_size": 2,
            "timeout": 30,
            **fields,
        },
    )


def _credentials() -> Credentials:
    return Credentials("AKIDEXAMPLE", "secret", "token")


@pytest.fixture
def aws_env(monkeypatch: pytest.MonkeyPatch) -> None:
    # Pin region and endpoint so AWS_SEARCH_* in the runner's env cannot change them.
    monkeypatch.setattr(
        service,
        "credentials",
        service.credentials.model_copy(
            update={
                "region": "us-east-1",
                "api_endpoint": "https://bedrock-agentcore.us-east-1.amazonaws.com",
            }
        ),
    )
    monkeypatch.setattr(
        "unique_search_proxy_client.web.core.search_engines.aws.service.resolve_aws_credentials",
        _credentials,
    )


class TestAwsSearchService:
    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_search_signs_and_maps_results(self, aws_env: None) -> None:
        seen: dict[str, Any] = {}

        def handler(request: httpx.Request) -> httpx.Response:
            seen["url"] = str(request.url)
            seen["authorization"] = request.headers["Authorization"]
            seen["body"] = json.loads(request.content)
            return httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "url": "https://snb.ch/rate",
                            "title": "SNB",
                            "text": "The policy rate is unchanged.",
                            "publishedAt": "2026-09-01T00:00:00Z",
                        },
                        {"text": "dropped because it has no url"},
                        {"url": "https://example.com/untitled", "text": "no title"},
                    ],
                },
            )

        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            _raw, curated = await AwsSearchService(http_client=client).search(
                _request(
                    include_domains=["snb.ch"],
                    published_after=datetime(2026, 8, 1, tzinfo=UTC),
                ),
            )

        assert seen["url"] == (
            "https://bedrock-agentcore.us-east-1.amazonaws.com/web-search/web-search.v1/invoke"
        )
        assert seen["authorization"].startswith("AWS4-HMAC-SHA256")
        assert seen["body"]["searchQuery"] == "Swiss National Bank"
        assert seen["body"]["maxResults"] == 2
        assert seen["body"]["filters"]["domainFilter"] == {"include": ["snb.ch"]}
        assert seen["body"]["filters"]["publishedDateFilter"]["publishedAfter"] == (
            "2026-08-01T00:00:00Z"
        )
        assert [item.url for item in curated.results] == [
            "https://snb.ch/rate",
            "https://example.com/untitled",
        ]
        assert curated.results[0].snippet == "The policy rate is unchanged."
        assert curated.results[1].title == ""

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_query_over_200_characters_is_rejected(self, aws_env: None) -> None:
        with pytest.raises(ValueError, match="200"):
            _request(query="a" * 201)
        unvalidated = AwsSearchRequest.model_construct(
            **{**_request().model_dump(), "query": "a" * 201}
        )
        transport = httpx.MockTransport(
            lambda request: httpx.Response(200, json={"results": []}),
        )
        async with httpx.AsyncClient(transport=transport) as client:
            with pytest.raises(ValidationProxyError):
                await AwsSearchService(http_client=client).search(unvalidated)

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_access_denied_is_not_configured(self, aws_env: None) -> None:
        transport = httpx.MockTransport(
            lambda request: httpx.Response(403, json={"message": "denied"}),
        )
        async with httpx.AsyncClient(transport=transport) as client:
            with pytest.raises(EngineNotConfiguredError):
                await AwsSearchService(http_client=client).search(_request())

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_throttling_is_rate_limited(self, aws_env: None) -> None:
        transport = httpx.MockTransport(
            lambda request: httpx.Response(429, json={"message": "slow down"}),
        )
        async with httpx.AsyncClient(transport=transport) as client:
            with pytest.raises(RateLimitedError):
                await AwsSearchService(http_client=client).search(_request())

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_rejected_request_is_a_validation_error(self, aws_env: None) -> None:
        transport = httpx.MockTransport(
            lambda request: httpx.Response(
                400,
                json={"message": "publishedAfter is after publishedBefore"},
                headers={"x-amzn-ErrorType": "ValidationException"},
            ),
        )
        async with httpx.AsyncClient(transport=transport) as client:
            with pytest.raises(ValidationProxyError) as exc_info:
                await AwsSearchService(http_client=client).search(_request())
        assert exc_info.value.retryable is False
        assert exc_info.value.message == (
            "AWS AgentCore Web Search returned HTTP 400 (ValidationException)"
        )

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_error_message_keeps_the_code_and_drops_aws_text(
        self, aws_env: None
    ) -> None:
        transport = httpx.MockTransport(
            lambda request: httpx.Response(
                500,
                json={
                    "__type": "com.amazon.coral.service#InternalServerException",
                    "message": "Failed on query Swiss National Bank",
                },
            ),
        )
        async with httpx.AsyncClient(transport=transport) as client:
            with pytest.raises(UpstreamError) as exc_info:
                await AwsSearchService(http_client=client).search(_request())
        assert exc_info.value.message == (
            "AWS AgentCore Web Search returned HTTP 500 (InternalServerException)"
        )

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_unusual_error_type_is_left_out(self, aws_env: None) -> None:
        transport = httpx.MockTransport(
            lambda request: httpx.Response(
                502,
                text="Swiss National Bank",
                headers={"x-amzn-ErrorType": "Swiss National Bank"},
            ),
        )
        async with httpx.AsyncClient(transport=transport) as client:
            with pytest.raises(UpstreamError) as exc_info:
                await AwsSearchService(http_client=client).search(_request())
        assert exc_info.value.message == "AWS AgentCore Web Search returned HTTP 502"

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_missing_region_and_endpoint_are_not_configured(
        self, monkeypatch: pytest.MonkeyPatch, aws_env: None
    ) -> None:
        monkeypatch.setattr(
            service,
            "credentials",
            service.credentials.model_copy(
                update={"region": NOT_PROVIDED, "api_endpoint": NOT_PROVIDED}
            ),
        )
        sent: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            sent.append(request)
            return httpx.Response(200, json={"results": []})

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            with pytest.raises(EngineNotConfiguredError) as exc_info:
                await AwsSearchService(http_client=client).search(_request())
        assert exc_info.value.missing_env_vars == [
            "AWS_SEARCH_REGION",
            "AWS_SEARCH_API_ENDPOINT",
        ]
        assert sent == []

    @pytest.mark.ai
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "response",
        [
            httpx.Response(200, text="<html>gateway</html>"),
            httpx.Response(200, json=[{"url": "https://www.snb.ch/"}]),
            httpx.Response(302, headers={"location": "https://example.com/"}),
        ],
    )
    async def test_malformed_response_is_an_upstream_error(
        self, aws_env: None, response: httpx.Response
    ) -> None:
        transport = httpx.MockTransport(lambda request: response)
        async with httpx.AsyncClient(transport=transport) as client:
            with pytest.raises(UpstreamError):
                await AwsSearchService(http_client=client).search(_request())

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_results_without_urls_are_empty(self, aws_env: None) -> None:
        transport = httpx.MockTransport(
            lambda request: httpx.Response(
                200,
                json={"results": [{"text": "no url"}]},
            ),
        )
        async with httpx.AsyncClient(transport=transport) as client:
            with pytest.raises(EmptySearchResultsError):
                await AwsSearchService(http_client=client).search(_request())

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_missing_login_dependency_is_not_configured(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def raise_missing() -> None:
            raise MissingDependencyException(msg="install botocore[crt]")

        monkeypatch.setattr(
            "unique_search_proxy_client.web.core.search_engines.aws.service.get_session",
            lambda: type(
                "Session", (), {"get_credentials": staticmethod(raise_missing)}
            )(),
        )
        transport = httpx.MockTransport(
            lambda request: httpx.Response(200, json={"results": []}),
        )
        async with httpx.AsyncClient(transport=transport) as client:
            with pytest.raises(EngineNotConfiguredError):
                await AwsSearchService(http_client=client).search(_request())

    @pytest.mark.ai
    @pytest.mark.parametrize(
        ("code", "expected"),
        [
            ("AccessDenied", EngineNotConfiguredError),
            ("InvalidIdentityToken", EngineNotConfiguredError),
            ("ExpiredTokenException", EngineNotConfiguredError),
            ("Throttling", RateLimitedError),
            ("IDPCommunicationError", UpstreamError),
        ],
    )
    def test_sts_rejection_maps_to_a_proxy_error(
        self,
        monkeypatch: pytest.MonkeyPatch,
        code: str,
        expected: type[Exception],
    ) -> None:
        class _Refreshable:
            def get_frozen_credentials(self) -> Credentials:
                raise ClientError(
                    {"Error": {"Code": code, "Message": "no"}},
                    "AssumeRoleWithWebIdentity",
                )

        class _Session:
            def get_credentials(self) -> _Refreshable:
                return _Refreshable()

        monkeypatch.setattr(
            "unique_search_proxy_client.web.core.search_engines.aws.service.get_session",
            _Session,
        )
        with pytest.raises(expected):
            resolve_aws_credentials()

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_credentials_are_resolved_off_the_event_loop(
        self,
        monkeypatch: pytest.MonkeyPatch,
        aws_env: None,
    ) -> None:
        threads: list[threading.Thread] = []

        def resolve() -> Credentials:
            threads.append(threading.current_thread())
            return _credentials()

        monkeypatch.setattr(
            "unique_search_proxy_client.web.core.search_engines.aws.service.resolve_aws_credentials",
            resolve,
        )
        transport = httpx.MockTransport(
            lambda request: httpx.Response(
                200,
                json={"results": [{"url": "https://www.snb.ch/", "title": "SNB"}]},
            ),
        )
        async with httpx.AsyncClient(transport=transport) as client:
            await AwsSearchService(http_client=client).search(_request())

        assert threads
        assert threads[0] is not threading.main_thread()
        # A dedicated thread, not the shared default executor.
        assert threads[0].name.startswith("aws-credentials")

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_concurrent_and_timed_out_callers_share_one_lookup(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        release = threading.Event()
        calls: list[int] = []

        def slow_resolve() -> Credentials:
            calls.append(1)
            release.wait(5)
            return _credentials()

        monkeypatch.setattr(service, "resolve_aws_credentials", slow_resolve)
        try:
            # Callers that give up while STS stalls do not queue new lookups.
            for _ in range(3):
                with pytest.raises(UpstreamTimeoutError):
                    await service.aws_credentials_within(0.05)
            waiting = [
                asyncio.create_task(service.aws_credentials_within(5)) for _ in range(5)
            ]
            await asyncio.sleep(0.05)
        finally:
            release.set()
        results = await asyncio.gather(*waiting)

        assert len(calls) == 1
        assert all(result.access_key == "AKIDEXAMPLE" for result in results)

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_timed_out_callers_detach_from_the_shared_lookup(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        release = threading.Event()

        def stalled_resolve() -> Credentials:
            release.wait(5)
            return _credentials()

        monkeypatch.setattr(service, "resolve_aws_credentials", stalled_resolve)
        try:
            with pytest.raises(UpstreamTimeoutError):
                await service.aws_credentials_within(0.01)
            assert service._credentials_lookup is not None
            shared = service._credentials_lookup[1]
            # The only remaining callback is wrap_future's own link to the thread.
            baseline = len(shared._callbacks or [])  # type: ignore[attr-defined]
            for _ in range(20):
                with pytest.raises(UpstreamTimeoutError):
                    await service.aws_credentials_within(0.01)
            assert service._credentials_lookup[1] is shared
            assert not shared.done()
            assert len(shared._callbacks or []) == baseline  # type: ignore[attr-defined]
        finally:
            release.set()

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_failed_lookup_is_retried_by_the_next_caller(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        outcomes: list[Exception | Credentials] = [
            EngineNotConfiguredError(),
            _credentials(),
        ]

        def resolve() -> Credentials:
            outcome = outcomes.pop(0)
            if isinstance(outcome, Exception):
                raise outcome
            return outcome

        monkeypatch.setattr(service, "resolve_aws_credentials", resolve)
        with pytest.raises(EngineNotConfiguredError):
            await service.aws_credentials_within(5)
        assert (await service.aws_credentials_within(5)).access_key == "AKIDEXAMPLE"

    @pytest.mark.ai
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "endpoint",
        [
            "https://search.example.com",
            "http://bedrock-agentcore.us-east-1.amazonaws.com",
            "https://amazonaws.com.example.com",
            "https://user:pw@bedrock-agentcore.us-east-1.amazonaws.com",
            "https://abc123.execute-api.us-east-1.amazonaws.com",
            "https://bedrock-agentcore.us-east-1.amazonaws.com.evil.example",
            "https://evil-bedrock-agentcore.us-east-1.amazonaws.com",
            "https://bucket.s3.us-east-1.amazonaws.com",
        ],
    )
    async def test_non_aws_endpoint_is_refused_before_signing(
        self,
        monkeypatch: pytest.MonkeyPatch,
        aws_env: None,
        endpoint: str,
    ) -> None:
        monkeypatch.setattr(
            service,
            "credentials",
            service.credentials.model_copy(update={"api_endpoint": endpoint}),
        )
        sent: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            sent.append(request)
            return httpx.Response(200, json={"results": []})

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            with pytest.raises(EngineNotConfiguredError):
                await AwsSearchService(http_client=client).search(_request())
        assert sent == []

    @pytest.mark.ai
    @pytest.mark.parametrize(
        ("endpoint", "region"),
        [
            ("https://bedrock-agentcore.eu-west-1.amazonaws.com", "eu-west-1"),
            (
                "https://vpce-0abc-xyz.bedrock-agentcore.eu-west-1.vpce.amazonaws.com/",
                "eu-west-1",
            ),
            (
                "https://vpce-0abc-xyz-eu-west-1a.bedrock-agentcore.eu-west-1.vpce.amazonaws.com",
                "eu-west-1",
            ),
            ("https://bedrock-agentcore-fips.us-east-1.amazonaws.com", "us-east-1"),
        ],
    )
    def test_aws_endpoints_are_accepted(self, endpoint: str, region: str) -> None:
        assert service._invoke_url(endpoint, region).endswith(
            "/web-search/web-search.v1/invoke"
        )

    @pytest.mark.ai
    @pytest.mark.parametrize(
        "endpoint",
        [
            "https://bedrock-agentcore.us-east-1.amazonaws.com",
            "https://vpce-0abc.bedrock-agentcore.us-east-1.vpce.amazonaws.com",
        ],
    )
    def test_endpoint_outside_the_signing_region_is_refused(
        self, endpoint: str
    ) -> None:
        with pytest.raises(EngineNotConfiguredError):
            service._invoke_url(endpoint, "eu-west-1")

    @pytest.mark.ai
    def test_session_is_reused_across_requests(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        created: list[object] = []

        class _Session:
            def __init__(self) -> None:
                created.append(self)

            def get_credentials(self) -> Credentials:
                return _credentials()

        monkeypatch.setattr(
            "unique_search_proxy_client.web.core.search_engines.aws.service.get_session",
            _Session,
        )
        resolve_aws_credentials()
        resolve_aws_credentials()
        assert len(created) == 1

    @pytest.mark.ai
    def test_sts_exchange_goes_through_the_egress_proxy(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        seen: list[str] = []
        server = socket.create_server(("127.0.0.1", 0))
        port = server.getsockname()[1]

        def serve() -> None:
            while True:
                try:
                    conn, _ = server.accept()
                except OSError:
                    return
                with conn:
                    seen.extend(conn.recv(4096).decode().splitlines())
                    conn.sendall(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n")

        threading.Thread(target=serve, daemon=True).start()
        # conftest resolves every dotted host to a public IP, 127.0.0.1 included.
        monkeypatch.setattr(socket, "getaddrinfo", _REAL_GETADDRINFO)
        token = tmp_path / "token"
        token.write_text("oidc-token")
        for name in [key for key in os.environ if key.startswith("AWS_")]:
            monkeypatch.delenv(name)
        monkeypatch.setenv("AWS_ROLE_ARN", "arn:aws:iam::123456789012:role/search")
        monkeypatch.setenv("AWS_WEB_IDENTITY_TOKEN_FILE", str(token))
        monkeypatch.setenv("AWS_REGION", "eu-west-1")
        monkeypatch.setenv("AWS_CONFIG_FILE", str(tmp_path / "none"))
        monkeypatch.setenv("AWS_SHARED_CREDENTIALS_FILE", str(tmp_path / "none"))
        monkeypatch.setattr(
            service,
            "http_client_settings",
            HttpClientSettings(
                proxy_auth_mode="username_password",
                proxy_host="127.0.0.1",
                proxy_port=port,
                proxy_username=SecretStr("search proxy"),
                proxy_password=SecretStr("p@ss:word"),
            ),
        )

        with pytest.raises(EngineNotConfiguredError):
            resolve_aws_credentials()
        server.close()

        assert seen[0].startswith("CONNECT sts.")
        assert seen[0].endswith(".amazonaws.com:443 HTTP/1.1")
        expected = base64.b64encode(b"search proxy:p@ss:word").decode()
        assert f"Proxy-Authorization: Basic {expected}" in seen

    @pytest.mark.ai
    def test_sts_exchange_stays_direct_without_a_proxy(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(service, "http_client_settings", HttpClientSettings())
        assert service._aws_session().get_default_client_config() is None

    @pytest.mark.ai
    def test_sts_exchange_uses_the_proxy_tls_settings(
        self,
        monkeypatch: pytest.MonkeyPatch,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        monkeypatch.setattr(
            service,
            "http_client_settings",
            HttpClientSettings(
                proxy_auth_mode="ssl_tls",
                proxy_host="proxy.corp",
                proxy_port=3128,
                proxy_ssl_ca_bundle_path="/etc/proxy/ca.pem",
                proxy_ssl_cert_path="/etc/proxy/client.pem",
                proxy_ssl_key_path="/etc/proxy/client.key",
                proxy_headers={"X-Tenant": SecretStr("acme")},
            ),
        )
        monkeypatch.setattr(
            logging.getLogger("unique_search_proxy_client"), "propagate", True
        )
        caplog.set_level(logging.WARNING)
        session = service._aws_session()
        config = session.get_default_client_config()
        assert config.proxies == {
            "http": "http://proxy.corp:3128",
            "https": "http://proxy.corp:3128",
        }
        assert config.client_cert == ("/etc/proxy/client.pem", "/etc/proxy/client.key")
        assert session.get_config_variable("ca_bundle") == "/etc/proxy/ca.pem"
        assert "HTTP_CLIENT_PROXY_HEADERS" in caplog.text

    @pytest.mark.ai
    def test_missing_credentials_are_looked_up_again(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        found: list[Credentials | None] = [None, _credentials()]

        class _Session:
            def get_credentials(self) -> Credentials | None:
                return found.pop(0)

        monkeypatch.setattr(
            "unique_search_proxy_client.web.core.search_engines.aws.service.get_session",
            _Session,
        )
        with pytest.raises(EngineNotConfiguredError):
            resolve_aws_credentials()
        assert resolve_aws_credentials().access_key == "AKIDEXAMPLE"

    @pytest.mark.ai
    def test_null_domain_lists_from_the_admin_form_become_empty(self) -> None:
        config = AwsConfig.model_validate(
            {"include_domains": None, "exclude_domains": None},
        )
        assert config.include_domains == []
        assert config.exclude_domains == []
        schema = AwsConfig.model_json_schema()
        assert schema["properties"]["includeDomains"]["type"] == ["array", "null"]

    @pytest.mark.ai
    def test_fetch_size_above_25_is_rejected(self) -> None:
        with pytest.raises(ValueError):
            AwsConfig(fetch_size=26)

    @pytest.mark.ai
    def test_domain_entries_become_bare_domains(self) -> None:
        entries = ["https://WWW.snb.ch/en/", " ", "nasa.gov.", "snb.ch/about"]
        expected = ["www.snb.ch", "nasa.gov", "snb.ch"]
        assert AwsConfig(include_domains=entries).include_domains == expected
        request = AwsSearchRequest.model_validate(
            {"query": "q", "includeDomains": entries, "excludeDomains": None}
        )
        assert request.include_domains == expected
        assert request.exclude_domains == []

    @pytest.mark.ai
    def test_entry_that_is_not_a_domain_is_rejected(self) -> None:
        with pytest.raises(ValueError, match="not a domain"):
            AwsSearchRequest.model_validate(
                {"query": "q", "excludeDomains": ["not a domain"]}
            )

    @pytest.mark.ai
    def test_reversed_published_range_is_rejected(self) -> None:
        with pytest.raises(ValueError, match="publishedAfter"):
            AwsSearchRequest.model_validate(
                {
                    "query": "q",
                    "publishedAfter": "2026-11-16T00:00:00Z",
                    "publishedBefore": "2026-11-15T00:00:00Z",
                }
            )
        with pytest.raises(ValueError, match="publishedAfter"):
            AwsConfig.model_validate(
                {
                    "publishedAfter": {"expose": True, "value": "2026-11-16T00:00:00"},
                    "publishedBefore": {
                        "expose": True,
                        "value": "2026-11-15T00:00:00Z",
                    },
                }
            )

    @pytest.mark.ai
    def test_equal_and_single_published_bounds_are_valid(self) -> None:
        same = "2026-11-15T00:00:00Z"
        AwsSearchRequest.model_validate(
            {"query": "q", "publishedAfter": same, "publishedBefore": same}
        )
        AwsSearchRequest.model_validate({"query": "q", "publishedAfter": same})

    @pytest.mark.ai
    def test_bounds_in_one_zone_are_compared_in_utc(self) -> None:
        zone = ZoneInfo("America/Los_Angeles")
        # 01:30 PDT (08:30 UTC) is before the repeated 01:15 PST (09:15 UTC).
        after = datetime(2020, 11, 1, 1, 30, tzinfo=zone, fold=0)
        before = datetime(2020, 11, 1, 1, 15, tzinfo=zone, fold=1)
        AwsSearchRequest(query="q", published_after=after, published_before=before)
        with pytest.raises(ValueError, match="publishedAfter"):
            AwsSearchRequest(query="q", published_after=before, published_before=after)
