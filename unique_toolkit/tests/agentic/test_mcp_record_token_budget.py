"""One MCP record larger than the token budget still fits after reduction.

Runs the wrapper, history manager, reference manager and loop token reducer
with the real tokenizer, on a budget tightened as ``context_overflow`` does.
"""

import json
import logging
from unittest.mock import AsyncMock, Mock, patch

import pytest

from unique_toolkit.agentic.history_manager.history_manager import (
    HistoryManager,
    HistoryManagerConfig,
)
from unique_toolkit.agentic.reference_manager.reference_manager import ReferenceManager
from unique_toolkit.agentic.tools.mcp.models import MCPToolConfig
from unique_toolkit.agentic.tools.mcp.tool_wrapper import MCPToolWrapper
from unique_toolkit.agentic.tools.schemas import ToolCallResponse
from unique_toolkit.app.schemas import ChatEvent, McpServer, McpTool
from unique_toolkit.language_model.schemas import (
    LanguageModelFunction,
    LanguageModelMessages,
    LanguageModelToolMessage,
    LanguageModelUserMessage,
)

_BUDGET_FACTOR = 0.1  # about 12k tokens for the default model
_BIG_BODY = "lorem ipsum dolor sit amet " * 8_000  # about 216k characters


def _event() -> ChatEvent:
    event = Mock(spec=ChatEvent)
    event.user_id = "user_1"
    event.company_id = "company_1"
    event.chat_id = "chat_1"
    event.assistant_id = "assistant_1"
    payload = Mock()
    payload.chat_id = "chat_1"
    payload.assistant_id = "assistant_1"
    payload.assistant_message = Mock(id="assistant_message_1")
    payload.user_message = Mock(id="user_message_1")
    payload.metadata_filter = None
    payload.correlation = None
    event.payload = payload
    return event


def _wrapper(event: ChatEvent) -> MCPToolWrapper:
    return MCPToolWrapper(
        mcp_server=McpServer(
            id="server_1", name="Wiki", system_prompt="", user_prompt="", tools=[]
        ),
        mcp_tool=McpTool(
            name="get_page",
            description="Read a wiki page",
            input_schema={"type": "object", "properties": {}},
            is_connected=True,
        ),
        config=MCPToolConfig(
            server_id="server_1",
            server_name="Wiki",
            server_system_prompt="",
            server_user_prompt="",
            mcp_source_id="source_1",
        ),
        event=event,
    )


def _big_record_result() -> dict[str, object]:
    record = {
        "title": "Big page",
        "url": "https://wiki.example.test/big",
        "body": _BIG_BODY,
    }
    return {"content": [{"type": "text", "text": json.dumps({"results": [record]})}]}


async def _compose(response: ToolCallResponse, event: ChatEvent) -> HistoryManager:
    reference_manager = ReferenceManager()
    history = HistoryManager(
        logger=logging.getLogger("repro"),
        event=event,
        config=HistoryManagerConfig(),
        language_model=HistoryManagerConfig().language_model,
        reference_manager=reference_manager,
    )
    history.tighten_token_budget(_BUDGET_FACTOR)
    history._append_tool_calls_to_history(
        [LanguageModelFunction(id=response.id, name=response.name, arguments={})]
    )
    history.add_tool_call_results([response])
    reference_manager.extract_referenceable_chunks([response])

    async def keep(text: str) -> str:
        return text

    db_history = LanguageModelMessages(
        root=[LanguageModelUserMessage(content="Summarize the page")]
    )
    with (
        patch(
            "unique_toolkit.agentic.history_manager.utils.is_flag_enabled",
            AsyncMock(return_value=False),
        ),
        patch(
            "unique_toolkit.agentic.history_manager.loop_token_reducer.get_full_history_with_contents_async",
            AsyncMock(return_value=db_history),
        ),
        patch(
            "unique_toolkit.agentic.history_manager.loop_token_reducer.get_full_history_with_contents_and_tool_calls_async",
            AsyncMock(return_value=db_history),
        ),
    ):
        await history.get_history_for_model_call(
            original_user_message="Summarize the page",
            rendered_user_message_string="Summarize the page",
            rendered_system_message_string="You are a helpful assistant.",
            remove_from_text=keep,
        )
    return history


async def _run_tool(wrapper: MCPToolWrapper) -> ToolCallResponse:
    with (
        patch("unique_sdk.MCP.call_tool_async", AsyncMock()) as call,
        patch.object(wrapper, "_create_or_update_message_log"),
    ):
        call.return_value = _big_record_result()
        return await wrapper.run(
            LanguageModelFunction(id="call_1", name="get_page", arguments={})
        )


def _tool_message(history: HistoryManager) -> LanguageModelToolMessage:
    return next(
        m for m in history._loop_history if isinstance(m, LanguageModelToolMessage)
    )


@pytest.mark.ai
@pytest.mark.asyncio
async def test_before_this_pr__a_big_plain_text_result_is_truncated_to_fit_AI() -> None:
    """Control: the wrapper on main sent this result as plain text."""
    event = _event()
    wrapper = _wrapper(event)
    plain_text, _ = wrapper._process_mcp_result(_big_record_result())
    response = ToolCallResponse(id="call_1", name="get_page", content=plain_text)

    history = await _compose(response, event)

    assert history.last_token_count <= history.effective_token_limit
    assert "tool response too long and was truncated" in str(
        _tool_message(history).content
    )


@pytest.mark.ai
@pytest.mark.asyncio
async def test_with_this_pr__a_big_single_record_fits_the_budget_AI() -> None:
    event = _event()
    response = await _run_tool(_wrapper(event))
    assert response.content_chunks is not None
    assert len(response.content_chunks) == 1

    history = await _compose(response, event)

    assert history.last_token_count <= history.effective_token_limit
    assert "tool response too long and was truncated" in str(
        _tool_message(history).content
    )
