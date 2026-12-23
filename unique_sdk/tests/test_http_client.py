# import threading
from unittest.mock import AsyncMock, MagicMock, Mock, patch

import pytest

from unique_sdk import _error
from unique_sdk._error import APIConnectionError
from unique_sdk._http_client import (
    AIOHTTPClient,
    HTTPXClient,
    NoImportFoundAsyncClient,
    RequestsClient,
    new_default_http_client,
    new_http_client_async_fallback,
)


# Mock requests, httpx, and aiohttp to simulate dependencies
@pytest.fixture
def mock_requests():
    with patch("unique_sdk._http_client.requests") as mock_requests:
        yield mock_requests


@pytest.fixture
def mock_httpx():
    with patch("unique_sdk._http_client.httpx") as mock_httpx:
        mock_httpx.AsyncClient.return_value.request = AsyncMock()
        yield mock_httpx


@pytest.fixture
def mock_anyio():
    with patch("unique_sdk._http_client.anyio") as mock_anyio:
        yield mock_anyio


@pytest.fixture
def mock_aiohttp():
    with patch("unique_sdk._http_client.aiohttp") as mock_aiohttp:
        mock_aiohttp.ClientSession.return_value.close = AsyncMock()
        mock_aiohttp.ClientSession.return_value.request = AsyncMock()
        yield mock_aiohttp


@pytest.fixture
def mock_threading():
    with patch("unique_sdk._http_client.threading.local") as mock_local:
        mock_local_instance = Mock()
        mock_local.return_value = mock_local_instance
        yield mock_local_instance


# Testing new_default_http_client
@patch("unique_sdk._http_client.requests")
def test_new_default_http_client(mock_requests, mock_anyio):
    mock_requests.return_value = "check"
    mock_anyio.return_value = True
    client = new_default_http_client()
    assert isinstance(client, RequestsClient)


# Testing new_http_client_async_fallback
def test_new_http_client_async_fallback_httpx(mock_httpx, mock_anyio):
    mock_httpx.return_value = True
    mock_anyio.return_value = True
    client = new_http_client_async_fallback()
    assert isinstance(client, HTTPXClient)


def test_new_http_client_async_fallback_aiohttp(mock_aiohttp, mock_anyio):
    mock_anyio.return_value = None
    mock_aiohttp.return_value = True
    with patch("unique_sdk._http_client.httpx", None):
        client = new_http_client_async_fallback()
    assert isinstance(client, AIOHTTPClient)


def test_new_http_client_async_fallback_no_imports(mock_anyio):
    mock_anyio.return_value = None
    with (
        patch("unique_sdk._http_client.httpx", None),
        patch("unique_sdk._http_client.aiohttp", None),
    ):
        client = new_http_client_async_fallback()
    assert isinstance(client, NoImportFoundAsyncClient)


# Testing RequestsClient
def test_requests_client_sync(mock_requests):
    # Mock response from requests
    mock_response = Mock()
    mock_response.content = b"mocked response"
    mock_response.status_code = 200
    mock_response.headers = {"content-type": "application/json"}
    mock_requests.Session.return_value.request.return_value = mock_response

    client = RequestsClient()
    content, status, headers = client.request(
        "GET", "https://mock-url", {"header": "value"}
    )

    assert content == b"mocked response"
    assert status == 200
    assert headers["content-type"] == "application/json"


def test_requests_client_error(mock_requests):
    mock_requests.Session.return_value.request.side_effect = Exception("Network error")

    client = RequestsClient()

    with pytest.raises(_error.APIConnectionError):
        client.request("GET", "https://mock-url", {"header": "value"})


def test_requests_client_close(mock_requests, mock_threading):
    # Simulate a session in the thread local storage
    mock_threading.session = mock_requests.Session.return_value

    client = RequestsClient()

    # Close the client, which should close the session
    client.close()

    # Ensure the session's close method was called
    mock_threading.session.close.assert_called_once()

    # After closing, thread-local session should still exist but closed
    assert mock_threading.session is not None


def test_requests_client_no_session_to_close(mock_requests, mock_threading):
    # Simulate that there's no session in thread local
    mock_threading.session = None

    client = RequestsClient()

    # Closing should not raise any errors or try to close a non-existent session
    client.close()

    # Ensure that no close was attempted
    if mock_threading.session is not None:
        mock_threading.session.close.assert_not_called()


# Testing HTTPXClient
@pytest.mark.asyncio
async def test_httpx_client_async_request(mock_httpx, mock_anyio):
    mock_response = Mock()
    mock_response.content = b"async response"
    mock_response.status_code = 200
    mock_response.headers = {"content-type": "application/json"}
    mock_httpx.AsyncClient.return_value.request.return_value = mock_response

    client = HTTPXClient()
    content, status, headers = await client.request_async(
        "GET", "https://mock-url", {"header": "value"}
    )

    assert content == b"async response"
    assert status == 200
    assert headers["content-type"] == "application/json"


def test_httpx_client_sync_request(mock_httpx, mock_anyio):
    mock_response = Mock()
    mock_response.content = b"sync response"
    mock_response.status_code = 200
    mock_response.headers = {"content-type": "application/json"}
    mock_httpx.Client.return_value.request.return_value = mock_response

    client = HTTPXClient()
    content, status, headers = client.request(
        "GET", "https://mock-url", {"header": "value"}
    )

    assert content == b"sync response"
    assert status == 200
    assert headers["content-type"] == "application/json"


# Testing AIOHTTPClient
@pytest.mark.asyncio
async def test_aiohttp_client_async_request(mock_aiohttp):
    mock_response = Mock()
    mock_response.content.read = AsyncMock(return_value=b"async aiohttp response")
    mock_response.status = 200
    mock_response.headers = {"content-type": "application/json"}
    mock_aiohttp.ClientSession.return_value.request.return_value = mock_response

    client = AIOHTTPClient()
    content, status, headers = await client.request_async(
        "GET", "https://mock-url", {"header": "value"}
    )

    assert content == b"async aiohttp response"
    assert status == 200
    assert headers["content-type"] == "application/json"


@pytest.mark.asyncio
async def test_aiohttp_client_async_error(mock_aiohttp):
    mock_aiohttp.ClientSession.return_value.request.side_effect = Exception(
        "Network error"
    )

    client = AIOHTTPClient()

    with pytest.raises(_error.APIConnectionError):
        await client.request_async("GET", "https://mock-url", {"header": "value"})


@pytest.mark.asyncio
async def test_aiohttp_client_close(mock_aiohttp):
    client = AIOHTTPClient()
    await client.close_async()
    assert mock_aiohttp.ClientSession.return_value.close.called


# Testing NoImportFoundAsyncClient
@pytest.mark.asyncio
async def test_no_import_found_async_client_request_error():
    client = NoImportFoundAsyncClient()
    with pytest.raises(ImportError):
        await client.request_async("GET", "https://mock-url", {"header": "value"})


@pytest.mark.asyncio
async def test_no_import_found_async_client_close_error():
    client = NoImportFoundAsyncClient()
    with pytest.raises(ImportError):
        await client.close_async()


def test_requests_client_raises_api_connection_error_with_original_error(mock_requests):
    mock_requests.Session.return_value.request.side_effect = Exception("Network error")

    client = RequestsClient()

    with pytest.raises(APIConnectionError) as excinfo:
        client.request("GET", "https://mock-url", {"header": "value"})

    assert "(Original error) Network error" in str(excinfo.value)


def test_async_libraries_not_imported_until_first_async_use():
    """Importing the SDK and building a sync client loads no async HTTP library.

    Guards CLI start time against a later eager import.
    """
    import subprocess
    import sys

    code = (
        "import sys, unique_sdk\n"
        "from unique_sdk._http_client import new_default_http_client, "
        "new_lazy_http_client_async_fallback\n"
        "new_default_http_client(async_fallback_client=new_lazy_http_client_async_fallback())\n"
        "loaded = [m for m in ('httpx', 'anyio', 'aiohttp') if m in sys.modules]\n"
        "assert not loaded, loaded\n"
    )
    subprocess.run([sys.executable, "-c", code], check=True)


@pytest.mark.asyncio
async def test_lazy_fallback_resolves_on_first_async_request():
    """The async fallback client is built on the first async request and reused after."""
    from unique_sdk._http_client import LazyAsyncFallbackClient

    inner = MagicMock()
    inner.request_async = AsyncMock(return_value=(b"{}", 200, {}))
    with patch(
        "unique_sdk._http_client.new_http_client_async_fallback", return_value=inner
    ) as factory:
        client = LazyAsyncFallbackClient()
        factory.assert_not_called()
        assert await client.request_async("GET", "http://x", {}) == (b"{}", 200, {})
        await client.request_async("GET", "http://x", {})
        factory.assert_called_once()
