"""Tests for the id that ``MCP.call_tool`` sends with every attempt of one call."""

import asyncio
import json
import re
import threading
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Literal, NamedTuple

import pytest

import unique_sdk

TOOL_CALL_ID_FORMAT = re.compile(r"[A-Za-z0-9_.:-]{1,128}")

CALL: dict[str, Any] = {
    "user_id": "user_1",
    "company_id": "company_1",
    "name": "search_documents",
    "messageId": "msg_1",
    "chatId": "chat_1",
    "arguments": {"query": "Q4 revenue"},
}
CALL_BODY = {k: v for k, v in CALL.items() if k not in ("user_id", "company_id")}

Failure = Literal["drop", "500"]


class ReceivedRequest(NamedTuple):
    path: str
    tool_call_id: str | None
    body: Any


class RecordingServer(ThreadingHTTPServer):
    """Records each request, and fails as many of them as ``failures`` lists."""

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), _Handler)
        self.received: list[ReceivedRequest] = []
        self.failures: list[Failure] = []

    @property
    def tool_call_ids(self) -> list[str | None]:
        return [request.tool_call_id for request in self.received]


class _Handler(BaseHTTPRequestHandler):
    server: RecordingServer  # pyright: ignore[reportIncompatibleVariableOverride]

    def do_GET(self) -> None:
        self._answer()

    def do_POST(self) -> None:
        self._answer()

    def _answer(self) -> None:
        raw = self.rfile.read(int(self.headers.get("content-length") or 0))
        self.server.received.append(
            ReceivedRequest(
                path=self.path,
                tool_call_id=self.headers.get("x-tool-call-id"),
                body=json.loads(raw) if raw else None,
            )
        )
        failure = self.server.failures.pop(0) if self.server.failures else None
        if failure == "drop":
            self.close_connection = True
            return
        payload = json.dumps({"object": "mcp.call_tool", "content": []}).encode()
        self.send_response(500 if failure == "500" else 200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format: str, *args: Any) -> None:
        pass


def _call_sync(**extra: Any) -> None:
    unique_sdk.MCP.call_tool(**CALL, **extra)


def _call_async(**extra: Any) -> None:
    asyncio.run(unique_sdk.MCP.call_tool_async(**CALL, **extra))


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch) -> Iterator[RecordingServer]:
    async def no_async_sleep(_: float) -> None:
        return None

    monkeypatch.setattr("unique_sdk._util.time.sleep", lambda _: None)
    monkeypatch.setattr("unique_sdk._util.asyncio.sleep", no_async_sleep)

    recording_server = RecordingServer()
    threading.Thread(target=recording_server.serve_forever, daemon=True).start()
    monkeypatch.setattr(unique_sdk, "api_key", "test-key")
    monkeypatch.setattr(unique_sdk, "app_id", "test-app")
    monkeypatch.setattr(
        unique_sdk, "api_base", f"http://127.0.0.1:{recording_server.server_port}"
    )
    yield recording_server
    recording_server.shutdown()
    recording_server.server_close()


both_variants = pytest.mark.parametrize(
    "call", [_call_sync, _call_async], ids=["sync", "async"]
)


@pytest.mark.ai
@both_variants
@pytest.mark.parametrize(
    "failures",
    [["drop"], ["500"], ["drop", "500"]],
    ids=["dropped-connection", "server-error", "both"],
)
def test_call_tool__keeps_tool_call_id__when_request_is_retried(
    server: RecordingServer, call: Callable[..., None], failures: list[Failure]
) -> None:
    """
    Purpose: Verify every attempt of one call carries the same generated id.
    Why this matters: The id is what tells a retry apart from a new call.
    Setup summary: Fail the first attempts, assert one valid id and one body.
    """
    # Arrange
    server.failures = list(failures)

    # Act
    call()

    # Assert
    assert len(server.received) == len(failures) + 1
    assert len(set(server.tool_call_ids)) == 1
    assert TOOL_CALL_ID_FORMAT.fullmatch(server.tool_call_ids[0] or "")
    assert [request.body for request in server.received] == [CALL_BODY] * (
        len(failures) + 1
    )


@pytest.mark.ai
@both_variants
def test_call_tool__sends_different_ids__for_two_identical_calls(
    server: RecordingServer, call: Callable[..., None]
) -> None:
    """
    Purpose: Verify two calls get two ids even when everything else is equal.
    Why this matters: A deliberate second call must not look like a retry.
    Setup summary: Call twice with the same arguments, assert two distinct ids.
    """
    # Act
    call()
    call()

    # Assert
    assert None not in server.tool_call_ids
    assert len(set(server.tool_call_ids)) == 2


@pytest.mark.ai
@both_variants
def test_call_tool__sends_callers_id_only_as_header__when_given(
    server: RecordingServer, call: Callable[..., None]
) -> None:
    """
    Purpose: Verify a caller's own id is used and stays out of the body.
    Why this matters: Callers that repeat a call themselves need one id for all
    repeats, and unknown body fields are rejected.
    Setup summary: Pass an id, drop the first attempt, check headers and bodies.
    """
    # Arrange
    server.failures = ["drop"]

    # Act
    call(tool_call_id="call-1")

    # Assert
    assert server.tool_call_ids == ["call-1", "call-1"]
    assert [request.body for request in server.received] == [CALL_BODY, CALL_BODY]


@pytest.mark.ai
@both_variants
@pytest.mark.parametrize("tool_call_id", ["", "has space", "a\n", "x" * 129])
def test_call_tool__rejects_unusable_id__before_sending(
    server: RecordingServer, call: Callable[..., None], tool_call_id: str
) -> None:
    """
    Purpose: Verify an id in another format raises instead of being sent.
    Why this matters: A caller that repeats a call must notice its id is unusable.
    Setup summary: Pass an unusable id, assert the error and that nothing was sent.
    """
    # Act / Assert
    with pytest.raises(ValueError, match="tool_call_id"):
        call(tool_call_id=tool_call_id)
    assert server.received == []


@pytest.mark.ai
def test_other_endpoints__send_no_tool_call_id(server: RecordingServer) -> None:
    """
    Purpose: Verify only tool calls carry the id.
    Why this matters: Other requests must stay unchanged.
    Setup summary: List servers, assert the header is absent.
    """
    # Act
    unique_sdk.MCP.list_servers(user_id="user_1", company_id="company_1")

    # Assert
    assert [(request.path, request.tool_call_id) for request in server.received] == [
        ("/mcp/servers", None)
    ]
