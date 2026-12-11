from __future__ import annotations

import asyncio
import gzip
import json
from collections.abc import AsyncIterator, Callable
from typing import Any

import httpx
import pytest
from pydantic import ValidationError

from unique_toolkit.experimental.resources.activity_records.config import (
    ActivityRecordsConfig,
)
from unique_toolkit.experimental.resources.activity_records.json_size import (
    json_byte_length,
)
from unique_toolkit.experimental.resources.activity_records.protocols import (
    Delivered,
    Delivery,
    Failed,
    Partial,
)
from unique_toolkit.experimental.resources.activity_records.publishers.graphql_transport import (
    MAX_RESPONSE_BYTES,
    SUBMIT_EVENTS_MUTATION,
    GraphqlTransport,
)
from unique_toolkit.experimental.resources.activity_records.schemas import (
    ActivityActor,
    ActivityCloudEvent,
    ActivityEventData,
)

pytestmark = pytest.mark.ai

FIRST_ID = "00000000-0000-4000-8000-000000000001"
SECOND_ID = "00000000-0000-4000-8000-000000000002"
EVENTS = [
    ActivityCloudEvent(
        id=event_id,
        source="web-search",
        type="web-search.tool.called",
        data=ActivityEventData(
            actor=ActivityActor(id="user-1", type=actor_type),
            company_id="company-1",
        ),
    ).to_wire()
    for event_id, actor_type in ((FIRST_ID, "user"), (SECOND_ID, "service"))
]
ACCEPTED = {"data": {"submitEvents": {"accepted": True, "eventCount": 2}}}

Handler = Callable[[httpx.Request], Any]


def errors(*codes: str, data: Any = None, **extensions: Any) -> dict[str, Any]:
    return {
        "data": data,
        "errors": [{"extensions": {"code": code, **extensions}} for code in codes],
    }


@pytest.fixture(autouse=True)
def api_env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    monkeypatch.setenv("ACTIVITY_RECORDS_API_URL", "http://intake.test/")
    monkeypatch.delenv("ACTIVITY_RECORDS_REQUEST_TIMEOUT_MS", raising=False)
    return monkeypatch


async def send(handler: Handler, events: list[dict[str, Any]] = EVENTS) -> Delivery:
    transport = GraphqlTransport(
        "node-chat", http_transport=httpx.MockTransport(handler)
    )
    try:
        return await transport.send("company-1", events)
    finally:
        await transport.close()


def answer(body: Any, status: int = 200) -> Handler:
    return lambda _request: httpx.Response(status, json=body)


@pytest.mark.parametrize(("event", "graphql_type"), zip(EVENTS, ["User", "Service"]))
async def test_posts_the_mutation_with_the_service_and_company_headers(
    event: dict[str, Any], graphql_type: str
) -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            200, json={"data": {"submitEvents": {"accepted": True, "eventCount": 1}}}
        )

    assert await send(handler, [event]) == Delivered()

    [request] = requests
    assert (request.method, str(request.url)) == ("POST", "http://intake.test/graphql")
    assert request.headers["content-type"] == "application/json"
    assert request.headers["accept-encoding"] == "identity"
    assert request.headers["x-service-id"] == "node-chat"
    assert request.headers["x-company-id"] == "company-1"
    body = json.loads(request.content)
    [sent] = body["variables"]["events"]
    assert (
        len(request.content) - json_byte_length([sent])
        == GraphqlTransport.request_overhead_bytes
    )
    actor = {**event["data"]["actor"], "type": graphql_type}
    assert body == {
        "query": SUBMIT_EVENTS_MUTATION,
        "variables": {"events": [{**event, "data": {**event["data"], "actor": actor}}]},
    }


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        (ACCEPTED, Delivered()),
        ({**ACCEPTED, "errors": []}, Delivered()),
        (errors("BAD_USER_INPUT"), Failed("rejected", "graphql_bad_user_input")),
        (
            errors("GRAPHQL_VALIDATION_FAILED", "BAD_USER_INPUT"),
            Failed("rejected", "graphql_bad_user_input"),
        ),
        (
            errors("EVENTS_REJECTED", eventIds=[SECOND_ID]),
            Partial(frozenset({SECOND_ID}), "graphql_events_rejected"),
        ),
        (errors("EVENTS_REJECTED"), Failed("invalid_response", "invalid_response")),
        (
            errors("EVENTS_REJECTED", eventIds=[]),
            Failed("invalid_response", "invalid_response"),
        ),
        (
            errors("FORBIDDEN", eventIds=None),
            Failed("invalid_response", "invalid_response"),
        ),
        (
            errors("BAD_USER_INPUT", eventIds=None),
            Failed("invalid_response", "invalid_response"),
        ),
        (
            errors("EVENTS_REJECTED", eventIds=[SECOND_ID, "not-sent"]),
            Failed("invalid_response", "event_ids_mismatch"),
        ),
        (errors("FORBIDDEN"), Failed("unavailable", "graphql_forbidden")),
        (
            errors("SERVICE_UNAVAILABLE"),
            Failed("unavailable", "graphql_service_unavailable"),
        ),
        (
            errors("INTERNAL_SERVER_ERROR"),
            Failed("unavailable", "graphql_internal_server_error"),
        ),
        (errors("SOMETHING_ELSE"), Failed("invalid_response", "invalid_response")),
        (
            errors("EVENTS_REJECTED", "SERVICE_UNAVAILABLE", eventIds=[SECOND_ID]),
            Failed("invalid_response", "invalid_response"),
        ),
        (
            errors("EVENTS_REJECTED", "EVENTS_REJECTED", eventIds=[SECOND_ID]),
            Failed("invalid_response", "invalid_response"),
        ),
        (
            errors("BAD_USER_INPUT", data=ACCEPTED["data"]),
            Failed("invalid_response", "invalid_response"),
        ),
        (
            {**ACCEPTED, "errors": [{"message": "no code"}]},
            Failed("invalid_response", "invalid_response"),
        ),
        *[
            (
                {**ACCEPTED, "errors": value},
                Failed("invalid_response", "invalid_response"),
            )
            for value in ("", {}, False, 0)
        ],
        ({"data": {}}, Failed("invalid_response", "invalid_response")),
        (
            {"data": {"submitEvents": {"accepted": "true", "eventCount": 2}}},
            Failed("invalid_response", "invalid_response"),
        ),
        (
            {"data": {"submitEvents": {"accepted": True, "eventCount": True}}},
            Failed("invalid_response", "invalid_response"),
        ),
        (
            {"data": {"submitEvents": {"accepted": True, "eventCount": 2.0}}},
            Failed("invalid_response", "invalid_response"),
        ),
        (
            {"data": {"submitEvents": {"accepted": False, "eventCount": 2}}},
            Failed("invalid_response", "not_accepted"),
        ),
        (
            {"data": {"submitEvents": {"accepted": True, "eventCount": 1}}},
            Failed("invalid_response", "event_count_mismatch"),
        ),
    ],
)
async def test_settles_a_2xx_answer_by_its_body(body: Any, expected: Delivery) -> None:
    assert await send(answer(body)) == expected


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (400, Failed("rejected", "http_400")),
        (413, Failed("rejected", "http_413")),
        (403, Failed("unavailable", "http_403")),
        (500, Failed("unavailable", "http_500")),
        (503, Failed("unavailable", "http_503")),
    ],
)
async def test_settles_a_non_2xx_answer_by_its_status(
    status: int, expected: Delivery
) -> None:
    assert await send(answer(ACCEPTED, status)) == expected


async def test_does_not_follow_a_redirect() -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(
            307, headers={"location": "http://elsewhere.test/graphql"}
        )

    assert await send(handler) == Failed("unavailable", "http_307")
    assert len(calls) == 1


OVER_THE_CAP = json.dumps({**ACCEPTED, "pad": "x" * MAX_RESPONSE_BYTES}).encode()


async def _chunked(body: bytes) -> AsyncIterator[bytes]:
    yield body


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, content=b"<html>secret</html>"),
        httpx.Response(200, content=_chunked(OVER_THE_CAP)),
        httpx.Response(
            200, content=json.dumps(ACCEPTED), headers={"content-length": "2000000"}
        ),
        httpx.Response(200, content=json.dumps({**ACCEPTED, "pad": float("nan")})),
        httpx.Response(200, content=b"\xef\xbb\xbf" + json.dumps(ACCEPTED).encode()),
        httpx.Response(
            200,
            content=gzip.compress(json.dumps(ACCEPTED).encode()),
            headers={"content-encoding": "gzip"},
        ),
    ],
    ids=[
        "not-json",
        "over-the-cap",
        "declared-over-the-cap",
        "nan",
        "bom",
        "compressed",
    ],
)
async def test_an_unreadable_body_is_an_invalid_response(
    response: httpx.Response,
) -> None:
    assert await send(lambda _request: response) == Failed(
        "invalid_response", "invalid_response"
    )


async def test_invalid_utf8_in_a_string_does_not_spoil_the_answer() -> None:
    body = json.dumps({**ACCEPTED, "note": "?"}).encode().replace(b"?", b"\xff")

    assert await send(lambda _request: httpx.Response(200, content=body)) == Delivered()


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (httpx.ConnectError, Failed("unavailable", "ConnectError")),
        (httpx.ConnectTimeout, Failed("timeout", "ConnectTimeout")),
    ],
)
async def test_an_httpx_error_is_unavailable_unless_it_is_a_timeout(
    error: type[httpx.TransportError], expected: Delivery
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise error("secret", request=request)

    assert await send(handler) == expected


async def test_no_answer_within_the_request_timeout_is_a_timeout(
    api_env: pytest.MonkeyPatch,
) -> None:
    api_env.setenv("ACTIVITY_RECORDS_REQUEST_TIMEOUT_MS", "10")

    async def handler(_request: httpx.Request) -> httpx.Response:
        await asyncio.sleep(1)
        return httpx.Response(200, json=ACCEPTED)

    assert await send(handler) == Failed("timeout", "timeout")


@pytest.mark.parametrize(
    "data",
    [{"companyId": "company-1"}, {**EVENTS[0]["data"], "targetName": "\ud800"}],
    ids=["no-actor", "lone-surrogate"],
)
async def test_an_event_that_cannot_be_encoded_is_rejected_without_a_request(
    data: dict[str, Any],
) -> None:
    calls: list[httpx.Request] = []
    event = {**EVENTS[0], "data": data}

    assert await send(calls.append, [event]) == Failed("rejected", "invalid_event")
    assert calls == []


@pytest.mark.parametrize("timeout", ["0", "45000", "soon"])
def test_an_invalid_request_timeout_fails_the_transport_only(
    api_env: pytest.MonkeyPatch, timeout: str
) -> None:
    api_env.setenv("ACTIVITY_RECORDS_REQUEST_TIMEOUT_MS", timeout)

    with pytest.raises(ValidationError):
        GraphqlTransport("node-chat")
    ActivityRecordsConfig()


@pytest.mark.parametrize(
    "unset_url",
    [
        lambda env: env.delenv("ACTIVITY_RECORDS_API_URL"),
        lambda env: env.setenv("ACTIVITY_RECORDS_API_URL", ""),
    ],
    ids=["missing", "empty"],
)
def test_the_api_url_is_required_by_the_transport_only(
    api_env: pytest.MonkeyPatch, unset_url: Callable[[pytest.MonkeyPatch], None]
) -> None:
    unset_url(api_env)

    with pytest.raises(ValueError, match="ACTIVITY_RECORDS_API_URL is required"):
        GraphqlTransport("node-chat")
    assert not ActivityRecordsConfig().api_url


@pytest.mark.parametrize("url", ["intake.test:4000", "ftp://intake.test", "http://"])
def test_an_api_url_that_is_not_http_fails_the_transport_only_without_echoing_it(
    api_env: pytest.MonkeyPatch, url: str
) -> None:
    api_env.setenv("ACTIVITY_RECORDS_API_URL", url)

    with pytest.raises(ValidationError) as error:
        GraphqlTransport("node-chat")
    assert url not in str(error.value)
    assert ActivityRecordsConfig().api_url == url
