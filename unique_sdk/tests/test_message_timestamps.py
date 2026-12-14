import json
import time
from collections.abc import Iterator
from datetime import datetime, timezone
from typing import Any

import httpx
import pytest

import unique_sdk
from unique_sdk._http_client import HTTPXClient
from unique_sdk.api_resources._message import Message

COMPLETED_AT = datetime(2026, 12, 9, 10, 0, 0, tzinfo=timezone.utc)
STOPPED_AT = datetime(2026, 12, 9, 9, 59, 30, 500000, tzinfo=timezone.utc)
MESSAGE = {"id": "msg_1", "object": "message", "chatId": "chat_1"}


@pytest.fixture
def sent_bodies(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[dict[str, Any]]]:
    bodies: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        bodies.append(json.loads(request.content))
        return httpx.Response(200, json=MESSAGE)

    client = HTTPXClient()
    transport = httpx.MockTransport(handler)
    client._client = httpx.Client(transport=transport)
    client._client_async = httpx.AsyncClient(transport=transport)
    monkeypatch.setattr(unique_sdk, "default_http_client", client)
    monkeypatch.setattr(unique_sdk, "api_key", "ukey_test")
    monkeypatch.setattr(unique_sdk, "app_id", "app_test")
    yield bodies


@pytest.mark.ai
def test_message_modify__datetime_timestamps__sends_iso_strings(
    sent_bodies: list[dict[str, Any]],
) -> None:
    """Purpose: Verify datetime timestamps survive the JSON body encoding as ISO 8601 strings.
    Why this matters: The params are typed as datetime; json.dumps cannot encode one and the call crashed.
    Setup summary: Send Message.modify through the real requestor and HTTP client to a mock transport.
    """
    Message.modify(
        user_id="user_1",
        company_id="company_1",
        id="msg_1",
        chatId="chat_1",
        completedAt=COMPLETED_AT,
        stoppedStreamingAt=STOPPED_AT,
    )

    assert sent_bodies[0]["completedAt"] == "2026-12-09T10:00:00+00:00"
    assert sent_bodies[0]["stoppedStreamingAt"] == "2026-12-09T09:59:30.500000+00:00"


@pytest.mark.ai
async def test_message_create_async__datetime_completed_at__sends_iso_string(
    sent_bodies: list[dict[str, Any]],
) -> None:
    """Purpose: Verify the async create encodes a datetime completedAt the same way.
    Why this matters: Conduct writes segments with the async calls.
    Setup summary: Send Message.create_async through the real async HTTP client to a mock transport.
    """
    await Message.create_async(
        user_id="user_1",
        company_id="company_1",
        chatId="chat_1",
        assistantId="assistant_1",
        role="ASSISTANT",
        text="Done",
        completedAt=COMPLETED_AT,
    )

    assert sent_bodies[0]["completedAt"] == "2026-12-09T10:00:00+00:00"


@pytest.mark.ai
def test_message_modify__string_timestamp__is_sent_unchanged(
    sent_bodies: list[dict[str, Any]],
) -> None:
    """Purpose: Verify a timestamp passed as a string is sent as given.
    Why this matters: unique_toolkit already passes formatted strings for these fields.
    Setup summary: Send Message.modify with a string completedAt to a mock transport.
    """
    Message.modify(
        user_id="user_1",
        company_id="company_1",
        id="msg_1",
        chatId="chat_1",
        completedAt="2026-12-09 10:00:00.000000",
    )

    assert sent_bodies[0]["completedAt"] == "2026-12-09 10:00:00.000000"


@pytest.fixture
def zurich_local_time(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("TZ", "Europe/Zurich")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


@pytest.mark.ai
@pytest.mark.usefixtures("zurich_local_time")
def test_message_modify__naive_datetime__sends_it_as_utc(
    sent_bodies: list[dict[str, Any]],
) -> None:
    """Purpose: Verify a naive datetime is read as UTC whatever the machine's time zone.
    Why this matters: Every request body is encoded here; shifting naive values by the local offset would change existing callers' filters.
    Setup summary: Pin local time to Europe/Zurich (UTC+1 in December) and send a naive completedAt.
    """
    Message.modify(
        user_id="user_1",
        company_id="company_1",
        id="msg_1",
        chatId="chat_1",
        completedAt=datetime(2026, 12, 9, 10, 0, 0),
    )

    assert sent_bodies[0]["completedAt"] == "2026-12-09T10:00:00+00:00"
