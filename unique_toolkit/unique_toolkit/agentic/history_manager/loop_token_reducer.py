import json
from logging import Logger
from typing import Awaitable, Callable, TypeGuard

from pydantic import BaseModel

from unique_toolkit._common.token.token_counting import (
    num_token_for_language_model_messages,
)
from unique_toolkit._common.validators import LMI
from unique_toolkit.agentic.history_manager.history_construction_with_contents import (
    FileContentSerializer,
    get_full_history_with_contents_and_tool_calls_async,
    get_full_history_with_contents_async,
)
from unique_toolkit.agentic.history_manager.settings import env_settings
from unique_toolkit.agentic.history_manager.utils import (
    _reminder_after_json,
    get_selected_uploaded_content_ids,
    serialize_tool_content_json,
)
from unique_toolkit.agentic.reference_manager.reference_manager import ReferenceManager
from unique_toolkit.app.schemas import ChatEvent
from unique_toolkit.app.unique_settings import UniqueSettings
from unique_toolkit.content.schemas import ContentChunk
from unique_toolkit.content.service import ContentService
from unique_toolkit.language_model.schemas import (
    LanguageModelAssistantMessage,
    LanguageModelMessage,
    LanguageModelMessageRole,
    LanguageModelMessages,
    LanguageModelSystemMessage,
    LanguageModelToolMessage,
    LanguageModelUserMessage,
)
from unique_toolkit.services.factory import UniqueServiceFactory

MAX_INPUT_TOKENS_SAFETY_PERCENTAGE = env_settings.input_correction_reduction_factor
SAFETY_MARGIN_FOR_AGGRESSIVE_REDUCTION = env_settings.input_aggressive_reduction_factor

PLAIN_TEXT_TRUNCATION_MARKER = "\n\n[... tool response too long and was truncated]"
MIN_PLAIN_TEXT_CHARS_TO_KEEP = 1000


def _truncate_plain_text(text: str, overshoot_factor: float) -> str:
    """Truncate plain text so it helps a tool response fit the token budget.

    Keeps the head and appends a marker. The amount kept scales with the
    overshoot (mirroring the source-reduction math) and never drops below
    ``MIN_PLAIN_TEXT_CHARS_TO_KEEP``. Truncation is on characters rather than
    tokens because the encoder is encode-only; on prose the character ratio is a
    good proxy for the token ratio, and the outer loop re-counts and re-enters
    until the payload fits or no further progress is possible. Any prior marker
    is stripped first so repeated rounds neither stack markers nor re-flag an
    already-floored string. Returns *text* unchanged when no truncation applies.
    """
    base = text.removesuffix(PLAIN_TEXT_TRUNCATION_MARKER)

    # Copied as for the case where the tool returns chunks (below)
    aggressive_divisor = overshoot_factor * SAFETY_MARGIN_FOR_AGGRESSIVE_REDUCTION
    divisor = max(
        aggressive_divisor if aggressive_divisor >= 1.2 else overshoot_factor, 1.0
    )
    chars_to_keep = max(MIN_PLAIN_TEXT_CHARS_TO_KEEP, int(len(base) // divisor))

    if chars_to_keep >= len(base):
        return text

    return base[:chars_to_keep] + PLAIN_TEXT_TRUNCATION_MARKER


def _can_truncate_text(text: str) -> bool:
    """Whether :func:`_truncate_plain_text` can still shorten *text*."""
    return len(text.removesuffix(PLAIN_TEXT_TRUNCATION_MARKER)) > (
        MIN_PLAIN_TEXT_CHARS_TO_KEEP
    )


class SourceReductionResult(BaseModel):
    message: LanguageModelToolMessage
    reduced_chunks: list[ContentChunk]
    chunk_offset: int
    source_offset: int

    class Config:
        arbitrary_types_allowed = True


class LoopTokenReducer:
    def __init__(
        self,
        logger: Logger,
        event: ChatEvent,
        max_history_tokens: int,
        reference_manager: ReferenceManager,
        language_model: LMI,
        enable_tool_call_persistence: bool = False,
        file_content_serializer: FileContentSerializer | None = None,
    ):
        self._max_history_tokens = max_history_tokens
        self._file_content_serializer = file_content_serializer
        self._logger = logger
        self._reference_manager = reference_manager
        self._language_model = language_model
        self._encoder = self._get_encoder(language_model)
        self._chat_service = UniqueServiceFactory(
            settings=UniqueSettings.from_chat_event(event)
        ).chat_service()
        self._content_service = ContentService.from_event(event)
        self._user_message = event.payload.user_message
        self._chat_id = event.payload.chat_id
        self._effective_token_limit = int(
            self._language_model.token_limits.token_limit_input
            * (1 - MAX_INPUT_TOKENS_SAFETY_PERCENTAGE)
        )
        self._last_token_count = 0
        self._max_db_source_number: int = -1
        self._db_source_map: dict[int, ContentChunk] = {}
        self._enable_tool_call_persistence = enable_tool_call_persistence
        self._event = event
        # Lazily resolved on first async use since the flag check is async;
        # `_resolved` distinguishes "not yet checked" from a resolved `None` (flag off).
        self._selected_content_ids: set[str] | None = None
        self._selected_content_ids_resolved = False

    async def _get_selected_content_ids(self) -> set[str] | None:
        if not self._selected_content_ids_resolved:
            self._selected_content_ids = await get_selected_uploaded_content_ids(
                self._event
            )
            self._selected_content_ids_resolved = True
        return self._selected_content_ids

    @property
    def max_db_source_number(self) -> int:
        return self._max_db_source_number

    @property
    def db_source_map(self) -> dict[int, ContentChunk]:
        return self._db_source_map

    @property
    def effective_token_limit(self) -> int:
        return self._effective_token_limit

    @property
    def last_token_count(self) -> int:
        return self._last_token_count

    def tighten_effective_token_limit(self, factor: float) -> None:
        """Shrink the input-token budget for the rest of the run after the provider counted more tokens than the local encoder."""
        previous_limit = self._effective_token_limit
        self._effective_token_limit = int(previous_limit * factor)
        self._logger.warning(
            f"Tightened effective token limit from {previous_limit} to "
            f"{self._effective_token_limit} tokens."
        )

    def _get_encoder(self, language_model: LMI) -> Callable[[str], list[int]]:
        return language_model.get_encoder()

    async def get_history_for_model_call(
        self,
        original_user_message: str,
        rendered_user_message_string: str,
        rendered_system_message_string: str,
        loop_history: list[LanguageModelMessage],
        remove_from_text: Callable[[str], Awaitable[str]],
        image_data_urls_from_tools: list[tuple[str, str]] | None = None,
    ) -> LanguageModelMessages:
        """Compose the system and user messages for the plan execution step, which is evaluating if any further tool calls are required."""

        history_from_db = await self._prep_db_history(
            original_user_message,
            rendered_user_message_string,
            rendered_system_message_string,
            remove_from_text,
            image_data_urls_from_tools=image_data_urls_from_tools or [],
        )

        messages = self._construct_history(
            history_from_db,
            loop_history,
        )

        token_count = self._count_message_tokens(messages)
        self._log_token_usage(token_count)

        while self._exceeds_token_limit(token_count) and self._can_reduce_history(
            loop_history
        ):
            token_count_before_reduction = token_count
            loop_history[:] = self._handle_token_limit_exceeded(
                loop_history, token_count
            )
            messages = self._construct_history(
                history_from_db,
                loop_history,
            )
            token_count = self._count_message_tokens(messages)
            self._log_token_usage(token_count)
            token_count_after_reduction = token_count
            if token_count_after_reduction >= token_count_before_reduction:
                break

        token_count = self._count_message_tokens(messages)
        self._last_token_count = token_count
        self._logger.info(
            f"Final token count after reduction: {token_count} of model_capacity {self._language_model.token_limits.token_limit_input}"
        )

        return messages

    def _exceeds_token_limit(self, token_count: int) -> bool:
        """Whether the payload is over the effective input-token limit.

        This is purely a size check. Whether anything can actually be reduced to
        get back under the limit is a separate concern (:meth:`_can_reduce_history`).
        """
        return token_count > self._effective_token_limit

    def _can_reduce_history(self, loop_history: list[LanguageModelMessage]) -> bool:
        """Whether there is any tool response left to reduce.

        Three reduction levers exist:
          * a tool call with more than one chunk can shed sources,
          * a tool call down to one long chunk can have that chunk truncated, and
          * a chunk-less plain-text tool response can be truncated.
        When none applies the reduction loop cannot make progress and stops.
        """
        has_multiple_chunks_for_a_tool_call = any(
            len(chunks) > 1
            for chunks in self._reference_manager.get_chunks_of_all_tools()
        )
        has_one_long_chunk_for_a_tool_call = any(
            tool.name != "TableSearch"
            and len(tool.chunks) == 1
            and _can_truncate_text(tool.chunks[0].text)
            for tool in self._reference_manager.get_tool_chunks().values()
        )
        return (
            has_multiple_chunks_for_a_tool_call
            or has_one_long_chunk_for_a_tool_call
            or any(self._can_truncate_message(message) for message in loop_history)
        )

    def _count_message_tokens(self, messages: LanguageModelMessages) -> int:
        """Count tokens in messages using the configured encoding model."""
        return num_token_for_language_model_messages(
            messages=messages,
            encode=self._encoder,
        )

    def _log_token_usage(self, token_count: int) -> None:
        """Log token usage and update debug info."""
        self._logger.info(f"Token messages: {token_count}")
        # self.agent_debug_info.add("token_messages", token_count)

    async def _prep_db_history(
        self,
        original_user_message: str,
        rendered_user_message_string: str,
        rendered_system_message_string: str,
        remove_from_text: Callable[[str], Awaitable[str]],
        image_data_urls_from_tools: list[tuple[str, str]],
    ) -> list[LanguageModelMessage]:
        history_from_db = await self.get_history_from_db(remove_from_text)
        history_from_db = self._replace_user_message(
            history_from_db,
            original_user_message,
            rendered_user_message_string,
            image_data_urls_from_tools,
        )
        system_message = LanguageModelSystemMessage(
            content=rendered_system_message_string
        )
        return [system_message] + history_from_db

    def _construct_history(
        self,
        history_from_db: list[LanguageModelMessage],
        loop_history: list[LanguageModelMessage],
    ) -> LanguageModelMessages:
        constructed_history = LanguageModelMessages(
            history_from_db + loop_history,
        )

        return constructed_history

    def _handle_token_limit_exceeded(
        self, loop_history: list[LanguageModelMessage], token_count: int
    ) -> list[LanguageModelMessage]:
        """Handle case where token limit is exceeded by reducing sources in tool responses."""
        overshoot_factor = (
            token_count / self._effective_token_limit
            if self._effective_token_limit > 0
            else 1.0
        )
        self._logger.warning(
            f"Length of messages exceeds limit of {self._effective_token_limit} tokens "
            f"(overshoot factor: {overshoot_factor:.2f}x). Reducing number of sources per tool call.",
        )

        return self._reduce_message_length_by_reducing_tool_responses_content(
            loop_history, overshoot_factor
        )

    def _replace_user_message(
        self,
        history: list[LanguageModelMessage],
        original_user_message: str,
        rendered_user_message_string: str,
        image_data_urls_from_tools: list[tuple[str, str]] | None = None,
    ) -> list[LanguageModelMessage]:
        """
        Replaces the original user message with the rendered string.
        When image_data_urls_from_tools is set (from any tool that returns
        ToolCallResponse.image_data_urls), appends those as image_url parts to
        the last user message so the model can see tool result images. This is only used
        for the outgoing model request (in-memory); the enriched message is never persisted.
        """
        if image_data_urls_from_tools is None:
            image_data_urls_from_tools = []
        text_content = rendered_user_message_string
        if history and history[-1].role == LanguageModelMessageRole.USER:
            m = history[-1]
            if isinstance(m.content, list):
                for t in reversed(m.content):
                    if isinstance(t, dict) and t.get("type") == "text":  # pyright: ignore[reportUnnecessaryIsInstance]
                        inner_field = t.get("text", "")
                        if isinstance(inner_field, str):
                            added_to_message_by_history = inner_field.replace(
                                original_user_message,
                                "",
                            )
                            text_content = (
                                rendered_user_message_string
                                + added_to_message_by_history
                            )
                        break
            elif m.content:
                added_to_message_by_history = str(m.content).replace(
                    original_user_message, ""
                )
                text_content = (
                    rendered_user_message_string + added_to_message_by_history
                )

        if image_data_urls_from_tools:
            content: list[dict[str, object]]
            if history and history[-1].role == LanguageModelMessageRole.USER:
                m = history[-1]
                if isinstance(m.content, list):
                    content = [dict(part) for part in m.content]
                    for t in reversed(content):
                        if isinstance(t, dict) and t.get("type") == "text":  # pyright: ignore[reportUnnecessaryIsInstance]
                            t["text"] = text_content
                            break
                else:
                    content = [{"type": "text", "text": text_content}]
            else:
                content = [{"type": "text", "text": text_content}]
            for url, tool_call_id in image_data_urls_from_tools:
                label = (
                    f"Image below is the tool's output (tool call ID: {tool_call_id}). "
                    "See the following tool message for the full result."
                )
                content.append({"type": "text", "text": label})
                content.append(
                    {"type": "image_url", "imageUrl": {"url": url}},
                )
            user_msg = LanguageModelUserMessage(content=content)
            if history and history[-1].role == LanguageModelMessageRole.USER:
                history = history[:-1] + [user_msg]
            else:
                history = history + [user_msg]
        else:
            if history and history[-1].role == LanguageModelMessageRole.USER:
                m = history[-1]
                if isinstance(m.content, list):
                    for t in reversed(m.content):
                        if isinstance(t, dict) and t.get("type") == "text":  # pyright: ignore[reportUnnecessaryIsInstance]
                            t["text"] = text_content
                            break
                else:
                    m.content = text_content
            else:
                history = history + [
                    LanguageModelUserMessage(content=text_content),
                ]
        return history

    async def get_history_from_db(
        self, remove_from_text: Callable[[str], Awaitable[str]] | None = None
    ) -> list[LanguageModelMessage]:
        """
        Get the history of the conversation. The function will retrieve a subset of the full history based on the configuration.

        Returns:
            list[LanguageModelMessage]: The history
        """
        selected_content_ids = await self._get_selected_content_ids()
        if self._enable_tool_call_persistence:
            (
                full_history,
                max_src,
                src_map,
            ) = await get_full_history_with_contents_and_tool_calls_async(
                user_message=self._user_message,
                chat_id=self._chat_id,
                chat_service=self._chat_service,
                content_service=self._content_service,
                file_content_serializer=self._file_content_serializer,
                selected_content_ids=selected_content_ids,
            )
            self._max_db_source_number = max_src
            self._db_source_map = src_map
        else:
            full_history = await get_full_history_with_contents_async(
                user_message=self._user_message,
                chat_id=self._chat_id,
                chat_service=self._chat_service,
                content_service=self._content_service,
                file_content_serializer=self._file_content_serializer,
                selected_content_ids=selected_content_ids,
            )

        if remove_from_text is not None:
            full_history.root = await self._clean_messages(
                full_history.root, remove_from_text
            )

        limited_history_messages = self._limit_to_token_window(
            full_history.root, self._max_history_tokens
        )

        if len(limited_history_messages) == 0:
            limited_history_messages = full_history.root[-1:]

        self._logger.info(
            f"Reduced history to {len(limited_history_messages)} messages from {len(full_history.root)}",
        )

        return self.ensure_last_message_is_user_message(limited_history_messages)

    def _limit_to_token_window(
        self,
        messages: list[LanguageModelMessage],
        token_limit: int,
        allow_mid_turn_truncation: bool = False,
    ) -> list[LanguageModelMessage]:
        """Trim *messages* so their total token count fits within *token_limit*.

        When *allow_mid_turn_truncation* is ``False`` (the default), messages
        are first grouped into conversational turns at USER message boundaries.
        Turns are included or dropped as whole units (most-recent first), which
        prevents interleaved tool-call sequences from being split mid-sequence.

        When *allow_mid_turn_truncation* is ``True``, the simpler per-message
        approach is used: messages are added from the back until the budget is
        exhausted.  This can leave the window starting mid-turn, so callers
        must use :meth:`ensure_last_message_is_user_message` afterwards.
        """
        if allow_mid_turn_truncation:
            selected: list[LanguageModelMessage] = []
            token_count = 0
            for msg in messages[::-1]:
                msg_tokens = self._count_message_tokens(
                    LanguageModelMessages(root=[msg])
                )
                if token_count + msg_tokens > token_limit:
                    break
                selected.append(msg)
                token_count += msg_tokens
            return selected[::-1]

        # Turn-based truncation: group at USER boundaries and drop whole turns.
        turns: list[list[LanguageModelMessage]] = []
        current_turn: list[LanguageModelMessage] = []
        for msg in messages:
            if msg.role == LanguageModelMessageRole.USER and current_turn:
                turns.append(current_turn)
                current_turn = [msg]
            else:
                current_turn.append(msg)
        if current_turn:
            turns.append(current_turn)

        selected_turns: list[list[LanguageModelMessage]] = []
        token_count = 0
        for turn in turns[::-1]:
            turn_tokens = sum(
                self._count_message_tokens(LanguageModelMessages(root=[msg]))
                for msg in turn
            )
            if token_count + turn_tokens > token_limit:
                break
            selected_turns.append(turn)
            token_count += turn_tokens

        return [msg for turn in selected_turns[::-1] for msg in turn]

    async def _clean_messages(
        self,
        messages: list[
            LanguageModelMessage
            | LanguageModelToolMessage
            | LanguageModelAssistantMessage
            | LanguageModelSystemMessage
            | LanguageModelUserMessage
        ],
        remove_from_text: Callable[[str], Awaitable[str]],
    ) -> list[LanguageModelMessage]:
        for message in messages:
            # Skip tool messages and assistant messages that carry tool_calls —
            # their content may be structured JSON and applying prose-cleaning
            # transforms to it would corrupt the data.
            if isinstance(message, LanguageModelToolMessage):
                continue
            if (
                isinstance(message, LanguageModelAssistantMessage)
                and message.tool_calls
            ):
                continue
            if isinstance(message.content, str):
                message.content = await remove_from_text(message.content)
            else:
                self._logger.warning(
                    f"Skipping message with unsupported content type: {type(message.content)}"
                )
        return messages

    def ensure_last_message_is_user_message(self, limited_history_messages):
        """
        As the token limit can be reached in the middle of a gpt_request,
        we move forward to the next user message,to avoid confusing messages for the LLM
        """
        idx = 0
        for idx, message in enumerate(limited_history_messages):
            if message.role == LanguageModelMessageRole.USER:
                break

        return limited_history_messages[idx:]

    def _reduce_message_length_by_reducing_tool_responses_content(
        self,
        history: list[LanguageModelMessage],
        overshoot_factor: float,
    ) -> list[LanguageModelMessage]:
        """
        Reduce the message length by removing sources from each tool call based on overshoot.

        The number of chunks to keep per tool call is calculated as:
        chunks_to_keep = num_sources / (overshoot_factor * SAFETY_MARGIN_FOR_AGGRESSIVE_REDUCTION)

        This ensures more aggressive reduction when we're significantly over the limit.
        Using SAFETY_MARGIN_FOR_AGGRESSIVE_REDUCTION factor provides a safety margin to avoid over-reduction.
        E.g., if overshoot_factor = 2 (2x over limit), keep 1/1.5 = 2/3 of chunks.
        Always keeps at least 1 chunk.
        """
        history_reduced: list[LanguageModelMessage] = []
        content_chunks_reduced: list[ContentChunk] = []
        chunk_offset = 0
        source_offset = max(0, self._max_db_source_number + 1)

        for message in history:
            if not self._should_reduce_message(message):
                result = message
            elif self._has_sources(message):
                source_result = self._reduce_sources_in_tool_message(
                    message,
                    chunk_offset,
                    source_offset,
                    overshoot_factor,
                )
                content_chunks_reduced.extend(source_result.reduced_chunks)
                chunk_offset = source_result.chunk_offset
                source_offset = source_result.source_offset
                result = source_result.message
            elif self._can_truncate_message(message):
                assert isinstance(message.content, str)
                truncated = _truncate_plain_text(message.content, overshoot_factor)
                if truncated != message.content:
                    self._logger.warning(
                        f"Truncated plain-text tool response '{message.name}' to "
                        f"{len(truncated)} chars "
                        f"(overshoot factor: {overshoot_factor:.2f}x)."
                    )
                result = LanguageModelToolMessage(
                    content=truncated,
                    tool_call_id=message.tool_call_id,
                    name=message.name,
                )
            else:
                result = message

            history_reduced.append(result)

        if len(content_chunks_reduced) > 0:
            self._reference_manager.replace(chunks=content_chunks_reduced)

        return history_reduced

    def _should_reduce_message(
        self, message: LanguageModelMessage
    ) -> TypeGuard[LanguageModelToolMessage]:
        """Determine if a message should have its sources reduced."""
        return message.role == LanguageModelMessageRole.TOOL and isinstance(
            message, LanguageModelToolMessage
        )

    def _has_sources(self, message: LanguageModelToolMessage) -> bool:
        return len(self._reference_manager.get_chunks_of_tool(message.tool_call_id)) > 0

    def _can_truncate_message(self, message: LanguageModelMessage) -> bool:
        if not self._should_reduce_message(message) or message.name == "TableSearch":
            return False
        if not isinstance(message.content, str):
            return False
        if self._has_sources(message):
            return False
        return _can_truncate_text(message.content)

    def _reduce_sources_in_tool_message(
        self,
        message: LanguageModelToolMessage,
        chunk_offset: int,
        source_offset: int,
        overshoot_factor: float,
    ) -> SourceReductionResult:
        """
        Reduce the sources in the tool message based on overshoot factor.

        Chunks to keep = num_sources / (overshoot_factor * SAFETY_MARGIN_FOR_AGGRESSIVE_REDUCTION)
        This ensures fewer chunks are kept when overshoot is larger.
        E.g., if overshoot_factor = 2 (2x over limit), keep 1/1.5 = 2/3 of chunks
        Always keeps at least 1 chunk. When only 1 chunk is left, its text is
        truncated instead (except for TableSearch).
        """
        tool_chunks = self._reference_manager.get_chunks_of_tool(message.tool_call_id)
        num_sources = len(tool_chunks)

        if num_sources == 0:
            return SourceReductionResult(
                message=message,
                reduced_chunks=[],
                chunk_offset=chunk_offset,
                source_offset=source_offset,
            )

        # Calculate how many chunks to keep based on overshoot
        # Use SAFETY_MARGIN_FOR_AGGRESSIVE_REDUCTION safety margin for aggressive reduction, but only when overshoot is
        # significant enough (>= ~1.33). Otherwise, the margin would prevent reduction.
        divisor = (
            overshoot_factor * SAFETY_MARGIN_FOR_AGGRESSIVE_REDUCTION
            if overshoot_factor * SAFETY_MARGIN_FOR_AGGRESSIVE_REDUCTION
            >= 1.2  # Skip safety margin for small overshoots (e.g., 1.03) to avoid tiny reduction steps
            else overshoot_factor
        )
        chunks_to_keep = max(1, int(num_sources // divisor))

        # Reduce chunks
        if chunks_to_keep >= num_sources:
            # No reduction needed for this tool call
            reduced_chunks = tool_chunks
            content_chunks_reduced = self._reference_manager.get_chunks()[
                chunk_offset : chunk_offset + num_sources
            ]
        else:
            reduced_chunks = tool_chunks[:chunks_to_keep]
            content_chunks_reduced = self._reference_manager.get_chunks()[
                chunk_offset : chunk_offset + chunks_to_keep
            ]
            self._reference_manager.replace_chunks_of_tool(
                message.tool_call_id, reduced_chunks
            )

        # A tool call already down to one source has nothing left to drop, so
        # that source's text is truncated the way a plain-text response is.
        if num_sources == 1 and message.name != "TableSearch":
            source = tool_chunks[0]
            truncated = _truncate_plain_text(source.text, overshoot_factor)
            if truncated != source.text:
                self._logger.warning(
                    f"Truncated the only source of tool response '{message.name}' "
                    f"to {len(truncated)} chars "
                    f"(overshoot factor: {overshoot_factor:.2f}x)."
                )
                shortened = source.model_copy(update={"text": truncated})
                reduced_chunks = [shortened]
                content_chunks_reduced = [shortened]
                self._reference_manager.replace_chunks_of_tool(
                    message.tool_call_id, reduced_chunks
                )

        # Create new message with reduced sources
        new_message = self._create_tool_call_message_with_reduced_sources(
            message=message,
            content_chunks=reduced_chunks,
            source_offset=source_offset,
        )

        return SourceReductionResult(
            message=new_message,
            reduced_chunks=content_chunks_reduced,
            chunk_offset=chunk_offset + num_sources,
            source_offset=source_offset + len(reduced_chunks),
        )

    def _create_tool_call_message_with_reduced_sources(
        self,
        message: LanguageModelToolMessage,
        content_chunks: list[ContentChunk] | None = None,
        source_offset: int = 0,
    ) -> LanguageModelToolMessage:
        # Handle special case for TableSearch tool
        if message.name == "TableSearch":
            return self._create_reduced_table_search_message(
                message, content_chunks, source_offset
            )

        # Handle empty content case
        if not content_chunks:
            return self._create_reduced_empty_sources_message(message)

        # Handle standard content chunks
        return self._create_reduced_standard_sources_message(
            message, content_chunks, source_offset
        )

    def _create_reduced_table_search_message(
        self,
        message: LanguageModelToolMessage,
        content_chunks: list[ContentChunk] | None,
        source_offset: int,
    ) -> LanguageModelToolMessage:
        """
        Create a message for TableSearch tool.

        Note: TableSearch content consists of a single result with SQL results,
        not content chunks.
        """
        if not content_chunks:
            content = message.content
        else:
            if isinstance(message.content, str):
                content_dict = json.loads(message.content)
            elif isinstance(message.content, dict):
                content_dict = message.content
            else:
                raise ValueError(f"Unexpected content type: {type(message.content)}")

            content = serialize_tool_content_json(
                {
                    "source_number": source_offset,
                    "content": content_dict.get("content"),
                }
            )

        return LanguageModelToolMessage(
            content=content,
            tool_call_id=message.tool_call_id,
            name=message.name,
        )

    def _create_reduced_empty_sources_message(
        self,
        message: LanguageModelToolMessage,
    ) -> LanguageModelToolMessage:
        """Create a message when no content chunks are available."""
        return LanguageModelToolMessage(
            content="No relevant sources found.",
            tool_call_id=message.tool_call_id,
            name=message.name,
        )

    def _create_reduced_standard_sources_message(
        self,
        message: LanguageModelToolMessage,
        content_chunks: list[ContentChunk],
        source_offset: int,
    ) -> LanguageModelToolMessage:
        """Create a message with standard content chunks."""
        sources = [
            {
                "source_number": source_offset + i,
                "content_id": chunk.id,
                "content": chunk.text,
            }
            for i, chunk in enumerate(content_chunks)
        ]

        reminder = (
            _reminder_after_json(message.content)
            if isinstance(message.content, str)
            else ""
        )
        return LanguageModelToolMessage(
            content=serialize_tool_content_json(sources) + reminder,
            tool_call_id=message.tool_call_id,
            name=message.name,
        )
