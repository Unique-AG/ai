import json
import threading
from collections.abc import Mapping
from typing import Any, ClassVar

import unique_sdk
from unique_sdk import _error

try:
    import requests
except ImportError:
    requests = None


def __getattr__(name: str) -> Any:
    """Import ``httpx``, ``anyio`` or ``aiohttp`` on first access and keep it as a module attribute.

    A missing library is kept as ``None``, as the eager imports did.
    """
    if name in ("httpx", "anyio"):
        try:
            import anyio
            import httpx
        except ImportError:
            globals()["httpx"] = None
            globals()["anyio"] = None
        else:
            globals()["httpx"] = httpx
            globals()["anyio"] = anyio
        return globals()[name]
    if name == "aiohttp":
        try:
            import aiohttp
        except ImportError:
            globals()["aiohttp"] = None
        else:
            globals()["aiohttp"] = aiohttp
        return globals()[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def _async_lib(name: str) -> Any:
    """The async library *name*, imported on first use; ``None`` when it is not installed."""
    if name in globals():
        return globals()[name]
    return __getattr__(name)


def new_default_http_client(*args, **kwargs) -> "HTTPClient":
    impl = RequestsClient
    return impl(*args, **kwargs)


def new_http_client_async_fallback(*args, **kwargs) -> "HTTPClient":
    if _async_lib("httpx"):
        impl = HTTPXClient
    elif _async_lib("aiohttp"):
        impl = AIOHTTPClient
    else:
        impl = NoImportFoundAsyncClient
    return impl(*args, **kwargs)


def new_lazy_http_client_async_fallback() -> "HTTPClient":
    """An async fallback client that imports its HTTP library on first use."""
    return LazyAsyncFallbackClient()


class HTTPClient(object):
    name: ClassVar[str]

    def __init__(
        self,
        async_fallback_client: "HTTPClient | None" = None,
    ):
        self._thread_local = threading.local()
        self._async_fallback_client = async_fallback_client

    def request(self, method, url, headers, post_data=None):
        raise NotImplementedError("HTTPClient subclasses must implement `request`")

    def close(self):
        raise NotImplementedError("HTTPClient subclasses must implement `close`")

    async def request_async(self, method, url, headers, post_data=None):
        if self._async_fallback_client is not None:
            return await self._async_fallback_client.request_async(
                method, url, headers, post_data
            )
        raise NotImplementedError(
            "HTTPClient subclasses must implement `request_async`"
        )

    async def close_async(self):
        if self._async_fallback_client is not None:
            return await self._async_fallback_client.close_async()
        raise NotImplementedError("HTTPClient subclasses must implement `close_async`")


class RequestsClient(HTTPClient):
    name = "requests"

    def __init__(
        self,
        timeout=600,
        session=None,
        async_fallback_client: HTTPClient | None = None,
        **kwargs,
    ):
        super(RequestsClient, self).__init__(
            async_fallback_client=async_fallback_client,
            **kwargs,
        )
        self._timeout = timeout
        self._session = session

        assert requests is not None
        self.requests = requests

    def request(self, method, url, headers, post_data=None):
        return self._request_internal(
            method,
            url,
            headers,
            post_data,
            is_streaming=False,
        )

    def _request_internal(self, method, url, headers, post_data, is_streaming):
        kwargs = {}

        if getattr(self._thread_local, "session", None) is None:
            self._thread_local.session = self._session or self.requests.Session()

        verify = unique_sdk.api_verify_mode

        try:
            try:
                result = self._thread_local.session.request(
                    method,
                    url,
                    headers=headers,
                    data=json.dumps(post_data) if post_data is not None else None,
                    timeout=self._timeout,
                    verify=verify,
                    **kwargs,
                )
            except TypeError as e:
                raise TypeError(
                    "Warning: It looks like your installed version of the "
                    '"requests" library is not compatible with Unique SDK\'s '
                    "usage thereof. (HINT: The most likely cause is that "
                    'your "requests" library is out of date. You can fix '
                    'that by running "pip install -U requests".) The '
                    "underlying error was: %s" % (e,)
                )

            content = result.content
            status_code = result.status_code

        except Exception as e:
            raise _error.APIConnectionError(
                "Unexpected error communicating with Unique. "
                "If this problem persists, let us know at support@unique.ch",
                http_status=500,
                original_error=e,
            )

        return content, status_code, result.headers

    def close(self):
        if getattr(self._thread_local, "session", None) is not None:
            self._thread_local.session.close()


class HTTPXClient(HTTPClient):
    name = "httpx"

    def __init__(
        self,
        timeout: float | None = 600,
        **kwargs,
    ):
        super(HTTPXClient, self).__init__(**kwargs)

        httpx = _async_lib("httpx")
        anyio = _async_lib("anyio")
        assert httpx is not None
        assert anyio is not None

        self.httpx = httpx
        self.anyio = anyio

        self._client_async = httpx.AsyncClient(**kwargs)
        self._client = httpx.Client(**kwargs)
        self._timeout = timeout

    def _get_request_args_kwargs(  # was returning list; tuple is more precise
        self, method: str, url: str, headers: Mapping[str, str], post_data: Any
    ) -> tuple[tuple[str, str], dict[str, Any]]:
        kwargs: dict[str, Any] = {}

        if self._timeout:
            kwargs["timeout"] = self._timeout
        return (
            (method, url),
            {
                "headers": headers,
                "data": json.dumps(post_data) if post_data is not None else None,
                **kwargs,
            },
        )

    def request(
        self,
        method: str,
        url: str,
        headers: Mapping[str, str],
        post_data=None,
    ) -> tuple[bytes, int, Mapping[str, str]]:
        args, kwargs = self._get_request_args_kwargs(method, url, headers, post_data)
        try:
            response = self._client.request(*args, **kwargs)
        except Exception as e:
            raise _error.APIConnectionError(
                "Unexpected error communicating with Unique. "
                "If this problem persists, let us know at support@unique.ch",
                http_status=500,
                original_error=e,
            )

        content = response.content
        status_code = response.status_code
        response_headers = response.headers
        return content, status_code, response_headers

    async def request_async(
        self,
        method: str,
        url: str,
        headers: Mapping[str, str],
        post_data=None,
    ) -> tuple[bytes, int, Mapping[str, str]]:
        args, kwargs = self._get_request_args_kwargs(method, url, headers, post_data)
        try:
            response = await self._client_async.request(*args, **kwargs)
        except Exception as e:
            raise _error.APIConnectionError(
                "Unexpected error communicating with Unique. "
                "If this problem persists, let us know at support@unique.ch",
                http_status=500,
                original_error=e,
            )

        content = response.content
        status_code = response.status_code
        response_headers = response.headers
        return content, status_code, response_headers

    def close(self):
        self._client.close()

    async def close_async(self):
        await self._client_async.aclose()


class AIOHTTPClient(HTTPClient):
    name = "aiohttp"

    def __init__(
        self,
        timeout: float | None = 80,
        **kwargs,
    ):
        super(AIOHTTPClient, self).__init__(**kwargs)

        if _async_lib("aiohttp") is None:
            raise ImportError(
                "Unexpected: tried to initialize AIOHTTPClient but the aiohttp module is not present."
            )

        self._timeout = timeout
        self._cached_session = None

    @property
    def _session(self):
        aiohttp = _async_lib("aiohttp")
        assert aiohttp is not None

        if self._cached_session is None:
            kwargs = {}
            kwargs["connector"] = aiohttp.TCPConnector(verify_ssl=False)
            self._cached_session = aiohttp.ClientSession(**kwargs)

        return self._cached_session

    def request(  # signature must match parent HTTPClient for basedpyright
        self,
        method: str,
        url: str,
        headers: Mapping[str, str],
        post_data: Any = None,
    ) -> tuple[bytes, int, Mapping[str, str]]:
        raise NotImplementedError(
            "AIOHTTPClient does not support synchronous requests."
        )

    def _get_request_args_kwargs(
        self, method: str, url: str, headers: Mapping[str, str], post_data
    ):
        args = (method, url)
        kwargs = {}
        if self._timeout:
            kwargs["timeout"] = self._timeout

        kwargs["headers"] = headers
        kwargs["data"] = json.dumps(post_data)
        return args, kwargs

    async def request_async(
        self,
        method: str,
        url: str,
        headers: Mapping[str, str],
        post_data=None,
    ) -> tuple[bytes, int, Mapping[str, str]]:
        (
            content,
            status_code,
            response_headers,
        ) = await self._internal_request_async(
            method, url, headers, post_data=post_data
        )

        return (await content.read()), status_code, response_headers

    async def _internal_request_async(
        self, method: str, url: str, headers: Mapping[str, str], post_data=None
    ):
        args, kwargs = self._get_request_args_kwargs(method, url, headers, post_data)
        try:
            response = await self._session.request(*args, **kwargs)
        except Exception as e:
            raise _error.APIConnectionError(
                "Unexpected error communicating with Unique. "
                "If this problem persists, let us know at support@unique.ch",
                http_status=500,
                original_error=e,
            )

        content = response.content
        status_code = response.status
        response_headers = response.headers
        return content, status_code, response_headers

    def close(self):
        pass

    async def close_async(self):
        await self._session.close()


class NoImportFoundAsyncClient(HTTPClient):
    def __init__(self, **kwargs):
        super(NoImportFoundAsyncClient, self).__init__(**kwargs)

    @staticmethod
    def raise_async_client_import_error():
        raise ImportError(
            (
                "Import httpx and aiohttp not found. To make async http requests,"
                "you must either install httpx or aiohttp."
            )
        )

    async def request_async(
        self, method: str, url: str, headers: Mapping[str, str], post_data=None
    ):
        self.raise_async_client_import_error()

    async def request_stream_async(
        self, method: str, url: str, headers: Mapping[str, str], post_data=None
    ):
        self.raise_async_client_import_error()

    async def close_async(self):
        self.raise_async_client_import_error()


class LazyAsyncFallbackClient(HTTPClient):
    """Async fallback that builds the real client on first use.

    Building it imports ``httpx`` or ``aiohttp``, which a process that only
    makes sync requests never needs.
    """

    def __init__(self) -> None:
        super().__init__()
        self._resolved: HTTPClient | None = None
        self._resolve_lock = threading.Lock()

    def _resolve(self) -> HTTPClient:
        """Return the real client; threads racing on first use share one."""
        if self._resolved is None:
            with self._resolve_lock:
                if self._resolved is None:
                    self._resolved = new_http_client_async_fallback()
        return self._resolved

    def request(
        self,
        method: str,
        url: str,
        headers: Mapping[str, str],
        post_data: Any = None,
    ) -> tuple[Any, int, Mapping[str, str]]:
        """Send a sync request through the real client."""
        return self._resolve().request(method, url, headers, post_data)

    def close(self) -> None:
        """Close the real client if one was built."""
        if self._resolved is not None:
            self._resolved.close()

    async def request_async(
        self,
        method: str,
        url: str,
        headers: Mapping[str, str],
        post_data: Any = None,
    ) -> tuple[Any, int, Mapping[str, str]]:
        """Send an async request through the real client."""
        return await self._resolve().request_async(method, url, headers, post_data)

    async def close_async(self) -> None:
        """Close the real client if one was built."""
        if self._resolved is not None:
            await self._resolved.close_async()
