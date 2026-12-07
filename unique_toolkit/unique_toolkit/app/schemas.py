from __future__ import annotations

import json
from enum import StrEnum
from logging import getLogger
from pathlib import Path
from typing import Annotated, Any, Generic, Optional, TypeVar, override

from humps import camelize
from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    JsonValue,
    field_validator,
)
from pydantic_settings import BaseSettings
from typing_extensions import deprecated

from unique_toolkit._common.exception import ConfigurationException
from unique_toolkit.app.chat_event_filter_options_settings import (
    CHAT_EVENT_FILTER_OPTIONS_SETTINGS,
)
from unique_toolkit.app.unique_settings import UniqueChatEventFilterOptions
from unique_toolkit.language_model.default_language_model import DEFAULT_LANGUAGE_MODEL
from unique_toolkit.language_model.infos import LanguageModelInfo
from unique_toolkit.smart_rules.compile import UniqueQL, parse_uniqueql

FilterOptionsT = TypeVar("FilterOptionsT", bound=BaseSettings)

# set config to convert camelCase to snake_case
model_config = ConfigDict(
    alias_generator=camelize,
    populate_by_name=True,
    arbitrary_types_allowed=True,
)
_logger = getLogger(__name__)


def _validate_language_model_info(v: Any) -> Any:
    from unique_toolkit._common.validators import validate_and_init_language_model_info

    return validate_and_init_language_model_info(v)


LMI = Annotated[LanguageModelInfo, BeforeValidator(_validate_language_model_info)]


class EventName(StrEnum):
    EXTERNAL_MODULE_CHOSEN = "unique.chat.external-module.chosen"
    USER_MESSAGE_CREATED = "unique.chat.user-message.created"
    INGESTION_CONTENT_UPLOADED = "unique.ingestion.content.uploaded"
    INGESTION_CONTENT_FINISHED = "unique.ingestion.content.finished"
    MAGIC_TABLE_IMPORT_COLUMNS = "unique.magic-table.import-columns"
    MAGIC_TABLE_ADD_META_DATA = "unique.magic-table.add-meta-data"
    MAGIC_TABLE_ADD_DOCUMENT = "unique.magic-table.add-document"
    MAGIC_TABLE_DELETE_ROW = "unique.magic-table.delete-row"
    MAGIC_TABLE_DELETE_COLUMN = "unique.magic-table.delete-column"
    MAGIC_TABLE_UPDATE_CELL = "unique.magic-table.update-cell"


class BaseEvent(BaseModel, Generic[FilterOptionsT]):
    model_config = model_config

    id: str
    event: str
    user_id: str
    company_id: str

    @classmethod
    def from_json_file(cls, file_path: Path) -> BaseEvent[Any]:
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        with file_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        return cls.model_validate(data)

    def filter(self) -> bool:
        return False

    def filter_event(self, *, filter_options: FilterOptionsT | None = None) -> bool:
        """Determine if event should be filtered out and be neglected."""
        return False


###
# MCP schemas
###


class McpReferenceMapping(BaseModel):
    """Optional per-tool rule for destructuring a list-returning MCP result into
    individual citation references. A Unique-specific override; when unset the
    generic citation heuristic is used. Paths are dotted (dict keys and numeric
    list indices), e.g. ``"issues"`` or ``"fields.summary"``.
    """

    model_config = model_config

    list_path: Optional[str] = Field(
        default=None,
        description="Dotted path to the array of records, e.g. 'issues' or 'result.items'.",
    )
    title_path: Optional[str] = Field(
        default=None,
        description="Dotted path to each record's title, e.g. 'key' or 'fields.summary'.",
    )
    url_path: Optional[str] = Field(
        default=None,
        description="Dotted path to each record's http(s) or unique://content link, e.g. 'webUrl'.",
    )
    title_template: Optional[str] = Field(
        default=None,
        description="Optional title template with {dotted.path} tokens, e.g. '{key} — {fields.summary}'. Takes precedence over title_path.",
    )
    details_path: Optional[str] = Field(
        default=None,
        description="Optional dotted path to a details line for each record.",
    )
    title_from_text: Optional[bool] = Field(
        default=None,
        description="Title from the leading text line instead of a field/template: for a single plain-text document (e.g. a fetched Markdown doc) or each plain-text item of a list.",
    )
    title_text_path: Optional[str] = Field(
        default=None,
        description="When titling a list of objects from text, the dotted path to the text field within each item (e.g. 'content'); leave unset when each list item is itself a plain string.",
    )
    title_max_chars: Optional[int] = Field(
        default=None,
        description="Max length of the title derived via title_from_text (default 120).",
    )


class McpTool(BaseModel):
    model_config = model_config

    name: str
    description: Optional[str] = None
    input_schema: dict[str, Any]
    output_schema: Optional[dict[str, Any]] = None
    annotations: Optional[dict[str, Any]] = None
    title: Optional[str] = Field(
        default=None,
        description="The display title for a tool. This is a Unique specific field.",
    )
    icon: Optional[str] = Field(
        default=None,
        description="An icon name from the Lucide icon set for the tool. This is a Unique specific field.",
    )
    system_prompt: Optional[str] = Field(
        default=None,
        description="An optional system prompt for the tool. This is a Unique specific field.",
    )
    user_prompt: Optional[str] = Field(
        default=None,
        description="An optional user prompt for the tool. This is a Unique specific field.",
    )
    tool_format_information: Optional[str] = Field(
        default=None,
        description="An optional tool format information. This is a Unique specific field.",
    )
    reference_mapping: Optional[McpReferenceMapping] = Field(
        default=None,
        description="Optional rule for destructuring a list-returning result into individual citation references. This is a Unique specific field.",
    )
    is_connected: bool = Field(
        description="Whether the tool is connected to the MCP server. This is a Unique specific field.",
    )


class McpServer(BaseModel):
    model_config = model_config

    id: str
    name: str
    system_prompt: Optional[str] = Field(
        default=None,
        description="An optional system prompt for the MCP server.",
    )
    user_prompt: Optional[str] = Field(
        default=None,
        description="An optional user prompt for the MCP server.",
    )
    tools: list[McpTool] = []


###
# ChatEvent schemas
###


class ChatEventUserMessage(BaseModel):
    model_config = model_config

    id: str = Field(
        description="The id of the user message. On an event this corresponds to the user message that created the event."
    )
    text: str = Field(description="The text of the user message.")
    original_text: str = Field(description="The original text of the user message.")
    created_at: str = Field(
        description="The creation date and time of the user message."
    )
    language: str = Field(description="The language of the user message.")


@deprecated(
    "Use `ChatEventUserMessage` instead. "
    "This class will be removed in the next major version."
)
class EventUserMessage(ChatEventUserMessage):
    """Deprecated: Use `ChatEventUserMessage` instead."""

    pass


class ChatEventAssistantMessage(BaseModel):
    model_config = model_config

    id: str = Field(
        description="The id of the assistant message. On an event this corresponds to the assistant message that will be returned by the process handling the event."
    )
    created_at: str = Field(
        description="The creation date and time of the assistant message."
    )


@deprecated(
    "Use `ChatEventAssistantMessage` instead. "
    "This class will be removed in the next major version."
)
class EventAssistantMessage(ChatEventAssistantMessage):
    """Deprecated: Use `ChatEventAssistantMessage` instead."""

    pass


class UploadedFileInfo(BaseModel):
    """Describes a file attached to the chat"""

    model_config = model_config

    id: str
    title: str = ""
    mime_type: str = ""


class ChatEventAdditionalParameters(BaseModel):
    model_config = model_config

    translate_to_language: Optional[str] = None
    content_id_to_translate: Optional[str] = None
    user_space_instructions: str
    uploaded_files: list[UploadedFileInfo] = Field(default_factory=list)
    selected_uploaded_files: list[UploadedFileInfo] = Field(default_factory=list)
    project_uploads: list[UploadedFileInfo] | None = Field(
        default=None,
        description=(
            "Files uploaded to the chat's project. They are searched with the "
            "knowledge base, never as chat uploads. None when the sender did "
            "not report them, which is not the same as an empty project."
        ),
    )

    @property
    def uploaded_file_ids(self) -> list[str]:
        return [f.id for f in self.uploaded_files]

    @property
    def selected_uploaded_file_ids(self) -> list[str]:
        return [f.id for f in self.selected_uploaded_files]


@deprecated(
    "Use `ChatEventAdditionalParameters` instead. "
    "This class will be removed in the next major version."
)
class EventAdditionalParameters(ChatEventAdditionalParameters):
    """Deprecated: Use `ChatEventAdditionalParameters` instead."""

    pass


class Correlation(BaseModel):
    model_config = model_config
    parent_message_id: str
    parent_chat_id: str
    parent_assistant_id: str


class ChatEventSkill(BaseModel):
    model_config = model_config

    name: str = Field(default="", description="Skill name.")
    scope_id: str = Field(
        default="",
        description="Knowledge base scope ID that contains the skill file.",
    )
    content_id: str = Field(
        default="",
        description="Knowledge base content ID of the ``SKILL.md`` file.",
    )


SkillReference = ChatEventSkill


class BaseEventPayload(BaseModel):
    """Common payload fields shared by all assistant-context webhook events.

    Both :class:`ChatEventPayload` and :class:`MagicTableBasePayload` extend
    this. Services that only need the common envelope (``chat_id``,
    ``assistant_id``, ``metadata_filter``, ``correlation``, ...) should
    accept :class:`AssistantWebhookEvent` and read the payload off this
    shared shape; services that need chat-only fields (``user_message``,
    ``assistant_message``) must accept :class:`ChatEvent` explicitly.
    """

    model_config = model_config

    name: str = Field(description="The module / action name driving the event.")
    chat_id: str
    assistant_id: str
    configuration: dict[str, Any]
    # Default is None as empty dict triggers error in `backend-ingestion`
    metadata_filter: dict[str, Any] | None = Field(
        default=None,
        description="Metadata filter compiled after module selection function calling and scope rules.",
    )
    correlation: Correlation | None = Field(
        default=None,
        description="The correlation to parent message in another chat.",
    )
    ui_language: str | None = Field(
        default=None,
        description="Base language tag of the chat UI the event was sent from (en, de, fr).",
    )


class ChatEventPayload(BaseEventPayload):
    description: str
    user_message: ChatEventUserMessage
    assistant_message: ChatEventAssistantMessage
    text: str | None = None
    additional_parameters: ChatEventAdditionalParameters | None = None
    user_metadata: dict[str, Any] | None = Field(
        default_factory=dict,
    )
    model_choice: LMI = Field(
        default_factory=lambda: LanguageModelInfo.from_name(DEFAULT_LANGUAGE_MODEL),
        description="The model choice the user has chosen to be used.",
    )
    thinking_level: str = Field(
        default="",
        description=(
            "Thinking or reasoning level chosen for this turn. "
            "Empty when the client did not send one."
        ),
    )
    tool_choices: list[str] = Field(
        default_factory=list,
        description="A list containing the tool names the user has chosen to be activated.",
    )
    skill_choices: list[ChatEventSkill] = Field(
        default_factory=list,
        description=(
            "A list containing selected skills with ``scope_id``, "
            "``content_id``, and ``name``."
        ),
    )
    available_skills: list[ChatEventSkill] = Field(
        default_factory=list,
        description=(
            "Per-turn skills exposed for this message (``content_id`` + "
            "``scope_id`` from the client). This list alone drives the "
            "Skill tool registry for the run."
        ),
    )
    disabled_tools: list[str] = Field(
        default_factory=list,
        description="A list containing the tool names of tools that are disabled at the company level",
    )
    tool_parameters: dict[str, Any] = Field(
        default_factory=dict,
        description="Parameters extracted from module selection function calling the tool.",
    )
    raw_scope_rules: UniqueQL | None = Field(
        default=None,
        description="Raw UniqueQL rule that can be compiled to a metadata filter.",
    )
    mcp_servers: list[McpServer] = Field(
        default_factory=list,
        description="A list of MCP servers with tools available for the chat session.",
    )
    message_execution_id: str | None = Field(
        default=None,
        description="The message execution id for triggering the chat event. Originates from the message execution service.",
    )
    session_config: JsonValue | None = Field(
        default=None,
        description="The session configuration for the chat session.",
    )
    project_id: str | None = Field(
        default=None,
        description=(
            "Project the chat belongs to (its user space id). Set only for "
            "project chats while Projects is enabled for the company."
        ),
    )

    @field_validator("raw_scope_rules", mode="before")
    def validate_scope_rules(cls, value: dict[str, Any] | None) -> UniqueQL | None:
        if value:
            return parse_uniqueql(value)

    @property
    def has_model_choice_override(self) -> bool:
        return "model_choice" in self.model_fields_set

    @property
    def has_thinking_level_override(self) -> bool:
        return "thinking_level" in self.model_fields_set and bool(self.thinking_level)


@deprecated("""Use `ChatEventPayload` instead.
            This class will be removed in the next major version.""")
class EventPayload(ChatEventPayload):
    pass
    # user_message: EventUserMessage
    # assistant_message: EventAssistantMessage
    # additional_parameters: Optional[EventAdditionalParameters] = None


PayloadT_co = TypeVar("PayloadT_co", bound=BaseEventPayload, covariant=True)


class AssistantWebhookEvent(
    BaseEvent[FilterOptionsT], Generic[FilterOptionsT, PayloadT_co]
):
    """Umbrella envelope for webhook events that carry assistant/chat context.

    The payload is constrained to :class:`BaseEventPayload`, giving consumers
    a typed view of the shared envelope fields (``chat_id``, ``assistant_id``,
    ``metadata_filter``, ``correlation``, ...). Concrete events specialize
    the payload type:

    * :class:`ChatEvent` → :class:`ChatEventPayload`
    * ``MagicTableEvent`` → ``MagicTablePayloadTypes`` (discriminated union)

    ``PayloadT_co`` is covariant so that ``AssistantWebhookEvent[..., ChildPayload]``
    is a subtype of ``AssistantWebhookEvent[..., ParentPayload]``. This lets a
    service signature accept *any* assistant-context event while still
    accessing the common ``BaseEventPayload`` shape in a type-checked way.
    """

    model_config = model_config

    # Covariant payload must stay read-only; reassignment through a widened type is unsound.
    payload: PayloadT_co = Field(frozen=True)
    created_at: Optional[int] = None
    version: Optional[str] = None


class ChatEvent(AssistantWebhookEvent[UniqueChatEventFilterOptions, ChatEventPayload]):
    model_config = model_config

    class FilterOptions(BaseSettings):
        assistant_ids: list[str] = Field(
            default=[],
            description="The assistant ids (space) to filter by. Default is all assistants.",
        )
        references_in_code: list[str] = Field(
            default=[],
            description="The module (reference) names in code to filter by. Default is all modules.",
        )

        model_config = CHAT_EVENT_FILTER_OPTIONS_SETTINGS

    @classmethod
    def from_json_file(cls, file_path: Path) -> ChatEvent:
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        with file_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        return cls.model_validate(data)

    def get_initial_debug_info(self) -> dict[str, Any]:
        """Get the debug information for the chat event"""

        # TODO: Make sure this coincides with what is shown in the first user message
        return {
            "user_metadata": self.payload.user_metadata,
            "tool_parameters": self.payload.tool_parameters,
            "chosen_module": self.payload.name,
            "assistant": {"id": self.payload.assistant_id},
        }

    @override
    def filter(self) -> bool:
        """Filter the chat event based on the assistant id and reference in code."""

        options = ChatEvent.FilterOptions()

        # Empty lists mean "do not filter by this criterion" (same as filter_event).
        if (
            options.assistant_ids
            and self.payload.assistant_id not in options.assistant_ids
        ):
            return True

        if (
            options.references_in_code
            and self.payload.name not in options.references_in_code
        ):
            return True

        return False

    @override
    def filter_event(
        self, *, filter_options: UniqueChatEventFilterOptions | None = None
    ) -> bool:
        # Empty string evals to False

        if filter_options is None:
            return False  # Don't filter when no options provided

        if not filter_options.assistant_ids and not filter_options.references_in_code:
            raise ConfigurationException(
                "No filter options provided, all events will be filtered! \n"
                "Please define: \n"
                " - 'UNIQUE_CHAT_EVENT_FILTER_OPTIONS_ASSISTANT_IDS' \n"
                " - 'UNIQUE_CHAT_EVENT_FILTER_OPTIONS_REFERENCES_IN_CODE' \n"
                "in your environment variables."
            )

        # Per reference in code there can be multiple assistants
        if (
            filter_options.assistant_ids
            and self.payload.assistant_id not in filter_options.assistant_ids
        ):
            return True

        if (
            filter_options.references_in_code
            and self.payload.name not in filter_options.references_in_code
        ):
            return True

        return super().filter_event(filter_options=filter_options)


@deprecated(
    """Use the more specific `ChatEvent` instead that has the same properties. \
This class will be removed in the next major version."""
)
class Event(ChatEvent):
    pass
    # The below should only affect type hints
    # event: EventName T
    # payload: EventPayload

    @classmethod
    def from_json_file(cls, file_path: Path) -> Event:
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        with file_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        return cls.model_validate(data)
