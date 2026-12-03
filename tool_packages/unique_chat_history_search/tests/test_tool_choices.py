"""ChatHistorySearch in the tool manager when the user picks tools explicitly."""

from __future__ import annotations

import logging
from unittest.mock import Mock

import pytest
from unique_toolkit.agentic.tools.a2a import SubAgentResponseWatcher
from unique_toolkit.agentic.tools.a2a.manager import A2AManager
from unique_toolkit.agentic.tools.config import ToolBuildConfig
from unique_toolkit.agentic.tools.mcp.manager import MCPManager
from unique_toolkit.agentic.tools.tool_manager import ToolManager, ToolManagerConfig
from unique_toolkit.agentic.tools.tool_progress_reporter import ToolProgressReporter
from unique_toolkit.app.schemas import ChatEvent
from unique_toolkit.chat.service import ChatService

from unique_chat_history_search import ChatHistorySearchConfig, ChatHistorySearchTool


def _event(tool_choices: list[str]) -> ChatEvent:
    return ChatEvent.model_validate(
        {
            "id": "event1",
            "event": "unique.chat.external-module.chosen",
            "userId": "user_1",
            "companyId": "company_1",
            "payload": {
                "name": "UniqueAI",
                "description": "",
                "configuration": {},
                "chatId": "chat_current",
                "assistantId": "assistant_1",
                "projectId": "custom_space_1",
                "toolChoices": tool_choices,
                "userMessage": {
                    "id": "msg_1",
                    "text": "What did we say about NVIDIA?",
                    "createdAt": "2026-11-24T15:00:00Z",
                    "originalText": "What did we say about NVIDIA?",
                    "language": "en",
                },
                "assistantMessage": {
                    "id": "msg_2",
                    "createdAt": "2026-11-24T15:00:01Z",
                },
            },
        }
    )


def _tool_manager(tool_choices: list[str]) -> ToolManager:
    event = _event(tool_choices)
    reporter = ToolProgressReporter(Mock(spec=ChatService))
    logger = logging.getLogger(__name__)
    return ToolManager(
        logger=logger,
        config=ToolManagerConfig(
            tools=[
                ToolBuildConfig(
                    name=ChatHistorySearchTool.name,
                    display_name=ChatHistorySearchTool.default_display_name,
                    configuration=ChatHistorySearchConfig(),
                )
            ]
        ),
        event=event,
        tool_progress_reporter=reporter,
        mcp_manager=MCPManager(
            mcp_servers=[], event=event, tool_progress_reporter=reporter
        ),
        a2a_manager=A2AManager(
            logger=logger,
            tool_progress_reporter=reporter,
            response_watcher=SubAgentResponseWatcher(),
        ),
    )


def _active(tool_manager: ToolManager) -> list[str]:
    return [tool.name for tool in tool_manager.get_tools()]


def _forced(tool_manager: ToolManager) -> list[str]:
    return [str(choice) for choice in tool_manager.get_forced_tools()]


@pytest.mark.ai
def test_tool_is_a_capability() -> None:
    """
    Purpose: The tool declares itself a capability.
    Why this matters: the tool manager keeps capability tools active whatever
    tools the user picked, the way UploadedSearch stays reachable.
    Setup summary: Default tool.
    """
    assert ChatHistorySearchTool(ChatHistorySearchConfig()).is_capability()


@pytest.mark.ai
def test_stays_available_but_not_forced_when_user_picks_tools() -> None:
    """
    Purpose: When the user picks another tool, ChatHistorySearch stays active
    and is not forced.
    Why this matters: explicit picks used to drop the tool, so the agent lost
    the user's earlier chats. Forcing it instead would make every turn search
    earlier chats, even when they don't matter.
    Setup summary: Real ToolManager; the user picked WebSearch.
    """
    tool_manager = _tool_manager(["WebSearch"])
    assert _active(tool_manager) == [ChatHistorySearchTool.name]
    assert not any(ChatHistorySearchTool.name in f for f in _forced(tool_manager))


@pytest.mark.ai
def test_offered_and_not_forced_without_tool_choices() -> None:
    """
    Purpose: Without explicit picks the tool is offered as before.
    Why this matters: the capability flag must not change the default case.
    Setup summary: Real ToolManager; no tool choices.
    """
    tool_manager = _tool_manager([])
    assert _active(tool_manager) == [ChatHistorySearchTool.name]
    assert _forced(tool_manager) == []
