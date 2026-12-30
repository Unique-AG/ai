import asyncio
from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, Mock

import httpx
import pytest
from google.genai.errors import APIError
from openai.types.responses.response_failed_event import ResponseFailedEvent
from unique_search_proxy_core.context import EntryPoint, RequestContext
from unique_search_proxy_core.errors import (
    EmptySearchResultsError,
    RateLimitedError,
    UpstreamError,
)
from unique_search_proxy_core.search_engines.base import SearchEngineType
from unique_search_proxy_core.search_engines.google.schema import GoogleConfig
from unique_search_proxy_sdk.errors import UniqueSearchProxyClientError

from unique_web_search import search_report
from unique_web_search.search_report import SearchOutcome, SearchReport
from unique_web_search.services.search_engine.base import SearchEngine
from unique_web_search.services.search_engine.bing import BingSearch, BingSearchConfig
from unique_web_search.services.search_engine.custom_api import (
    CustomAPI,
    CustomAPIConfig,
)
from unique_web_search.services.search_engine.google import GoogleSearch

pytestmark = pytest.mark.ai

_BASE = "unique_web_search.services.search_engine.base"
_BING = "unique_web_search.services.search_engine.bing"
_GOOGLE = "unique_web_search.services.search_engine.google"


def _context(entry_point: EntryPoint = EntryPoint.CHAT_TOOL) -> RequestContext:
    return RequestContext(
        company_id="company-1",
        user_id="user-1",
        chat_id="chat-1",
        assistant_id="assistant-1",
        entry_point=entry_point,
    )


class _Engine(SearchEngine):
    def __init__(
        self,
        error: BaseException | None = None,
        entry_point: EntryPoint = EntryPoint.CHAT_TOOL,
    ) -> None:
        super().__init__(
            SimpleNamespace(engine=SearchEngineType.GOOGLE),
            request_context=_context(entry_point),
        )
        self._error = error

    async def _legacy_search(self, query, params):
        await asyncio.sleep(0)
        if self._error:
            raise self._error
        return []


@pytest.fixture(autouse=True)
def direct_route(mocker: Any) -> None:
    mocker.patch(f"{_BASE}.search_proxy_client_enabled", False)


@pytest.fixture
def reporter() -> Iterator[Mock]:
    mock = Mock()
    search_report.set_search_reporter(mock)
    yield mock
    search_report.set_search_reporter(None)


def _outcomes(reporter: Mock) -> list[SearchOutcome]:
    return [call.args[0].outcome for call in reporter.call_args_list]


def _http_status_error(status_code: int) -> httpx.HTTPStatusError:
    request = httpx.Request("GET", "https://example.com")
    return httpx.HTTPStatusError(
        "failed", request=request, response=httpx.Response(status_code)
    )


@pytest.mark.parametrize(
    ("entry_point", "path"),
    [
        (EntryPoint.CHAT_TOOL, "/web-search/unique-ai"),
        (EntryPoint.DEEP_RESEARCH, "/web-search/deep-research/unique"),
    ],
)
async def test_three_concurrent_queries__give_three_reports(
    reporter: Mock, entry_point: EntryPoint, path: str
) -> None:
    engine = _Engine(entry_point=entry_point)

    await asyncio.gather(*(engine.search(query) for query in ("a", "b", "c")))

    expected = SearchReport(
        company_id="company-1",
        user_id="user-1",
        assistant_id="assistant-1",
        path=path,
        outcome=SearchOutcome.SUCCESS,
    )
    assert [call.args for call in reporter.call_args_list] == [(expected,)] * 3


@pytest.mark.parametrize(
    "entry_point",
    [
        e
        for e in EntryPoint
        if e not in (EntryPoint.CHAT_TOOL, EntryPoint.DEEP_RESEARCH)
    ],
)
async def test_other_entry_points__give_no_report(
    reporter: Mock, entry_point: EntryPoint
) -> None:
    await _Engine(entry_point=entry_point).search("news")

    reporter.assert_not_called()


@pytest.mark.parametrize(
    ("error", "outcome"),
    [
        (_http_status_error(503), SearchOutcome.SERVER_ERROR),
        (_http_status_error(422), SearchOutcome.SERVER_ERROR),
        (_http_status_error(401), SearchOutcome.CLIENT_ERROR),
        (RateLimitedError("slow down"), SearchOutcome.CLIENT_ERROR),
        (UpstreamError("down"), SearchOutcome.SERVER_ERROR),
        # Not a failure: the proxy raises this when nothing matches.
        (EmptySearchResultsError("no results"), SearchOutcome.SUCCESS),
        (APIError(429, {}), SearchOutcome.CLIENT_ERROR),
        (httpx.ConnectError("down"), SearchOutcome.SERVER_ERROR),
        (ValueError("no status"), SearchOutcome.SERVER_ERROR),
        (asyncio.CancelledError(), SearchOutcome.SERVER_ERROR),
    ],
)
async def test_failed_search__gives_one_report_and_keeps_the_error(
    reporter: Mock, error: BaseException, outcome: SearchOutcome
) -> None:
    with pytest.raises(type(error)) as raised:
        await _Engine(error).search("news")

    assert raised.value is error
    assert _outcomes(reporter) == [outcome]


@pytest.mark.parametrize("error", [None, _http_status_error(503)])
async def test_failing_reporter__does_not_change_the_search(
    reporter: Mock, error: Exception | None
) -> None:
    reporter.side_effect = RuntimeError("reporter down")

    if error is None:
        assert await _Engine().search("news") == []
    else:
        with pytest.raises(httpx.HTTPStatusError) as raised:
            await _Engine(error).search("news")
        assert raised.value is error

    reporter.assert_called_once()


async def test_no_reporter__search_works() -> None:
    assert await _Engine().search("news") == []


@pytest.mark.parametrize(
    ("responses", "fetch_size", "outcome"),
    [
        # Google leaves out "items" when nothing matches.
        ([httpx.Response(200, json={})], 5, SearchOutcome.SUCCESS),
        (
            [httpx.Response(200, text="<html>blocked</html>")],
            5,
            SearchOutcome.SERVER_ERROR,
        ),
        ([httpx.Response(429, json={"error": {}})], 5, SearchOutcome.CLIENT_ERROR),
        ([httpx.Response(503, text="down")], 5, SearchOutcome.SERVER_ERROR),
        ([httpx.ConnectError("down")], 5, SearchOutcome.SERVER_ERROR),
        (
            [httpx.Response(200, json={"items": []}), httpx.ConnectError("down")],
            20,
            SearchOutcome.SERVER_ERROR,
        ),
    ],
)
async def test_google_swallows_the_failure__report_keeps_the_outcome(
    mocker: Any,
    reporter: Mock,
    responses: list[Any],
    fetch_size: int,
    outcome: SearchOutcome,
) -> None:
    mocker.patch(
        f"{_GOOGLE}.get_google_search_settings",
        return_value=SimpleNamespace(
            is_configured=True,
            search_engine_id="cx",
            api_key="key",
            api_endpoint="https://www.googleapis.com/customsearch/v1",
        ),
    )
    client = Mock(get=AsyncMock(side_effect=responses))
    mocker.patch(f"{_GOOGLE}.client_for", AsyncMock(return_value=client))
    engine = GoogleSearch(
        GoogleConfig(fetch_size=fetch_size), request_context=_context()
    )

    assert await engine.search("news") == []

    assert _outcomes(reporter) == [outcome]


async def test_failed_bing_run__direct_route__is_a_server_error(
    mocker: Any, reporter: Mock
) -> None:
    async def events():
        yield ResponseFailedEvent.model_construct(type="response.failed")

    stream = MagicMock()
    stream.__aiter__.side_effect = events
    mocker.patch(f"{_BING}.get_project_client", return_value=MagicMock())
    mocker.patch(
        "unique_web_search.services.search_engine.utils.grounding.bing.runner.get_openai_client",
        return_value=Mock(responses=Mock(create=AsyncMock(return_value=stream))),
    )
    engine = BingSearch(BingSearchConfig(), request_context=_context())

    assert await engine.search("news") == []

    assert _outcomes(reporter) == [SearchOutcome.SERVER_ERROR]


@pytest.mark.parametrize(
    ("answer", "outcome"),
    [
        ("", SearchOutcome.SERVER_ERROR),
        ("I found no sources.", SearchOutcome.SUCCESS),
    ],
)
async def test_bing_without_results__proxy_route__fails_only_without_text(
    mocker: Any, reporter: Mock, answer: str, outcome: SearchOutcome
) -> None:
    mocker.patch(f"{_BASE}.search_proxy_client_enabled", True)
    client = AsyncMock()
    client.agent_search.search.return_value = Mock(answer=answer, citations=[])
    open_client = mocker.patch(f"{_BASE}.open_search_proxy_client")
    open_client.return_value.__aenter__.return_value = client
    engine = BingSearch(BingSearchConfig(), request_context=_context())

    assert await engine.search("news") == []

    assert _outcomes(reporter) == [outcome]


async def test_custom_api_client_error__uses_the_response_status(
    mocker: Any, reporter: Mock
) -> None:
    mocker.patch(
        "httpx.AsyncClient.request", AsyncMock(return_value=httpx.Response(401))
    )
    mocker.patch.object(CustomAPI, "_report_url_safety", AsyncMock())
    engine = CustomAPI(CustomAPIConfig(), request_context=_context())

    with pytest.raises(ValueError, match="status 401"):
        await engine.search("news")

    assert _outcomes(reporter) == [SearchOutcome.CLIENT_ERROR]


async def test_proxy_error_without_an_envelope__uses_the_response_status(
    mocker: Any, reporter: Mock
) -> None:
    mocker.patch(f"{_BASE}.search_proxy_client_enabled", True)
    mocker.patch(
        "unique_web_search.services.proxy.bridge.env_settings",
        Mock(search_proxy_base_url="http://search-proxy"),
    )
    mocker.patch(
        "httpx.AsyncHTTPTransport.handle_async_request",
        AsyncMock(return_value=httpx.Response(403, text="forbidden")),
    )
    engine = GoogleSearch(GoogleConfig(), request_context=_context())

    with pytest.raises(UniqueSearchProxyClientError):
        await engine.search("news")

    assert _outcomes(reporter) == [SearchOutcome.CLIENT_ERROR]
