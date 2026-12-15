# Space API

The Space API manages conversational spaces (assistants) and their chats in Unique AI.

## Overview

Spaces are conversational assistants with configured tools, scope rules, and modules. Use this API to:

- Create spaces
- Delete spaces
- Manage space access control
- Send messages to spaces
- Manage space chats
- Retrieve space configuration
- Access message history
- List and filter spaces

## Methods

??? example "`unique_sdk.Space.get_spaces` - List spaces"

    List all spaces accessible to the user, with optional filtering by name and pagination.

    **Parameters:**

    - `name` (str, optional) - Filter by name (case-insensitive partial match)
    - `skip` (int, optional) - Number of records to skip for pagination (default: 0, min: 0)
    - `take` (int, optional) - Number of records to return (default: 50, min: 1, max: 1000)

    **Returns:**

    Returns a [`Spaces`](#getspacesresponse) object.

    **Example - List all spaces:**

    ```python
    result = unique_sdk.Space.get_spaces(
        user_id=user_id,
        company_id=company_id,
    )

    for space in result["data"]:
        print(f"{space['id']}: {space['name']}")
    ```

    **Example - Filter by name with pagination:**

    ```python
    result = unique_sdk.Space.get_spaces(
        user_id=user_id,
        company_id=company_id,
        name="support",
        skip=0,
        take=10,
    )

    print(f"Found {len(result['data'])} spaces")
    ```

??? example "`unique_sdk.Space.create_space` - Create a new space"

    Create a new space (assistant) with the specified configuration.

    **Parameters:**

    - `name` (str, required) - The name of the space
    - `fallbackModule` (str, required) - The fallback module name (must match one of the module names)
    - `modules` (List[ModuleParams], required) - List of modules to create for the space
        - `name` (str, required) - The name of the module
        - `description` (str, optional) - The description of the module
        - `weight` (int, optional) - The weight/priority of the module
        - `isExternal` (bool, optional) - Whether the module is external
        - `isCustomInstructionEnabled` (bool, optional) - Whether custom instruction is enabled
        - `configuration` (Dict, optional) - Configuration for the module
        - `toolDefinition` (Dict, optional) - Tool definition for the module
    - `explanation` (str, optional) - Description of the space
    - `alert` (str, optional) - Alert message for the space
    - `chatUpload` (Literal["ENABLED", "DISABLED"], optional) - Chat upload setting
    - `languageModel` (str, optional) - Language model to use
    - `allowModelSwitching` (bool, optional) - Whether end users may switch the language model in chat (default: False)
    - `switchableLanguageModels` (List[SwitchableLanguageModel], optional) - Admin-defined list of models end users may switch to. Only meaningful when `allowModelSwitching` is True. See [`Space.SwitchableLanguageModel`](#spaceswitchablelanguagemodel) for structure.
    - `isExternal` (bool, optional) - Whether the space is external
    - `isPinned` (bool, optional) - Whether the space is pinned
    - `uiType` (Literal["MAGIC_TABLE", "UNIQUE_CUSTOM", "TRANSLATION", "UNIQUE_AI", "SWAPPABLE_INTELLIGENCE"], optional) - UI type. `SWAPPABLE_INTELLIGENCE` creates a Unique AI Conduct space: use one `SwappableIntelligence` module as `fallbackModule` and put the harness settings in its `configuration`.
    - `settings` (Dict, optional) - Space settings
    - `isSubAgent` (bool, optional) - Set to `True` to create the space as a sub-agent
    - `subAgentSettings` (Dict, optional) - Tool settings for a sub-agent. See [`Space.SubAgentSettings`](#spacesubagentsettings) for structure.
    - `subAgentIds` (List[str], optional) - Full list of sub-agent assistant IDs to link to this parent space
    - `mcpServers` (List[McpServerParams], optional) - MCP servers (connectors) to attach, each with its tool selection. See [`Space.McpServerParams`](#spacemcpserverparams). An unknown `mcpServerId` returns 404; a space-restricted server, an unknown tool name, or enabling a tool the company has disabled returns 400. Nothing is created when the input is rejected.
    - `scopeRules` (List[ScopeRuleParams], optional) - Knowledge-base folder scope and filter rules. See [`Space.ScopeRuleParams`](#spacescoperuleparams). An invalid rule returns 400.

    **Returns:**

    Returns a [`Space`](#space) object.

    **Example:**

    ```python
    space = unique_sdk.Space.create_space(
        user_id=user_id,
        company_id=company_id,
        name="Customer Support Assistant",
        fallbackModule="UniqueAi",
        modules=[
            {
                "name": "UniqueAi",
                "weight": 10000
            }
        ]
    )

    print(f"Created space: {space['id']}")
    ```

    **Example - With Additional Options:**

    ```python
    space = unique_sdk.Space.create_space(
        user_id=user_id,
        company_id=company_id,
        name="Engineering Assistant",
        fallbackModule="UniqueAi",
        modules=[
            {
                "name": "UniqueAi",
                "weight": 10000,
                "description": "Main AI module"
            }
        ],
        explanation="Assistant for engineering team",
        chatUpload="ENABLED",
        isPinned=True
    )
    ```

    **Example - Create a Sub-Agent:**

    ```python
    sub_agent = unique_sdk.Space.create_space(
        user_id=user_id,
        company_id=company_id,
        name="Research Assistant",
        fallbackModule="UniqueAi",
        modules=[
            {
                "name": "UniqueAi",
                "weight": 10000
            }
        ],
        isSubAgent=True,
        subAgentSettings={
            "icon": "search",
            "name": "research",
            "displayName": "Research",
            "selectionPolicy": "AUTO",
            "isExclusive": False,
            "configuration": {"depth": "high"}
        }
    )
    ```

    **Example - Link Sub-Agents on Creation:**

    ```python
    parent_space = unique_sdk.Space.create_space(
        user_id=user_id,
        company_id=company_id,
        name="Customer Support Assistant",
        fallbackModule="UniqueAi",
        modules=[
            {
                "name": "UniqueAi",
                "weight": 10000
            }
        ],
        subAgentIds=["assistant_hjcdga64bkcjnhu4", "assistant_l9sv3d2q8bmnxk4p"]
    )
    ```

    **Example - Create a Conduct Space from a Template Space:**

    Read the setup of an existing Conduct space with `Space.get_space`, then create a new space from it. Change the name, instructions or tool selection before you create it.

    ```python
    template = unique_sdk.Space.get_space(
        user_id=user_id,
        company_id=company_id,
        space_id="assistant_conduct_template",
    )

    space = unique_sdk.Space.create_space(
        user_id=user_id,
        company_id=company_id,
        name="Due Diligence Agent",
        uiType="SWAPPABLE_INTELLIGENCE",
        fallbackModule=template["fallbackModule"],
        modules=[
            {
                "name": module["name"],
                "weight": module["weight"],
                "configuration": module["configuration"],
            }
            for module in template["modules"]
        ],
        settings=template["settings"] or {},
        mcpServers=[
            {"mcpServerId": server["mcpServerId"], "tools": server["tools"]}
            for server in template["assistantMcpServers"]
        ],
    )
    ```

    **Example - Attach MCP Servers on Creation:**

    ```python
    servers = unique_sdk.MCP.list_servers(user_id=user_id, company_id=company_id)
    jira = next(s for s in servers["mcpServers"] if s["name"] == "Jira")

    space = unique_sdk.Space.create_space(
        user_id=user_id,
        company_id=company_id,
        name="Issue Triage Assistant",
        fallbackModule="UniqueAi",
        modules=[{"name": "UniqueAi", "weight": 10000}],
        mcpServers=[
            {
                "mcpServerId": jira["id"],
                "tools": [{"name": "search_issues", "isEnabled": True}],
            }
        ],
    )
    ```

??? example "`unique_sdk.Space.update_space` - Update a space"

    !!! info "Compatibility"
        Compatible with release >.10

    Update an existing space (assistant). Preserves assistant_id so end users keep chat history.

    **Parameters:**

    - `space_id` (str, required) - The ID of the space to update
    - `name` (str, optional) - The name of the space
    - `title` (str, optional) - The title of the space
    - `modules` (List[UpdateModuleItem], optional) - Update existing modules by ID. Use to change configuration (tools, languageModel, customInstructions) without replacing modules. Mutually exclusive with creating new modules.
        - `moduleId` (str, required) - Module ID to update
        - `configuration` (Dict, optional) - Module configuration (tools, languageModel, customInstructions, services, etc.)
        - `name` (str, optional) - Module name
        - `description` (str, optional) - Module description
        - `weight` (int, optional) - Module weight
    - `explanation` (str, optional) - Explanation or description of the space
    - `alert` (str, optional) - Alert message for the space
    - `chatUpload` (Literal["ENABLED", "DISABLED"], optional) - Chat upload setting
    - `languageModel` (str, optional) - Language model to use
    - `isPinned` (bool, optional) - Whether the space is pinned
    - `settings` (Dict, optional) - Space settings
    - `allowModelSwitching` (bool, optional) - Whether end users may switch the language model in chat
    - `switchableLanguageModels` (List[SwitchableLanguageModel], optional) - Admin-defined list of models end users may switch to. Only meaningful when `allowModelSwitching` is True. Pass an empty list to clear the allowlist. See [`Space.SwitchableLanguageModel`](#spaceswitchablelanguagemodel) for structure.
    - `allowEndUserSpace` (bool, optional) - Allow end users to create custom spaces from this assistant
    - `uiType` (Literal["MAGIC_TABLE", "UNIQUE_CUSTOM", "TRANSLATION", "UNIQUE_AI", "SWAPPABLE_INTELLIGENCE"], optional) - UI type of the space. Use UNIQUE_AI to migrate from legacy. A space cannot be converted to or from an Embedded App.
    - `isSubAgent` (bool, optional) - Whether the space is a sub-agent
    - `subAgentSettings` (Dict, optional) - Tool settings for a sub-agent. See [`Space.SubAgentSettings`](#spacesubagentsettings) for structure.
    - `subAgentIds` (List[str], optional) - Full replacement list of caller-visible linked sub-agent assistant IDs. Pass `[]` to remove all caller-visible linked sub-agents. Omit the field to keep existing links unchanged. Linked sub-agents hidden from the caller because they lack Use access are preserved by the API.
    - `mcpServers` (List[McpServerParams], optional) - MCP servers to attach or change. Only listed servers change; servers that are not listed keep their state. Pass `"tools": []` to disable a server for the space. See [`Space.McpServerParams`](#spacemcpserverparams).
    - `scopeRules` (List[ScopeRuleParams], optional) - Full replacement list of scope rules. Omit to keep the current rules, pass `[]` to remove them all, and send a rule's `id` (from `Space.get_space()`) to keep and update that rule. See [`Space.ScopeRuleParams`](#spacescoperuleparams).

    **Returns:**

    Returns a [`Space`](#space) object.

    **Example - Update Name and Title:**

    ```python
    space = unique_sdk.Space.update_space(
        user_id=user_id,
        company_id=company_id,
        space_id="space_abc123",
        name="Updated Customer Support",
        title="How can I help you today?"
    )
    ```

    **Example - Update Module Configuration:**

    ```python
    space = unique_sdk.Space.update_space(
        user_id=user_id,
        company_id=company_id,
        space_id="space_abc123",
        modules=[
            {
                "moduleId": "module_u3x61phmqxvlhswjlm3byvvr",
                "name": "Updated Module Name",
                "configuration": {
                    "tools": ["search", "calculator"],
                    "languageModel": "AZURE_GPT_4o_2024_0806"
                },
                "weight": 5000
            }
        ]
    )
    ```

    **Example - Update Sub-Agent Settings:**

    ```python
    space = unique_sdk.Space.update_space(
        user_id=user_id,
        company_id=company_id,
        space_id="assistant_research",
        subAgentSettings={
            "icon": "search",
            "name": "research",
            "displayName": "Research",
            "selectionPolicy": "MANUAL",
            "isUserInitiatedOnly": True,
            "isExclusive": True,
            "configuration": {"depth": "medium"}
        }
    )
    ```

    **Example - Replace Linked Sub-Agents:**

    ```python
    space = unique_sdk.Space.update_space(
        user_id=user_id,
        company_id=company_id,
        space_id="assistant_parent",
        subAgentIds=["assistant_hjcdga64bkcjnhu4", "assistant_l9sv3d2q8bmnxk4p"]
    )
    ```

    **Example - Remove All Linked Sub-Agents:**

    ```python
    space = unique_sdk.Space.update_space(
        user_id=user_id,
        company_id=company_id,
        space_id="assistant_parent",
        subAgentIds=[]
    )
    ```

    **Example - Disable an MCP Server for the Space:**

    ```python
    space = unique_sdk.Space.update_space(
        user_id=user_id,
        company_id=company_id,
        space_id="assistant_parent",
        mcpServers=[{"mcpServerId": "mcp_server_u3x61phmqxvlhswjlm3byvvr", "tools": []}],
    )
    ```

??? example "`unique_sdk.Space.get_mcp_server_status` - Get MCP server status for the caller"

    Get the MCP servers enabled on a space with the calling user's own connection state. Use it after installing a space to find servers the user still has to sign in to. Never returns other users' state.

    **Parameters:**

    - `space_id` (str, required) - The ID of the space

    **Returns:**

    Returns a [`McpServerStatusResponse`](#spacemcpserverstatusresponse) object.

    **Example:**

    ```python
    status = unique_sdk.Space.get_mcp_server_status(
        user_id=user_id,
        company_id=company_id,
        space_id="assistant_abc123",
    )

    for server in status["mcpServers"]:
        if server["requiresOAuth"] and not server["isOAuth2Connected"]:
            print(f"Sign in to {server['name']}: {server['oauth2Url']}")
    ```

??? example "`unique_sdk.Space.get_skills` - Get the skills the caller can read"

    Get the skills of a space that the calling user can read: personal skills first, then the skills in the space's configured skill folders. Each skill comes with the last-modified time of its skill file, which changes whenever the file is edited. The list is empty when the space has no skills or the caller may not use the space.

    **Parameters:**

    - `space_id` (str, required) - The ID of the space

    **Returns:**

    Returns a [`SkillsResponse`](#spaceskillsresponse) object.

    **Example:**

    ```python
    result = unique_sdk.Space.get_skills(
        user_id=user_id,
        company_id=company_id,
        space_id="assistant_abc123",
    )

    for skill in result["skills"]:
        print(skill["name"], skill["contentId"], skill["updatedAt"])
    ```

??? example "`unique_sdk.Space.get_space_access` - Get space access entries"

    Get access entries for a space. Requires manage access to the space.

    **Parameters:**

    - `space_id` (str, required) - The ID of the space

    **Returns:**

    Returns a [`SpaceAccessResponse`](#spaceaccessresponse) object.

    **Example:**

    ```python
    access = unique_sdk.Space.get_space_access(
        user_id=user_id,
        company_id=company_id,
        space_id="assistant_hjcdga64bkcjnhu4"
    )

    for entry in access["access"]:
        print(f"{entry['entityType']}: {entry['entityId']} - {entry['type']}")
    ```

??? example "`unique_sdk.Space.add_space_access` - Add access to a space"

    Add access entries to a space. Requires manage access to the space.

    **Parameters:**

    - `space_id` (str, required) - The ID of the space
    - `accessIds` (List[AccessEntry], required) - List of access entries to add
        - `entityId` (str, required) - The ID of the entity (user or group)
        - `entityType` (Literal["USER", "GROUP"], required) - The type of entity
        - `type` (Literal["USE", "MANAGE", "UPLOAD"], required) - The type of access

    **Returns:**

    Returns an [`AddSpaceAccessResponse`](#addspaceaccessresponse) object.

    **Example:**

    ```python
    result = unique_sdk.Space.add_space_access(
        user_id=user_id,
        company_id=company_id,
        space_id="assistant_hjcdga64bkcjnhu4",
        accessIds=[
            {
                "entityId": "228959553377538182",
                "entityType": "USER",
                "type": "USE"
            }
        ]
    )
    ```

    **Example - Add Group Access:**

    ```python
    result = unique_sdk.Space.add_space_access(
        user_id=user_id,
        company_id=company_id,
        space_id="assistant_hjcdga64bkcjnhu4",
        accessIds=[
            {
                "entityId": "group_abc123",
                "entityType": "GROUP",
                "type": "MANAGE"
            }
        ]
    )
    ```

??? example "`unique_sdk.Space.delete_space_access` - Remove access from a space"

    Remove access entries from a space. Requires manage access to the space.

    **Parameters:**

    - `space_id` (str, required) - The ID of the space
    - `accessIds` (List[str], required) - List of access entry IDs to delete

    **Returns:**

    Returns a [`DeleteSpaceAccessResponse`](#deletespaceaccessresponse) object.

    **Example:**

    ```python
    result = unique_sdk.Space.delete_space_access(
        user_id=user_id,
        company_id=company_id,
        space_id="assistant_hjcdga64bkcjnhu4",
        accessIds=["access_yptvsdq8sqjfsxe1ih0mnug7"]
    )
    ```

??? example "`unique_sdk.Space.create_message` - Send message in space"

    Send a message in a space. Creates a new chat if no `chatId` provided.

    **Parameters:**

    - `assistantId` (str, required) - Space/assistant ID
    - `text` (str, optional) - Message text
    - `chatId` (str, optional) - Continue existing chat or start new
    - `languageModel` (str, optional) - Language model group name to answer **this single message** with (e.g. `"AZURE_GPT_4o_2024_1120"` or `"litellm:gemini-2-5-pro"`). Requires access to use the space, `allowModelSwitching` enabled on it, and a model taken from its `switchableLanguageModels`. Omitting it uses the space default. This is not the same field as the space-level `languageModel` on `Space.create_space` / `Space.update_space`, which changes the space default for every message.
    - `toolChoices` (List[str], optional) - List of tools to use (e.g., `["WebSearch", "InternalSearch"]`)
    - `skillChoices` (List[`Space.SkillChoice`](#spaceskillchoice), optional) - Selected skills to use for this message
    - `availableSkills` (List[`Space.SkillChoice`](#spaceskillchoice), optional) - Skills available for the assistant to choose from
    - `scopeRules` (Dict[str, Any], optional) - UniqueQL filter for document scope
    - `selectedUploadedFileIds` (List[str], optional) - Content IDs of uploaded documents the assistant may read via UploadedSearch. Overrides documents otherwise derived from the chat. An empty list blocks all uploaded documents.
    - `correlation` ([`Space.Correlation`](#spacecorrelation), optional) - Correlation data to link this message to a parent message in another chat
    - `autoApproveElicitation` (bool, optional) - When `true`, automatically approves elicitation requests during the assistant run. Use for non-interactive SDK/automation flows where no user is present to respond.

    **Returns:**

    Returns a [`Space.Message`](#spacemessage) object.

    **Example - New Chat:**

    ```python
    message = unique_sdk.Space.create_message(
        user_id=user_id,
        company_id=company_id,
        assistantId="assistant_abc123",
        text="Hello, how can you help me?",
        toolChoices=["WebSearch", "InternalSearch"]
    )

    chat_id = message.chatId  # Save for next message
    ```

    **Example - Continue Chat:**

    ```python
    message = unique_sdk.Space.create_message(
        user_id=user_id,
        company_id=company_id,
        chatId="chat_dejfhe729br398",  # Existing chat
        assistantId="assistant_abc123",
        text="Tell me more"
    )
    ```

    **Example - With Scope Rules:**

    ```python
    message = unique_sdk.Space.create_message(
        user_id=user_id,
        company_id=company_id,
        assistantId="assistant_abc123",
        text="Search our engineering docs",
        toolChoices=["InternalSearch"],
        scopeRules={
            "or": [
                {
                    "operator": "contains",
                    "path": ["folderIdPath"],
                    "value": "uniquepathid://scope_engineering_docs"
                }
            ]
        }
    )
    ```

    **Example - With Correlation:**

    ```python
    message = unique_sdk.Space.create_message(
        user_id=user_id,
        company_id=company_id,
        assistantId="assistant_abc123",
        text="Follow up on the previous analysis",
        correlation={
            "parentMessageId": "msg_xyz789",
            "parentChatId": "chat_abc123",
            "parentAssistantId": "assistant_def456",
        }
    )
    ```

    **Example - With a Specific Model for One Message:**

    ```python
    message = unique_sdk.Space.create_message(
        user_id=user_id,
        company_id=company_id,
        assistantId="assistant_abc123",
        text="Hello",
        languageModel="AZURE_GPT_55_2026_0424",
    )
    ```

    To discover which models a space accepts, read its allowlist first:

    ```python
    space = unique_sdk.Space.get_space(
        user_id=user_id,
        company_id=company_id,
        space_id="assistant_abc123",
    )
    allowed = [entry["languageModel"] for entry in space["switchableLanguageModels"] or []]

    message = unique_sdk.Space.create_message(
        user_id=user_id,
        company_id=company_id,
        assistantId="assistant_abc123",
        text="Hello",
        languageModel=allowed[0],
    )
    ```

    The SDK forwards `languageModel` as-is and does not bypass any Unique API gate. The
    request fails with the existing Unique API errors when per-message model selection is
    disabled for the company, when the space has `allowModelSwitching` off, or when the
    requested model is not in `switchableLanguageModels`. The space default is untouched:
    the next message without `languageModel` runs on the space's configured model again.

    **Example - Non-interactive automation (auto-approve elicitations):**

    ```python
    message = unique_sdk.Space.create_message(
        user_id=user_id,
        company_id=company_id,
        assistantId="assistant_abc123",
        text="Run the scheduled report workflow",
        autoApproveElicitation=True,
    )
    ```

??? example "`unique_sdk.Space.create_chat` - Create a chat"

    Create a chat linked to an assistant without sending a message. Corresponds to `POST /public/space/chat` on the node-chat public API.

    **Parameters:**

    - `title` (str, required) - Chat title
    - `assistantId` (str, required) - Assistant (space) ID to attach the chat to
    - `source` (Literal["USER", "SCHEDULED_TASK", "BENCHMARK", "AGENT", "HARNESS_SUBAGENT"], optional) - Who created the chat. Omitted means `USER`
    - `sourceId` (str, optional) - Parent id for `source`
    - `visible` (bool, optional) - Whether the chat shows in the user's chat list. Omitted means `True`

    **Returns:**

    Returns a [`ChatResult`](#chatresult) object.

    **Harness subagent chat:** with `source="HARNESS_SUBAGENT"`, `sourceId` must be the message log id of the run's launch step, written before this call. The chat is always hidden (`visible` is ignored), and a repeat request for the same launch step returns the same chat, so a retry is safe. Errors: `InvalidRequestError` with `http_status` 404 when the launch step is not found (or not written yet), 400 when `sourceId` is missing; `APIError` with `http_status` 409 when the run's chat was deleted. Write the run's messages with [`Message.create`](message.md) and a `correlation` whose `parentChatId` is the chat holding the launch step.

    ```python
    run_chat = unique_sdk.Space.create_chat(
        user_id=user_id,
        company_id=company_id,
        title="Claude Code: fix the tests",
        assistantId=assistant_id,
        source="HARNESS_SUBAGENT",
        sourceId=launch_message_log_id,
    )
    ```

    **Example:**

    ```python
    chat = unique_sdk.Space.create_chat(
        user_id=user_id,
        company_id=company_id,
        title="Support thread",
        assistantId="assistant_abc123",
    )

    print(chat["id"], chat["createdAt"])
    ```

??? example "`unique_sdk.Space.update_chat` - Rename a chat"

    Rename an existing chat (conversation thread). Corresponds to `PATCH /public/space/chat/{chatId}` on the node-chat public API. The chat must belong to the calling user.

    **Parameters:**

    - `chat_id` (str, required) - Chat ID to rename
    - `title` (str, required) - New chat title (non-empty)

    **Returns:**

    Returns a [`ChatResult`](#chatresult) object with the updated title.

    **Example:**

    ```python
    chat = unique_sdk.Space.update_chat(
        user_id=user_id,
        company_id=company_id,
        chat_id="chat_dejfhe729br398",
        title="Q3 Financial Analysis",
    )

    print(chat["title"])
    ```

??? example "`unique_sdk.Space.get_chat_messages` - Get paginated messages"

    !!! info "Compatibility"
        Compatible with release >.48

    Get paginated messages from a space chat.

    **Parameters:**

    - `chat_id` (str, required) - Chat ID to retrieve messages from
    - `skip` (int, optional) - Number of messages to skip (default: 0)
    - `take` (int, optional) - Number of messages to return (default: 10, max: 100)
    - `excludeGptRequest` (bool, optional) - When `True`, `gptRequest` is not loaded and is returned as `None` on every message. It holds each message's full prompt history and can be very large on long chats. Defaults to `False`. Platform releases without support reject the parameter with a 400, so only pass it when the platform supports it.

    **Returns:**

    Returns a [`GetAllMessagesResponse`](#getallmessagesresponse) object.

    ```python
    messages = unique_sdk.Space.get_chat_messages(
        user_id=user_id,
        company_id=company_id,
        chat_id="chat_dejfhe729br398",
        skip=0,
        take=50
    )

    for msg in messages.data:
        print(f"{msg.role}: {msg.text}")
    ```

??? example "`unique_sdk.Space.get_latest_message` - Get most recent message"

    Get the most recent message in a space chat.

    **Parameters:**

    - `chat_id` (str, required) - Chat ID to get latest message from

    **Returns:**

    Returns a [`Space.Message`](#spacemessage) object.

    **Example:**

    ```python
    message = unique_sdk.Space.get_latest_message(
        user_id=user_id,
        company_id=company_id,
        chat_id="chat_dejfhe729br398"
    )

    print(f"Latest: {message.text}")
    ```

??? example "`unique_sdk.Space.get_space` - Get space configuration"

    !!! info "Compatibility"
        Compatible with release >.48

    Get detailed space configuration including modules and scope rules.

    **Parameters:**

    - `space_id` (str, required) - Space/assistant ID

    **Returns:**

    Returns a [`Space`](#space) object.

    **Example:**

    ```python
    space = unique_sdk.Space.get_space(
        user_id=user_id,
        company_id=company_id,
        space_id="assistant_hjcdga64bkcjnhu4"
    )

    print(f"Space: {space.name}")
    print(f"Modules: {space.modules}")
    print(f"Scope Rules: {space.scopeRules}")
    ```

??? example "`unique_sdk.Space.delete_chat` - Delete a chat"

    Delete a chat by ID.

    **Parameters:**

    - `chat_id` (str, required) - Chat ID to delete

    **Returns:**

    Returns a [`DeleteChatResponse`](#deletechatresponse) object.

    **Example:**

    ```python
    unique_sdk.Space.delete_chat(
        user_id=user_id,
        company_id=company_id,
        chat_id="chat_dejfhe729br398"
    )
    ```

??? example "`unique_sdk.Space.delete_space` - Delete a space"

    Delete a space (assistant) by ID. Requires manage access to the space. (compatible with release > 2026.06)

    **Parameters:**

    - `space_id` (str, required) - Space/assistant ID to delete

    **Returns:**

    Returns a [`DeleteSpaceResponse`](#deletespaceresponse) object.

    **Example:**

    ```python
    result = unique_sdk.Space.delete_space(
        user_id=user_id,
        company_id=company_id,
        space_id="assistant_hjcdga64bkcjnhu4"
    )

    print(f"Deleted space: {result['id']}")
    ```

## Use Cases

??? example "Chat Against File"

    ```python
    from unique_sdk.utils.chat_in_space import chat_against_file

    async def process_document(file_path):
        """Upload and chat with a document."""
        result = await chat_against_file(
            user_id=user_id,
            company_id=company_id,
            assistant_id="assistant_abc123",
            path_to_file=file_path,
            displayed_filename="report.pdf",
            mime_type="application/pdf",
            text="Summarize the key findings",
            should_delete_chat=True  # Clean up after
        )
        
        return result.text

    # Usage
    import asyncio
    summary = asyncio.run(process_document("/path/to/report.pdf"))
    ```

??? example "Wait for Response"

    ```python
    from unique_sdk.utils.chat_in_space import send_message_and_wait_for_completion

    async def get_space_response(assistant_id, question):
        """Send message and wait for completion."""
        message = await send_message_and_wait_for_completion(
            user_id=user_id,
            company_id=company_id,
            assistant_id=assistant_id,
            text=question,
            tool_choices=["WebSearch", "InternalSearch"],
            poll_interval=2,  # Check every 2 seconds
            max_wait=120,  # Wait up to 2 minutes
            stop_condition="completedAt"  # Wait for full completion
        )
        
        return message.text

    # Usage
    import asyncio
    answer = asyncio.run(
        get_space_response(
            "assistant_abc123",
            "What are the latest developments in AI?"
        )
    )
    ```

??? example "Scoped Search"

    ```python
    def search_department_docs(assistant_id, query, department_scope):
        """Search specific department documents."""
        message = unique_sdk.Space.create_message(
            user_id=user_id,
            company_id=company_id,
            assistantId=assistant_id,
            text=query,
            toolChoices=["InternalSearch"],
            scopeRules={
                "or": [
                    {
                        "operator": "contains",
                        "path": ["folderIdPath"],
                        "value": f"uniquepathid://{department_scope}"
                    }
                ]
            }
        )
        
        return message

    # Search engineering docs only
    result = search_department_docs(
        "assistant_abc123",
        "API documentation",
        "scope_engineering_123"
    )
    ```

## Return Types

#### Spaces {#getspacesresponse}

??? note "The `Spaces` object contains a list of spaces"

    **Fields:**

    - `data` (List[Space]) - List of space objects. See [`Space`](#space) for structure.

    **Returned by:** `Space.get_spaces()`, `Space.get_spaces_async()`

#### Space.Message {#spacemessage}

??? note "The `Space.Message` object represents a message in a space chat"

    **Fields:**

    - `id` (str) - Unique message identifier
    - `chatId` (str) - Chat ID containing the message
    - `text` (str | None) - Message text content
    - `originalText` (str | None) - Original message text before processing
    - `role` (Literal["SYSTEM", "USER", "ASSISTANT"]) - Message role
    - `gptRequest` (Dict[str, Any] | None) - GPT request data
    - `debugInfo` (Dict[str, Any] | None) - Debug information dictionary
    - `completedAt` (str | None) - Completion timestamp (ISO 8601)
    - `createdAt` (str | None) - Creation timestamp (ISO 8601)
    - `updatedAt` (str | None) - Last update timestamp (ISO 8601)
    - `startedStreamingAt` (str | None) - When streaming started (ISO 8601)
    - `stoppedStreamingAt` (str | None) - When streaming stopped (ISO 8601)
    - `references` (List[Reference] | None) - List of source references. See [`Space.Reference`](#spacereference) for structure.
    - `assessment` (List[Assessment] | None) - List of message assessments. See [`Space.Assessment`](#spaceassessment) for structure.

    **Returned by:** `Space.create_message()`, `Space.get_latest_message()`

#### Space.Reference {#spacereference}

??? note "The `Space.Reference` type defines source reference information for messages"

    **Fields:**

    - `name` (str) - Reference name/title
    - `description` (str | None) - Reference description
    - `url` (str | None) - Reference URL
    - `sequenceNumber` (int) - Sequence number for ordering references
    - `originalIndex` (list[int] | None) - Original index positions
    - `sourceId` (str) - Source identifier
    - `source` (str) - Source name/path

    **Used in:** `Space.Message.references`

#### Space.Assessment {#spaceassessment}

??? note "The `Space.Assessment` type defines assessment information for messages"

    **Fields:**

    - `id` (str) - Unique assessment identifier
    - `createdAt` (str) - Creation timestamp (ISO 8601)
    - `updatedAt` (str) - Last update timestamp (ISO 8601)
    - `messageId` (str) - Associated message ID
    - `status` (str) - Assessment status
    - `explanation` (str | None) - Assessment explanation
    - `label` (str | None) - Assessment label
    - `type` (str | None) - Assessment type
    - `title` (str | None) - Assessment title
    - `companyId` (str) - Company ID
    - `userId` (str) - User ID
    - `isVisible` (bool) - Whether assessment is visible
    - `createdBy` (str | None) - Creator user ID

    **Used in:** `Space.Message.assessment`

#### GetAllMessagesResponse {#getallmessagesresponse}

??? note "The `GetAllMessagesResponse` object contains paginated messages"

    **Fields:**

    - `messages` (List[Space.Message]) - List of message objects
    - `totalCount` (int) - Total number of messages in chat

    **Returned by:** `Space.get_chat_messages()`

#### Space {#space}

??? note "The `Space` object represents a conversational space/assistant"

    **Fields:**

    - `id` (str) - Unique space identifier
    - `name` (str) - Space name
    - `defaultForCompanyId` (str | None) - Default company ID
    - `title` (str | None) - Space title
    - `subtitle` (str | None) - Space subtitle
    - `explanation` (str | None) - Space explanation
    - `alert` (str | None) - Alert message
    - `inputLimit` (int | None) - Input character limit
    - `inputPlaceholder` (str | None) - Input placeholder text
    - `chatUpload` (str) - Chat upload configuration
    - `goals` (List[str]) - List of space goals
    - `languageModel` (str | None) - Language model identifier
    - `allowModelSwitching` (bool) - Whether end users may switch the language model in chat
    - `switchableLanguageModels` (List[SwitchableLanguageModel] | None) - Admin-defined list of models end users may switch to. See [`Space.SwitchableLanguageModel`](#spaceswitchablelanguagemodel) for structure.
    - `fallbackModule` (str) - Fallback module identifier
    - `access` (List[str]) - Access control list
    - `isExternal` (bool) - Whether space is external
    - `isPinned` (bool) - Whether space is pinned
    - `isSubAgent` (bool, optional) - Whether the space is a sub-agent
    - `uiType` (str) - UI type identifier
    - `settings` (Dict[str, Any] | None) - Space settings
    - `subAgentSettings` (SubAgentSettings | None) - This space's own sub-agent tool settings. See [`Space.SubAgentSettings`](#spacesubagentsettings) for structure.
    - `subAgents` (List[SubAgent], optional) - Linked sub-agents. See [`Space.SubAgent`](#spacesubagent) for structure.
    - `assistantMcpServers` (List[AssistantMcpServer]) - List of MCP servers. See [`Space.AssistantMcpServer`](#spaceassistantmcpserver) for structure.
    - `modules` (List[Module]) - List of configured modules. See [`Space.Module`](#spacemodule) for structure.
    - `scopeRules` (List[ScopeRule]) - List of scope rules. See [`Space.ScopeRule`](#spacescoperule) for structure.
    - `assistantAccess` (List[AssistantAccess]) - List of access controls. See [`Space.AssistantAccess`](#spaceassistantaccess) for structure.
    - `createdAt` (str) - Creation timestamp (ISO 8601)
    - `updatedAt` (str) - Last update timestamp (ISO 8601)

    **Returned by:** `Space.get_space()`, `Space.create_space()`, `Space.update_space()`

#### Space.SubAgentSettings {#spacesubagentsettings}

??? note "The `Space.SubAgentSettings` type defines tool settings for a sub-agent"

    **Fields:**

    - `icon` (str) - Icon identifier
    - `name` (str) - Internal tool name
    - `displayName` (str) - Display name shown to users
    - `selectionPolicy` (str) - Tool selection policy
    - `isUserInitiatedOnly` (bool | None, optional) - Whether the sub-agent can only be invoked explicitly by the user
    - `isExclusive` (bool) - Whether this sub-agent is exclusive
    - `configuration` (Dict[str, Any]) - Sub-agent configuration

    **Used in:** `Space.create_space()`, `Space.update_space()`

#### Space.SubAgent {#spacesubagent}

??? note "The `Space.SubAgent` object represents a linked sub-agent"

    **Fields:**

    - `id` (str) - Sub-agent assistant ID
    - `name` (str) - Sub-agent name
    - `title` (str | None) - Sub-agent title
    - `subtitle` (str | None) - Sub-agent subtitle
    - `explanation` (str | None) - Sub-agent explanation
    - `isSubAgent` (bool) - Whether the linked space is a sub-agent
    - `settingsOverride` (SubAgentSettingsOverride | None, optional) - Settings override for this linked sub-agent. See [`Space.SubAgentSettingsOverride`](#spacesubagentsettingsoverride) for structure.

    **Used in:** `Space.subAgents`

#### Space.SubAgentSettingsOverride {#spacesubagentsettingsoverride}

??? note "The `Space.SubAgentSettingsOverride` type uses the same structure as `Space.SubAgentSettings`"

    **Fields:**

    - `icon` (str) - Icon identifier
    - `name` (str) - Internal tool name
    - `displayName` (str) - Display name shown to users
    - `selectionPolicy` (str) - Tool selection policy
    - `isUserInitiatedOnly` (bool | None, optional) - Whether the sub-agent can only be invoked explicitly by the user
    - `isExclusive` (bool) - Whether this sub-agent is exclusive
    - `configuration` (Dict[str, Any]) - Sub-agent configuration

    **Used in:** `Space.SubAgent.settingsOverride`

#### SpaceAccessResponse {#spaceaccessresponse}

??? note "The `SpaceAccessResponse` object contains access entries for a space"

    **Fields:**

    - `access` (List[AssistantAccess]) - List of access control entries. See [`Space.AssistantAccess`](#spaceassistantaccess) for structure.

    **Returned by:** `Space.get_space_access()`

#### AddSpaceAccessResponse {#addspaceaccessresponse}

??? note "The `AddSpaceAccessResponse` object contains the added access entries"

    **Fields:**

    - `access` (List[AssistantAccess]) - List of added access control entries. See [`Space.AssistantAccess`](#spaceassistantaccess) for structure.

    **Returned by:** `Space.add_space_access()`

#### DeleteSpaceAccessResponse {#deletespaceaccessresponse}

??? note "The `DeleteSpaceAccessResponse` object indicates success of deletion"

    **Fields:**

    - `success` (bool) - Whether the deletion was successful

    **Returned by:** `Space.delete_space_access()`

#### Space.AssistantMcpServer {#spaceassistantmcpserver}

??? note "The `Space.AssistantMcpServer` object represents an MCP server associated with a space"

    **Fields:**

    - `id` (str) - Unique MCP server association identifier
    - `name` (str) - MCP server name
    - `assistantId` (str) - Associated assistant/space ID
    - `mcpServerId` (str) - MCP server ID
    - `isEnabled` (bool) - Whether the MCP server is enabled
    - `tools` (List[McpServerTool]) - Tool selection on this space, sorted by name. Each entry has `name` (str) and `isEnabled` (bool).
    - `createdAt` (str) - Creation timestamp (ISO 8601)
    - `updatedAt` (str) - Last update timestamp (ISO 8601)

    **Used in:** `Space.assistantMcpServers`

#### Space.McpServerParams {#spacemcpserverparams}

??? note "The `Space.McpServerParams` type attaches an MCP server (connector) to a space"

    **Fields:**

    - `mcpServerId` (str) - MCP server ID from [`MCP.list_servers`](mcp.md)
    - `tools` (List[McpServerToolParams] | None, optional) - The complete tool selection for this server. Each entry has `name` (str) and `isEnabled` (bool). Listed tools take the given state, unlisted tools are disabled, and an empty list disables the server for the space. Omit to enable every tool the company has enabled.

    Module configurations can also reference MCP tools (`configuration.mcpTool` with `mcpServerId`). Those entries are applied first, so `mcpServers` wins for a server that appears in both.

    **Used in:** `Space.create_space()`, `Space.update_space()`

#### Space.ScopeRuleParams {#spacescoperuleparams}

??? note "The `Space.ScopeRuleParams` type writes a knowledge-base scope rule on a space"

    **Fields:**

    - `title` (str) - The admin UI shows the rule titled `knowledge-base` as the folder scope and rules titled `advanced-filter` as the filter
    - `rule` (Dict[str, Any]) - [UniqueQL](../uniqueql.md) rule. Folder rules use `folderIdPath` with `contains` and `uniquepathid://<scope_id>`; folder IDs differ per environment (see `Folder.get_info`)
    - `isAdvanced` (bool, optional) - Whether the admin UI opens the rule in its JSON editor (`True`) or its visual rule builder (`False`). Defaults to `False`
    - `id` (str, optional) - Existing rule ID to keep and update (`Space.update_space()` only)

    **Used in:** `Space.create_space()`, `Space.update_space()`

#### Space.McpServerStatusResponse {#spacemcpserverstatusresponse}

??? note "The `Space.McpServerStatusResponse` object contains the caller's MCP server state for a space"

    **Fields:**

    - `spaceId` (str) - Space ID
    - `mcpServers` (List[McpServerStatus]) - Servers enabled on the space, sorted by name:
        - `mcpServerId` (str) - MCP server ID
        - `name` (str) - MCP server name
        - `isEnabled` (bool) - Whether the server is enabled for the space
        - `requiresOAuth` (bool) - Whether each user has to sign in before the server's tools run
        - `isOAuth2Connected` (bool) - Whether the calling user has a usable connection
        - `oauth2Url` (str | None) - URL the calling user opens to connect. `None` when connected or when no sign-in is needed.
        - `enabledToolNames` (List[str]) - Tools enabled on the space that the caller can run

    **Returned by:** `Space.get_mcp_server_status()`

#### Space.SkillsResponse {#spaceskillsresponse}

??? note "The `Space.SkillsResponse` object contains the skills of a space the caller can read"

    **Fields:**

    - `spaceId` (str) - Space ID
    - `skills` (List[Skill]) - Skills the calling user can read, personal skills first:
        - `contentId` (str) - Content ID of the skill file (`SKILL.md`)
        - `scopeId` (str) - Knowledge base folder ID of the skill
        - `name` (str) - Skill name, the name of its folder
        - `updatedAt` (str | None) - Last-modified time of the skill file, ISO-8601

    **Returned by:** `Space.get_skills()`

#### Space.Module {#spacemodule}

??? note "The `Space.Module` object represents a module configured for a space"

    **Fields:**

    - `id` (str) - Unique module identifier
    - `name` (str) - Module name
    - `description` (str | None) - Module description
    - `toolDefinition` (Dict[str, Any] | None) - Tool definition dictionary
    - `configuration` (Dict[str, Any]) - Module configuration dictionary
    - `assistantId` (str) - Associated assistant/space ID
    - `weight` (int) - Module weight/priority
    - `isExternal` (bool) - Whether module is external
    - `isCustomInstructionEnabled` (bool) - Whether custom instructions are enabled
    - `moduleTemplateId` (str | None) - Module template ID
    - `createdAt` (str) - Creation timestamp (ISO 8601)
    - `updatedAt` (str) - Last update timestamp (ISO 8601)

    **Used in:** `Space.modules`

#### Space.ScopeRule {#spacescoperule}

??? note "The `Space.ScopeRule` object represents a scope rule for a space"

    **Fields:**

    - `id` (str) - Unique scope rule identifier
    - `assistantId` (str) - Associated assistant/space ID
    - `title` (str) - Scope rule title
    - `companyId` (str) - Company ID
    - `rule` (Dict[str, Any]) - UniqueQL rule definition
    - `isAdvanced` (bool) - Whether rule uses advanced syntax
    - `createdAt` (str) - Creation timestamp (ISO 8601)
    - `updatedAt` (str) - Last update timestamp (ISO 8601)

    **Used in:** `Space.scopeRules`

#### Space.AssistantAccess {#spaceassistantaccess}

??? note "The `Space.AssistantAccess` object represents access control for a space"

    **Fields:**

    - `id` (str) - Unique access control identifier
    - `entityId` (str) - User or group ID
    - `entityType` (str) - Entity type ("USER" or "GROUP")
    - `type` (str) - Access type ("USE", "MANAGE", or "UPLOAD")

    **Used in:** `Space.assistantAccess`, `SpaceAccessResponse.access`, `AddSpaceAccessResponse.access`

#### Space.SwitchableLanguageModel {#spaceswitchablelanguagemodel}

??? note "The `Space.SwitchableLanguageModel` type defines a language model end users may switch to"

    **Fields:**

    - `displayName` (str, required) - Human-readable label shown in the chat model picker
    - `languageModel` (str | Dict[str, Any], required) - Model identifier (e.g. `"AZURE_GPT_4o_2024_0806"`) or a language-model-info object

    **Used in:** `Space.switchableLanguageModels`, `Space.create_space()`, `Space.update_space()`

#### Space.Correlation {#spacecorrelation}

??? note "The `Space.Correlation` type defines correlation data to link a message to a parent message in another chat"

    **Fields:**

    - `parentMessageId` (str, required) - The ID of the parent message
    - `parentChatId` (str, required) - The ID of the parent chat
    - `parentAssistantId` (str, required) - The ID of the parent assistant

    **Used in:** `Space.create_message()`

#### Space.SkillChoice {#spaceskillchoice}

??? note "The `Space.SkillChoice` type defines a skill reference for message create"

    **Fields:**

    - `scopeId` (str, optional) - Knowledge base scope ID that contains the skill file
    - `contentId` (str, optional) - Knowledge base content ID of the skill file
    - `name` (str, optional) - Skill name

    **Used in:** `Space.create_message()` (`skillChoices`, `availableSkills`)

#### ChatResult {#chatresult}

??? note "The `ChatResult` object is returned when creating a chat via the space API"

    **Fields:**

    - `id` (str) - Chat identifier
    - `title` (str | None) - Chat title
    - `createdAt` (str) - Creation timestamp (ISO 8601)
    - `object` (Literal["chat"]) - Object type discriminator
    - `source` (str, optional) - Who created the chat
    - `sourceId` (str | None, optional) - Parent id for `source`
    - `visible` (bool, optional) - Whether the chat shows in the user's chat list

    **Returned by:** `Space.create_chat()`, `Space.create_chat_async()`, `Space.update_chat()`, `Space.update_chat_async()`

#### DeleteChatResponse {#deletechatresponse}

??? note "The `DeleteChatResponse` object contains the deleted chat ID"

    **Fields:**

    - `chat_id` (str) - ID of the deleted chat

    **Returned by:** `Space.delete_chat()`

#### DeleteSpaceResponse {#deletespaceresponse}

??? note "The `DeleteSpaceResponse` object contains the deleted space ID"

    **Fields:**

    - `id` (str) - ID of the deleted space

    **Returned by:** `Space.delete_space()`

## Related Resources

- [Message API](message.md) - Direct message management
- [Chat in Space Utility](../utilities/chat_in_space.md) - Helper functions
- [UniqueQL](../uniqueql.md) - Scope rule filtering

