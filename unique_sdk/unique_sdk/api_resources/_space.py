from typing import (
    Any,
    Literal,
    NotRequired,
    TypeAlias,
    TypedDict,
    Unpack,
    cast,
)

from unique_sdk._api_resource import APIResource
from unique_sdk._request_options import RequestOptions
from unique_sdk._util import classproperty


class Space(APIResource["Space"]):
    @classproperty
    def OBJECT_NAME(cls) -> Literal["space"]:
        return "space"

    UiType: TypeAlias = Literal[
        "MAGIC_TABLE",
        "UNIQUE_CUSTOM",
        "TRANSLATION",
        "UNIQUE_AI",
        "SWAPPABLE_INTELLIGENCE",
    ]

    ChatSource: TypeAlias = Literal[
        "USER", "SCHEDULED_TASK", "BENCHMARK", "AGENT", "HARNESS_SUBAGENT"
    ]

    class ModuleParams(TypedDict):
        name: str
        description: NotRequired[str | None]
        weight: NotRequired[int | None]
        isExternal: NotRequired[bool | None]
        isCustomInstructionEnabled: NotRequired[bool | None]
        configuration: NotRequired[dict[str, Any] | None]
        toolDefinition: NotRequired[dict[str, Any] | None]

    class UpdateModuleParams(TypedDict):
        moduleId: str
        configuration: NotRequired[dict[str, Any] | None]
        name: NotRequired[str | None]
        description: NotRequired[str | None]
        weight: NotRequired[int | None]

    class AssistantPromptParams(TypedDict):
        title: str
        prompt: str
        id: NotRequired[str | None]
        order: NotRequired[int | None]

    class SwitchableLanguageModel(TypedDict):
        displayName: str
        languageModel: str | dict[str, Any]

    class SubAgentSettings(TypedDict):
        icon: str
        name: str
        displayName: str
        selectionPolicy: str
        isUserInitiatedOnly: NotRequired[bool | None]
        isExclusive: bool
        configuration: dict[str, Any]

    class McpServerToolParams(TypedDict):
        name: str
        isEnabled: bool

    class McpServerParams(TypedDict):
        """
        An MCP server (connector) to attach to a space.

        Only listed servers change. ``tools`` is the complete selection for the server:
        listed tools take ``isEnabled``, unlisted tools are disabled, and an empty list
        disables the server for the space. Omit ``tools`` to enable every callable tool.
        Applied after MCP tool entries in module configurations, so it wins for a server
        that appears in both. Use ``MCP.list_servers`` for the ids and tool names.
        """

        mcpServerId: str
        tools: NotRequired[list["Space.McpServerToolParams"] | None]

    class ScopeRuleParams(TypedDict):
        """
        A knowledge-base scope rule to write on a space.

        ``rule`` is a UniqueQL object. The admin UI shows the rule titled
        ``knowledge-base`` as the folder scope and rules titled ``advanced-filter``
        as the filter. On update, send a rule's ``id`` to keep and update it.
        """

        title: str
        rule: dict[str, Any]
        isAdvanced: NotRequired[bool]
        id: NotRequired[str]

    class CreateSpaceParams(RequestOptions):
        name: str
        fallbackModule: str
        modules: list["Space.ModuleParams"]
        explanation: NotRequired[str | None]
        alert: NotRequired[str | None]
        chatUpload: NotRequired[Literal["ENABLED", "DISABLED"] | None]
        languageModel: NotRequired[str | None]
        isExternal: NotRequired[bool | None]
        isPinned: NotRequired[bool | None]
        allowModelSwitching: NotRequired[bool | None]
        switchableLanguageModels: NotRequired[
            list["Space.SwitchableLanguageModel"] | None
        ]
        uiType: NotRequired["Space.UiType | None"]
        settings: NotRequired[dict[str, Any] | None]
        assistantPrompts: NotRequired[list["Space.AssistantPromptParams"] | None]
        isSubAgent: NotRequired[bool | None]
        subAgentSettings: NotRequired["Space.SubAgentSettings | None"]
        subAgentIds: NotRequired[list[str] | None]
        mcpServers: NotRequired[list["Space.McpServerParams"] | None]
        scopeRules: NotRequired[list["Space.ScopeRuleParams"]]

    class UpdateParams(RequestOptions):
        name: NotRequired[str | None]
        title: NotRequired[str | None]
        modules: NotRequired[list["Space.UpdateModuleParams"] | None]
        explanation: NotRequired[str | None]
        alert: NotRequired[str | None]
        chatUpload: NotRequired[Literal["ENABLED", "DISABLED"] | None]
        languageModel: NotRequired[str | None]
        isPinned: NotRequired[bool | None]
        settings: NotRequired[dict[str, Any] | None]
        allowModelSwitching: NotRequired[bool | None]
        switchableLanguageModels: NotRequired[
            list["Space.SwitchableLanguageModel"] | None
        ]
        allowEndUserSpace: NotRequired[bool | None]
        uiType: NotRequired["Space.UiType | None"]
        assistantPrompts: NotRequired[list["Space.AssistantPromptParams"] | None]
        isSubAgent: NotRequired[bool | None]
        subAgentSettings: NotRequired["Space.SubAgentSettings | None"]
        subAgentIds: NotRequired[list[str] | None]
        mcpServers: NotRequired[list["Space.McpServerParams"] | None]
        scopeRules: NotRequired[list["Space.ScopeRuleParams"]]

    class AccessEntry(TypedDict):
        entityId: str
        entityType: Literal["USER", "GROUP"]
        type: Literal["USE", "MANAGE", "UPLOAD"]

    class AddSpaceAccessParams(RequestOptions):
        access: list["Space.AccessEntry"]

    class DeleteSpaceAccessParams(RequestOptions):
        accessIds: list[str]

    class Correlation(TypedDict):
        parentMessageId: str
        parentChatId: str
        parentAssistantId: str

    class SkillChoice(TypedDict):
        """
        Skill selection for a space message (skillChoices / availableSkills).
        """

        scopeId: NotRequired[str]
        contentId: NotRequired[str]
        name: NotRequired[str]

    class CreateMessageParams(RequestOptions):
        """
        Parameters for querying the assistant for a message.
        """

        chatId: NotRequired[str | None]
        assistantId: str
        languageModel: NotRequired[str | None]
        text: NotRequired[str | None]
        toolChoices: NotRequired[list[str] | None]
        skillChoices: NotRequired[list["Space.SkillChoice"] | None]
        availableSkills: NotRequired[list["Space.SkillChoice"] | None]
        scopeRules: NotRequired[dict[str, Any] | None]
        selectedUploadedFileIds: NotRequired[list[str] | None]
        correlation: NotRequired["Space.Correlation | None"]
        autoApproveElicitation: NotRequired[bool | None]

    class GetChatMessagesParams(RequestOptions):
        """
        Parameters for getting chat messages.

        Attributes:
            skip: Number of messages to skip. Server default: 0.
            take: Number of messages to return. Server default: 10, max: 100.
            excludeGptRequest: When True, `gptRequest` is not loaded and is
                returned as None on every message. Server default: False.
        """

        skip: NotRequired[int]
        take: NotRequired[int]
        excludeGptRequest: NotRequired[bool]

    class GetSpacesParams(RequestOptions):
        """
        Parameters for listing spaces.

        Attributes:
            name: Optional case-insensitive partial name filter. Server default: no filter.
            skip: Number of records to skip for pagination. Server default: 0, min: 0.
            take: Number of records to return. Server default: 50, min: 1, max: 1000.
        """

        name: NotRequired[str | None]
        skip: NotRequired[int]
        take: NotRequired[int]

    class Spaces(TypedDict):
        """
        Response for listing spaces.
        """

        data: list["Space"]

    class Reference(TypedDict):
        """
        Reference information for a message.
        """

        name: str
        description: str | None
        url: str | None
        sequenceNumber: int
        originalIndex: list[int] | None
        sourceId: str
        source: str

    class Assessment(TypedDict):
        """
        Assessment information for a message.
        """

        id: str
        createdAt: str
        updatedAt: str
        messageId: str
        status: str
        explanation: str | None
        label: str | None
        type: str | None
        title: str | None
        companyId: str
        userId: str
        isVisible: bool
        createdBy: str | None

    class Message(TypedDict):
        """
        Represents a message in the space.
        """

        id: str
        chatId: str
        text: str | None
        originalText: str | None
        role: Literal["SYSTEM", "USER", "ASSISTANT"]
        debugInfo: dict[str, Any] | None
        gptRequest: dict[str, Any] | None
        completedAt: str | None
        createdAt: str | None
        updatedAt: str | None
        startedStreamingAt: str | None
        stoppedStreamingAt: str | None
        references: list["Space.Reference"] | None
        assessment: list["Space.Assessment"] | None
        triggeringUserMessageId: NotRequired[str]

    class DeleteChatResponse(TypedDict):
        """
        Response for deleting a chat in a space.
        """

        chat_id: str

    class CreateChatParams(RequestOptions):
        """
        Parameters for creating a chat.

        Attributes:
            title: Chat title.
            assistantId: Space the chat belongs to.
            source: Who created the chat. Omitted means ``USER``. With
                ``HARNESS_SUBAGENT``, ``sourceId`` must be the message log id
                of the launch step, the chat is always hidden, and a repeat
                request for the same launch step returns the same chat.
            sourceId: Parent id for ``source``.
            visible: Whether the chat shows in the user's chat list. Omitted
                means true. Ignored for ``HARNESS_SUBAGENT``.
        """

        title: str
        assistantId: str
        source: NotRequired["Space.ChatSource"]
        sourceId: NotRequired[str]
        visible: NotRequired[bool]

    class UpdateChatParams(RequestOptions):
        """
        Parameters for renaming a chat.

        Attributes:
            title: New chat title. Must be a non-empty string.
            isGenerated: Marks the title as generated by an assistant. It is
                applied only while the chat still has its prompt-based title;
                otherwise the request fails with HTTP 409.
        """

        title: str
        isGenerated: NotRequired[bool]

    class ChatResult(TypedDict):
        id: str
        title: str | None
        createdAt: str
        source: NotRequired["Space.ChatSource"]
        sourceId: NotRequired[str | None]
        visible: NotRequired[bool]

    class GetAllMessagesResponse(TypedDict):
        """
        Response for getting all messages in a chat.
        """

        messages: list["Space.Message"]
        totalCount: int

    class McpServerTool(TypedDict):
        name: str
        isEnabled: bool

    class McpServer(TypedDict):
        """
        Represents an MCP server associated with a space.
        """

        id: str
        name: str
        assistantId: str
        mcpServerId: str
        isEnabled: bool
        tools: NotRequired[list["Space.McpServerTool"]]
        createdAt: str
        updatedAt: str

    class McpServerStatus(TypedDict):
        """
        The calling user's own state for an MCP server enabled on a space.
        """

        mcpServerId: str
        name: str
        isEnabled: bool
        requiresOAuth: bool
        isOAuth2Connected: bool
        oauth2Url: str | None
        enabledToolNames: list[str]

    class McpServerStatusResponse(TypedDict):
        spaceId: str
        mcpServers: list["Space.McpServerStatus"]

    class Skill(TypedDict):
        """
        A skill of a space that the calling user can read.
        """

        contentId: str
        scopeId: str
        name: str
        updatedAt: str | None

    class SkillsResponse(TypedDict):
        spaceId: str
        skills: list["Space.Skill"]

    class Module(TypedDict):
        """
        Represents a module configured for a space.
        """

        id: str
        name: str
        description: str | None
        toolDefinition: dict[str, Any] | None
        configuration: dict[str, Any]
        assistantId: str
        weight: int
        isExternal: bool
        isCustomInstructionEnabled: bool
        moduleTemplateId: str | None
        createdAt: str
        updatedAt: str

    class ScopeRule(TypedDict):
        """
        Represents a scope rule for a space.
        """

        id: str
        assistantId: str
        title: str
        companyId: str
        rule: dict[str, Any]
        isAdvanced: bool
        createdAt: str
        updatedAt: str

    SubAgentSettingsOverride: TypeAlias = SubAgentSettings

    class SubAgent(TypedDict):
        id: str
        name: str
        title: NotRequired[str | None]
        subtitle: NotRequired[str | None]
        explanation: NotRequired[str | None]
        isSubAgent: bool
        settingsOverride: NotRequired["Space.SubAgentSettingsOverride | None"]

    class Access(TypedDict):
        id: str
        entityId: str
        entityType: str
        type: str

    class SpaceAccessResponse(TypedDict):
        access: list["Space.Access"]

    class DeleteSpaceAccessResponse(TypedDict):
        success: bool

    class DeleteSpaceResponse(TypedDict):
        id: str

    id: str
    name: str
    defaultForCompanyId: str | None
    title: str | None
    subtitle: str | None
    explanation: str | None
    alert: str | None
    inputLimit: int | None
    inputPlaceholder: str | None
    chatUpload: str
    goals: list[str]
    languageModel: str | None
    allowModelSwitching: bool
    switchableLanguageModels: list["Space.SwitchableLanguageModel"] | None
    fallbackModule: str
    access: list[str]
    isExternal: bool
    isPinned: bool
    isSubAgent: bool | None
    subAgentSettings: SubAgentSettings | None
    uiType: str
    settings: dict[str, Any] | None
    subAgents: list["Space.SubAgent"] | None
    assistantMcpServers: list["Space.McpServer"]
    modules: list["Space.Module"]
    scopeRules: list["Space.ScopeRule"]
    assistantAccess: list["Space.Access"]
    createdAt: str
    updatedAt: str

    @classmethod
    def create_message(
        cls,
        user_id: str,
        company_id: str,
        **params: Unpack["Space.CreateMessageParams"],
    ) -> "Space.Message":
        """
        Send a message in a space.
        """
        params["toolChoices"] = params.get("toolChoices") or []
        params["skillChoices"] = params.get("skillChoices") or []
        return cast(
            "Space.Message",
            cls._static_request(
                "post",
                "/space/message",
                user_id,
                company_id,
                params=params,
            ),
        )

    @classmethod
    async def create_message_async(
        cls,
        user_id: str,
        company_id: str,
        **params: Unpack["Space.CreateMessageParams"],
    ) -> "Space.Message":
        """
        Async send a message in a space.
        """
        params["toolChoices"] = params.get("toolChoices") or []
        params["skillChoices"] = params.get("skillChoices") or []
        return cast(
            "Space.Message",
            await cls._static_request_async(
                "post",
                "/space/message",
                user_id,
                company_id,
                params=params,
            ),
        )

    @classmethod
    def create_chat(
        cls,
        user_id: str,
        company_id: str,
        **params: Unpack["Space.CreateChatParams"],
    ) -> "Space.ChatResult":
        return cast(
            "Space.ChatResult",
            cls._static_request(
                "post",
                "/space/chat",
                user_id,
                company_id,
                params=params,
            ),
        )

    @classmethod
    async def create_chat_async(
        cls,
        user_id: str,
        company_id: str,
        **params: Unpack["Space.CreateChatParams"],
    ) -> "Space.ChatResult":
        return cast(
            "Space.ChatResult",
            await cls._static_request_async(
                "post",
                "/space/chat",
                user_id,
                company_id,
                params=params,
            ),
        )

    @classmethod
    def update_chat(
        cls,
        user_id: str,
        company_id: str,
        chat_id: str,
        **params: Unpack["Space.UpdateChatParams"],
    ) -> "Space.ChatResult":
        """
        Rename a chat in a space.
        """
        return cast(
            "Space.ChatResult",
            cls._static_request(
                "patch",
                f"/space/chat/{chat_id}",
                user_id,
                company_id,
                params=params,
            ),
        )

    @classmethod
    async def update_chat_async(
        cls,
        user_id: str,
        company_id: str,
        chat_id: str,
        **params: Unpack["Space.UpdateChatParams"],
    ) -> "Space.ChatResult":
        """
        Async rename a chat in a space.
        """
        return cast(
            "Space.ChatResult",
            await cls._static_request_async(
                "patch",
                f"/space/chat/{chat_id}",
                user_id,
                company_id,
                params=params,
            ),
        )

    @classmethod
    def get_chat_messages(
        cls,
        user_id: str,
        company_id: str,
        chat_id: str,
        **params: Unpack["Space.GetChatMessagesParams"],
    ) -> "Space.GetAllMessagesResponse":
        """
        Get all messages in a space chat.
        """
        return cast(
            "Space.GetAllMessagesResponse",
            cls._static_request(
                "get",
                f"/space/chat/{chat_id}/messages",
                user_id,
                company_id,
                params=params,
            ),
        )

    @classmethod
    async def get_chat_messages_async(
        cls,
        user_id: str,
        company_id: str,
        chat_id: str,
        **params: Unpack["Space.GetChatMessagesParams"],
    ) -> "Space.GetAllMessagesResponse":
        """
        Async get all messages in a space chat.
        """
        return cast(
            "Space.GetAllMessagesResponse",
            await cls._static_request_async(
                "get",
                f"/space/chat/{chat_id}/messages",
                user_id,
                company_id,
                params=params,
            ),
        )

    @classmethod
    def get_latest_message(
        cls, user_id: str, company_id: str, chat_id: str
    ) -> "Space.Message":
        """
        Get the latest message in a space.
        """
        return cast(
            "Space.Message",
            cls._static_request(
                "get",
                f"/space/{chat_id}/messages/latest",
                user_id,
                company_id,
            ),
        )

    @classmethod
    async def get_latest_message_async(
        cls, user_id: str, company_id: str, chat_id: str
    ) -> "Space.Message":
        """
        Async get the latest message in a space.
        """
        return cast(
            "Space.Message",
            await cls._static_request_async(
                "get",
                f"/space/{chat_id}/messages/latest",
                user_id,
                company_id,
            ),
        )

    @classmethod
    def delete_chat(
        cls,
        user_id: str,
        company_id: str,
        chat_id: str,
    ) -> "Space.DeleteChatResponse":
        """
        Delete a chat in a space.
        """
        return cast(
            "Space.DeleteChatResponse",
            cls._static_request(
                "delete",
                f"/space/chat/{chat_id}",
                user_id,
                company_id,
            ),
        )

    @classmethod
    async def delete_chat_async(
        cls,
        user_id: str,
        company_id: str,
        chat_id: str,
    ) -> "Space.DeleteChatResponse":
        """
        Async delete a chat in a space.
        """
        return cast(
            "Space.DeleteChatResponse",
            await cls._static_request_async(
                "delete",
                f"/space/chat/{chat_id}",
                user_id,
                company_id,
            ),
        )

    @classmethod
    def get_space(
        cls,
        user_id: str,
        company_id: str,
        space_id: str,
    ) -> "Space":
        """
        Get detailed information about a space (assistant).
        """
        return cast(
            "Space",
            cls._static_request(
                "get",
                f"/space/{space_id}",
                user_id,
                company_id,
            ),
        )

    @classmethod
    async def get_space_async(
        cls,
        user_id: str,
        company_id: str,
        space_id: str,
    ) -> "Space":
        """
        Async get detailed information about a space (assistant).
        """
        return cast(
            "Space",
            await cls._static_request_async(
                "get",
                f"/space/{space_id}",
                user_id,
                company_id,
            ),
        )

    @classmethod
    def create_space(
        cls,
        user_id: str,
        company_id: str,
        **params: Unpack["Space.CreateSpaceParams"],
    ) -> "Space":
        return cast(
            "Space",
            cls._static_request(
                "post",
                "/space",
                user_id,
                company_id,
                params=params,
            ),
        )

    @classmethod
    async def create_space_async(
        cls,
        user_id: str,
        company_id: str,
        **params: Unpack["Space.CreateSpaceParams"],
    ) -> "Space":
        return cast(
            "Space",
            await cls._static_request_async(
                "post",
                "/space",
                user_id,
                company_id,
                params=params,
            ),
        )

    @classmethod
    def get_space_access(
        cls,
        user_id: str,
        company_id: str,
        space_id: str,
    ) -> "Space.SpaceAccessResponse":
        return cast(
            "Space.SpaceAccessResponse",
            cls._static_request(
                "get",
                f"/space/{space_id}/access",
                user_id,
                company_id,
            ),
        )

    @classmethod
    async def get_space_access_async(
        cls,
        user_id: str,
        company_id: str,
        space_id: str,
    ) -> "Space.SpaceAccessResponse":
        return cast(
            "Space.SpaceAccessResponse",
            await cls._static_request_async(
                "get",
                f"/space/{space_id}/access",
                user_id,
                company_id,
            ),
        )

    @classmethod
    def add_space_access(
        cls,
        user_id: str,
        company_id: str,
        space_id: str,
        **params: Unpack["Space.AddSpaceAccessParams"],
    ) -> "Space.SpaceAccessResponse":
        return cast(
            "Space.SpaceAccessResponse",
            cls._static_request(
                "post",
                f"/space/{space_id}/access",
                user_id,
                company_id,
                params=params,
            ),
        )

    @classmethod
    async def add_space_access_async(
        cls,
        user_id: str,
        company_id: str,
        space_id: str,
        **params: Unpack["Space.AddSpaceAccessParams"],
    ) -> "Space.SpaceAccessResponse":
        return cast(
            "Space.SpaceAccessResponse",
            await cls._static_request_async(
                "post",
                f"/space/{space_id}/access",
                user_id,
                company_id,
                params=params,
            ),
        )

    @classmethod
    def delete_space_access(
        cls,
        user_id: str,
        company_id: str,
        space_id: str,
        **params: Unpack["Space.DeleteSpaceAccessParams"],
    ) -> "Space.DeleteSpaceAccessResponse":
        return cast(
            "Space.DeleteSpaceAccessResponse",
            cls._static_request(
                "delete",
                f"/space/{space_id}/access",
                user_id,
                company_id,
                params=params,
            ),
        )

    @classmethod
    async def delete_space_access_async(
        cls,
        user_id: str,
        company_id: str,
        space_id: str,
        **params: Unpack["Space.DeleteSpaceAccessParams"],
    ) -> "Space.DeleteSpaceAccessResponse":
        return cast(
            "Space.DeleteSpaceAccessResponse",
            await cls._static_request_async(
                "delete",
                f"/space/{space_id}/access",
                user_id,
                company_id,
                params=params,
            ),
        )

    @classmethod
    def update_space(
        cls,
        user_id: str,
        company_id: str,
        space_id: str,
        **params: Unpack["Space.UpdateParams"],
    ) -> "Space":
        return cast(
            "Space",
            cls._static_request(
                "patch",
                f"/space/{space_id}",
                user_id,
                company_id,
                params=params,
            ),
        )

    @classmethod
    async def update_space_async(
        cls,
        user_id: str,
        company_id: str,
        space_id: str,
        **params: Unpack["Space.UpdateParams"],
    ) -> "Space":
        return cast(
            "Space",
            await cls._static_request_async(
                "patch",
                f"/space/{space_id}",
                user_id,
                company_id,
                params=params,
            ),
        )

    @classmethod
    def delete_space(
        cls,
        user_id: str,
        company_id: str,
        space_id: str,
    ) -> "Space.DeleteSpaceResponse":
        """
        Delete a space.
        """
        return cast(
            "Space.DeleteSpaceResponse",
            cls._static_request(
                "delete",
                f"/space/{space_id}",
                user_id,
                company_id,
            ),
        )

    @classmethod
    async def delete_space_async(
        cls,
        user_id: str,
        company_id: str,
        space_id: str,
    ) -> "Space.DeleteSpaceResponse":
        """
        Async delete a space.
        """
        return cast(
            "Space.DeleteSpaceResponse",
            await cls._static_request_async(
                "delete",
                f"/space/{space_id}",
                user_id,
                company_id,
            ),
        )

    @classmethod
    def get_spaces(
        cls,
        user_id: str,
        company_id: str,
        **params: Unpack["Space.GetSpacesParams"],
    ) -> "Space.Spaces":
        """
        List spaces, optionally filtered by name (case-insensitive partial match).
        """
        return cast(
            "Space.Spaces",
            cls._static_request(
                "get",
                "/space",
                user_id,
                company_id,
                params=params,
            ),
        )

    @classmethod
    async def get_spaces_async(
        cls,
        user_id: str,
        company_id: str,
        **params: Unpack["Space.GetSpacesParams"],
    ) -> "Space.Spaces":
        """
        Async list spaces, optionally filtered by name (case-insensitive partial match).
        """
        return cast(
            "Space.Spaces",
            await cls._static_request_async(
                "get",
                "/space",
                user_id,
                company_id,
                params=params,
            ),
        )

    @classmethod
    def get_skills(
        cls,
        user_id: str,
        company_id: str,
        space_id: str,
    ) -> "Space.SkillsResponse":
        """
        Get the skills of a space that the calling user can read, each with the
        last-modified time of its skill file (``updatedAt``).
        """
        return cast(
            "Space.SkillsResponse",
            cls._static_request(
                "get",
                f"/space/{space_id}/skills",
                user_id,
                company_id,
            ),
        )

    @classmethod
    async def get_skills_async(
        cls,
        user_id: str,
        company_id: str,
        space_id: str,
    ) -> "Space.SkillsResponse":
        """
        Async get the skills of a space that the calling user can read, each with
        the last-modified time of its skill file (``updatedAt``).
        """
        return cast(
            "Space.SkillsResponse",
            await cls._static_request_async(
                "get",
                f"/space/{space_id}/skills",
                user_id,
                company_id,
            ),
        )

    @classmethod
    def get_mcp_server_status(
        cls,
        user_id: str,
        company_id: str,
        space_id: str,
    ) -> "Space.McpServerStatusResponse":
        """
        Get the MCP servers enabled on a space with the calling user's own OAuth
        connection state (``isOAuth2Connected``, ``oauth2Url``).
        """
        return cast(
            "Space.McpServerStatusResponse",
            cls._static_request(
                "get",
                f"/space/{space_id}/mcp-servers/status",
                user_id,
                company_id,
            ),
        )

    @classmethod
    async def get_mcp_server_status_async(
        cls,
        user_id: str,
        company_id: str,
        space_id: str,
    ) -> "Space.McpServerStatusResponse":
        """
        Async get the MCP servers enabled on a space with the calling user's own OAuth
        connection state (``isOAuth2Connected``, ``oauth2Url``).
        """
        return cast(
            "Space.McpServerStatusResponse",
            await cls._static_request_async(
                "get",
                f"/space/{space_id}/mcp-servers/status",
                user_id,
                company_id,
            ),
        )
