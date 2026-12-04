"""The hallucination check sees MCP text that is not a cited source.

An MCP result's records become cited chunks. Text outside the records, such as
a paging cursor or a sync warning, goes to the model as a reminder. The answer
can rely on that text, so the hallucination check must read it as context too.
"""

import json
from unittest.mock import AsyncMock, Mock, patch

import pytest

from unique_toolkit.agentic.evaluation.hallucination import (
    hallucination_evaluation as he,
)
from unique_toolkit.agentic.evaluation.hallucination.constants import (
    HallucinationConfig,
)
from unique_toolkit.agentic.evaluation.schemas import (
    EvaluationMetricName,
    EvaluationMetricResult,
)
from unique_toolkit.agentic.reference_manager.reference_manager import ReferenceManager
from unique_toolkit.agentic.tools.mcp.models import MCPToolConfig
from unique_toolkit.agentic.tools.mcp.tool_wrapper import MCPToolWrapper
from unique_toolkit.agentic.tools.schemas import ToolCallResponse
from unique_toolkit.app.schemas import ChatEvent, McpServer, McpTool
from unique_toolkit.chat.schemas import ChatMessageRole
from unique_toolkit.content.schemas import ContentChunk
from unique_toolkit.language_model.schemas import (
    LanguageModelFunction,
    LanguageModelStreamResponse,
    LanguageModelStreamResponseMessage,
)

_WARNING = "Mailbox sync is 2 hours behind."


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
    payload.user_message = Mock(id="user_message_1", text="Where is the offsite?")
    payload.metadata_filter = None
    payload.correlation = None
    event.payload = payload
    return event


def _wrapper(event: ChatEvent) -> MCPToolWrapper:
    return MCPToolWrapper(
        mcp_server=McpServer(
            id="server_1", name="Outlook", system_prompt="", user_prompt="", tools=[]
        ),
        mcp_tool=McpTool(
            name="search_mail",
            description="Search mail",
            input_schema={"type": "object", "properties": {}},
            is_connected=True,
        ),
        config=MCPToolConfig(
            server_id="server_1",
            server_name="Outlook",
            server_system_prompt="",
            server_user_prompt="",
            mcp_source_id="source_1",
        ),
        event=event,
    )


async def _run(wrapper: MCPToolWrapper, payload: object) -> ToolCallResponse:
    with (
        patch("unique_sdk.MCP.call_tool_async", AsyncMock()) as call,
        patch.object(wrapper, "_create_or_update_message_log"),
    ):
        call.return_value = {"content": [{"type": "text", "text": json.dumps(payload)}]}
        return await wrapper.run(
            LanguageModelFunction(id="call_1", name="search_mail", arguments={})
        )


def _answer(text: str) -> LanguageModelStreamResponse:
    return LanguageModelStreamResponse(
        message=LanguageModelStreamResponseMessage(
            id="msg_1",
            previous_message_id=None,
            role=ChatMessageRole.ASSISTANT,
            text=text,
            chat_id="chat_1",
            original_text=text,
            references=None,
        ),
        tool_calls=None,
    )


@pytest.fixture
def judge_context(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """What the hallucination check receives as context, captured instead of an LLM call."""
    captured: list[str] = []

    async def _fake_check_hallucination(
        *, input, **_: object
    ) -> EvaluationMetricResult:
        captured.extend(input.context_texts or [])
        return EvaluationMetricResult(
            name=EvaluationMetricName.HALLUCINATION, value="LOW", reason="grounded"
        )

    monkeypatch.setattr(he, "check_hallucination", _fake_check_hallucination)
    return captured


@pytest.mark.ai
@pytest.mark.asyncio
async def test_judge_reads_the_cited_record_and_the_reminder_AI(
    judge_context: list[str],
) -> None:
    event = _event()
    response = await _run(
        _wrapper(event),
        {
            "results": [
                {
                    "title": "Offsite",
                    "url": "https://outlook.test/mail/1",
                    "body": "The offsite is in room 2.",
                }
            ],
            "next_page_token": "p2",
            "syncWarning": _WARNING,
        },
    )
    manager = ReferenceManager()
    manager.extract_referenceable_chunks([response])

    await he.HallucinationEvaluation(HallucinationConfig(), event, manager).run(
        _answer("The offsite is in room 2 [source0]. Your mailbox is 2 hours behind.")
    )

    assert len(judge_context) == 2
    record_text, reminder = judge_context
    assert "room 2" in record_text
    assert "p2" in reminder
    assert _WARNING in reminder


@pytest.mark.ai
@pytest.mark.asyncio
async def test_a_result_without_a_reminder_adds_no_context_AI() -> None:
    response = await _run(
        _wrapper(_event()),
        {"results": [{"title": "Offsite", "url": "https://outlook.test/mail/1"}]},
    )

    assert response.system_reminder == ""
    assert response.external_context_texts == []


@pytest.mark.ai
def test_reference_manager_registers_context_of_a_response_without_chunks_AI() -> None:
    manager = ReferenceManager()
    with_chunks = ToolCallResponse(
        id="call_1",
        name="search",
        content_chunks=[ContentChunk(id="c1", text="body", order=0)],
        external_context_texts=["next page: p2"],
    )
    without_chunks = ToolCallResponse(
        id="call_2", name="status", external_context_texts=["sync is behind"]
    )

    manager.extract_referenceable_chunks([with_chunks, without_chunks])

    assert manager.get_external_context_texts() == ["next page: p2", "sync is behind"]
    assert [c.id for c in manager.get_chunks()] == ["c1"]
