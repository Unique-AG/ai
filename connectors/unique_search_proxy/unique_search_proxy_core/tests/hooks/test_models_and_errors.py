"""Tests for the hook wire models, the Hook protocol and the error types."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from unique_search_proxy_core.context import RequestContext
from unique_search_proxy_core.errors import ProxyError
from unique_search_proxy_core.hooks import (
    CrawlBeforeRequest,
    Hook,
    HookBlockedError,
    HookError,
    HookPoint,
    HookRequest,
    HookResponse,
    HookUnavailableError,
    SearchBeforeRequest,
)
from unique_search_proxy_core.hooks.errors import (
    HookContractMismatchError,
    HookInvalidResponseError,
    HookTimeoutError,
)
from unique_search_proxy_core.hooks.models import (
    HOOK_REQUEST_ADAPTER,
    CrawlHookPayload,
    SearchHookPayload,
    build_hook_request,
)
from unique_search_proxy_core.schema import ProxyErrorCode

pytestmark = pytest.mark.ai

_CONTEXT = RequestContext(company_id="1", user_id="2", chat_id="chat-1")


def test_build_hook_request_serializes_to_the_camel_case_wire_format() -> None:
    request = build_hook_request(
        HookPoint.SEARCH_BEFORE_REQUEST,
        SearchHookPayload(query="hello", engine="google"),
        context=_CONTEXT,
        contract_version="1.1",
    )

    assert isinstance(request, SearchBeforeRequest)
    assert request.model_dump(mode="json", by_alias=True) == {
        "contractVersion": "1.1",
        "event": "search.before_request",
        "context": {"companyId": "1", "userId": "2", "chatId": "chat-1"},
        "payload": {"query": "hello", "engine": "google"},
    }


def test_build_hook_request_rejects_a_payload_of_another_hook_point() -> None:
    with pytest.raises(ValidationError):
        build_hook_request(
            HookPoint.SEARCH_BEFORE_REQUEST,
            CrawlHookPayload(urls=["https://example.com"], crawler="Basic"),
            context=_CONTEXT,
            contract_version="1.1",
        )


def test_request_is_parsed_by_event_and_ignores_unknown_fields() -> None:
    parsed = HOOK_REQUEST_ADAPTER.validate_python(
        {
            "contractVersion": "1.7",
            "event": "crawl.before_request",
            "context": {"companyId": "1", "userId": "2", "chatId": "c", "new": 1},
            "payload": {"urls": ["https://example.com"], "crawler": "Basic", "x": 1},
            "addedLater": True,
        },
    )

    assert isinstance(parsed, CrawlBeforeRequest)
    assert parsed.payload.urls == ["https://example.com"]


def test_request_with_unknown_event_is_rejected() -> None:
    with pytest.raises(ValidationError):
        HOOK_REQUEST_ADAPTER.validate_python(
            {
                "contractVersion": "1.1",
                "event": "search.after_response",
                "context": {"companyId": "1", "userId": "2", "chatId": "c"},
                "payload": {},
            },
        )


def test_response_helpers_and_unknown_field_tolerance() -> None:
    assert HookResponse.allow().allowed is True
    blocked = HookResponse.block("pii", categories=["pii"])
    assert blocked.allowed is False
    assert blocked.model_dump(mode="json", by_alias=True) == {
        "action": "block",
        "reason": "pii",
        "categories": ["pii"],
        "metadata": {},
    }
    assert HookResponse.model_validate({"action": "allow", "later": 1}).allowed


def test_response_with_unknown_action_is_rejected() -> None:
    with pytest.raises(ValidationError):
        HookResponse.model_validate({"action": "rewrite"})


def test_class_with_name_and_handle_satisfies_the_protocol() -> None:
    class AllowAll:
        name = "allow-all"

        async def handle(self, request: HookRequest) -> HookResponse:
            return HookResponse.allow()

    assert isinstance(AllowAll(), Hook)
    assert not isinstance(object(), Hook)


@pytest.mark.parametrize(
    ("exc_type", "status", "code", "retryable"),
    [
        (HookBlockedError, 403, ProxyErrorCode.HOOK_BLOCKED, False),
        (HookUnavailableError, 503, ProxyErrorCode.HOOK_UNAVAILABLE, True),
        (HookTimeoutError, 504, ProxyErrorCode.HOOK_TIMEOUT, True),
        (HookInvalidResponseError, 502, ProxyErrorCode.HOOK_UNAVAILABLE, True),
        (
            HookContractMismatchError,
            502,
            ProxyErrorCode.HOOK_CONTRACT_MISMATCH,
            False,
        ),
    ],
)
def test_error_maps_to_status_and_code(
    exc_type: type[HookError],
    status: int,
    code: ProxyErrorCode,
    retryable: bool,
) -> None:
    detail = exc_type("boom").to_detail()

    assert exc_type.status_code == status
    assert detail.code == code.value
    assert detail.retryable is retryable


def test_error_hierarchy_separates_blocked_from_no_decision() -> None:
    assert issubclass(HookError, ProxyError)
    assert not issubclass(HookBlockedError, HookUnavailableError)
    for exc_type in (
        HookTimeoutError,
        HookInvalidResponseError,
        HookContractMismatchError,
    ):
        assert issubclass(exc_type, HookUnavailableError)


def test_blocked_error_carries_hook_reason_and_categories_in_details() -> None:
    exc = HookBlockedError.from_response(
        HookResponse.block("contains client names", categories=["pii", "names"]),
        hook="guard",
    )

    assert exc.hook_name == "guard"
    assert exc.reason == "contains client names"
    assert exc.categories == ["pii", "names"]
    assert exc.to_detail().details == [
        {"hook": "guard"},
        {"reason": "contains client names"},
        {"category": "pii"},
        {"category": "names"},
    ]


def test_blocked_error_message_never_contains_the_hook_reason() -> None:
    """The message is logged; the reason is hook-written and may quote the request."""
    exc = HookBlockedError.from_response(
        HookResponse.block("query mentions ACME Holding"),
        hook="guard",
    )

    assert exc.message == "Request was blocked by the 'guard' hook"
    assert "ACME" not in str(exc)


def test_blocked_error_without_reason_or_categories() -> None:
    exc = HookBlockedError.from_response(HookResponse.block(), hook="guard")

    assert exc.reason is None
    assert exc.categories == []
    assert exc.details == [{"hook": "guard"}]


def test_for_hook_records_the_name_once() -> None:
    exc = HookTimeoutError("slow").for_hook("guard").for_hook("other")

    assert exc.hook_name == "guard"
    assert exc.details == [{"hook": "guard"}]
