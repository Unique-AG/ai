"""
Logger Service for Unique Agentic tools.

Target of the method is to extend the step tracking on all levels of the tool.
"""

from logging import getLogger

from unique_toolkit.agentic.message_log_order import next_message_log_order
from unique_toolkit.chat.schemas import (
    MessageLog,
    MessageLogDetails,
    MessageLogStatus,
    MessageLogUncitedReferences,
)
from unique_toolkit.chat.service import ChatService
from unique_toolkit.content.schemas import ContentReference

_LOGGER = getLogger(__name__)


class MessageStepLogger:
    """
    Logger class for tracking message steps in agentic tools.

    This class provides utilities for creating message log entries with proper
    ordering, references, and details.
    """

    def __init__(
        self, chat_service: ChatService, *, message_id: str | None = None
    ) -> None:
        """
        Initialize the MessageStepLogger.

        Args:
            chat_service: ChatService instance for logging
            message_id: Message the log entries belong to. Defaults to the
                chat service's assistant message.
        """
        self._chat_service: ChatService = chat_service
        self._message_id = message_id

    @property
    def _target_message_id(self) -> str | None:
        if self._message_id is not None:
            return self._message_id
        return self._chat_service._assistant_message_id

    def _get_next_message_order(self, *, message_id: str) -> int:
        """
        Get the next message log order number for a specific request.

        Each message_id (request) gets its own counter: 1, 2, 3, 4, ...
        This ensures proper ordering within each request while avoiding
        race conditions between concurrent requests.

        Args:
            message_id: The message ID to get the next order for

        Returns:
            Next order number for this specific request
        """

        return next_message_log_order(message_id=message_id)

    def create_message_log_entry(
        self,
        *,
        text: str,
        status: MessageLogStatus = MessageLogStatus.COMPLETED,
        details: MessageLogDetails | None = None,
        references: list[ContentReference] = [],
    ) -> MessageLog | None:
        """
        Create a full message log entry with question, hits, and references.
        The created message log entry is returned. If the message log entry is not created, None is returned.
        """
        message_id = self._target_message_id
        if not message_id:
            _LOGGER.warning(
                "Assistant message id is not set. Skipping message log entry creation."
            )
            return
        return self._chat_service.create_message_log(
            message_id=message_id,
            text=text,
            status=status,
            order=self._get_next_message_order(message_id=message_id),
            details=details or MessageLogDetails(data=[]),
            uncited_references=MessageLogUncitedReferences(data=references),
            references=[],
        )

    def update_message_log_entry(
        self,
        *,
        message_log: MessageLog,
        text: str | None = None,
        status: MessageLogStatus,
        details: MessageLogDetails | None = None,
        references: list[ContentReference] = [],
    ) -> MessageLog:
        """
        Update a message log entry with a new status.
        The updated message log entry is returned. If the message log entry is not updated, None is returned.
        """
        if message_log.message_log_id is None:
            _LOGGER.warning(
                "Message log id is not set. Skipping message log entry update."
            )
            return message_log
        return self._chat_service.update_message_log(
            message_log_id=message_log.message_log_id,
            order=message_log.order,
            text=text,
            status=status,
            details=details or MessageLogDetails(data=[]),
            uncited_references=MessageLogUncitedReferences(data=references),
            references=[],
        )

    def create_or_update_message_log(
        self,
        *,
        active_message_log: MessageLog | None,
        header: str,
        progress_message: str | None = None,
        status: MessageLogStatus = MessageLogStatus.RUNNING,
        details: MessageLogDetails | None = None,
        references: list[ContentReference] | None = [],
    ) -> MessageLog | None:
        """
        Create a new message log entry or update an existing one.

        This is a convenience method that handles the common pattern of:
        - Creating a new message log if active_message_log is None
        - Updating the existing message log otherwise

        Args:
            active_message_log: The current active message log, or None if none exists
            header: The header to show in bold (e.g., "Internal Search", "Web Search")
            progress_message: Optional progress message to append after the display name
            status: The status of the message log
            details: Optional message log details
            references: Optional list of content references

        Returns:
            The created or updated MessageLog, or None if the operation failed
        """
        text = (
            f"**{header}**\n{progress_message}"
            if progress_message is not None
            else f"**{header}**"
        )

        if references is None:
            references = []

        if active_message_log is None:
            return self.create_message_log_entry(
                text=text,
                details=details,
                references=references,
                status=status,
            )
        else:
            return self.update_message_log_entry(
                message_log=active_message_log,
                text=text,
                status=status,
                details=details,
                references=references,
            )

    async def create_message_log_entry_async(
        self,
        *,
        text: str,
        status: MessageLogStatus = MessageLogStatus.COMPLETED,
        details: MessageLogDetails | None = None,
        references: list[ContentReference] = [],
    ) -> MessageLog | None:
        """
        Create a full message log entry with question, hits, and references.
        The created message log entry is returned. If the message log entry is not created, None is returned.
        """
        message_id = self._target_message_id
        if not message_id:
            _LOGGER.warning(
                "Assistant message id is not set. Skipping message log entry creation."
            )
            return
        return await self._chat_service.create_message_log_async(
            message_id=message_id,
            text=text,
            status=status,
            order=self._get_next_message_order(message_id=message_id),
            details=details or MessageLogDetails(data=[]),
            uncited_references=MessageLogUncitedReferences(data=references),
            references=[],
        )

    async def update_message_log_entry_async(
        self,
        *,
        message_log: MessageLog,
        text: str | None = None,
        status: MessageLogStatus,
        details: MessageLogDetails | None = None,
        references: list[ContentReference] = [],
    ) -> MessageLog:
        """
        Update a message log entry with a new status.
        The updated message log entry is returned. If the message log entry is not updated, None is returned.
        """
        if message_log.message_log_id is None:
            _LOGGER.warning(
                "Message log id is not set. Skipping message log entry update."
            )
            return message_log
        return await self._chat_service.update_message_log_async(
            message_log_id=message_log.message_log_id,
            order=message_log.order,
            text=text,
            status=status,
            details=details or MessageLogDetails(data=[]),
            uncited_references=MessageLogUncitedReferences(data=references),
            references=[],
        )

    async def create_or_update_message_log_async(
        self,
        *,
        active_message_log: MessageLog | None,
        header: str,
        progress_message: str | None = None,
        status: MessageLogStatus = MessageLogStatus.RUNNING,
        details: MessageLogDetails | None = None,
        references: list[ContentReference] | None = [],
    ) -> MessageLog | None:
        """
        Create a new message log entry or update an existing one.

        This is a convenience method that handles the common pattern of:
        - Creating a new message log if active_message_log is None
        - Updating the existing message log otherwise

        Args:
            active_message_log: The current active message log, or None if none exists
            header: The header to show in bold (e.g., "Internal Search", "Web Search")
            progress_message: Optional progress message to append after the display name
            status: The status of the message log
            details: Optional message log details
            references: Optional list of content references

        Returns:
            The created or updated MessageLog, or None if the operation failed
        """
        text = (
            f"**{header}**\n{progress_message}"
            if progress_message is not None
            else f"**{header}**"
        )

        if references is None:
            references = []

        if active_message_log is None:
            return await self.create_message_log_entry_async(
                text=text,
                details=details,
                references=references,
                status=status,
            )
        else:
            return await self.update_message_log_entry_async(
                message_log=active_message_log,
                text=text,
                status=status,
                details=details,
                references=references,
            )
