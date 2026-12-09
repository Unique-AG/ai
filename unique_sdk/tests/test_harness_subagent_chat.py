import json
from collections.abc import Iterator
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from unique_sdk._api_requestor import APIRequestor
from unique_sdk._error import APIError, InvalidRequestError, UniqueError
from unique_sdk.api_resources._message import Message
from unique_sdk.api_resources._space import Space

LAUNCH_LOG_ID = "mlog_launch_1"
RUN_CHAT = {
    "id": "chat_run_1",
    "object": "chat",
    "title": "Claude Code: fix the tests",
    "createdAt": "2026-12-09T10:00:00.000Z",
    "source": "HARNESS_SUBAGENT",
    "sourceId": LAUNCH_LOG_ID,
    "visible": False,
}
CORRELATION: Message.Correlation = {
    "parentChatId": "chat_main_1",
    "parentMessageId": "msg_main_turn_1",
    "parentAssistantId": "assistant_1",
}


def _response(status: int, body: dict[str, Any]) -> tuple[str, int, dict[str, str]]:
    return json.dumps(body), status, {}


def _error(status: int, message: str) -> tuple[str, int, dict[str, str]]:
    return _response(
        status,
        {
            "error": {
                "type": "invalid_request_error",
                "code": None,
                "message": message,
                "params": None,
            }
        },
    )


@pytest.fixture
def request_raw() -> Iterator[MagicMock]:
    with patch.object(APIRequestor, "request_raw") as mock:
        yield mock


@pytest.fixture(autouse=True)
def no_retry_sleep() -> Iterator[None]:
    with (
        patch("unique_sdk._util.time.sleep"),
        patch("unique_sdk._util.asyncio.sleep", new=AsyncMock()),
    ):
        yield


def _create_run_chat() -> Space.ChatResult:
    return Space.create_chat(
        user_id="user_1",
        company_id="company_1",
        assistantId="assistant_1",
        title="Claude Code: fix the tests",
        source="HARNESS_SUBAGENT",
        sourceId=LAUNCH_LOG_ID,
    )


@pytest.mark.ai
def test_create_chat__harness_subagent__posts_source_and_launch_step(
    request_raw: MagicMock,
) -> None:
    """Purpose: Verify a harness subagent chat is created with its source and launch step.
    Why this matters: node-chat links the run chat to its launch step only through sourceId.
    Setup summary: Mock a 201 with the hidden run chat and inspect the posted body.
    """
    request_raw.return_value = _response(201, RUN_CHAT)

    chat = _create_run_chat()

    request_raw.assert_called_once()
    method, url, params, *_ = request_raw.call_args.args
    assert (method, url) == ("post", "/space/chat")
    assert params == {
        "assistantId": "assistant_1",
        "title": "Claude Code: fix the tests",
        "source": "HARNESS_SUBAGENT",
        "sourceId": LAUNCH_LOG_ID,
    }
    assert chat["id"] == "chat_run_1"
    assert chat.get("source") == "HARNESS_SUBAGENT"
    assert chat.get("sourceId") == LAUNCH_LOG_ID
    assert chat.get("visible") is False


@pytest.mark.ai
async def test_create_chat_async__harness_subagent__posts_source_and_launch_step() -> (
    None
):
    """Purpose: Verify the async create sends the same harness subagent body.
    Why this matters: Conduct runs on asyncio and calls the async variant.
    Setup summary: Mock request_raw_async with a 201 and inspect the posted body.
    """
    with patch.object(
        APIRequestor,
        "request_raw_async",
        new=AsyncMock(return_value=_response(201, RUN_CHAT)),
    ) as request_raw_async:
        chat = await Space.create_chat_async(
            user_id="user_1",
            company_id="company_1",
            assistantId="assistant_1",
            title="Claude Code: fix the tests",
            source="HARNESS_SUBAGENT",
            sourceId=LAUNCH_LOG_ID,
        )

    _, url, params, *_ = request_raw_async.call_args.args
    assert url == "/space/chat"
    assert params["source"] == "HARNESS_SUBAGENT"
    assert params["sourceId"] == LAUNCH_LOG_ID
    assert chat["id"] == "chat_run_1"


@pytest.mark.ai
def test_create_chat__retry_after_gateway_error__returns_the_same_chat(
    request_raw: MagicMock,
) -> None:
    """Purpose: Verify a retried create sends the same launch step and gets one chat.
    Why this matters: A 5xx can arrive after node-chat stored the chat; the retry must not make a second one.
    Setup summary: First call answers 502, the retry answers with the existing chat.
    """
    request_raw.side_effect = [
        _error(502, "Upstream service reached a hard timeout"),
        _response(201, RUN_CHAT),
    ]

    chat = _create_run_chat()

    assert request_raw.call_count == 2
    first, second = (call.args[2] for call in request_raw.call_args_list)
    assert first == second
    assert second["sourceId"] == LAUNCH_LOG_ID
    assert chat["id"] == "chat_run_1"


@pytest.mark.ai
@pytest.mark.parametrize(
    ("status", "message", "error_type"),
    [
        (404, "Harness subagent launch step not found", InvalidRequestError),
        (
            400,
            "sourceId must name the launch step of the harness subagent run",
            InvalidRequestError,
        ),
        (409, "The launch step already has a harness subagent chat", APIError),
    ],
)
def test_create_chat__rejected__raises_without_retry(
    request_raw: MagicMock,
    status: int,
    message: str,
    error_type: type[UniqueError],
) -> None:
    """Purpose: Verify node-chat's 404, 400 and 409 reach the caller with their status.
    Why this matters: The caller must write the launch step first (404), fix its request (400) or stop (409).
    Setup summary: Mock each error body once and check the raised type, status and single attempt.
    """
    request_raw.return_value = _error(status, message)

    with pytest.raises(error_type) as caught:
        _create_run_chat()

    error = caught.value
    assert error.http_status == status
    assert str(error) == message
    request_raw.assert_called_once()


@pytest.mark.ai
def test_message_create__run_prompt__posts_user_role_with_correlation(
    request_raw: MagicMock,
) -> None:
    """Purpose: Verify the run's prompt is written as a USER message linked to the parent turn.
    Why this matters: The run chat shows the harness subagent's prompt like a normal chat turn.
    Setup summary: Create a USER message with correlation and inspect the posted body.
    """
    request_raw.return_value = _response(
        201,
        {"id": "msg_prompt_1", "object": "message", "chatId": "chat_run_1"},
    )

    message = Message.create(
        user_id="user_1",
        company_id="company_1",
        chatId="chat_run_1",
        assistantId="assistant_1",
        role="USER",
        text="Fix the failing tests",
        correlation=CORRELATION,
    )

    method, url, params, *_ = request_raw.call_args.args
    assert (method, url) == ("post", "/messages")
    assert params == {
        "chatId": "chat_run_1",
        "assistantId": "assistant_1",
        "role": "USER",
        "text": "Fix the failing tests",
        "correlation": CORRELATION,
    }
    assert message["id"] == "msg_prompt_1"


@pytest.mark.ai
async def test_message_create_async__run_segment__posts_segment_with_correlation() -> (
    None
):
    """Purpose: Verify an assistant segment is written into the run chat with its segment fields.
    Why this matters: The side panel renders the run's segments like the main chat's turn.
    Setup summary: Create a PROCESS segment asynchronously and inspect the posted body.
    """
    with patch.object(
        APIRequestor,
        "request_raw_async",
        new=AsyncMock(
            return_value=_response(
                201,
                {"id": "msg_segment_1", "object": "message", "chatId": "chat_run_1"},
            )
        ),
    ) as request_raw_async:
        await Message.create_async(
            user_id="user_1",
            company_id="company_1",
            chatId="chat_run_1",
            assistantId="assistant_1",
            role="ASSISTANT",
            text="Running the tests",
            segmentKind="PROCESS",
            responseTurnId="turn_run_1",
            correlation=CORRELATION,
        )

    _, url, params, *_ = request_raw_async.call_args.args
    assert url == "/messages"
    assert params == {
        "chatId": "chat_run_1",
        "assistantId": "assistant_1",
        "role": "ASSISTANT",
        "text": "Running the tests",
        "segmentKind": "PROCESS",
        "responseTurnId": "turn_run_1",
        "correlation": CORRELATION,
    }


@pytest.mark.ai
def test_message_create__parent_chat_mismatch__raises_invalid_request(
    request_raw: MagicMock,
) -> None:
    """Purpose: Verify node-chat's 400 for a correlation outside the launching chat reaches the caller.
    Why this matters: A run hangs only under a turn of the chat that launched it; nothing is stored otherwise.
    Setup summary: Mock the 400 body and check one attempt and the raised error.
    """
    request_raw.return_value = _error(
        400,
        "The correlation must point to the chat that launched the harness subagent run",
    )

    with pytest.raises(InvalidRequestError) as caught:
        Message.create(
            user_id="user_1",
            company_id="company_1",
            chatId="chat_run_1",
            assistantId="assistant_1",
            role="USER",
            text="Fix the failing tests",
            correlation={**CORRELATION, "parentChatId": "chat_other"},
        )

    assert caught.value.http_status == 400
    request_raw.assert_called_once()
