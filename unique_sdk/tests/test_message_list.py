"""Tests for Message.list(_async) query parameters (UN-29788)."""

from unittest.mock import AsyncMock, patch

import pytest

from unique_sdk._list_object import ListObject
from unique_sdk.api_resources._message import Message

_USER_ID = "user-1"
_COMPANY_ID = "company-1"
_CHAT_ID = "chat-1"


def _empty_list() -> ListObject[Message]:
    return ListObject.construct_from(
        {"object": "list", "data": []}, _USER_ID, _COMPANY_ID
    )


@pytest.mark.ai
def test_list__sends_slim_projection_and_take__as_query_params():
    """Purpose: The sync variant sends projection and take with the chat id.

    Why this matters: A caller that reads only recent turns relies on the
    platform receiving both, or it gets every full message of the chat.
    Setup summary: Patch _static_request, call list, assert method, URL, params.
    """
    with patch.object(Message, "_static_request") as mock_request:
        mock_request.return_value = _empty_list()

        Message.list(
            _USER_ID, _COMPANY_ID, chatId=_CHAT_ID, projection="slim", take=100
        )

    mock_request.assert_called_once_with(
        "get",
        "/messages",
        _USER_ID,
        _COMPANY_ID,
        params={"chatId": _CHAT_ID, "projection": "slim", "take": 100},
    )


@pytest.mark.ai
@pytest.mark.asyncio
async def test_list_async__sends_slim_projection_and_take__as_query_params():
    """Purpose: The async variant sends projection and take with the chat id.

    Why this matters: Conduct reads a chat's recent turns through the async
    variant before every turn.
    Setup summary: Patch _static_request_async, call list_async, assert the call.
    """
    with patch.object(
        Message, "_static_request_async", new_callable=AsyncMock
    ) as mock_request:
        mock_request.return_value = _empty_list()

        await Message.list_async(
            _USER_ID, _COMPANY_ID, chatId=_CHAT_ID, projection="slim", take=100
        )

    mock_request.assert_called_once_with(
        "get",
        "/messages",
        _USER_ID,
        _COMPANY_ID,
        params={"chatId": _CHAT_ID, "projection": "slim", "take": 100},
    )


@pytest.mark.ai
def test_list__sends_only_chat_id__when_no_window_is_given():
    """Purpose: Without projection or take, list sends only the chat id.

    Why this matters: Every existing caller must keep getting full messages.
    Setup summary: Patch _static_request, call list with chatId only.
    """
    with patch.object(Message, "_static_request") as mock_request:
        mock_request.return_value = _empty_list()

        Message.list(_USER_ID, _COMPANY_ID, chatId=_CHAT_ID)

    mock_request.assert_called_once_with(
        "get", "/messages", _USER_ID, _COMPANY_ID, params={"chatId": _CHAT_ID}
    )
