"""The ProjectChatSearch tool for the Unique AI orchestrator.

A thin wrapper: it binds :class:`ProjectChatSearchEngine` to the chat event and
turns the engine's result into a ``ToolCallResponse``.
"""

from __future__ import annotations

from typing import override

from unique_toolkit.agentic.evaluation.schemas import EvaluationMetricName
from unique_toolkit.agentic.tools.factory import ToolFactory
from unique_toolkit.agentic.tools.schemas import ToolCallResponse
from unique_toolkit.agentic.tools.tool import Tool
from unique_toolkit.app.schemas import ChatEvent
from unique_toolkit.experimental.resources.project_chat import ProjectChats
from unique_toolkit.language_model.schemas import (
    LanguageModelFunction,
    LanguageModelToolDescription,
)

from unique_project_chat_search.config import ProjectChatSearchConfig
from unique_project_chat_search.engine import (
    ProjectChatSearchEngine,
    ProjectChatSearchResult,
    current_chat_ids,
)
from unique_project_chat_search.schemas import ProjectChatSearchInput

PROJECT_CHAT_SEARCH_TOOL_NAME = "ProjectChatSearch"
NOT_A_PROJECT_CHAT = "ProjectChatSearch only works in project chats."


class ProjectChatSearchTool(Tool[ProjectChatSearchConfig]):
    """Search and read the user's earlier chats in the current project.

    One input schema for every use (``mode`` = search, read or recent) and one
    output: the platform's standard sources, cited like internal or web search
    results. It needs a chat event with a ``project_id`` (a project chat).
    """

    name = PROJECT_CHAT_SEARCH_TOOL_NAME
    default_display_name = "Project Chat Search"

    @override
    def display_name(self) -> str:
        return self.settings.display_name or self.default_display_name

    @override
    def tool_description(self) -> LanguageModelToolDescription:
        return LanguageModelToolDescription(
            name=self.name,
            description=self.config.tool_description,
            parameters=ProjectChatSearchInput,
        )

    @override
    def tool_description_for_system_prompt(self) -> str:
        return self.config.tool_description_for_system_prompt

    @override
    def tool_format_information_for_system_prompt(self) -> str:
        return self.config.tool_format_information_for_system_prompt

    @override
    def evaluation_check_list(self) -> list[EvaluationMetricName]:
        return []

    @override
    def get_evaluation_checks_based_on_tool_response(
        self, tool_response: ToolCallResponse
    ) -> list[EvaluationMetricName]:
        return []

    @override
    async def run(self, tool_call: LanguageModelFunction) -> ToolCallResponse:
        call_id = tool_call.id or "unknown_id"
        event: ChatEvent | None = getattr(self, "_event", None)
        if event is None or not event.payload.project_id:
            return self._response(
                call_id, ProjectChatSearchResult(error=NOT_A_PROJECT_CHAT)
            )
        engine = ProjectChatSearchEngine(
            config=self.config,
            project_chats=ProjectChats.from_event(event),
            current_chat_ids=current_chat_ids(event),
        )
        return self._response(call_id, await engine.run(tool_call.arguments))

    def _response(
        self, call_id: str, result: ProjectChatSearchResult
    ) -> ToolCallResponse:
        return ToolCallResponse(
            id=call_id,
            name=self.name,
            content=result.correction,
            content_chunks=list(result.sources),
            error_message=result.error,
            system_reminder=result.reminder,
        )


ToolFactory.register_tool(ProjectChatSearchTool, ProjectChatSearchConfig)
