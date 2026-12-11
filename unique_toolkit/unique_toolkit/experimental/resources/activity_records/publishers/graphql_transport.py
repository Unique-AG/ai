"""Activity records over the intake's ``submitEvents`` GraphQL mutation, ported from the Node
``GraphqlActivityEventTransport``."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Sequence
from typing import Annotated, Any, Final, NoReturn

import httpx
from pydantic import (
    AnyHttpUrl,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    TypeAdapter,
    ValidationError,
)

from unique_toolkit.experimental.resources.activity_records.config import (
    ActivityRecordsConfig,
)
from unique_toolkit.experimental.resources.activity_records.json_size import (
    json_byte_length,
    json_bytes,
)
from unique_toolkit.experimental.resources.activity_records.prepare import (
    WireEvent,
    to_last_error,
)
from unique_toolkit.experimental.resources.activity_records.protocols import (
    Delivered,
    Delivery,
    Failed,
    Partial,
)

SUBMIT_EVENTS_MUTATION: Final = "mutation($events:[CloudEventInput!]!){ submitEvents(events:$events){ accepted eventCount } }"
# A healthy intake answers in a few hundred bytes; the cap only bounds a misbehaving one.
MAX_RESPONSE_BYTES: Final = 1_048_576

_BAD_INPUT_CODES: Final = frozenset({"BAD_USER_INPUT", "GRAPHQL_VALIDATION_FAILED"})
_UNAVAILABLE_CODES: Final = {
    "FORBIDDEN": "graphql_forbidden",
    "SERVICE_UNAVAILABLE": "graphql_service_unavailable",
    "INTERNAL_SERVER_ERROR": "graphql_internal_server_error",
}
_GRAPHQL_ACTOR_TYPES: Final = {"user": "User", "service": "Service"}
_INVALID_RESPONSE: Final = Failed("invalid_response", "invalid_response")
_HIDE_INPUT: Final = ConfigDict(hide_input_in_errors=True)
# Empty counts as unset, as in Node; any other value must be an http(s) URL.
_API_URL: Final = TypeAdapter(
    Annotated[AnyHttpUrl | None, BeforeValidator(lambda value: value or None)],
    config=_HIDE_INPUT,
)
# Node's cap; with the relay's settle margin a request always ends inside the lease.
_REQUEST_TIMEOUT_MS: Final = TypeAdapter(
    Annotated[int, Field(gt=0, le=44_999)], config=_HIDE_INPUT
)


class _ErrorExtensions(BaseModel):
    """``extensions`` of one GraphQL error, checked as Node's zod schema does."""

    model_config = ConfigDict(strict=True)

    code: str
    # A missing key is allowed; null or [] fails, as in Node's zod schema.
    eventIds: list[str] = Field(default_factory=list, min_length=1)


class _GraphqlError(BaseModel):
    """One entry of a GraphQL ``errors`` list."""

    extensions: _ErrorExtensions


_GRAPHQL_ERRORS: Final = TypeAdapter(
    Annotated[list[_GraphqlError], Field(min_length=1)]
)


class GraphqlTransport:
    """Sends each batch as one ``submitEvents`` request; only a 2xx that accepts every event
    and carries no ``errors`` is ``Delivered``. Reads ``ActivityRecordsConfig`` at init."""

    request_overhead_bytes = json_byte_length(
        {"query": SUBMIT_EVENTS_MUTATION, "variables": {"events": []}}
    ) - json_byte_length([])

    def __init__(
        self,
        service_id: str,
        *,
        http_transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        settings = ActivityRecordsConfig()
        api_url = _API_URL.validate_python(settings.api_url)
        if api_url is None:
            raise ValueError(
                "ACTIVITY_RECORDS_API_URL is required for the GraphQL transport"
            )
        self._endpoint = f"{str(api_url).rstrip('/')}/graphql"
        timeout_ms = _REQUEST_TIMEOUT_MS.validate_python(
            settings.request_timeout_ms or 30_000
        )
        self._timeout_seconds = timeout_ms / 1000
        self._service_id = service_id
        # asyncio.timeout bounds the whole request; httpx's own timeouts are per phase.
        # Like Node's fetch, ignore proxy variables and .netrc.
        self._client = httpx.AsyncClient(
            transport=http_transport,
            timeout=None,
            follow_redirects=False,
            trust_env=False,
        )

    async def close(self) -> None:
        """Close the HTTP client; the transport cannot send after this."""
        await self._client.aclose()

    async def send(self, company_id: str, events: Sequence[WireEvent]) -> Delivery:
        """Send one company's batch as one request. Never raises: a failure is ``Failed``."""
        try:
            body = json_bytes(
                {
                    "query": SUBMIT_EVENTS_MUTATION,
                    "variables": {"events": [_to_graphql_event(e) for e in events]},
                }
            )
        except (AttributeError, KeyError, TypeError, UnicodeError):
            # An event without data or data.actor, or with a lone surrogate, can never be sent.
            return Failed("rejected", "invalid_event")

        try:
            async with (
                asyncio.timeout(self._timeout_seconds),
                self._client.stream(
                    "POST",
                    self._endpoint,
                    content=body,
                    headers={
                        "content-type": "application/json",
                        # Uncompressed, so the response cap counts the bytes received.
                        "accept-encoding": "identity",
                        "x-service-id": self._service_id,
                        "x-company-id": company_id,
                    },
                ) as response,
            ):
                status = response.status_code
                if not 200 <= status < 300:
                    # 400 and 413 refuse the batch itself; any other status is about the intake.
                    reason = "rejected" if status in (400, 413) else "unavailable"
                    return Failed(reason, f"http_{status}")
                answer = await _read_json(response)
        except TimeoutError:
            return Failed("timeout", "timeout")
        except httpx.TimeoutException as error:
            return Failed("timeout", to_last_error(error))
        except Exception as error:
            return Failed("unavailable", to_last_error(error))
        return _to_delivery(answer, events)


def _to_graphql_event(event: WireEvent) -> WireEvent:
    data = event["data"]
    actor = data["actor"]
    actor_type = _GRAPHQL_ACTOR_TYPES.get(actor.get("type"))
    return {**event, "data": {**data, "actor": {**actor, "type": actor_type}}}


async def _read_json(response: httpx.Response) -> Any:
    """``None`` for a body over the cap or not JSON, which the answer checks then refuse."""
    # The cap counts decoded bytes, so a compressed answer could grow past it.
    if response.headers.get("content-encoding", "identity") != "identity":
        return None
    declared = response.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > MAX_RESPONSE_BYTES:
        return None
    body = bytearray()
    async for chunk in response.aiter_bytes():
        body += chunk
        if len(body) > MAX_RESPONSE_BYTES:
            return None
    try:
        # As Node reads it: invalid UTF-8 replaced, NaN and Infinity refused.
        return json.loads(
            body.decode("utf-8", errors="replace"), parse_constant=_refuse_constant
        )
    except (ValueError, RecursionError):
        return None


def _refuse_constant(constant: str) -> NoReturn:
    raise ValueError(constant)


def _to_delivery(answer: Any, events: Sequence[WireEvent]) -> Delivery:
    """Settle a 2xx answer; only a full confirmation without ``errors`` is ``Delivered``."""
    # Any errors value but null or [] makes the answer a failure, whatever its data says.
    if isinstance(answer, dict) and answer.get("errors") not in (None, []):
        return _errors_delivery(answer, events)
    match answer:
        case {
            "data": {
                "submitEvents": {"accepted": bool(accepted), "eventCount": int(count)}
            }
        } if not isinstance(count, bool):
            if not accepted:
                return Failed("invalid_response", "not_accepted")
            if count != len(events):
                return Failed("invalid_response", "event_count_mismatch")
            return Delivered()
        case _:
            return _INVALID_RESPONSE


def _errors_delivery(answer: dict[str, Any], events: Sequence[WireEvent]) -> Delivery:
    """Settle an answer that carries ``errors`` by its GraphQL error codes."""
    try:
        errors = _GRAPHQL_ERRORS.validate_python(answer["errors"])
    except ValidationError:
        return _INVALID_RESPONSE
    if answer.get("data") is None and all(
        error.extensions.code in _BAD_INPUT_CODES for error in errors
    ):
        return Failed("rejected", "graphql_bad_user_input")
    # A second error could name more refused events, so settle no row on the first alone.
    if len(errors) > 1:
        return _INVALID_RESPONSE

    first = errors[0].extensions
    if first.code in _UNAVAILABLE_CODES:
        return Failed("unavailable", _UNAVAILABLE_CODES[first.code])
    if first.code != "EVENTS_REJECTED" or not first.eventIds:
        return _INVALID_RESPONSE
    rejected = frozenset(first.eventIds)
    # An id the batch did not send matches no row, so what was stored is unknown.
    if not rejected <= {event.get("id") for event in events}:
        return Failed("invalid_response", "event_ids_mismatch")
    return Partial(rejected, "graphql_events_rejected")
