"""The ChatHistorySearch tool for the Unique AI orchestrator.

A thin wrapper: it binds :class:`ChatHistorySearchEngine` to the chat event and
turns the engine's result into a ``ToolCallResponse``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar, override

from unique_toolkit.agentic.evaluation.schemas import EvaluationMetricName
from unique_toolkit.agentic.tools.factory import ToolFactory
from unique_toolkit.agentic.tools.schemas import ToolCallResponse
from unique_toolkit.agentic.tools.tool import Tool
from unique_toolkit.app.schemas import ChatEvent
from unique_toolkit.chat.schemas import (
    MessageLog,
    MessageLogDetails,
    MessageLogStatus,
)
from unique_toolkit.content.schemas import ContentReference
from unique_toolkit.experimental.resources.project_chat import ProjectChats
from unique_toolkit.language_model.schemas import (
    LanguageModelFunction,
    LanguageModelToolDescription,
)

from unique_chat_history_search.config import ChatHistorySearchConfig
from unique_chat_history_search.engine import (
    ChatHistorySearchEngine,
    ChatHistorySearchResult,
    current_chat_ids,
)
from unique_chat_history_search.schemas import ChatHistorySearchInput
from unique_chat_history_search.steps import (
    SEARCHING,
    step_event,
    step_message,
    step_references,
)

if TYPE_CHECKING:
    from unique_toolkit.agentic.message_log_manager.service import MessageStepLogger

CHAT_HISTORY_SEARCH_TOOL_NAME = "ChatHistorySearch"
NOT_A_PROJECT_CHAT = "ChatHistorySearch only works in project chats."


class ChatHistorySearchTool(Tool[ChatHistorySearchConfig]):
    """Search and read the user's earlier chats in the current project.

    One input schema for every use (``mode`` = search, read or recent) and one
    output: the platform's standard sources, cited like internal or web search
    results. It needs a chat event with a ``project_id`` (a project chat).
    """

    name: str = CHAT_HISTORY_SEARCH_TOOL_NAME
    default_display_name: ClassVar[str] = "Chat History Search"

    @override
    def display_name(self) -> str:
        return self.settings.display_name or self.default_display_name

    @override
    def tool_description(self) -> LanguageModelToolDescription:
        return LanguageModelToolDescription(
            name=self.name,
            description=self.config.tool_description,
            parameters=ChatHistorySearchInput,
        )

    @override
    def tool_description_for_system_prompt(self) -> str:
        return self.config.tool_description_for_system_prompt

    @override
    def tool_format_information_for_system_prompt(self) -> str:
        return self.config.tool_format_information_for_system_prompt

    @override
    def is_capability(self) -> bool:
        """Stay available when the user picks tools explicitly.

        The tool manager drops every tool outside the user's tool choices.
        Like UploadedSearch, this tool must stay reachable in a project chat,
        but unlike a tool choice, a capability is never forced: the model
        still decides when earlier chats are relevant.

        Like the other capability tools (AskUser, the skill tool), it is also
        kept when the user picks an exclusive tool such as DeepResearch. That
        is intended: the exclusive tool is still the only forced call.
        """
        return True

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
                call_id, ChatHistorySearchResult(error=NOT_A_PROJECT_CHAT)
            )
        engine = ChatHistorySearchEngine(
            config=self.config,
            project_chats=ProjectChats.from_event(event),
            current_chat_ids=current_chat_ids(event),
        )
        step = await self._log_step(None, progress_message=SEARCHING)
        result = await engine.run(tool_call.arguments)
        event_line = step_event(tool_call.arguments, result)
        _ = await self._log_step(
            step,
            progress_message=step_message(result),
            details=MessageLogDetails(data=[event_line] if event_line else []),
            references=step_references(result.sources),
            status=(
                MessageLogStatus.FAILED if result.error else MessageLogStatus.COMPLETED
            ),
        )
        return self._response(call_id, result)

    async def _log_step(
        self,
        step: MessageLog | None,
        *,
        progress_message: str,
        details: MessageLogDetails | None = None,
        references: list[ContentReference] | None = None,
        status: MessageLogStatus = MessageLogStatus.RUNNING,
    ) -> MessageLog | None:
        """Show the call in the Steps panel; never let that break the call."""
        step_logger: MessageStepLogger | None = getattr(
            self, "_message_step_logger", None
        )
        if step_logger is None:
            return step
        try:
            return await step_logger.create_or_update_message_log_async(
                active_message_log=step,
                header=self.display_name(),
                progress_message=progress_message,
                details=details,
                references=references or [],
                status=status,
            )
        except Exception:
            self.logger.warning(
                "Could not log the ChatHistorySearch step", exc_info=True
            )
            return step

    def _response(
        self, call_id: str, result: ChatHistorySearchResult
    ) -> ToolCallResponse:
        return ToolCallResponse(
            id=call_id,
            name=self.name,
            content=result.correction,
            content_chunks=list(result.sources),
            error_message=result.error,
            system_reminder=result.reminder,
        )


ToolFactory.register_tool(ChatHistorySearchTool, ChatHistorySearchConfig)
