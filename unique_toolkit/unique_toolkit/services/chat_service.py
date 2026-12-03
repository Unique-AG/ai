import asyncio
import logging
import warnings
from contextlib import suppress
from typing import TYPE_CHECKING, Any, Sequence, overload

import unique_sdk
from openai.types.chat import ChatCompletionToolChoiceOptionParam
from openai.types.chat.chat_completion_message_param import ChatCompletionMessageParam
from openai.types.responses import (
    ResponseIncludable,
    ResponseTextConfigParam,
    ToolParam,
    response_create_params,
)
from openai.types.shared_params import Metadata, Reasoning
from pydantic import BaseModel
from typing_extensions import Self, deprecated

from unique_toolkit._common.metadata_filter_scope import (
    build_folder_id_in_clause,
    merge_scope_clause_into_metadata_filter,
)
from unique_toolkit._common.utils.files import is_image_content
from unique_toolkit.agentic.message_log_order import next_message_log_order
from unique_toolkit.app.unique_settings import UniqueContext, UniqueSettings
from unique_toolkit.chat.cancellation import CancellationWatcher
from unique_toolkit.chat.constants import (
    DEFAULT_MAX_MESSAGES,
    DEFAULT_PERCENT_OF_MAX_TOKENS,
    DOMAIN_NAME,
)
from unique_toolkit.chat.deprecated.service import ChatServiceDeprecated
from unique_toolkit.chat.functions import (
    create_message,
    create_message_assessment,
    create_message_assessment_async,
    create_message_async,
    create_message_execution,
    create_message_execution_async,
    create_message_log,
    create_message_log_async,
    create_message_tools,
    create_message_tools_async,
    get_full_history,
    get_full_history_async,
    get_message_execution,
    get_message_execution_async,
    get_message_tools,
    get_message_tools_async,
    get_selection_from_history,
    mark_turn_system_interrupted_async,
    modify_message,
    modify_message_assessment,
    modify_message_assessment_async,
    modify_message_async,
    stream_complete_with_references,
    stream_complete_with_references_async,
    update_message_execution,
    update_message_execution_async,
    update_message_log,
    update_message_log_async,
)
from unique_toolkit.chat.responses_api import (
    rate_limit_retry_config,
    stream_responses_with_references,
    stream_responses_with_references_async,
)
from unique_toolkit.chat.schemas import (
    ChatMessage,
    ChatMessageAssessment,
    ChatMessageAssessmentLabel,
    ChatMessageAssessmentStatus,
    ChatMessageAssessmentType,
    ChatMessageRole,
    ChatMessageTool,
    MessageExecution,
    MessageExecutionType,
    MessageExecutionUpdateStatus,
    MessageLog,
    MessageLogDetails,
    MessageLogStatus,
    MessageLogUncitedReferences,
)
from unique_toolkit.content.constants import DEFAULT_SEARCH_LANGUAGE
from unique_toolkit.content.functions import (
    download_content_to_bytes,
    download_content_to_bytes_async,
    search_content_chunks_async,
    search_contents,
    search_contents_async,
    upload_content_from_bytes,
    upload_content_from_bytes_async,
)
from unique_toolkit.content.schemas import (
    Content,
    ContentChunk,
    ContentReference,
    ContentRerankerConfig,
    ContentSearchMergeStrategy,
    ContentSearchType,
)
from unique_toolkit.elicitation.service import ElicitationService
from unique_toolkit.language_model.constants import (
    DEFAULT_COMPLETE_TEMPERATURE,
    DEFAULT_COMPLETE_TIMEOUT,
)
from unique_toolkit.language_model.functions import (
    count_tokens_with_provider_async,
)
from unique_toolkit.language_model.infos import (
    LanguageModelName,
)
from unique_toolkit.language_model.schemas import (
    LanguageModelMessages,
    LanguageModelResponse,
    LanguageModelStreamResponse,
    LanguageModelTool,
    LanguageModelToolDescription,
    ResponsesLanguageModelStreamResponse,
    ResponsesMessageInput,
)
from unique_toolkit.short_term_memory.functions import (
    create_memory,
    create_memory_async,
    find_latest_memory,
    find_latest_memory_async,
)
from unique_toolkit.short_term_memory.schemas import ShortTermMemory

if TYPE_CHECKING:
    from unique_toolkit.app.schemas import ChatEvent

_LOGGER = logging.getLogger(f"toolkit.{DOMAIN_NAME}.{__name__}")


class ChatService(ChatServiceDeprecated):
    """Provides all functionalities to manage the chat session."""

    @deprecated(
        "Use UniqueContext.from_chat_event(event) with UniqueServiceFactory instead."
    )
    def __init__(
        self,
        event: "ChatEvent",
        content_scope_chat_id: str | None = None,
    ) -> None:
        """Initialize ChatService from an event (deprecated). Use :meth:`from_context` instead."""
        super().__init__(event, content_scope_chat_id)
        self._elicitation_service: ElicitationService | None = None
        self._elicitation_message_id: str | None = None
        self._cancellation_watcher: CancellationWatcher = CancellationWatcher(
            user_id=self._user_id,
            company_id=self._company_id,
            chat_id=self._chat_id,
            assistant_message_id=self._assistant_message_id,
        )

    @classmethod
    def from_settings(cls, settings: UniqueSettings, **kwargs: Any) -> Self:
        """Create a ChatService from a :class:`UniqueSettings` or :class:`UniqueContext`.

        This is the preferred constructor when using the service factory pattern.

        Args:
            settings: Either a :class:`UniqueSettings` (whose ``context`` is used)
                or a :class:`UniqueContext` carrying auth and chat information directly.

        Raises:
            ValueError: If the resolved context has no chat or ``last_user_message_id`` is missing.
        """
        return cls.from_context(context=settings.context)

    @classmethod
    def from_context(cls, context: UniqueContext) -> Self:
        if context.chat is None:
            raise ValueError(
                "ChatService requires a chat context (context.chat is None)"
            )
        chat = context.chat
        user_message_id = chat.last_user_message_id
        instance: ChatService = cls.__new__(cls)
        instance._event = None
        instance._company_id = context.auth.get_confidential_company_id()
        instance._user_id = context.auth.get_confidential_user_id()
        instance._chat_id = chat.chat_id
        instance._assistant_id = chat.assistant_id
        instance._assistant_message_id = chat.last_assistant_message_id
        instance._user_message_id = user_message_id
        instance._user_message_text = chat.last_user_message_text
        instance._content_scope_chat_id = chat.parent_chat_id or chat.chat_id
        instance._elicitation_service = None
        instance._elicitation_message_id = chat.last_assistant_message_id
        instance._cancellation_watcher = CancellationWatcher(
            user_id=instance._user_id,
            company_id=instance._company_id,
            chat_id=instance._chat_id,
            assistant_message_id=instance._assistant_message_id,
        )
        return instance

    @property
    def cancellation(self) -> CancellationWatcher:
        """Cancellation watcher for this chat session."""
        return self._cancellation_watcher

    def _set_assistant_message_id(self, message_id: str) -> None:
        """Point active assistant operations and cancellation polling at *message_id*."""
        self._assistant_message_id = message_id
        self._cancellation_watcher.set_assistant_message_id(message_id)

    @property
    def elicitation(self) -> ElicitationService:
        """Get the ElicitationService for this chat session."""
        if self._elicitation_service is not None:
            return self._elicitation_service

        if self._event is not None:  # pyright: ignore[reportUnnecessaryComparison]
            self._elicitation_service = ElicitationService.from_chat_event(self._event)
        else:
            self._elicitation_service = ElicitationService(
                user_id=self._user_id,
                company_id=self._company_id,
                chat_id=self._content_scope_chat_id,
                message_id=self._elicitation_message_id,
            )

        return self._elicitation_service

    def get_debug_info(self) -> dict[str, Any]:
        """Retrieves the debug information from the current user message.

        Returns:
            dict[str, Any]: The debug information stored on the user message,
                or an empty dict if retrieval fails or no debug info exists.

        """
        try:
            raw_msg = unique_sdk.Message.retrieve(
                user_id=self._user_id,
                company_id=self._company_id,
                id=self._user_message_id,
                chatId=self._chat_id,
            )
            return getattr(raw_msg, "debugInfo", {}) or {}
        except Exception:
            logging.getLogger(__name__).warning(
                "Failed to retrieve debug info from user message", exc_info=True
            )
            return {}

    async def get_debug_info_async(self) -> dict[str, Any]:
        """Retrieves the debug information from the current user message asynchronously.

        Returns:
            dict[str, Any]: The debug information stored on the user message,
                or an empty dict if retrieval fails or no debug info exists.

        """
        try:
            raw_msg = await unique_sdk.Message.retrieve_async(
                user_id=self._user_id,
                company_id=self._company_id,
                id=self._user_message_id,
                chatId=self._chat_id,
            )
            return getattr(raw_msg, "debugInfo", {}) or {}
        except Exception:
            logging.getLogger(__name__).warning(
                "Failed to retrieve debug info from user message", exc_info=True
            )
            return {}

    async def update_debug_info_async(self, debug_info: dict[str, Any]):
        """Updates the debug information for the chat session.

        Args:
            debug_info (dict): The new debug information.

        """
        return await modify_message_async(
            user_id=self._user_id,
            company_id=self._company_id,
            assistant_message_id=self._assistant_message_id,
            chat_id=self._chat_id,
            user_message_id=self._user_message_id,
            user_message_text=self._user_message_text,
            assistant=False,
            debug_info=debug_info,
        )

    def replace_debug_info(self, debug_info: dict[str, Any]):
        """Replace the debug information in the last user message

        Args:
            debug_info (dict): The new debug information.

        """
        return modify_message(
            user_id=self._user_id,
            company_id=self._company_id,
            assistant_message_id=self._assistant_message_id,
            chat_id=self._chat_id,
            user_message_id=self._user_message_id,
            user_message_text=self._user_message_text,
            assistant=False,
            debug_info=debug_info,
        )

    async def update_chat_title_async(
        self, title: str, *, is_generated: bool = False
    ) -> None:
        """Rename the current chat.

        Args:
            title (str): The new chat title. Must be non-empty.
            is_generated (bool): Set when an assistant generated the title. The
                platform then applies it only while the chat still has its
                prompt-based title and raises an HTTP 409 error otherwise.

        """
        if is_generated:
            await unique_sdk.Space.update_chat_async(
                user_id=self._user_id,
                company_id=self._company_id,
                chat_id=self._chat_id,
                title=title,
                isGenerated=True,
            )
            return
        await unique_sdk.Space.update_chat_async(
            user_id=self._user_id,
            company_id=self._company_id,
            chat_id=self._chat_id,
            title=title,
        )

    # Message Methods
    ############################################################################

    def modify_user_message(
        self,
        content: str,
        references: list[ContentReference] | None = None,
        debug_info: dict[str, Any] | None = None,
        message_id: str | None = None,
        set_completed_at: bool | None = False,
    ) -> ChatMessage:
        """Modifies a user message in the chat session synchronously.

        Args:
            content (str): The new content for the message.
            references (list[ContentReference]): list of ContentReference objects.
            debug_info (dict[str, Any]]]): Debug information.
            message_id (str, optional): The message ID, if not specified the last user message is edited.
            set_completed_at (Optional[bool]): Whether to set the completedAt field with the current date time. Defaults to False.

        Returns:
            ChatMessage: The modified message.

        Raises:
            Exception: If the modification fails.

        """
        return modify_message(
            user_id=self._user_id,
            company_id=self._company_id,
            assistant_message_id=self._assistant_message_id,
            chat_id=self._chat_id,
            user_message_id=self._user_message_id,
            user_message_text=self._user_message_text,
            assistant=False,
            content=content,
            references=references,
            debug_info=debug_info,
            message_id=message_id,
            set_completed_at=set_completed_at or False,
        )

    async def modify_user_message_async(
        self,
        content: str,
        references: list[ContentReference] = [],
        debug_info: dict[str, Any] = {},
        message_id: str | None = None,
        set_completed_at: bool | None = False,
    ) -> ChatMessage:
        """Modifies a message in the chat session asynchronously.

        Args:
            content (str): The new content for the message.
            message_id (str, optional): The message ID. Defaults to None, then the ChatState user message id is used.
            references (list[ContentReference]): list of ContentReference objects. Defaults to None.
            debug_info (dict[str, Any]]]): Debug information. Defaults to {}.
            set_completed_at (bool, optional): Whether to set the completedAt field with the current date time. Defaults to False.

        Returns:
            ChatMessage: The modified message.

        Raises:
            Exception: If the modification fails.

        """
        return await modify_message_async(
            user_id=self._user_id,
            company_id=self._company_id,
            assistant_message_id=self._assistant_message_id,
            chat_id=self._chat_id,
            user_message_id=self._user_message_id,
            user_message_text=self._user_message_text,
            assistant=False,
            content=content,
            references=references,
            debug_info=debug_info,
            message_id=message_id,
            set_completed_at=set_completed_at or False,
        )

    async def mark_turn_system_interrupted_async(self) -> ChatMessage:
        """Marks the current turn as system-interrupted.

        Persists ``turnInterruptionReason = SYSTEM_INTERRUPTED`` on the current
        chat context's originating USER message via a dedicated
        service-authenticated node-chat endpoint.

        Call this only for system-side unexpected endings: timeout, truncation,
        terminal backend failure, and equivalents. Do not call it for
        user-initiated cancellation or normal completion.

        The operation is idempotent and never overwrites ``userAbortedAt``: if
        the user pressed Stop and the system interruption race, the user stop
        wins and this call is a server-side no-op.

        Returns:
            ChatMessage: The USER message anchoring the turn.

        Raises:
            Exception: If the request fails. Callers invoking this from
                failure-handling paths should treat it as best-effort.

        """
        return await mark_turn_system_interrupted_async(
            user_id=self._user_id,
            company_id=self._company_id,
            chat_id=self._chat_id,
            user_message_id=self._user_message_id,
        )

    def modify_assistant_message(
        self,
        content: str | None = None,
        original_content: str | None = None,
        references: list[ContentReference] | None = None,
        debug_info: dict[str, Any] | None = None,
        message_id: str | None = None,
        set_completed_at: bool | None = None,
        set_stopped_streaming_at: bool | None = None,
        segment_kind: str | None = None,
    ) -> ChatMessage:
        """Modifies a message in the chat session synchronously if parameter is not specified the corresponding field will remain as is.

        Args:
            content (str, optional): The new content for the message.
            original_content (str, optional): The original content for the message.
            references (list[ContentReference]): list of ContentReference objects. Defaults to [].
            debug_info (dict[str, Any]]]): Debug information. Defaults to {}.
            message_id (Optional[str]): The message ID. Defaults to None.
            set_completed_at (Optional[bool]): Whether to set the completedAt field with the current date time. Defaults to False.
            set_stopped_streaming_at (Optional[bool]): Whether to set the stoppedStreamingAt field with the current date time. Use this to unblock user input as soon as model streaming ends, ahead of slower post-processing (e.g. evaluations) that still needs to run before completedAt is set. Defaults to False.
            segment_kind (str, optional): The segment kind (e.g. "PROCESS", "PREFACE", "ELICITATION", "ANSWER") to relabel the segment to in place, e.g. relabeling M0 from PROCESS to PREFACE once content is set. Defaults to None (kind unchanged).

        Returns:
            ChatMessage: The modified message.

        Raises:
            Exception: If the modification fails.

        """

        return modify_message(
            user_id=self._user_id,
            company_id=self._company_id,
            assistant_message_id=self._assistant_message_id,
            chat_id=self._chat_id,
            user_message_id=self._user_message_id,
            user_message_text=self._user_message_text,
            assistant=True,
            content=content,
            original_content=original_content,
            references=references,
            debug_info=debug_info,
            message_id=message_id,
            set_completed_at=set_completed_at or False,
            set_stopped_streaming_at=set_stopped_streaming_at or False,
            segment_kind=segment_kind,
        )

    async def modify_assistant_message_async(
        self,
        content: str | None = None,
        original_content: str | None = None,
        references: list[ContentReference] | None = None,
        debug_info: dict[str, Any] | None = None,
        message_id: str | None = None,
        set_completed_at: bool | None = False,
        set_stopped_streaming_at: bool | None = False,
        segment_kind: str | None = None,
    ) -> ChatMessage:
        """Modifies a message in the chat session asynchronously.

        Args:
            content (str, optional): The new content for the message.
            original_content (str, optional): The original content for the message.
            message_id (str, optional): The message ID. Defaults to None, then the ChatState assistant message id is used.
            references (list[ContentReference]): list of ContentReference objects. Defaults to None.
            debug_info (dict[str, Any]], optional): Debug information. Defaults to None.
            set_completed_at (bool, optional): Whether to set the completedAt field with the current date time. Defaults to False.
            set_stopped_streaming_at (bool, optional): Whether to set the stoppedStreamingAt field with the current date time. Use this to unblock user input as soon as model streaming ends, ahead of slower post-processing (e.g. evaluations) that still needs to run before completedAt is set. Defaults to False.
            segment_kind (str, optional): The segment kind (e.g. "PROCESS", "PREFACE", "ELICITATION", "ANSWER") to relabel the segment to in place, e.g. relabeling M0 from PROCESS to PREFACE once content is set. Defaults to None (kind unchanged).

        Returns:
            ChatMessage: The modified message.

        Raises:
            Exception: If the modification fails.

        """
        return await modify_message_async(
            user_id=self._user_id,
            company_id=self._company_id,
            assistant_message_id=self._assistant_message_id,
            chat_id=self._chat_id,
            user_message_id=self._user_message_id,
            user_message_text=self._user_message_text,
            assistant=True,
            content=content,
            original_content=original_content,
            references=references,
            debug_info=debug_info,
            message_id=message_id,
            set_completed_at=set_completed_at or False,
            set_stopped_streaming_at=set_stopped_streaming_at or False,
            segment_kind=segment_kind,
        )

    def create_assistant_message(
        self,
        content: str,
        original_content: str | None = None,
        references: list[ContentReference] | None = None,
        debug_info: dict[str, Any] | None = None,
        set_completed_at: bool | None = False,
        segment_kind: str | None = None,
        response_turn_id: str | None = None,
        segment_index: int | None = None,
    ) -> ChatMessage:
        """Creates a message in the chat session synchronously.

        Args:
            content (str): The content for the message.
            original_content (str, optional): The original content for the message.
            references (list[ContentReference]): list of ContentReference objects. Defaults to None.
            debug_info (dict[str, Any]]): Debug information. Defaults to None.
            set_completed_at (Optional[bool]): Whether to set the completedAt field with the current date time. Defaults to False.
            segment_kind (str, optional): The segment kind (e.g. "PROCESS", "PREFACE", "ELICITATION", "ANSWER"). Defaults to None.
            response_turn_id (str, optional): The response turn ID grouping segments of the same assistant turn. Defaults to None.
            segment_index (int, optional): The segment index within the turn. Defaults to None (derived by node-chat).

        Returns:
            ChatMessage: The created message.

        Raises:
            Exception: If the creation fails.

        """
        chat_message = create_message(
            user_id=self._user_id,
            company_id=self._company_id,
            chat_id=self._chat_id,
            assistant_id=self._assistant_id,
            role=ChatMessageRole.ASSISTANT,
            content=content,
            original_content=original_content,
            references=references,
            debug_info=debug_info,
            set_completed_at=set_completed_at,
            segment_kind=segment_kind,
            response_turn_id=response_turn_id,
            segment_index=segment_index,
        )
        self._set_assistant_message_id(chat_message.id or "unknown")
        return chat_message

    async def create_assistant_message_async(
        self,
        content: str,
        original_content: str | None = None,
        references: list[ContentReference] | None = None,
        debug_info: dict[str, Any] | None = None,
        set_completed_at: bool | None = False,
        segment_kind: str | None = None,
        response_turn_id: str | None = None,
        segment_index: int | None = None,
    ) -> ChatMessage:
        """Creates a message in the chat session asynchronously.

        Args:
            content (str): The content for the message.
            original_content (str, optional): The original content for the message.
            references (list[ContentReference]): list of references. Defaults to None.
            debug_info (dict[str, Any]]): Debug information. Defaults to None.
            set_completed_at (Optional[bool]): Whether to set the completedAt field with the current date time. Defaults to False.
            segment_kind (str, optional): The segment kind (e.g. "PROCESS", "PREFACE", "ELICITATION", "ANSWER"). Defaults to None.
            response_turn_id (str, optional): The response turn ID grouping segments of the same assistant turn. Defaults to None.
            segment_index (int, optional): The segment index within the turn. Defaults to None (derived by node-chat).

        Returns:
            ChatMessage: The created message.

        Raises:
            Exception: If the creation fails.

        """
        chat_message = await create_message_async(
            user_id=self._user_id,
            company_id=self._company_id,
            chat_id=self._chat_id,
            assistant_id=self._assistant_id,
            role=ChatMessageRole.ASSISTANT,
            content=content,
            original_content=original_content,
            references=references,
            debug_info=debug_info,
            set_completed_at=set_completed_at,
            segment_kind=segment_kind,
            response_turn_id=response_turn_id,
            segment_index=segment_index,
        )
        self._set_assistant_message_id(chat_message.id or "unknown")
        return chat_message

    def create_user_message(
        self,
        content: str,
        original_content: str | None = None,
        references: list[ContentReference] | None = None,
        debug_info: dict[str, Any] | None = None,
        set_completed_at: bool | None = False,
    ) -> ChatMessage:
        """Creates a user message in the chat session synchronously.

        Args:
            content (str): The content for the message.
            original_content (str, optional): The original content for the message.
            references (list[ContentReference]): list of ContentReference objects. Defaults to None.
            debug_info (dict[str, Any]]): Debug information. Defaults to None.
            set_completed_at (Optional[bool]): Whether to set the completedAt field with the current date time. Defaults to False.

        Returns:
            ChatMessage: The created message.

        Raises:
            Exception: If the creation fails.

        """
        chat_message = create_message(
            user_id=self._user_id,
            company_id=self._company_id,
            chat_id=self._chat_id,
            assistant_id=self._assistant_id,
            role=ChatMessageRole.USER,
            content=content,
            original_content=original_content,
            references=references,
            debug_info=debug_info,
            set_completed_at=set_completed_at,
        )
        # Update the user message id
        self._user_message_id = chat_message.id or "unknown"
        return chat_message

    async def create_user_message_async(
        self,
        content: str,
        original_content: str | None = None,
        references: list[ContentReference] | None = None,
        debug_info: dict[str, Any] | None = None,
        set_completed_at: bool | None = False,
    ) -> ChatMessage:
        """Creates a user message in the chat session asynchronously.

        Args:
            content (str): The content for the message.
            original_content (str, optional): The original content for the message.
            references (list[ContentReference]): list of references. Defaults to None.
            debug_info (dict[str, Any]]): Debug information. Defaults to None.
            set_completed_at (Optional[bool]): Whether to set the completedAt field with the current date time. Defaults to False.

        Returns:
            ChatMessage: The created message.

        Raises:
            Exception: If the creation fails.

        """
        chat_message = await create_message_async(
            user_id=self._user_id,
            company_id=self._company_id,
            chat_id=self._chat_id,
            assistant_id=self._assistant_id,
            role=ChatMessageRole.USER,
            content=content,
            original_content=original_content,
            references=references,
            debug_info=debug_info,
            set_completed_at=set_completed_at,
        )
        # Update the user message id
        self._user_message_id = chat_message.id or "unknown"
        return chat_message

    def free_user_input(self) -> None:
        """Unblocks the next user input"""
        self.modify_assistant_message(set_completed_at=True)

    def signal_streaming_stopped(self) -> None:
        """Marks model streaming as finished without marking the message fully completed.

        Call this as soon as the model stops emitting tokens, before running any
        slower post-processing (e.g. evaluations, hallucination checks). Clients
        that unblock user input on ``stoppedStreamingAt`` (in addition to
        ``completedAt``) will re-enable input immediately instead of waiting for
        post-processing to finish.
        """
        self.modify_assistant_message(set_stopped_streaming_at=True)

    # History Methods
    ############################################################################

    def get_full_history(self) -> list[ChatMessage]:
        """Loads the full chat history for the chat session synchronously.

        Returns:
            list[ChatMessage]: The full chat history.

        Raises:
            Exception: If the loading fails.

        """
        return get_full_history(
            event_user_id=self._user_id,
            event_company_id=self._company_id,
            event_payload_chat_id=self._chat_id,
        )

    async def get_full_history_async(self) -> list[ChatMessage]:
        """Loads the full chat history for the chat session asynchronously.

        Returns:
            list[ChatMessage]: The full chat history.

        Raises:
            Exception: If the loading fails.

        """
        return await get_full_history_async(
            event_user_id=self._user_id,
            event_company_id=self._company_id,
            event_payload_chat_id=self._chat_id,
        )

    def get_full_and_selected_history(
        self,
        token_limit: int,
        percent_of_max_tokens: float = DEFAULT_PERCENT_OF_MAX_TOKENS,
        max_messages: int = DEFAULT_MAX_MESSAGES,
    ) -> tuple[list[ChatMessage], list[ChatMessage]]:
        """Loads the chat history for the chat session synchronously.

        Args:
            token_limit (int): The maximum number of tokens to load.
            percent_of_max_tokens (float): The percentage of the maximum tokens to load. Defaults to 0.15.
            max_messages (int): The maximum number of messages to load. Defaults to 4.

        Returns:
            tuple[list[ChatMessage], list[ChatMessage]]: The selected and full chat history.

        Raises:
            Exception: If the loading fails.

        """
        full_history = get_full_history(
            event_user_id=self._user_id,
            event_company_id=self._company_id,
            event_payload_chat_id=self._chat_id,
        )
        selected_history = get_selection_from_history(
            full_history=full_history,
            max_tokens=int(round(token_limit * percent_of_max_tokens)),
            max_messages=max_messages,
            model_info=None,  # TODO: Pass language_model when available
        )

        return full_history, selected_history

    async def get_full_and_selected_history_async(
        self,
        token_limit: int,
        percent_of_max_tokens: float = DEFAULT_PERCENT_OF_MAX_TOKENS,
        max_messages: int = DEFAULT_MAX_MESSAGES,
    ) -> tuple[list[ChatMessage], list[ChatMessage]]:
        """Loads the chat history for the chat session asynchronously.

        Args:
            token_limit (int): The maximum number of tokens to load.
            percent_of_max_tokens (float): The percentage of the maximum tokens to load. Defaults to 0.15.
            max_messages (int): The maximum number of messages to load. Defaults to 4.

        Returns:
            tuple[list[ChatMessage], list[ChatMessage]]: The selected and full chat history.

        Raises:
            Exception: If the loading fails.

        """
        full_history = await get_full_history_async(
            event_user_id=self._user_id,
            event_company_id=self._company_id,
            event_payload_chat_id=self._chat_id,
        )
        selected_history = get_selection_from_history(
            full_history=full_history,
            max_tokens=int(round(token_limit * percent_of_max_tokens)),
            max_messages=max_messages,
            model_info=None,  # TODO: Pass language_model when available
        )

        return full_history, selected_history

    # Message Assessment Methods
    ############################################################################

    def create_message_assessment(
        self,
        assistant_message_id: str,
        status: ChatMessageAssessmentStatus,
        type: ChatMessageAssessmentType,
        title: str | None = None,
        explanation: str | None = None,
        label: ChatMessageAssessmentLabel | None = None,
        is_visible: bool = True,
    ) -> ChatMessageAssessment:
        """Creates a message assessment for an assistant message synchronously.

        Args:
            assistant_message_id (str): The ID of the assistant message to assess
            status (MessageAssessmentStatus): The status of the assessment (e.g. "DONE")
            type (MessageAssessmentType): The type of assessment (e.g. "HALLUCINATION")
            title (str | None): The title of the assessment
            explanation (str | None): Explanation of the assessment
            label (MessageAssessmentLabel | None): The assessment label (e.g. "RED")
            is_visible (bool): Whether the assessment is visible to users. Defaults to True.

        Returns:
            ChatMessageAssessment: The created message assessment

        Raises:
            Exception: If the creation fails

        """
        return create_message_assessment(
            user_id=self._user_id,
            company_id=self._company_id,
            assistant_message_id=assistant_message_id,
            status=status,
            type=type,
            title=title,
            explanation=explanation,
            label=label,
            is_visible=is_visible,
        )

    async def create_message_assessment_async(
        self,
        assistant_message_id: str,
        status: ChatMessageAssessmentStatus,
        type: ChatMessageAssessmentType,
        title: str | None = None,
        explanation: str | None = None,
        label: ChatMessageAssessmentLabel | None = None,
        is_visible: bool = True,
    ) -> ChatMessageAssessment:
        """Creates a message assessment for an assistant message asynchronously.

        Args:
            assistant_message_id (str): The ID of the assistant message to assess
            status (ChatMessageAssessmentStatus): The status of the assessment (e.g. "DONE")
            type (ChatMessageAssessmentType): The type of assessment (e.g. "HALLUCINATION")
            title (str | None): The title of the assessment
            explanation (str | None): Explanation of the assessment
            label (ChatMessageAssessmentLabel | None): The assessment label (e.g. "RED")
            is_visible (bool): Whether the assessment is visible to users. Defaults to True.

        Returns:
            ChatMessageAssessment: The created message assessment

        Raises:
            Exception: If the creation fails

        """
        return await create_message_assessment_async(
            user_id=self._user_id,
            company_id=self._company_id,
            assistant_message_id=assistant_message_id,
            status=status,
            type=type,
            title=title,
            explanation=explanation,
            label=label,
            is_visible=is_visible,
        )

    def modify_message_assessment(
        self,
        assistant_message_id: str,
        status: ChatMessageAssessmentStatus,
        type: ChatMessageAssessmentType,
        title: str | None = None,
        explanation: str | None = None,
        label: ChatMessageAssessmentLabel | None = None,
    ) -> ChatMessageAssessment:
        """Modifies a message assessment for an assistant message synchronously.

        Args:
            assistant_message_id (str): The ID of the assistant message to assess
            status (MessageAssessmentStatus): The status of the assessment (e.g. "DONE")
            title (str | None): The title of the assessment
            explanation (str | None): Explanation of the assessment
            label (ChatMessageAssessmentLabel | None): The assessment label (e.g. "RED")
            type (ChatMessageAssessmentType): The type of assessment (e.g. "HALLUCINATION")

        Returns:
            dict: The modified message assessment

        Raises:
            Exception: If the modification fails

        """
        return modify_message_assessment(
            user_id=self._user_id,
            company_id=self._company_id,
            assistant_message_id=assistant_message_id,
            status=status,
            type=type,
            title=title,
            explanation=explanation,
            label=label,
        )

    async def modify_message_assessment_async(
        self,
        assistant_message_id: str,
        type: ChatMessageAssessmentType,
        title: str | None = None,
        status: ChatMessageAssessmentStatus | None = None,
        explanation: str | None = None,
        label: ChatMessageAssessmentLabel | None = None,
    ) -> ChatMessageAssessment:
        """Modifies a message assessment for an assistant message asynchronously.

        Args:
            assistant_message_id (str): The ID of the assistant message to assess
            status (ChatMessageAssessmentStatus): The status of the assessment (e.g. "DONE")
            title (str | None): The title of the assessment
            explanation (str | None): Explanation of the assessment
            label (ChatMessageAssessmentLabel | None): The assessment label (e.g. "RED")
            type (ChatMessageAssessmentType): The type of assessment (e.g. "HALLUCINATION")

        Returns:
            ChatMessageAssessment: The modified message assessment

        Raises:
            Exception: If the modification fails

        """
        return await modify_message_assessment_async(
            user_id=self._user_id,
            company_id=self._company_id,
            assistant_message_id=assistant_message_id,
            status=status,
            type=type,
            title=title,
            explanation=explanation,
            label=label,
        )

    # Message Log Methods
    ############################################################################

    def create_message_log(
        self,
        *,
        message_id: str,
        text: str,
        status: MessageLogStatus,
        order: int,
        details: MessageLogDetails | None = None,
        uncited_references: MessageLogUncitedReferences | None = None,
        references: list[ContentReference] | None = None,
    ) -> MessageLog:
        """Creates a message log for tracking execution steps synchronously.

        Args:
            message_id (str): The ID of the message this log belongs to
            text (str): The log text content
            status (MessageLogStatus): The status of this log entry
            order (int): The order/sequence number of this log entry
            details (MessageLogDetails | None): Additional details about this log entry
            uncited_references (MessageLogUncitedReferences | None): References that are not cited
            references (list[ContentReference] | None): List of references for this log

        Returns:
            MessageLog: The created message log

        Raises:
            Exception: If the creation fails

        """
        return create_message_log(
            user_id=self._user_id,
            company_id=self._company_id,
            message_id=message_id,
            text=text,
            status=status,
            order=order,
            details=details,
            uncited_references=uncited_references,
            references=references,
        )

    async def create_message_log_async(
        self,
        *,
        message_id: str,
        text: str,
        status: MessageLogStatus,
        order: int,
        details: MessageLogDetails | None = None,
        uncited_references: MessageLogUncitedReferences | None = None,
        references: list[ContentReference] | None = None,
    ) -> MessageLog:
        """Creates a message log for tracking execution steps asynchronously.

        Args:
            message_id (str): The ID of the message this log belongs to
            text (str): The log text content
            status (MessageLogStatus): The status of this log entry
            order (int): The order/sequence number of this log entry
            details (MessageLogDetails | None): Additional details about this log entry
            uncited_references (MessageLogUncitedReferences | None): References that are not cited
            references (list[ContentReference] | None): List of references for this log

        Returns:
            MessageLog: The created message log

        Raises:
            Exception: If the creation fails

        """
        return await create_message_log_async(
            user_id=self._user_id,
            company_id=self._company_id,
            message_id=message_id,
            text=text,
            status=status,
            order=order,
            details=details,
            uncited_references=uncited_references,
            references=references,
        )

    def update_message_log(
        self,
        *,
        message_log_id: str,
        order: int,
        text: str | None = None,
        status: MessageLogStatus | None = None,
        details: MessageLogDetails | None = None,
        uncited_references: MessageLogUncitedReferences | None = None,
        references: list[ContentReference] | None = None,
    ) -> MessageLog:
        """Updates a message log synchronously.

        Args:
            message_log_id (str): The ID of the message log to update
            order (int): The order/sequence number (required)
            text (str | None): The updated log text content
            status (MessageLogStatus | None): The updated status
            details (MessageLogDetails | None): Updated additional details
            uncited_references (MessageLogUncitedReferences | None): Updated uncited references
            references (list[ContentReference] | None): Updated list of references

        Returns:
            MessageLog: The updated message log

        Raises:
            Exception: If the update fails

        """
        return update_message_log(
            user_id=self._user_id,
            company_id=self._company_id,
            message_log_id=message_log_id,
            order=order,
            text=text,
            status=status,
            details=details,
            uncited_references=uncited_references,
            references=references,
        )

    async def update_message_log_async(
        self,
        *,
        message_log_id: str,
        order: int,
        text: str | None = None,
        status: MessageLogStatus | None = None,
        details: MessageLogDetails | None = None,
        uncited_references: MessageLogUncitedReferences | None = None,
        references: list[ContentReference] | None = None,
    ) -> MessageLog:
        """Updates a message log asynchronously.

        Args:
            message_log_id (str): The ID of the message log to update
            order (int): The order/sequence number (required)
            text (str | None): The updated log text content
            status (MessageLogStatus | None): The updated status
            details (MessageLogDetails | None): Updated additional details
            uncited_references (MessageLogUncitedReferences | None): Updated uncited references
            references (list[ContentReference] | None): Updated list of references

        Returns:
            MessageLog: The updated message log

        Raises:
            Exception: If the update fails

        """
        return await update_message_log_async(
            user_id=self._user_id,
            company_id=self._company_id,
            message_log_id=message_log_id,
            order=order,
            text=text,
            status=status,
            details=details,
            uncited_references=uncited_references,
            references=references,
        )

    def create_assistant_message_log(
        self,
        *,
        text: str,
        status: MessageLogStatus,
        order: int,
        details: MessageLogDetails | None = None,
        uncited_references: MessageLogUncitedReferences | None = None,
        references: list[ContentReference] | None = None,
    ) -> MessageLog:
        """Creates a message log for the current assistant message synchronously.

        This is a convenience method that uses the current assistant message ID.

        Args:
            text (str): The log text content
            status (MessageLogStatus): The status of this log entry
            order (int): The order/sequence number of this log entry
            details (MessageLogDetails | None): Additional details about this log entry
            uncited_references (MessageLogUncitedReferences | None): References that are not cited
            references (list[ContentReference] | None): List of references for this log

        Returns:
            MessageLog: The created message log

        Raises:
            Exception: If the creation fails

        """
        return self.create_message_log(
            message_id=self._assistant_message_id,
            text=text,
            status=status,
            order=order,
            details=details,
            uncited_references=uncited_references,
            references=references,
        )

    async def create_assistant_message_log_async(
        self,
        *,
        text: str,
        status: MessageLogStatus,
        order: int,
        details: MessageLogDetails | None = None,
        uncited_references: MessageLogUncitedReferences | None = None,
        references: list[ContentReference] | None = None,
    ) -> MessageLog:
        """Creates a message log for the current assistant message asynchronously.

        This is a convenience method that uses the current assistant message ID.

        Args:
            text (str): The log text content
            status (MessageLogStatus): The status of this log entry
            order (int): The order/sequence number of this log entry
            details (MessageLogDetails | None): Additional details about this log entry
            uncited_references (MessageLogUncitedReferences | None): References that are not cited
            references (list[ContentReference] | None): List of references for this log

        Returns:
            MessageLog: The created message log

        Raises:
            Exception: If the creation fails

        """
        return await self.create_message_log_async(
            message_id=self._assistant_message_id,
            text=text,
            status=status,
            order=order,
            details=details,
            uncited_references=uncited_references,
            references=references,
        )

    # Message Execution Methods
    ############################################################################

    def create_message_execution(
        self,
        *,
        message_id: str,
        type: MessageExecutionType = MessageExecutionType.DEEP_RESEARCH,
        seconds_remaining: int | None = None,
        percentage_completed: int | None = None,
        is_queueable: bool = True,
        execution_options: dict[str, Any] | None = None,
        progress_title: str | None = None,
    ) -> MessageExecution:
        """Creates a message execution for tracking long-running operations synchronously.

        Args:
            message_id (str): The ID of the message this execution belongs to
            type (MessageExecutionType): The type of execution. Defaults to DEEP_RESEARCH.
            seconds_remaining (int | None): Deprecated — no longer used by the SDK.
            percentage_completed (int | None): Deprecated — no longer used by the SDK.
            is_queueable (bool): Whether the execution is queueable. Defaults to True. If true, then the progress will be updated in the background by the execution pipeline. Set to False if you want to update the progress manually.
            execution_options (dict | None): Additional execution options. Defaults to None.
            progress_title (str | None): The title of the progress bar. If not provided, the title of the last message log is taken.

        Returns:
            MessageExecution: The created message execution

        Raises:
            Exception: If the creation fails

        """
        return create_message_execution(
            user_id=self._user_id,
            company_id=self._company_id,
            message_id=message_id,
            type=type,
            is_queueable=is_queueable,
            execution_options=execution_options,
            progress_title=progress_title,
        )

    async def create_message_execution_async(
        self,
        *,
        message_id: str,
        type: MessageExecutionType = MessageExecutionType.DEEP_RESEARCH,
        seconds_remaining: int | None = None,
        percentage_completed: int | None = None,
        is_queueable: bool = True,
        execution_options: dict[str, Any] | None = None,
        progress_title: str | None = None,
    ) -> MessageExecution:
        """Creates a message execution for tracking long-running operations asynchronously.

        Args:
            message_id (str): The ID of the message this execution belongs to
            type (MessageExecutionType): The type of execution. Defaults to DEEP_RESEARCH.
            seconds_remaining (int | None): Deprecated — no longer used by the SDK.
            percentage_completed (int | None): Deprecated — no longer used by the SDK.
            is_queueable (bool): Whether the execution is queueable. Defaults to True. If true, then the progress will be updated in the background by the execution pipeline. Set to False if you want to update the progress manually.
            execution_options (dict | None): Additional execution options. Defaults to None.
            progress_title (str | None): The title of the progress bar. If not provided, the title of the last message log is taken.

        Returns:
            MessageExecution: The created message execution

        Raises:
            Exception: If the creation fails

        """
        return await create_message_execution_async(
            user_id=self._user_id,
            company_id=self._company_id,
            message_id=message_id,
            type=type,
            is_queueable=is_queueable,
            execution_options=execution_options,
            progress_title=progress_title,
        )

    def get_message_execution(
        self,
        *,
        message_id: str,
    ) -> MessageExecution:
        """Gets a message execution by message ID synchronously.

        Args:
            message_id (str): The ID of the message to get execution for

        Returns:
            MessageExecution: The message execution

        Raises:
            Exception: If the retrieval fails

        """
        return get_message_execution(
            user_id=self._user_id,
            company_id=self._company_id,
            message_id=message_id,
        )

    async def get_message_execution_async(
        self,
        *,
        message_id: str,
    ) -> MessageExecution:
        """Gets a message execution by message ID asynchronously.

        Args:
            message_id (str): The ID of the message to get execution for

        Returns:
            MessageExecution: The message execution

        Raises:
            Exception: If the retrieval fails

        """
        return await get_message_execution_async(
            user_id=self._user_id,
            company_id=self._company_id,
            message_id=message_id,
        )

    def update_message_execution(
        self,
        *,
        message_id: str,
        status: MessageExecutionUpdateStatus | None = None,
        seconds_remaining: int | None = None,
        percentage_completed: int | None = None,
        progress_title: str | None = None,
    ) -> MessageExecution:
        """Updates a message execution synchronously.

        Args:
            message_id (str): The ID of the message to update execution for
            status (MessageExecutionUpdateStatus | None): The updated status (COMPLETED or FAILED). Defaults to None
            seconds_remaining (int | None): Updated estimated seconds remaining
            percentage_completed (int | None): Updated percentage of completion (0-100)
            progress_title (str | None): The title of the progress bar. If not provided, the title of the last message log is taken.

        Returns:
            MessageExecution: The updated message execution

        Raises:
            Exception: If the update fails

        """
        return update_message_execution(
            user_id=self._user_id,
            company_id=self._company_id,
            message_id=message_id,
            status=status,
            seconds_remaining=seconds_remaining,
            percentage_completed=percentage_completed,
            progress_title=progress_title,
        )

    async def update_message_execution_async(
        self,
        *,
        message_id: str,
        status: MessageExecutionUpdateStatus | None = None,
        seconds_remaining: int | None = None,
        percentage_completed: int | None = None,
        progress_title: str | None = None,
    ) -> MessageExecution:
        """Updates a message execution asynchronously.

        Args:
            message_id (str): The ID of the message to update execution for
            status (MessageExecutionUpdateStatus | None): The updated status (COMPLETED or FAILED). Defaults to None
            seconds_remaining (int | None): Updated estimated seconds remaining
            percentage_completed (int | None): Updated percentage of completion (0-100)
            progress_title (str | None): The title of the progress bar. If not provided, the title of the last message log is taken.

        Returns:
            MessageExecution: The updated message execution

        Raises:
            Exception: If the update fails

        """
        return await update_message_execution_async(
            user_id=self._user_id,
            company_id=self._company_id,
            message_id=message_id,
            status=status,
            seconds_remaining=seconds_remaining,
            percentage_completed=percentage_completed,
            progress_title=progress_title,
        )

    def create_assistant_message_execution(
        self,
        *,
        type: MessageExecutionType = MessageExecutionType.DEEP_RESEARCH,
        seconds_remaining: int | None = None,
        percentage_completed: int | None = None,
        is_queueable: bool = True,
        execution_options: dict[str, Any] | None = None,
        progress_title: str | None = None,
    ) -> MessageExecution:
        """Creates a message execution for the current assistant message synchronously.

        This is a convenience method that uses the current assistant message ID.

        Args:
            type (MessageExecutionType): The type of execution. Defaults to DEEP_RESEARCH.
            seconds_remaining (int | None): Deprecated — no longer used by the SDK.
            percentage_completed (int | None): Deprecated — no longer used by the SDK.
            is_queueable (bool): Whether the execution is queueable. Defaults to True. If true, then the progress will be updated in the background by the execution pipeline. Set to False if you want to update the progress manually.
            execution_options (dict | None): Additional execution options. Defaults to None.
            progress_title (str | None): The title of the progress bar. If not provided, the title of the last message log is taken.

        Returns:
            MessageExecution: The created message execution

        Raises:
            Exception: If the creation fails

        """
        return self.create_message_execution(
            message_id=self._assistant_message_id,
            type=type,
            is_queueable=is_queueable,
            execution_options=execution_options,
            progress_title=progress_title,
        )

    async def create_assistant_message_execution_async(
        self,
        *,
        type: MessageExecutionType = MessageExecutionType.DEEP_RESEARCH,
        seconds_remaining: int | None = None,
        percentage_completed: int | None = None,
        is_queueable: bool = True,
        execution_options: dict[str, Any] | None = None,
        progress_title: str | None = None,
    ) -> MessageExecution:
        """Creates a message execution for the current assistant message asynchronously.

        This is a convenience method that uses the current assistant message ID.

        Args:
            type (MessageExecutionType): The type of execution. Defaults to DEEP_RESEARCH.
            seconds_remaining (int | None): Deprecated — no longer used by the SDK.
            percentage_completed (int | None): Deprecated — no longer used by the SDK.
            is_queueable (bool): Whether the execution is queueable. Defaults to True. If true, then the progress will be updated in the background by the execution pipeline. Set to False if you want to update the progress manually.
            execution_options (dict | None): Additional execution options. Defaults to None.
            progress_title (str | None): The title of the progress bar. If not provided, the title of the last message log is taken.

        Returns:
            MessageExecution: The created message execution

        Raises:
            Exception: If the creation fails

        """
        return await self.create_message_execution_async(
            message_id=self._assistant_message_id,
            type=type,
            is_queueable=is_queueable,
            execution_options=execution_options,
            progress_title=progress_title,
        )

    def get_assistant_message_execution(self) -> MessageExecution:
        """Gets the message execution for the current assistant message synchronously.

        This is a convenience method that uses the current assistant message ID.

        Returns:
            MessageExecution: The message execution

        Raises:
            Exception: If the retrieval fails

        """
        return self.get_message_execution(message_id=self._assistant_message_id)

    async def get_assistant_message_execution_async(self) -> MessageExecution:
        """Gets the message execution for the current assistant message asynchronously.

        This is a convenience method that uses the current assistant message ID.

        Returns:
            MessageExecution: The message execution

        Raises:
            Exception: If the retrieval fails

        """
        return await self.get_message_execution_async(
            message_id=self._assistant_message_id
        )

    def update_assistant_message_execution(
        self,
        *,
        status: MessageExecutionUpdateStatus | None = None,
        seconds_remaining: int | None = None,
        percentage_completed: int | None = None,
    ) -> MessageExecution:
        """Updates the message execution for the current assistant message synchronously.

        This is a convenience method that uses the current assistant message ID.

        Args:
            status (MessageExecutionUpdateStatus | None): The updated status (COMPLETED or FAILED). Defaults to None
            seconds_remaining (int | None): Updated estimated seconds remaining
            percentage_completed (int | None): Updated percentage of completion (0-100)

        Returns:
            MessageExecution: The updated message execution

        Raises:
            Exception: If the update fails

        """
        return self.update_message_execution(
            message_id=self._assistant_message_id,
            status=status,
            seconds_remaining=seconds_remaining,
            percentage_completed=percentage_completed,
        )

    async def update_assistant_message_execution_async(
        self,
        *,
        status: MessageExecutionUpdateStatus | None = None,
        seconds_remaining: int | None = None,
        percentage_completed: int | None = None,
    ) -> MessageExecution:
        """Updates the message execution for the current assistant message asynchronously.

        This is a convenience method that uses the current assistant message ID.

        Args:
            status (MessageExecutionUpdateStatus | None): The updated status (COMPLETED or FAILED). Defaults to None
            seconds_remaining (int | None): Updated estimated seconds remaining
            percentage_completed (int | None): Updated percentage of completion (0-100)

        Returns:
            MessageExecution: The updated message execution

        Raises:
            Exception: If the update fails

        """
        return await self.update_message_execution_async(
            message_id=self._assistant_message_id,
            status=status,
            seconds_remaining=seconds_remaining,
            percentage_completed=percentage_completed,
        )

    # Language Model Methods
    ############################################################################

    @deprecated("Use complete_with_references instead")
    def stream_complete(
        self,
        messages: LanguageModelMessages | list[ChatCompletionMessageParam],
        model_name: LanguageModelName | str,
        content_chunks: list[ContentChunk] | None = None,
        debug_info: dict[str, Any] = {},
        temperature: float = DEFAULT_COMPLETE_TEMPERATURE,
        timeout: int = DEFAULT_COMPLETE_TIMEOUT,
        tools: Sequence[LanguageModelTool | LanguageModelToolDescription] | None = None,
        start_text: str | None = None,
        tool_choice: ChatCompletionToolChoiceOptionParam | None = None,
        other_options: dict[str, Any] | None = None,
    ) -> LanguageModelStreamResponse:
        return self.complete_with_references(
            messages=messages,
            model_name=model_name,
            content_chunks=content_chunks,
            debug_info=debug_info,
            temperature=temperature,
            timeout=timeout,
            tools=tools,
            start_text=start_text,
            tool_choice=tool_choice,
            other_options=other_options,
        )

    def complete_with_references(
        self,
        messages: LanguageModelMessages | list[ChatCompletionMessageParam],
        model_name: LanguageModelName | str,
        content_chunks: list[ContentChunk] | None = None,
        debug_info: dict[str, Any] | None = None,
        temperature: float = DEFAULT_COMPLETE_TEMPERATURE,
        timeout: int = DEFAULT_COMPLETE_TIMEOUT,
        tools: Sequence[LanguageModelTool | LanguageModelToolDescription] | None = None,
        start_text: str | None = None,
        tool_choice: ChatCompletionToolChoiceOptionParam | None = None,
        other_options: dict[str, Any] | None = None,
    ) -> LanguageModelStreamResponse:
        """Streams a completion in the chat session synchronously."""
        return stream_complete_with_references(
            company_id=self._company_id,
            user_id=self._user_id,
            assistant_message_id=self._assistant_message_id,
            user_message_id=self._user_message_id,
            chat_id=self._chat_id,
            assistant_id=self._assistant_id,
            messages=messages,
            model_name=model_name,
            content_chunks=content_chunks,
            debug_info=debug_info,
            temperature=temperature,
            timeout=timeout,
            tools=tools,
            start_text=start_text,
            tool_choice=tool_choice,
            other_options=other_options,
        )

    def complete(
        self,
        messages: LanguageModelMessages | list[ChatCompletionMessageParam],
        model_name: LanguageModelName | str,
        content_chunks: list[ContentChunk] | None = None,
        debug_info: dict[str, Any] | None = None,
        temperature: float = DEFAULT_COMPLETE_TEMPERATURE,
        timeout: int = DEFAULT_COMPLETE_TIMEOUT,
        tools: Sequence[LanguageModelTool | LanguageModelToolDescription] | None = None,
        start_text: str | None = None,
        tool_choice: ChatCompletionToolChoiceOptionParam | None = None,
        other_options: dict[str, Any] | None = None,
    ) -> LanguageModelResponse:
        response = self.complete_with_references(
            messages=messages,
            model_name=model_name,
            content_chunks=content_chunks,
            debug_info=debug_info,
            temperature=temperature,
            timeout=timeout,
            tools=tools,
            start_text=start_text,
            tool_choice=tool_choice,
            other_options=other_options,
        )

        return LanguageModelResponse.from_stream_response(response)

    @deprecated("use complete_with_references_async instead.")
    async def stream_complete_async(
        self,
        messages: LanguageModelMessages | list[ChatCompletionMessageParam],
        model_name: LanguageModelName | str,
        content_chunks: list[ContentChunk] | None = None,
        debug_info: dict[str, Any] | None = None,
        temperature: float = DEFAULT_COMPLETE_TEMPERATURE,
        timeout: int = DEFAULT_COMPLETE_TIMEOUT,
        tools: Sequence[LanguageModelTool | LanguageModelToolDescription] | None = None,
        start_text: str | None = None,
        tool_choice: ChatCompletionToolChoiceOptionParam | None = None,
        other_options: dict[str, Any] | None = None,
    ) -> LanguageModelStreamResponse:
        """Stream a completion in the chat session asynchronously."""
        return await self.complete_with_references_async(
            messages=messages,
            model_name=model_name,
            content_chunks=content_chunks,
            debug_info=debug_info,
            temperature=temperature,
            timeout=timeout,
            tools=tools,
            start_text=start_text,
            tool_choice=tool_choice,
            other_options=other_options,
        )

    async def complete_with_references_async(
        self,
        messages: LanguageModelMessages | list[ChatCompletionMessageParam],
        model_name: LanguageModelName | str,
        content_chunks: list[ContentChunk] | None = None,
        debug_info: dict[str, Any] | None = None,
        temperature: float = DEFAULT_COMPLETE_TEMPERATURE,
        timeout: int = DEFAULT_COMPLETE_TIMEOUT,
        tools: Sequence[LanguageModelTool | LanguageModelToolDescription] | None = None,
        tool_choice: ChatCompletionToolChoiceOptionParam | None = None,
        start_text: str | None = None,
        other_options: dict[str, Any] | None = None,
    ) -> LanguageModelStreamResponse:
        return await stream_complete_with_references_async(
            company_id=self._company_id,
            user_id=self._user_id,
            assistant_message_id=self._assistant_message_id,
            user_message_id=self._user_message_id,
            chat_id=self._chat_id,
            assistant_id=self._assistant_id,
            messages=messages,
            model_name=model_name,
            content_chunks=content_chunks,
            debug_info=debug_info,
            temperature=temperature,
            timeout=timeout,
            tools=tools,
            start_text=start_text,
            tool_choice=tool_choice,
            other_options=other_options,
        )

    async def count_tokens_async(
        self,
        *,
        messages: LanguageModelMessages | list[ChatCompletionMessageParam],
        model_name: LanguageModelName | str,
        temperature: float = DEFAULT_COMPLETE_TEMPERATURE,
        tools: Sequence[LanguageModelTool | LanguageModelToolDescription] | None = None,
        other_options: dict[str, Any] | None = None,
    ) -> int:
        return await count_tokens_with_provider_async(
            company_id=self._company_id,
            user_id=self._user_id,
            messages=messages,
            model_name=model_name,
            temperature=temperature,
            tools=tools,
            other_options=other_options,
        )

    async def complete_async(
        self,
        messages: LanguageModelMessages | list[ChatCompletionMessageParam],
        model_name: LanguageModelName | str,
        content_chunks: list[ContentChunk] | None,
        debug_info: dict[str, Any] | None = None,
        temperature: float = DEFAULT_COMPLETE_TEMPERATURE,
        timeout: int = DEFAULT_COMPLETE_TIMEOUT,
        tools: Sequence[LanguageModelTool | LanguageModelToolDescription] | None = None,
        start_text: str | None = None,
        tool_choice: ChatCompletionToolChoiceOptionParam | None = None,
        other_options: dict[str, Any] | None = None,
    ) -> LanguageModelResponse:
        response = self.complete_with_references_async(
            messages=messages,
            model_name=model_name,
            content_chunks=content_chunks,
            debug_info=debug_info,
            temperature=temperature,
            timeout=timeout,
            tools=tools,
            start_text=start_text,
            tool_choice=tool_choice,
            other_options=other_options,
        )

        return LanguageModelResponse.from_stream_response(await response)

    def complete_responses_with_references(
        self,
        *,
        model_name: LanguageModelName | str,
        messages: ResponsesMessageInput,
        content_chunks: list[ContentChunk] | None = None,
        tools: Sequence[LanguageModelToolDescription | ToolParam] | None = None,
        temperature: float = DEFAULT_COMPLETE_TEMPERATURE,
        debug_info: dict[str, Any] | None = None,
        start_text: str | None = None,
        include: list[ResponseIncludable] | None = None,
        instructions: str | None = None,
        max_output_tokens: int | None = None,
        metadata: Metadata | None = None,
        parallel_tool_calls: bool | None = None,
        text: ResponseTextConfigParam | None = None,
        tool_choice: response_create_params.ToolChoice | None = None,
        top_p: float | None = None,
        reasoning: Reasoning | None = None,
        other_options: dict[str, Any] | None = None,
    ) -> ResponsesLanguageModelStreamResponse:
        return stream_responses_with_references(
            company_id=self._company_id,
            user_id=self._user_id,
            assistant_message_id=self._assistant_message_id,
            user_message_id=self._user_message_id,
            chat_id=self._chat_id,
            assistant_id=self._assistant_id,
            model_name=model_name,
            messages=messages,
            content_chunks=content_chunks,
            tools=tools,
            temperature=temperature,
            debug_info=debug_info,
            start_text=start_text,
            include=include,
            instructions=instructions,
            max_output_tokens=max_output_tokens,
            metadata=metadata,
            parallel_tool_calls=parallel_tool_calls,
            text=text,
            tool_choice=tool_choice,
            top_p=top_p,
            reasoning=reasoning,
            other_options=other_options,
        )

    async def complete_responses_with_references_async(
        self,
        *,
        model_name: LanguageModelName | str,
        messages: ResponsesMessageInput,
        content_chunks: list[ContentChunk] | None = None,
        tools: Sequence[LanguageModelToolDescription | ToolParam] | None = None,
        temperature: float = DEFAULT_COMPLETE_TEMPERATURE,
        debug_info: dict[str, Any] | None = None,
        start_text: str | None = None,
        include: list[ResponseIncludable] | None = None,
        instructions: str | None = None,
        max_output_tokens: int | None = None,
        metadata: Metadata | None = None,
        parallel_tool_calls: bool | None = None,
        text: ResponseTextConfigParam | None = None,
        tool_choice: response_create_params.ToolChoice | None = None,
        top_p: float | None = None,
        reasoning: Reasoning | None = None,
        other_options: dict[str, Any] | None = None,
    ) -> ResponsesLanguageModelStreamResponse:
        # UN-19878: rate-limit retry UX via message logs. After the streaming refactor
        # (UN-20053) merges and is adopted, this should be integrated with the shared
        # streaming layer instead of living on ChatService.
        # Single-element box so nested callbacks and finally see assignments (pyright).
        rate_limit_log_box: list[MessageLog | None] = [None]
        _ticker_task: asyncio.Task[None] | None = None

        async def _cancel_ticker() -> None:
            nonlocal _ticker_task
            if _ticker_task is not None and not _ticker_task.done():
                _ = _ticker_task.cancel()
                with suppress(asyncio.CancelledError):
                    await _ticker_task
            _ticker_task = None

        async def _on_rate_limit_retry(attempt: int, wait_secs: float) -> None:
            nonlocal _ticker_task

            if not rate_limit_retry_config.log_message_on_retry:
                return

            await _cancel_ticker()

            msg_id = self._assistant_message_id
            # Use round(), not int() and not :.0f in isolation: tenacity adds jitter, so
            # wait_secs is often non-integer. Rounding once keeps the first banner and the
            # countdown start value identical (e.g. avoid "31s" then 29, 28…).
            wait_display_seconds = max(0, round(float(wait_secs)))
            initial = (
                f"Rate limit reached; retrying in {wait_display_seconds}s "
                f"(attempt {attempt})"
            )

            try:
                if rate_limit_log_box[0] is None:
                    order = next_message_log_order(message_id=msg_id)
                    rate_limit_log_box[0] = await self.create_message_log_async(
                        message_id=msg_id,
                        text=initial,
                        status=MessageLogStatus.RUNNING,
                        order=order,
                    )
                else:
                    existing = rate_limit_log_box[0]
                    if existing.message_log_id is None:
                        return
                    rate_limit_log_box[0] = await self.update_message_log_async(
                        message_log_id=existing.message_log_id,
                        order=existing.order,
                        text=initial,
                        status=MessageLogStatus.RUNNING,
                    )
            except Exception:
                _LOGGER.warning(
                    "Failed to write rate-limit retry message log",
                    exc_info=True,
                )
                return

            active = rate_limit_log_box[0]
            if active is None or active.message_log_id is None:  # pyright: ignore[reportUnnecessaryComparison]
                return

            log_id = active.message_log_id
            log_order = active.order

            async def _countdown() -> None:
                remaining = wait_display_seconds
                while remaining > 0:
                    await asyncio.sleep(1)
                    remaining -= 1
                    if remaining <= 0:
                        break
                    try:
                        _ = await self.update_message_log_async(
                            message_log_id=log_id,
                            order=log_order,
                            text=(
                                f"Rate limit reached; retrying in {remaining}s "
                                f"(attempt {attempt})"
                            ),
                            status=MessageLogStatus.RUNNING,
                        )
                    except Exception:
                        _LOGGER.debug(
                            "Rate limit countdown message log update failed",
                            exc_info=True,
                        )
                        break

            _ticker_task = asyncio.create_task(_countdown())

        stream_error: BaseException | None = None
        try:
            return await stream_responses_with_references_async(
                company_id=self._company_id,
                user_id=self._user_id,
                assistant_message_id=self._assistant_message_id,
                user_message_id=self._user_message_id,
                chat_id=self._chat_id,
                assistant_id=self._assistant_id,
                model_name=model_name,
                messages=messages,
                content_chunks=content_chunks,
                tools=tools,
                temperature=temperature,
                debug_info=debug_info,
                start_text=start_text,
                include=include,
                instructions=instructions,
                max_output_tokens=max_output_tokens,
                metadata=metadata,
                parallel_tool_calls=parallel_tool_calls,
                text=text,
                tool_choice=tool_choice,
                top_p=top_p,
                reasoning=reasoning,
                other_options=other_options,
                on_rate_limit_retry=_on_rate_limit_retry,
            )
        except BaseException as exc:
            stream_error = exc
            raise
        finally:
            await _cancel_ticker()
            fin = rate_limit_log_box[0]
            if fin is not None and fin.message_log_id is not None:
                try:
                    if stream_error is None:
                        _ = await self.update_message_log_async(
                            message_log_id=fin.message_log_id,
                            order=fin.order,
                            text="Rate limit resolved; resuming.",
                            status=MessageLogStatus.COMPLETED,
                        )
                    else:
                        _ = await self.update_message_log_async(
                            message_log_id=fin.message_log_id,
                            order=fin.order,
                            text="Rate limit retries exhausted.",
                            status=MessageLogStatus.FAILED,
                        )
                except Exception:
                    _LOGGER.warning(
                        "Failed to finalize rate-limit message log",
                        exc_info=True,
                    )

    # Chat Content Methods
    ############################################################################

    def upload_to_chat_from_bytes(
        self,
        *,
        content: bytes,
        content_name: str,
        mime_type: str,
        scope_id: str | None = None,
        skip_ingestion: bool = False,
        hide_in_chat: bool = False,
        ingestion_config: unique_sdk.Content.IngestionConfig | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> Content:
        return upload_content_from_bytes(
            user_id=self._user_id,
            company_id=self._company_id,
            content=content,
            content_name=content_name,
            mime_type=mime_type,
            scope_id=scope_id,
            chat_id=self._chat_id,
            skip_ingestion=skip_ingestion,
            hide_in_chat=hide_in_chat,
            ingestion_config=ingestion_config,
            metadata=metadata,
        )

    async def upload_to_chat_from_bytes_async(
        self,
        *,
        content: bytes,
        content_name: str,
        mime_type: str,
        scope_id: str | None = None,
        skip_ingestion: bool = False,
        hide_in_chat: bool = False,
        ingestion_config: unique_sdk.Content.IngestionConfig | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> Content:
        return await upload_content_from_bytes_async(
            user_id=self._user_id,
            company_id=self._company_id,
            content=content,
            content_name=content_name,
            mime_type=mime_type,
            scope_id=scope_id,
            chat_id=self._chat_id,
            skip_ingestion=skip_ingestion,
            hide_in_chat=hide_in_chat,
            ingestion_config=ingestion_config,
            metadata=metadata,
        )

    def download_chat_content_to_bytes(self, *, content_id: str) -> bytes:
        """Download content by id from the content-scope chat (e.g. parent chat when subagent).

        Uses the service's content-scope chat id, so when running as a subagent
        with correlation, this accesses files from the primary chat session.

        Args:
            content_id: The content id to download.

        Returns:
            bytes: The raw content bytes.
        """
        return download_content_to_bytes(
            user_id=self._user_id,
            company_id=self._company_id,
            content_id=content_id,
            chat_id=self._content_scope_chat_id,
        )

    async def download_chat_content_to_bytes_async(self, *, content_id: str) -> bytes:
        """Async download content by id from the content-scope chat (e.g. parent chat when subagent).

        Uses the service's content-scope chat id, so when running as a subagent
        with correlation, this accesses files from the primary chat session.

        Args:
            content_id: The content id to download.

        Returns:
            bytes: The raw content bytes.
        """
        return await download_content_to_bytes_async(
            user_id=self._user_id,
            company_id=self._company_id,
            content_id=content_id,
            chat_id=self._content_scope_chat_id,
        )

    @staticmethod
    def _filter_images_and_documents(
        contents: list[Content],
    ) -> tuple[list[Content], list[Content]]:
        images: list[Content] = []
        files: list[Content] = []
        for c in contents:
            if is_image_content(filename=c.key):
                images.append(c)
            else:
                files.append(c)
        return images, files

    def _chat_uploads_where(self, content_ids: Sequence[str] | None) -> dict[str, Any]:
        owned_by_chat: dict[str, Any] = {
            "ownerId": {"equals": self._content_scope_chat_id}
        }
        if not content_ids:
            return owned_by_chat
        return {"OR": [owned_by_chat, {"id": {"in": list(content_ids)}}]}

    def download_chat_images_and_documents(
        self, content_ids: Sequence[str] | None = None
    ) -> tuple[list[Content], list[Content]]:
        """Return images and documents from the content-scope chat (e.g. parent chat when subagent).

        Uses the service's content-scope chat id, so when running as a subagent
        with correlation, this accesses files from the primary chat session.

        Args:
            content_ids: Additional uploads to include by id, such as the
                project uploads node-chat lists in the event's ``uploaded_files``.
                They are owned by the project's scope, not by the chat, so the
                chat-owner filter alone does not find them. The content search
                still applies the user's read access to every id.

        Returns:
            tuple[list[Content], list[Content]]: (images, documents) from the content-scope chat.
        """
        contents = search_contents(
            user_id=self._user_id,
            company_id=self._company_id,
            chat_id=self._content_scope_chat_id,
            where=self._chat_uploads_where(content_ids),
        )
        return self._filter_images_and_documents(contents)

    async def download_chat_images_and_documents_async(
        self, content_ids: Sequence[str] | None = None
    ) -> tuple[list[Content], list[Content]]:
        """Async version of download_chat_images_and_documents.

        Return images and documents from the content-scope chat (e.g. parent chat when subagent).

        Uses the service's content-scope chat id, so when running as a subagent
        with correlation, this accesses files from the primary chat session.

        Args:
            content_ids: Additional uploads to include by id. See
                :meth:`download_chat_images_and_documents`.

        Returns:
            tuple[list[Content], list[Content]]: (images, documents) from the content-scope chat.
        """
        contents = await search_contents_async(
            user_id=self._user_id,
            company_id=self._company_id,
            chat_id=self._content_scope_chat_id,
            where=self._chat_uploads_where(content_ids),
        )
        return self._filter_images_and_documents(contents)

    async def search_content_chunks_async(
        self,
        *,
        search_string: str,
        search_type: ContentSearchType,
        limit: int,
        search_language: str = DEFAULT_SEARCH_LANGUAGE,
        reranker_config: ContentRerankerConfig | None = None,
        scope_ids: list[str] | None = None,
        metadata_filter: dict[str, Any] | None = None,
        content_ids: list[str] | None = None,
        score_threshold: float | None = None,
        merge_strategy: ContentSearchMergeStrategy | None = None,
        include_scores: bool | None = None,
    ) -> list[ContentChunk]:
        """Search content chunks scoped to this chat session (chat_only=True).

        Args:
            merge_strategy: How a COMBINED search merges vector and full-text results. ``ZIP`` interleaves the two lists and keeps each result's original score. ``RRF`` and ``DBSF`` replace those scores with a fused score. Ignored by other search types. Defaults to the backend configuration.
            include_scores: When true, each ``ContentChunk.score`` is set. Vector search returns a similarity score, full-text search a BM25 score, and a COMBINED search a fused score for ``RRF`` and ``DBSF``. Scores are only comparable within one search type.
        """
        if scope_ids:
            warnings.warn(
                "Passing scope_ids to ChatService.search_content_chunks_async is "
                "deprecated; use metadata_filter with folderId operator 'in' instead.",
                DeprecationWarning,
                stacklevel=2,
            )
            clause = build_folder_id_in_clause(scope_ids)
            metadata_filter = merge_scope_clause_into_metadata_filter(
                clause, metadata_filter
            )
            scope_ids = None
        return await search_content_chunks_async(
            user_id=self._user_id,
            company_id=self._company_id,
            chat_id=self._content_scope_chat_id,
            search_string=search_string,
            search_type=search_type,
            limit=limit,
            search_language=search_language,
            reranker_config=reranker_config,
            scope_ids=scope_ids,
            chat_only=True,
            metadata_filter=metadata_filter,
            content_ids=content_ids,
            score_threshold=score_threshold,
            merge_strategy=merge_strategy,
            include_scores=include_scores,
        )

    async def search_contents_async(
        self,
        *,
        where: dict[str, Any],
        include_failed_content: bool = False,
    ) -> list[Content]:
        """Search content files uploaded to this chat session."""
        return await search_contents_async(
            user_id=self._user_id,
            company_id=self._company_id,
            chat_id=self._content_scope_chat_id,
            where=where,
            include_failed_content=include_failed_content,
        )

    # Short Term Memories
    ############################################################################

    def create_chat_memory_by_id(
        self, *, chat_id: str, key: str, value: str | dict[str, Any] | BaseModel
    ) -> ShortTermMemory:
        """Creates a short-term memory for a specific chat synchronously.

        Args:
            chat_id (str): The chat ID
            key (str): The memory key
            value (str | dict | BaseModel): The memory value

        Returns:
            ShortTermMemory: The created short-term memory

        Raises:
            Exception: If the creation fails
        """
        # Convert BaseModel to JSON string if needed
        if isinstance(value, BaseModel):
            value = value.model_dump_json()

        return create_memory(
            user_id=self._user_id,
            company_id=self._company_id,
            key=key,
            value=value,
            chat_id=chat_id,
        )

    async def create_chat_memory_by_id_async(
        self, *, chat_id: str, key: str, value: str | dict[str, Any] | BaseModel
    ) -> ShortTermMemory:
        """Creates a short-term memory for a specific chat asynchronously.

        Args:
            chat_id (str): The chat ID
            key (str): The memory key
            value (str | dict | BaseModel): The memory value

        Returns:
            ShortTermMemory: The created short-term memory

        Raises:
            Exception: If the creation fails
        """
        # Convert BaseModel to JSON string if needed
        if isinstance(value, BaseModel):
            value = value.model_dump_json()

        return await create_memory_async(
            user_id=self._user_id,
            company_id=self._company_id,
            key=key,
            value=value,
            chat_id=chat_id,
        )

    def create_message_memory_by_id(
        self, *, message_id: str, key: str, value: str | dict[str, Any] | BaseModel
    ) -> ShortTermMemory:
        """Creates a short-term memory for a specific message synchronously.

        Args:
            message_id (str): The message ID
            key (str): The memory key
            value (str | dict | BaseModel): The memory value

        Returns:
            ShortTermMemory: The created short-term memory

        Raises:
            Exception: If the creation fails
        """
        # Convert BaseModel to JSON string if needed
        if isinstance(value, BaseModel):
            value = value.model_dump_json()

        return create_memory(
            user_id=self._user_id,
            company_id=self._company_id,
            key=key,
            value=value,
            message_id=message_id,
        )

    async def create_message_memory_by_id_async(
        self, *, message_id: str, key: str, value: str | dict[str, Any] | BaseModel
    ) -> ShortTermMemory:
        """Creates a short-term memory for a specific message asynchronously.

        Args:
            message_id (str): The message ID
            key (str): The memory key
            value (str | dict | BaseModel): The memory value

        Returns:
            ShortTermMemory: The created short-term memory

        Raises:
            Exception: If the creation fails
        """
        # Convert BaseModel to JSON string if needed
        if isinstance(value, BaseModel):
            value = value.model_dump_json()

        return await create_memory_async(
            user_id=self._user_id,
            company_id=self._company_id,
            key=key,
            value=value,
            message_id=message_id,
        )

    def find_chat_memory_by_id(
        self, *, chat_id: str, key: str
    ) -> ShortTermMemory | None:
        """Finds the latest short-term memory for a specific chat synchronously.

        Args:
            chat_id (str): The chat ID
            key (str): The memory key

        Returns:
            ShortTermMemory | None: The latest short-term memory, or None if not found

        Raises:
            Exception: If the retrieval fails
        """
        return find_latest_memory(
            user_id=self._user_id,
            company_id=self._company_id,
            key=key,
            chat_id=chat_id,
        )

    async def find_chat_memory_by_id_async(
        self, *, chat_id: str, key: str
    ) -> ShortTermMemory | None:
        """Finds the latest short-term memory for a specific chat asynchronously.

        Args:
            chat_id (str): The chat ID
            key (str): The memory key

        Returns:
            ShortTermMemory | None: The latest short-term memory, or None if not found

        Raises:
            Exception: If the retrieval fails
        """
        return await find_latest_memory_async(
            user_id=self._user_id,
            company_id=self._company_id,
            key=key,
            chat_id=chat_id,
        )

    def find_message_memory_by_id(
        self, *, message_id: str, key: str
    ) -> ShortTermMemory | None:
        """Finds the latest short-term memory for a specific message synchronously.

        Args:
            message_id (str): The message ID
            key (str): The memory key

        Returns:
            ShortTermMemory | None: The latest short-term memory, or None if not found

        Raises:
            Exception: If the retrieval fails
        """
        return find_latest_memory(
            user_id=self._user_id,
            company_id=self._company_id,
            key=key,
            message_id=message_id,
        )

    async def find_message_memory_by_id_async(
        self, *, message_id: str, key: str
    ) -> ShortTermMemory | None:
        """Finds the latest short-term memory for a specific message asynchronously.

        Args:
            message_id (str): The message ID
            key (str): The memory key

        Returns:
            ShortTermMemory | None: The latest short-term memory, or None if not found

        Raises:
            Exception: If the retrieval fails
        """
        return await find_latest_memory_async(
            user_id=self._user_id,
            company_id=self._company_id,
            key=key,
            message_id=message_id,
        )

    # Convenience methods using current chat/message IDs
    ############################################################################

    def create_chat_memory(
        self, *, key: str, value: str | dict[str, Any] | BaseModel
    ) -> ShortTermMemory:
        """Creates a short-term memory for the current chat synchronously.

        Args:
            key (str): The memory key
            value (str | dict | BaseModel): The memory value

        Returns:
            ShortTermMemory: The created short-term memory

        Raises:
            Exception: If the creation fails
        """
        return self.create_chat_memory_by_id(
            chat_id=self._chat_id,
            key=key,
            value=value,
        )

    async def create_chat_memory_async(
        self, *, key: str, value: str | dict[str, Any] | BaseModel
    ) -> ShortTermMemory:
        """Creates a short-term memory for the current chat asynchronously.

        Args:
            key (str): The memory key
            value (str | dict | BaseModel): The memory value

        Returns:
            ShortTermMemory: The created short-term memory

        Raises:
            Exception: If the creation fails
        """
        return await self.create_chat_memory_by_id_async(
            chat_id=self._chat_id,
            key=key,
            value=value,
        )

    @overload
    def create_message_memory(
        self,
        *,
        key: str,
        value: str | dict[str, Any] | BaseModel,
    ) -> ShortTermMemory: ...

    @overload
    def create_message_memory(
        self, *, key: str, value: str | dict[str, Any] | BaseModel, message_id: str
    ) -> ShortTermMemory: ...

    def create_message_memory(
        self,
        *,
        key: str,
        value: str | dict[str, Any] | BaseModel,
        message_id: str | None = None,
    ) -> ShortTermMemory:
        """Creates a short-term memory for the current assistant message synchronously.

        Args:
            key (str): The memory key
            value (str | dict | BaseModel): The memory value

        Returns:
            ShortTermMemory: The created short-term memory

        Raises:
            Exception: If the creation fails
        """
        return self.create_message_memory_by_id(
            key=key,
            value=value,
            message_id=message_id or self._assistant_message_id,
        )

    @overload
    async def create_message_memory_async(
        self,
        *,
        key: str,
        value: str | dict[str, Any] | BaseModel,
    ) -> ShortTermMemory: ...

    @overload
    async def create_message_memory_async(
        self, *, key: str, value: str | dict[str, Any] | BaseModel, message_id: str
    ) -> ShortTermMemory: ...

    async def create_message_memory_async(
        self,
        *,
        key: str,
        value: str | dict[str, Any] | BaseModel,
        message_id: str | None = None,
    ) -> ShortTermMemory:
        """Creates a short-term memory for the current assistant message asynchronously.

        Args:
            key (str): The memory key
            value (str | dict | BaseModel): The memory value

        Returns:
            ShortTermMemory: The created short-term memory

        Raises:
            Exception: If the creation fails
        """
        return await self.create_message_memory_by_id_async(
            message_id=message_id or self._assistant_message_id,
            key=key,
            value=value,
        )

    def find_chat_memory(self, *, key: str) -> ShortTermMemory | None:
        """Finds the latest short-term memory for the current chat synchronously.

        Args:
            key (str): The memory key

        Returns:
            ShortTermMemory | None: The latest short-term memory, or None if not found

        Raises:
            Exception: If the retrieval fails
        """
        return self.find_chat_memory_by_id(
            chat_id=self._chat_id,
            key=key,
        )

    async def find_chat_memory_async(self, *, key: str) -> ShortTermMemory | None:
        """Finds the latest short-term memory for the current chat asynchronously.

        Args:
            key (str): The memory key

        Returns:
            ShortTermMemory | None: The latest short-term memory, or None if not found

        Raises:
            Exception: If the retrieval fails
        """
        return await self.find_chat_memory_by_id_async(
            chat_id=self._chat_id,
            key=key,
        )

    @overload
    def find_message_memory(self, *, key: str) -> ShortTermMemory | None: ...

    @overload
    def find_message_memory(
        self, *, key: str, message_id: str
    ) -> ShortTermMemory | None: ...

    def find_message_memory(
        self, *, key: str, message_id: str | None = None
    ) -> ShortTermMemory | None:
        """Finds the latest short-term memory for the current assistant message synchronously.

        Args:
            key (str): The memory key

        Returns:
            ShortTermMemory | None: The latest short-term memory, or None if not found

        Raises:
            Exception: If the retrieval fails
        """
        return self.find_message_memory_by_id(
            message_id=message_id or self._assistant_message_id,
            key=key,
        )

    @overload
    async def find_message_memory_async(
        self, *, key: str
    ) -> ShortTermMemory | None: ...

    @overload
    async def find_message_memory_async(
        self, *, key: str, message_id: str
    ) -> ShortTermMemory | None: ...

    async def find_message_memory_async(
        self, *, key: str, message_id: str | None = None
    ) -> ShortTermMemory | None:
        """Finds the latest short-term memory for the current assistant message asynchronously.

        Args:
            key (str): The memory key

        Returns:
            ShortTermMemory | None: The latest short-term memory, or None if not found

        Raises:
            Exception: If the retrieval fails
        """
        return await self.find_message_memory_by_id_async(
            message_id=message_id or self._assistant_message_id,
            key=key,
        )

    # Message Tool Methods
    ############################################################################

    def create_message_tools(
        self,
        *,
        tool_calls: list[ChatMessageTool],
        message_id: str | None = None,
    ) -> list[ChatMessageTool]:
        """Persist tool call records for an assistant message.

        Args:
            tool_calls: The tool call records to persist.
            message_id: The assistant message to attach records to.
                Defaults to the current turn's assistant message.
        """
        return create_message_tools(
            user_id=self._user_id,
            company_id=self._company_id,
            message_id=message_id or self._assistant_message_id,
            tool_calls=tool_calls,
        )

    async def create_message_tools_async(
        self,
        *,
        tool_calls: list[ChatMessageTool],
        message_id: str | None = None,
    ) -> list[ChatMessageTool]:
        """Async variant of create_message_tools.

        Args:
            tool_calls: The tool call records to persist.
            message_id: The assistant message to attach records to.
                Defaults to the current turn's assistant message.
        """
        return await create_message_tools_async(
            user_id=self._user_id,
            company_id=self._company_id,
            message_id=message_id or self._assistant_message_id,
            tool_calls=tool_calls,
        )

    def get_message_tools(
        self,
        *,
        message_id: str | None = None,
        message_ids: list[str] | None = None,
    ) -> list[ChatMessageTool]:
        """Fetch persisted tool call records for one or more assistant messages."""
        return get_message_tools(
            user_id=self._user_id,
            company_id=self._company_id,
            message_id=message_id,
            message_ids=message_ids,
        )

    async def get_message_tools_async(
        self,
        *,
        message_id: str | None = None,
        message_ids: list[str] | None = None,
    ) -> list[ChatMessageTool]:
        """Async variant of get_message_tools."""
        return await get_message_tools_async(
            user_id=self._user_id,
            company_id=self._company_id,
            message_id=message_id,
            message_ids=message_ids,
        )
