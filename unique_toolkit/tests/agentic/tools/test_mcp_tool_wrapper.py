"""
Test suite for MCPToolWrapper class.

This test suite validates the MCPToolWrapper's ability to:
1. Wrap MCP tools and provide proper tool descriptions
2. Handle tool execution via SDK
3. Extract and validate arguments in various formats
4. Handle errors gracefully
5. Report progress during tool execution
6. Convert JSON schema types to Python types
"""

import json
import logging
import time
from unittest.mock import AsyncMock, Mock, patch

import pytest

from unique_toolkit.agentic.tools.mcp.models import MCPToolConfig
from unique_toolkit.agentic.tools.mcp.tool_wrapper import MCPToolWrapper
from unique_toolkit.agentic.tools.schemas import ToolCallResponse
from unique_toolkit.agentic.tools.tool_progress_reporter import ToolProgressReporter
from unique_toolkit.app.schemas import (
    ChatEvent,
    McpReferenceMapping,
    McpServer,
    McpTool,
)
from unique_toolkit.chat.schemas import MessageLogStatus
from unique_toolkit.language_model.schemas import (
    LanguageModelFunction,
    LanguageModelToolDescription,
)


@pytest.fixture
def mock_mcp_tool() -> McpTool:
    """Create a mock MCP tool for testing."""
    return McpTool(
        name="test_mcp_tool",
        description="A test MCP tool",
        input_schema={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search query"},
                "limit": {"type": "integer", "description": "Result limit"},
            },
            "required": ["query"],
        },
        output_schema={"type": "object"},
        system_prompt="System prompt for test tool",
        user_prompt="User prompt for test tool",
        tool_format_information="Format information for test tool",
        is_connected=True,
    )


@pytest.fixture
def mock_mcp_server() -> McpServer:
    """Create a mock MCP server for testing."""
    return McpServer(
        id="server_123",
        name="Test MCP Server",
        system_prompt="Server system prompt",
        user_prompt="Server user prompt",
        tools=[],
    )


@pytest.fixture
def mock_mcp_tool_config() -> MCPToolConfig:
    """Create a mock MCP tool configuration."""
    return MCPToolConfig(
        server_id="server_123",
        server_name="Test MCP Server",
        server_system_prompt="Server system prompt",
        server_user_prompt="Server user prompt",
        mcp_source_id="source_123",
    )


@pytest.fixture
def mock_chat_event() -> ChatEvent:
    """Create a mock ChatEvent for testing."""
    event = Mock(spec=ChatEvent)
    event.user_id = "user_123"
    event.company_id = "company_456"
    event.chat_id = "chat_789"
    event.assistant_id = "assistant_101"

    # Mock the payload structure
    mock_payload = Mock()
    mock_payload.chat_id = "chat_789"
    mock_payload.assistant_id = "assistant_101"
    mock_payload.assistant_message = Mock()
    mock_payload.assistant_message.id = "assistant_message_202"
    mock_payload.user_message = Mock()
    mock_payload.user_message.id = "user_message_303"
    mock_payload.metadata_filter = None
    mock_payload.correlation = None
    event.payload = mock_payload

    return event


@pytest.fixture
def mcp_tool_wrapper(
    mock_mcp_server: McpServer,
    mock_mcp_tool: McpTool,
    mock_mcp_tool_config: MCPToolConfig,
    mock_chat_event: ChatEvent,
) -> MCPToolWrapper:
    """Create an MCPToolWrapper instance for testing."""
    return MCPToolWrapper(
        mcp_server=mock_mcp_server,
        mcp_tool=mock_mcp_tool,
        config=mock_mcp_tool_config,
        event=mock_chat_event,
    )


class TestMCPToolWrapperInitialization:
    """Test suite for MCPToolWrapper initialization."""

    @pytest.mark.ai
    def test_init__sets_correct_attributes__with_valid_inputs_AI(
        self,
        mock_mcp_server: McpServer,
        mock_mcp_tool: McpTool,
        mock_mcp_tool_config: MCPToolConfig,
        mock_chat_event: ChatEvent,
    ) -> None:
        """
        Purpose: Verify that MCPToolWrapper initializes with correct attributes.
        Why this matters: Proper initialization ensures the wrapper has access to all necessary data.
        Setup summary: Create wrapper with mocks, verify attributes are set correctly.
        """
        # Act
        wrapper = MCPToolWrapper(
            mcp_server=mock_mcp_server,
            mcp_tool=mock_mcp_tool,
            config=mock_mcp_tool_config,
            event=mock_chat_event,
        )

        # Assert
        assert wrapper.name == "test_mcp_tool"
        assert wrapper._mcp_tool == mock_mcp_tool
        assert wrapper._mcp_server == mock_mcp_server
        assert wrapper.configuration == mock_mcp_tool_config

    @pytest.mark.ai
    def test_init__accepts_optional_progress_reporter__with_reporter_AI(
        self,
        mock_mcp_server: McpServer,
        mock_mcp_tool: McpTool,
        mock_mcp_tool_config: MCPToolConfig,
        mock_chat_event: ChatEvent,
    ) -> None:
        """
        Purpose: Verify that MCPToolWrapper can be initialized with a progress reporter.
        Why this matters: Progress reporting is optional but important for user feedback.
        Setup summary: Create wrapper with mock progress reporter (with new UI disabled), verify it's stored.
        """
        # Arrange
        mock_progress_reporter = Mock(spec=ToolProgressReporter)

        # Act - progress reporter should be stored as-is (no feature flag check in __init__)
        wrapper = MCPToolWrapper(
            mcp_server=mock_mcp_server,
            mcp_tool=mock_mcp_tool,
            config=mock_mcp_tool_config,
            event=mock_chat_event,
            tool_progress_reporter=mock_progress_reporter,
        )

        # Assert
        assert wrapper._tool_progress_reporter == mock_progress_reporter


class TestMCPToolWrapperToolDescription:
    """Test suite for tool description methods."""

    @pytest.mark.ai
    def test_tool_description__returns_correct_schema__with_valid_tool_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
        mock_mcp_tool: McpTool,
    ) -> None:
        """
        Purpose: Verify that tool_description returns proper LanguageModelToolDescription.
        Why this matters: Tool descriptions are used by LLMs to understand how to call tools.
        Setup summary: Call tool_description, verify structure and content.
        """
        # Act
        description = mcp_tool_wrapper.tool_description()

        # Assert
        assert isinstance(description, LanguageModelToolDescription)
        assert description.name == "test_mcp_tool"
        assert description.description == "A test MCP tool"
        assert description.parameters == mock_mcp_tool.input_schema

    @pytest.mark.ai
    def test_tool_description__handles_missing_description__with_none_AI(
        self,
        mock_mcp_server: McpServer,
        mock_mcp_tool_config: MCPToolConfig,
        mock_chat_event: ChatEvent,
    ) -> None:
        """
        Purpose: Verify that tool_description handles tools with no description gracefully.
        Why this matters: Not all MCP tools may have descriptions defined.
        Setup summary: Create tool without description, verify empty string is used.
        """
        # Arrange
        tool_without_description = McpTool(
            name="tool_no_desc",
            description=None,
            input_schema={"type": "object"},
            is_connected=True,
        )
        wrapper = MCPToolWrapper(
            mcp_server=mock_mcp_server,
            mcp_tool=tool_without_description,
            config=mock_mcp_tool_config,
            event=mock_chat_event,
        )

        # Act
        description = wrapper.tool_description()

        # Assert
        assert description.description == ""

    @pytest.mark.ai
    def test_tool_description_for_system_prompt__includes_server_and_tool_info__AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        """
        Purpose: Verify system prompt includes both server and tool information.
        Why this matters: System prompts provide context to LLMs about tool capabilities.
        Setup summary: Call method, verify output contains expected sections.
        """
        # Act
        system_prompt = mcp_tool_wrapper.tool_description_for_system_prompt()

        # Assert
        assert "**MCP Server**: Test MCP Server" in system_prompt
        assert "**Tool Name**: test_mcp_tool" in system_prompt
        assert "System prompt for test tool" in system_prompt

    @pytest.mark.ai
    def test_tool_description_for_system_prompt__omits_none_system_prompt__AI(
        self,
        mock_mcp_server: McpServer,
        mock_mcp_tool_config: MCPToolConfig,
        mock_chat_event: ChatEvent,
    ) -> None:
        """
        Purpose: Verify a missing per-tool system_prompt is not rendered as "None".
        Why this matters: A literal "None" leaking into the system prompt is noise
        that can mislead the model.
        Setup summary: Create a tool without system_prompt, verify output is clean.
        """
        # Arrange
        tool_no_system_prompt = McpTool(
            name="tool_no_system",
            input_schema={"type": "object"},
            system_prompt=None,
            is_connected=True,
        )
        wrapper = MCPToolWrapper(
            mcp_server=mock_mcp_server,
            mcp_tool=tool_no_system_prompt,
            config=mock_mcp_tool_config,
            event=mock_chat_event,
        )

        # Act
        system_prompt = wrapper.tool_description_for_system_prompt()

        # Assert
        assert "None" not in system_prompt
        assert "**Tool Name**: tool_no_system" in system_prompt

    @pytest.mark.ai
    def test_tool_description_for_user_prompt__returns_user_prompt__AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        """
        Purpose: Verify user prompt is correctly returned.
        Why this matters: User prompts provide guidance on tool usage.
        Setup summary: Call method, verify it returns the tool's user prompt.
        """
        # Act
        user_prompt = mcp_tool_wrapper.tool_description_for_user_prompt()

        # Assert
        assert user_prompt == "User prompt for test tool"

    @pytest.mark.ai
    def test_tool_description_for_user_prompt__returns_empty_string__when_none_AI(
        self,
        mock_mcp_server: McpServer,
        mock_mcp_tool_config: MCPToolConfig,
        mock_chat_event: ChatEvent,
    ) -> None:
        """
        Purpose: Verify empty string is returned when user_prompt is None.
        Why this matters: Handles optional fields gracefully.
        Setup summary: Create tool without user_prompt, verify empty string returned.
        """
        # Arrange
        tool_no_user_prompt = McpTool(
            name="tool_no_user",
            input_schema={"type": "object"},
            user_prompt=None,
            is_connected=True,
        )
        wrapper = MCPToolWrapper(
            mcp_server=mock_mcp_server,
            mcp_tool=tool_no_user_prompt,
            config=mock_mcp_tool_config,
            event=mock_chat_event,
        )

        # Act
        user_prompt = wrapper.tool_description_for_user_prompt()

        # Assert
        assert user_prompt == ""

    @pytest.mark.ai
    def test_tool_format_information_for_system_prompt__returns_format_info__AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        """
        Purpose: Verify format information is correctly returned.
        Why this matters: Format information guides LLMs on output structure.
        Setup summary: Call method, verify it returns tool format information.
        """
        # Act
        format_info = mcp_tool_wrapper.tool_format_information_for_system_prompt()

        # Assert
        assert format_info == "Format information for test tool"

    @pytest.mark.ai
    @pytest.mark.parametrize("empty_format_info", [None, ""])
    def test_tool_format_information_for_system_prompt__returns_default_when_empty_AI(
        self,
        mock_mcp_server: McpServer,
        mock_mcp_tool_config: MCPToolConfig,
        mock_chat_event: ChatEvent,
        empty_format_info: str | None,
    ) -> None:
        tool = McpTool(
            name="tool_empty_format",
            input_schema={"type": "object"},
            tool_format_information=empty_format_info,
            is_connected=True,
        )
        wrapper = MCPToolWrapper(
            mcp_server=mock_mcp_server,
            mcp_tool=tool,
            config=mock_mcp_tool_config,
            event=mock_chat_event,
        )

        format_info = wrapper.tool_format_information_for_system_prompt()

        assert "[source0]" in format_info
        assert "source_number" in format_info

    @pytest.mark.ai
    def test_tool_format_information_for_system_prompt__returns_configured_value_without_default_AI(
        self,
        mock_mcp_server: McpServer,
        mock_mcp_tool_config: MCPToolConfig,
        mock_chat_event: ChatEvent,
    ) -> None:
        configured = "Summarize results in plain text without inline citations."
        tool = McpTool(
            name="tool_custom_format",
            input_schema={"type": "object"},
            tool_format_information=configured,
            is_connected=True,
        )
        wrapper = MCPToolWrapper(
            mcp_server=mock_mcp_server,
            mcp_tool=tool,
            config=mock_mcp_tool_config,
            event=mock_chat_event,
        )

        format_info = wrapper.tool_format_information_for_system_prompt()

        assert format_info == configured

    @pytest.mark.ai
    def test_tool_format_information_for_user_prompt__returns_empty_string__AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        """
        Purpose: Verify tool_format_information_for_user_prompt returns empty string.
        Why this matters: MCP tools don't provide user-facing format information.
        Setup summary: Call method, verify empty string is returned.
        """
        # Act
        format_info = mcp_tool_wrapper.tool_format_information_for_user_prompt()

        # Assert
        assert format_info == ""


class TestMCPToolWrapperEvaluation:
    """Test suite for evaluation-related methods."""

    @pytest.mark.ai
    def test_evaluation_check_list__returns_empty_list__AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        """
        Purpose: Verify evaluation_check_list returns empty list for MCP tools.
        Why this matters: MCP tools don't currently have evaluation metrics defined.
        Setup summary: Call method, verify empty list is returned.
        """
        # Act
        check_list = mcp_tool_wrapper.evaluation_check_list()

        # Assert
        assert check_list == []

    @pytest.mark.ai
    def test_get_evaluation_checks_based_on_tool_response__returns_empty_list__AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        """
        Purpose: Verify evaluation checks based on response returns empty list.
        Why this matters: MCP tools don't have response-based evaluation yet.
        Setup summary: Create mock response, call method, verify empty list.
        """
        # Arrange
        mock_response = ToolCallResponse(
            id="test_id",
            name="test_mcp_tool",
            content="test content",
            debug_info={},
            error_message="",
        )

        # Act
        checks = mcp_tool_wrapper.get_evaluation_checks_based_on_tool_response(
            mock_response
        )

        # Assert
        assert checks == []


class TestMCPToolWrapperArgumentExtraction:
    """Test suite for argument extraction and validation."""

    @pytest.mark.ai
    def test_extract_arguments__parses_json_string__with_valid_json_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        """
        Purpose: Verify arguments are correctly parsed from JSON string.
        Why this matters: OpenAI API returns arguments as JSON strings.
        Setup summary: Create tool call with JSON string arguments, verify parsing.
        """
        # Arrange
        tool_call = LanguageModelFunction(
            id="call_123",
            name="test_mcp_tool",
            arguments='{"query": "test search", "limit": 10}',
        )

        # Act
        arguments = mcp_tool_wrapper._extract_and_validate_arguments(tool_call)

        # Assert
        assert arguments == {"query": "test search", "limit": 10}

    @pytest.mark.ai
    def test_extract_arguments__handles_dict_arguments__with_dict_input_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        """
        Purpose: Verify arguments are correctly handled when already a dict.
        Why this matters: Internal processing may provide arguments as dicts.
        Setup summary: Create tool call with dict arguments, verify pass-through.
        """
        # Arrange
        tool_call = LanguageModelFunction(
            id="call_123",
            name="test_mcp_tool",
            arguments={"query": "test search", "limit": 10},
        )

        # Act
        arguments = mcp_tool_wrapper._extract_and_validate_arguments(tool_call)

        # Assert
        assert arguments == {"query": "test search", "limit": 10}

    @pytest.mark.ai
    def test_extract_arguments__returns_empty_dict__with_none_arguments_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        """
        Purpose: Verify empty dict is returned when arguments are None.
        Why this matters: Handles edge case of tools with no required arguments.
        Setup summary: Create tool call with None arguments, verify empty dict returned.
        """
        # Arrange
        tool_call = LanguageModelFunction(
            id="call_123",
            name="test_mcp_tool",
            arguments=None,
        )

        # Act
        arguments = mcp_tool_wrapper._extract_and_validate_arguments(tool_call)

        # Assert
        assert arguments == {}

    @pytest.mark.ai
    def test_extract_arguments__returns_empty_dict__with_empty_string_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        """
        Purpose: Verify empty dict is returned when arguments are empty string.
        Why this matters: Handles edge case of malformed API responses.
        Setup summary: Create tool call with empty string arguments, verify empty dict.
        """
        # Arrange
        tool_call = LanguageModelFunction(
            id="call_123",
            name="test_mcp_tool",
            arguments={},
        )

        # Act
        arguments = mcp_tool_wrapper._extract_and_validate_arguments(tool_call)

        # Assert
        assert arguments == {}


class TestMCPToolWrapperJsonSchemaConversion:
    """Test suite for JSON schema to Python type conversion."""

    @pytest.mark.ai
    def test_json_schema_to_python_type__converts_string__AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        """
        Purpose: Verify string JSON type is converted to Python str.
        Why this matters: Type conversion enables proper type checking.
        Setup summary: Call method with string schema, verify str type returned.
        """
        # Act
        python_type = mcp_tool_wrapper._json_schema_to_python_type({"type": "string"})

        # Assert
        assert python_type is str

    @pytest.mark.ai
    def test_json_schema_to_python_type__converts_integer__AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        """
        Purpose: Verify integer JSON type is converted to Python int.
        Why this matters: Numeric type conversion is essential for validation.
        Setup summary: Call method with integer schema, verify int type returned.
        """
        # Act
        python_type = mcp_tool_wrapper._json_schema_to_python_type({"type": "integer"})

        # Assert
        assert python_type is int

    @pytest.mark.ai
    def test_json_schema_to_python_type__converts_number__AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        """
        Purpose: Verify number JSON type is converted to Python float.
        Why this matters: Handles decimal numbers correctly.
        Setup summary: Call method with number schema, verify float type returned.
        """
        # Act
        python_type = mcp_tool_wrapper._json_schema_to_python_type({"type": "number"})

        # Assert
        assert python_type is float

    @pytest.mark.ai
    def test_json_schema_to_python_type__converts_boolean__AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        """
        Purpose: Verify boolean JSON type is converted to Python bool.
        Why this matters: Boolean handling is essential for flags and switches.
        Setup summary: Call method with boolean schema, verify bool type returned.
        """
        # Act
        python_type = mcp_tool_wrapper._json_schema_to_python_type({"type": "boolean"})

        # Assert
        assert python_type is bool

    @pytest.mark.ai
    def test_json_schema_to_python_type__converts_array__AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        """
        Purpose: Verify array JSON type is converted to Python list.
        Why this matters: List handling is essential for collections.
        Setup summary: Call method with array schema, verify list type returned.
        """
        # Act
        python_type = mcp_tool_wrapper._json_schema_to_python_type({"type": "array"})

        # Assert
        assert python_type is list

    @pytest.mark.ai
    def test_json_schema_to_python_type__converts_object__AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        """
        Purpose: Verify object JSON type is converted to Python dict.
        Why this matters: Object handling is essential for complex structures.
        Setup summary: Call method with object schema, verify dict type returned.
        """
        # Act
        python_type = mcp_tool_wrapper._json_schema_to_python_type({"type": "object"})

        # Assert
        assert python_type is dict

    @pytest.mark.ai
    def test_json_schema_to_python_type__defaults_to_string__with_unknown_type_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        """
        Purpose: Verify unknown types default to str.
        Why this matters: Provides safe fallback for unsupported types.
        Setup summary: Call method with unknown type, verify str is returned.
        """
        # Act
        python_type = mcp_tool_wrapper._json_schema_to_python_type(
            {"type": "unknown_type"}
        )

        # Assert
        assert python_type is str

    @pytest.mark.ai
    def test_json_schema_to_python_type__defaults_to_string__with_missing_type_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        """
        Purpose: Verify missing type defaults to str.
        Why this matters: Handles incomplete schemas gracefully.
        Setup summary: Call method with empty schema, verify str is returned.
        """
        # Act
        python_type = mcp_tool_wrapper._json_schema_to_python_type({})

        # Assert
        assert python_type is str


class TestMCPToolWrapperRun:
    """Test suite for tool execution."""

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_run__executes_successfully__with_valid_input_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        """
        Purpose: Verify tool executes successfully with valid input.
        Why this matters: Core functionality of the wrapper is tool execution.
        Setup summary: Mock SDK call, execute tool, verify response.
        """
        # Arrange
        tool_call = LanguageModelFunction(
            id="call_123",
            name="test_mcp_tool",
            arguments={"query": "test"},
        )

        with (
            patch("unique_sdk.MCP.call_tool_async") as mock_sdk_call,
            patch.object(mcp_tool_wrapper, "_create_or_update_message_log"),
        ):
            mock_sdk_call.return_value = {"result": "success", "data": [1, 2, 3]}

            # Act
            response: ToolCallResponse = await mcp_tool_wrapper.run(tool_call)

            # Assert
            assert isinstance(response, ToolCallResponse)
            assert response.id == "call_123"
            assert response.name == "test_mcp_tool"
            assert response.error_message == ""
            assert json.loads(response.content) == {
                "result": "success",
                "data": [1, 2, 3],
            }
            assert response.debug_info is not None
            assert response.debug_info["mcp_tool"] == "test_mcp_tool"
            assert response.debug_info["arguments"] is not None
            assert response.debug_info["arguments"] == {"query": "test"}

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_run__calls_sdk_with_correct_parameters__AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
        mock_chat_event: ChatEvent,
    ) -> None:
        """
        Purpose: Verify SDK is called with correct parameters from event.
        Why this matters: Ensures proper integration with backend API.
        Setup summary: Mock SDK call, execute tool, verify SDK call parameters.
        """
        # Arrange
        tool_call = LanguageModelFunction(
            id="call_123",
            name="test_mcp_tool",
            arguments={"query": "test", "limit": 5},
        )

        with (
            patch("unique_sdk.MCP.call_tool_async") as mock_sdk_call,
            patch.object(mcp_tool_wrapper, "_create_or_update_message_log"),
        ):
            mock_sdk_call.return_value = {"result": "ok"}

            # Act
            await mcp_tool_wrapper.run(tool_call)

            # Assert
            mock_sdk_call.assert_called_once_with(
                user_id="user_123",
                company_id="company_456",
                name="test_mcp_tool",
                messageId="assistant_message_202",
                chatId=mock_chat_event.payload.chat_id,
                arguments={"query": "test", "limit": 5},
            )

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_run__processes_image_content__and_populates_image_data_urls_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        """
        Purpose: Verify MCP tool processes image content from SDK response.
        Why this matters: MCP tools can return images that must reach the LLM via data URLs.
        """
        # Arrange
        tool_call = LanguageModelFunction(
            id="call_123",
            name="test_mcp_tool",
            arguments={"query": "chart"},
        )
        mcp_result = {
            "content": [
                {"type": "text", "text": "Here is the chart"},
                {
                    "type": "image",
                    "data": "iVBORw0KGgo=",
                    "mimeType": "image/png",
                },
            ],
        }

        with (
            patch(
                "unique_toolkit.agentic.tools.mcp.tool_wrapper.upload_content_from_bytes"
            ) as mock_upload,
            patch("unique_sdk.MCP.call_tool_async") as mock_sdk_call,
            patch.object(mcp_tool_wrapper, "_create_or_update_message_log"),
        ):
            mock_sdk_call.return_value = mcp_result
            mock_content = Mock()
            mock_content.id = "content_abc123"
            mock_upload.return_value = mock_content

            # Act
            response: ToolCallResponse = await mcp_tool_wrapper.run(tool_call)

            # Assert
            assert response.image_data_urls
            assert len(response.image_data_urls) == 1
            assert response.image_data_urls[0].startswith("data:image/png;base64,")
            assert "Here is the chart" in response.content
            assert "unique://content/content_abc123" in response.content
            assert "Include the image(s)" in response.content
            assert mock_upload.call_args.kwargs["metadata"] == {
                "assistantGenerated": True
            }

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_run__handles_sdk_exception__with_error_response_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        """
        Purpose: Verify tool handles SDK exceptions gracefully.
        Why this matters: Errors should be captured and returned, not propagated.
        Setup summary: Mock SDK to raise exception, execute tool, verify error response.
        """
        # Arrange
        tool_call = LanguageModelFunction(
            id="call_123",
            name="test_mcp_tool",
            arguments={"query": "test"},
        )

        with (
            patch("unique_sdk.MCP.call_tool_async") as mock_sdk_call,
            patch.object(mcp_tool_wrapper, "_create_or_update_message_log"),
        ):
            mock_sdk_call.side_effect = Exception("SDK error occurred")

            # Act
            response = await mcp_tool_wrapper.run(tool_call)

            # Assert
            assert isinstance(response, ToolCallResponse)
            assert response.id == "call_123"
            assert response.name == "test_mcp_tool"
            assert response.error_message == "SDK error occurred"
            assert response.debug_info is not None
            assert response.debug_info["mcp_tool"] == "test_mcp_tool"
            assert response.debug_info["error"] == "SDK error occurred"

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_run__does_not_notify_progress_reporter__AI(
        self,
        mock_mcp_server: McpServer,
        mock_mcp_tool: McpTool,
        mock_mcp_tool_config: MCPToolConfig,
        mock_chat_event: ChatEvent,
    ) -> None:
        """
        Purpose: Verify progress reporter is never notified during execution.
        Why this matters: Progress is reported via the message log now, not tool_progress_reporter.
        Setup summary: Create wrapper with mock reporter, execute tool, verify no notifications.
        """
        # Arrange
        mock_progress_reporter = Mock(spec=ToolProgressReporter)
        mock_progress_reporter.notify_from_tool_call = AsyncMock()

        wrapper = MCPToolWrapper(
            mcp_server=mock_mcp_server,
            mcp_tool=mock_mcp_tool,
            config=mock_mcp_tool_config,
            event=mock_chat_event,
            tool_progress_reporter=mock_progress_reporter,
        )

        tool_call = LanguageModelFunction(
            id="call_123",
            name="test_mcp_tool",
            arguments={"query": "test"},
        )

        with (
            patch("unique_sdk.MCP.call_tool_async") as mock_sdk_call,
            patch.object(wrapper, "_create_or_update_message_log"),
        ):
            mock_sdk_call.return_value = {"result": "ok"}

            # Act
            response = await wrapper.run(tool_call)

            # Assert - tool should still execute successfully
            assert response.error_message == ""
            assert response.name == "test_mcp_tool"

            # But progress reporter should NOT be called
            assert mock_progress_reporter.notify_from_tool_call.call_count == 0

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_run__does_not_notify_progress_reporter_on_error__AI(
        self,
        mock_mcp_server: McpServer,
        mock_mcp_tool: McpTool,
        mock_mcp_tool_config: MCPToolConfig,
        mock_chat_event: ChatEvent,
    ) -> None:
        """
        Purpose: Verify progress reporter is never notified on failure.
        Why this matters: Error states must not resurrect the old progress-reporting path.
        Setup summary: Create wrapper with reporter, cause failure, verify no notifications.
        """
        # Arrange
        mock_progress_reporter = Mock(spec=ToolProgressReporter)
        mock_progress_reporter.notify_from_tool_call = AsyncMock()

        wrapper = MCPToolWrapper(
            mcp_server=mock_mcp_server,
            mcp_tool=mock_mcp_tool,
            config=mock_mcp_tool_config,
            event=mock_chat_event,
            tool_progress_reporter=mock_progress_reporter,
        )

        tool_call = LanguageModelFunction(
            id="call_123",
            name="test_mcp_tool",
            arguments={"query": "test"},
        )

        with (
            patch("unique_sdk.MCP.call_tool_async") as mock_sdk_call,
            patch.object(wrapper, "_create_or_update_message_log"),
        ):
            mock_sdk_call.side_effect = Exception("Test error")

            # Act
            response = await wrapper.run(tool_call)

            # Assert - error should still be captured in response
            assert response.error_message == "Test error"

            # But progress reporter should NOT be called
            assert mock_progress_reporter.notify_from_tool_call.call_count == 0

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_run__works_without_progress_reporter__with_none_reporter_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        """
        Purpose: Verify tool works without progress reporter.
        Why this matters: Progress reporter is optional functionality.
        Setup summary: Execute tool without reporter, verify success.
        """
        # Arrange
        tool_call = LanguageModelFunction(
            id="call_123",
            name="test_mcp_tool",
            arguments={"query": "test"},
        )

        with (
            patch("unique_sdk.MCP.call_tool_async") as mock_sdk_call,
            patch.object(mcp_tool_wrapper, "_create_or_update_message_log"),
        ):
            mock_sdk_call.return_value = {"result": "ok"}

            # Act
            response = await mcp_tool_wrapper.run(tool_call)

            # Assert
            assert response.error_message == ""
            assert response.name == "test_mcp_tool"

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_run__preserves_tool_call_id__in_response_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        """
        Purpose: Verify tool call ID is preserved in response.
        Why this matters: ID tracking is essential for matching requests to responses.
        Setup summary: Execute tool with specific ID, verify ID in response.
        """
        # Arrange
        tool_call = LanguageModelFunction(
            id="unique_call_id_789",
            name="test_mcp_tool",
            arguments='{"query": "test"}',
        )

        with (
            patch("unique_sdk.MCP.call_tool_async") as mock_sdk_call,
            patch.object(mcp_tool_wrapper, "_create_or_update_message_log"),
        ):
            mock_sdk_call.return_value = {"result": "ok"}

            # Act
            response = await mcp_tool_wrapper.run(tool_call)

            # Assert
            assert response.id == "unique_call_id_789"


class TestMCPToolWrapperCallSDK:
    """Test suite for SDK call method."""

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_call_mcp_tool_via_sdk__returns_result__with_successful_call_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        """
        Purpose: Verify _call_mcp_tool_via_sdk returns SDK result.
        Why this matters: Direct SDK integration is core functionality.
        Setup summary: Mock SDK, call method, verify result.
        """
        # Arrange
        arguments = {"query": "test search"}

        with patch("unique_sdk.MCP.call_tool_async") as mock_sdk_call:
            mock_sdk_call.return_value = {"status": "success", "items": []}

            # Act
            result = await mcp_tool_wrapper._call_mcp_tool_via_sdk(arguments)

            # Assert
            assert result == {"status": "success", "items": []}

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_call_mcp_tool_via_sdk__raises_exception__on_sdk_error_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        """
        Purpose: Verify SDK errors are propagated.
        Why this matters: Allows higher-level error handling.
        Setup summary: Mock SDK to raise exception, verify it's propagated.
        """
        # Arrange
        arguments = {"query": "test"}

        with patch("unique_sdk.MCP.call_tool_async") as mock_sdk_call:
            mock_sdk_call.side_effect = Exception("Connection timeout")

            # Act & Assert
            with pytest.raises(Exception) as exc_info:
                await mcp_tool_wrapper._call_mcp_tool_via_sdk(arguments)

            assert "Connection timeout" in str(exc_info.value)


class TestMCPToolWrapperEdgeCases:
    """Test suite for edge cases and unusual scenarios."""

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_run__handles_empty_sdk_response__AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        """
        Purpose: Verify tool handles empty SDK responses.
        Why this matters: Some tools may return empty results.
        Setup summary: Mock SDK to return empty dict, verify handling.
        """
        # Arrange
        tool_call = LanguageModelFunction(
            id="call_123",
            name="test_mcp_tool",
            arguments={"query": "test"},
        )

        with (
            patch("unique_sdk.MCP.call_tool_async") as mock_sdk_call,
            patch.object(mcp_tool_wrapper, "_create_or_update_message_log"),
        ):
            mock_sdk_call.return_value = {}

            # Act
            response = await mcp_tool_wrapper.run(tool_call)

            # Assert
            assert response.error_message == ""
            assert json.loads(response.content) == {}

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_run__handles_complex_nested_arguments__AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        """
        Purpose: Verify tool handles complex nested argument structures.
        Why this matters: Real-world tools often have complex parameters.
        Setup summary: Execute with nested arguments, verify proper handling.
        """
        # Arrange
        complex_args = {
            "query": "test",
            "filters": {
                "date": {"start": "2023-01-01", "end": "2023-12-31"},
                "categories": ["cat1", "cat2"],
            },
            "pagination": {"page": 1, "size": 20},
        }
        tool_call = LanguageModelFunction(
            id="call_123",
            name="test_mcp_tool",
            arguments=complex_args,
        )

        with (
            patch("unique_sdk.MCP.call_tool_async") as mock_sdk_call,
            patch.object(mcp_tool_wrapper, "_create_or_update_message_log"),
        ):
            mock_sdk_call.return_value = {"result": "ok"}

            # Act
            response = await mcp_tool_wrapper.run(tool_call)

            # Assert
            assert response.error_message == ""
            mock_sdk_call.assert_called_once()
            called_args = mock_sdk_call.call_args[1]["arguments"]
            assert called_args == complex_args


def _structured_text_item(
    *,
    content_id: str,
    chunk_id: str,
    text: str,
    sequence_number: int,
    name: str = "Doc.pdf",
) -> dict:
    reference = {
        "id": content_id,
        "messageId": "",
        "name": f"{name} : {sequence_number}",
        "sequenceNumber": sequence_number,
        "source": "node-ingestion-chunks",
        "sourceId": f"{content_id}_{chunk_id}",
        "description": None,
        "url": f"unique://content/{content_id}",
        "originalIndex": [],
    }
    return {
        "type": "text",
        "text": f"[{name}](https://example.unique.app/knowledge-upload/scope_x?file={content_id})\n\n{text}",
        "_meta": {
            "id": content_id,
            "text": text,
            "order": 0,
            "chunk_id": chunk_id,
            "key": name,
            "title": name,
            "start_page": sequence_number,
            "end_page": sequence_number,
            "unique.app/reference": reference,
        },
    }


class TestMCPToolWrapperStructuredReferences:
    """Consume unique.app/reference like Internal Search content_chunks."""

    @pytest.mark.ai
    def test_extract_structured_references__keeps_order_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        result = {
            "content": [
                _structured_text_item(
                    content_id="cont_aaaaaaaaaaaaaaaaaaaaaaaa",
                    chunk_id="chunk_aaaaaaaaaaaaaaaaaaaaaaa",
                    text="first passage",
                    sequence_number=1,
                    name="A.pdf",
                ),
                _structured_text_item(
                    content_id="cont_bbbbbbbbbbbbbbbbbbbbbbbb",
                    chunk_id="chunk_bbbbbbbbbbbbbbbbbbbbbbb",
                    text="second passage",
                    sequence_number=2,
                    name="B.pdf",
                ),
                {
                    "type": "text",
                    "text": "How to cite: paste markdown links. Do not write [sourceN].",
                },
            ]
        }

        chunks, refs = mcp_tool_wrapper._extract_structured_references(result)

        assert [c.text for c in chunks] == ["first passage", "second passage"]
        assert [r.sequence_number for r in refs] == [1, 2]
        assert refs[0].source == "node-ingestion-chunks"
        assert refs[0].url == "unique://content/cont_aaaaaaaaaaaaaaaaaaaaaaaa"
        assert refs[0].source_id.startswith("cont_")

    @pytest.mark.ai
    def test_extract_structured_references__ignores_invalid_and_missing_meta_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        result = {
            "content": [
                {"type": "text", "text": "plain text without meta"},
                {
                    "type": "text",
                    "text": "bad ref",
                    "_meta": {
                        "id": "cont_cccccccccccccccccccccccc",
                        "text": "bad ref",
                        "order": 0,
                        "unique.app/reference": {"name": "incomplete"},
                    },
                },
            ]
        }

        chunks, refs = mcp_tool_wrapper._extract_structured_references(result)

        assert chunks == []
        assert refs == []
        content, _images = mcp_tool_wrapper._process_mcp_result(result)
        assert "plain text without meta" in content
        assert "bad ref" in content

    @pytest.mark.ai
    def test_extract_structured_references__real_kb_mcp_payload_shape_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        """Regression test against an actual kb-mcp ``search`` response shape
        (captured live, text trimmed for brevity), not just the synthetic
        helper above. Covers a paginated PDF chunk, a plain-text doc with
        the ``start_page=-1``/``end_page=-1`` non-paginated convention, and a
        Confluence result whose reference ``url`` is a plain ``https://``
        link rather than ``unique://content/...`` — the wrapper must not
        assume a fixed URL scheme.
        """
        result = {
            "_meta": None,
            "isError": False,
            "structuredContent": None,
            "content": [
                {
                    "type": "text",
                    "text": (
                        "[Audit_Report_AlpenSys_FY2023.pdf : 1]"
                        "(unique://content/cont_ioi3voailf7hr011zcp6b7eh) (page 1)\n\n"
                        "placeholder"
                    ),
                    "annotations": None,
                    "_meta": {
                        "id": "cont_ioi3voailf7hr011zcp6b7eh",
                        "text": "placeholder",
                        "order": 0,
                        "key": "Audit_Report_AlpenSys_FY2023.pdf : 1",
                        "chunk_id": "chunk_qmur39xl2y9uyr7e9hs7v7m2",
                        "url": None,
                        "title": "Audit_Report_AlpenSys_FY2023.pdf : 1",
                        "start_page": 1,
                        "end_page": 1,
                        "object": "search.search",
                        "unique.app/reference": {
                            "id": "cont_ioi3voailf7hr011zcp6b7eh",
                            "messageId": "",
                            "name": "Audit_Report_AlpenSys_FY2023.pdf : 1",
                            "sequenceNumber": 1,
                            "source": "node-ingestion-chunks",
                            "sourceId": (
                                "cont_ioi3voailf7hr011zcp6b7eh_"
                                "chunk_qmur39xl2y9uyr7e9hs7v7m2"
                            ),
                            "description": None,
                            "url": "unique://content/cont_ioi3voailf7hr011zcp6b7eh",
                            "originalIndex": [],
                        },
                    },
                },
                {
                    "type": "text",
                    "text": (
                        "[Wire_Transfer_Conf_WT20241021.txt]"
                        "(unique://content/cont_cxy0us1zu1jmpxo6vtss3fez)\n\nplaceholder"
                    ),
                    "annotations": None,
                    "_meta": {
                        "id": "cont_cxy0us1zu1jmpxo6vtss3fez",
                        "text": "placeholder",
                        "order": 0,
                        "key": "Wire_Transfer_Conf_WT20241021.txt",
                        "chunk_id": "chunk_e1fzffy8yu2yr2dqazyadc2d",
                        "url": None,
                        "title": "Wire_Transfer_Conf_WT20241021.txt",
                        "start_page": -1,
                        "end_page": -1,
                        "object": "search.search",
                        "unique.app/reference": {
                            "id": "cont_cxy0us1zu1jmpxo6vtss3fez",
                            "messageId": "",
                            "name": "Wire_Transfer_Conf_WT20241021.txt",
                            "sequenceNumber": 56,
                            "source": "node-ingestion-chunks",
                            "sourceId": (
                                "cont_cxy0us1zu1jmpxo6vtss3fez_"
                                "chunk_e1fzffy8yu2yr2dqazyadc2d"
                            ),
                            "description": None,
                            "url": "unique://content/cont_cxy0us1zu1jmpxo6vtss3fez",
                            "originalIndex": [],
                        },
                    },
                },
                {
                    "type": "text",
                    "text": (
                        "[SZKB - Gondola]"
                        "(https://unique-ch.atlassian.net/wiki/spaces/CS/pages/"
                        "644153553/SZKB+-+Gondola)\n\nplaceholder"
                    ),
                    "annotations": None,
                    "_meta": {
                        "id": "cont_fzy4j9863g7szld966dyp563",
                        "text": "placeholder",
                        "order": 0,
                        "key": "https://unique-ch.atlassian.net/644153553",
                        "chunk_id": "chunk_grw6qkxhvgvifkui1o3cox87",
                        "url": (
                            "https://unique-ch.atlassian.net/wiki/spaces/CS/pages/"
                            "644153553/SZKB+-+Gondola"
                        ),
                        "title": "SZKB - Gondola",
                        "start_page": -1,
                        "end_page": -1,
                        "object": "search.search",
                        "unique.app/reference": {
                            "id": "cont_fzy4j9863g7szld966dyp563",
                            "messageId": "",
                            "name": "SZKB - Gondola",
                            "sequenceNumber": 106,
                            "source": "node-ingestion-chunks",
                            "sourceId": (
                                "cont_fzy4j9863g7szld966dyp563_"
                                "chunk_grw6qkxhvgvifkui1o3cox87"
                            ),
                            "description": None,
                            "url": (
                                "https://unique-ch.atlassian.net/wiki/spaces/CS/pages/"
                                "644153553/SZKB+-+Gondola"
                            ),
                            "originalIndex": [],
                        },
                    },
                },
                {
                    # The tool's trailing citation-instruction footer: real
                    # text content but no `_meta` at all — must be skipped,
                    # not raise.
                    "type": "text",
                    "text": (
                        "How to cite: paste the exact [<document name>](<url>) "
                        "markdown links from the result headers inline after "
                        "each claim. Do not write [sourceN] or other bracket "
                        "placeholders. End with a Sources list using those "
                        "same markdown links."
                    ),
                    "annotations": None,
                    "_meta": None,
                },
            ],
        }

        chunks, refs = mcp_tool_wrapper._extract_structured_references(result)

        assert len(chunks) == 3
        assert len(refs) == 3

        # Paginated PDF chunk.
        assert chunks[0].start_page == 1
        assert chunks[0].end_page == 1
        assert refs[0].url == "unique://content/cont_ioi3voailf7hr011zcp6b7eh"

        # Non-paginated plain-text doc uses the -1/-1 convention, not None/0.
        assert chunks[1].start_page == -1
        assert chunks[1].end_page == -1
        assert refs[1].sequence_number == 56

        # Confluence reference keeps its own https:// URL — the wrapper must
        # not rewrite it to a unique://content/... scheme.
        assert refs[2].url == (
            "https://unique-ch.atlassian.net/wiki/spaces/CS/pages/644153553/SZKB+-+Gondola"
        )
        assert refs[2].source == "node-ingestion-chunks"

        # The trailing citation-instruction footer (no `_meta`) contributed
        # nothing and did not raise.
        assert all(r.name != "" for r in refs)

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_run__routes_structured_refs_through_content_chunks_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        tool_call = LanguageModelFunction(
            id="call_ref",
            name="test_mcp_tool",
            arguments={"query": "policy"},
        )
        mcp_result = {
            "content": [
                _structured_text_item(
                    content_id="cont_dddddddddddddddddddddddd",
                    chunk_id="chunk_ddddddddddddddddddddddd",
                    text="policy body",
                    sequence_number=1,
                ),
                {
                    "type": "text",
                    "text": "How to cite: paste the exact markdown links.",
                },
            ]
        }

        with (
            patch("unique_sdk.MCP.call_tool_async") as mock_sdk_call,
            patch.object(mcp_tool_wrapper, "_create_or_update_message_log") as mock_log,
        ):
            mock_sdk_call.return_value = mcp_result
            response = await mcp_tool_wrapper.run(tool_call)

        assert response.content == ""
        assert response.content_chunks is not None
        assert len(response.content_chunks) == 1
        assert response.content_chunks[0].text == "policy body"
        assert "knowledge-upload" not in response.content

        completed = [
            c
            for c in mock_log.call_args_list
            if c.kwargs.get("status") == MessageLogStatus.COMPLETED
        ]
        assert len(completed) == 1
        refs = completed[0].kwargs["references"]
        assert len(refs) == 1
        assert refs[0].source_id.startswith("cont_")
        assert refs[0].url == "unique://content/cont_dddddddddddddddddddddddd"

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_run__keeps_images_alongside_structured_refs_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        """A result carrying both a structured text chunk and an image item
        must not drop the image just because content_chunks took over the
        text — content_str is suppressed, image_data_urls must not be.
        """
        tool_call = LanguageModelFunction(
            id="call_img",
            name="test_mcp_tool",
            arguments={"query": "chart"},
        )
        mcp_result = {
            "content": [
                _structured_text_item(
                    content_id="cont_eeeeeeeeeeeeeeeeeeeeeeee",
                    chunk_id="chunk_eeeeeeeeeeeeeeeeeeeeeee",
                    text="policy body",
                    sequence_number=1,
                ),
                {
                    "type": "image",
                    "data": "iVBORw0KGgo=",
                    "mimeType": "image/png",
                },
            ]
        }

        with (
            patch(
                "unique_toolkit.agentic.tools.mcp.tool_wrapper.upload_content_from_bytes"
            ) as mock_upload,
            patch("unique_sdk.MCP.call_tool_async") as mock_sdk_call,
            patch.object(mcp_tool_wrapper, "_create_or_update_message_log"),
        ):
            mock_sdk_call.return_value = mcp_result
            mock_content = Mock()
            mock_content.id = "content_abc123"
            mock_upload.return_value = mock_content

            response = await mcp_tool_wrapper.run(tool_call)

        assert response.content == ""
        assert response.content_chunks is not None
        assert len(response.content_chunks) == 1
        assert response.image_data_urls
        assert response.image_data_urls[0].startswith("data:image/png;base64,")


def _json_text_result(payload: object) -> dict[str, object]:
    return {"content": [{"type": "text", "text": json.dumps(payload)}]}


class TestMCPToolWrapperRecordReferences:
    """Results without ``unique.app/reference`` are cited per record."""

    @pytest.mark.ai
    def test_extract_record_references__cites_each_linked_record_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        result = _json_text_result(
            {
                "files": [
                    {
                        "name": "Quarterly Plan.xlsx",
                        "web_url": "https://contoso.sharepoint.com/sites/a/plan",
                        "download_url": "https://download.contoso.test/plan",
                    },
                    {
                        "name": "Roadmap.pdf",
                        "web_url": "https://contoso.sharepoint.com/sites/a/roadmap",
                    },
                ]
            }
        )

        chunks, references, _ = mcp_tool_wrapper._extract_record_references(result)

        assert [(c.title, c.url) for c in chunks] == [
            ("Quarterly Plan.xlsx", "https://contoso.sharepoint.com/sites/a/plan"),
            ("Roadmap.pdf", "https://contoso.sharepoint.com/sites/a/roadmap"),
        ]
        assert json.loads(chunks[0].text)["download_url"] == (
            "https://download.contoso.test/plan"
        )
        assert [(r.name, r.url, r.sequence_number) for r in references] == [
            ("Quarterly Plan.xlsx", "https://contoso.sharepoint.com/sites/a/plan", 1),
            ("Roadmap.pdf", "https://contoso.sharepoint.com/sites/a/roadmap", 2),
        ]
        assert {r.source for r in references} == {"mcp:Test MCP Server"}
        assert references[0].source_id == chunks[0].id

    @pytest.mark.ai
    def test_extract_record_references__describes_each_record_as_a_connector_card_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        result = _json_text_result(
            {
                "results": [
                    {
                        "subject": "Weekly sync",
                        "date": "2026-12-07",
                        "organizer": "Jamie",
                    },
                    {"subject": "Retro"},
                ]
            }
        )

        chunks, references, _ = mcp_tool_wrapper._extract_record_references(result)

        cards = [json.loads(chunk.description or "") for chunk in chunks]
        assert cards == [
            {
                "mcp": {
                    "connectorName": "Test MCP Server",
                    "title": "Weekly sync",
                    "mcpServerId": "server_123",
                    "details": "2026-12-07",
                }
            },
            {
                "mcp": {
                    "connectorName": "Test MCP Server",
                    "title": "Retro",
                    "mcpServerId": "server_123",
                }
            },
        ]
        assert [r.description for r in references] == [c.description for c in chunks]

    @pytest.mark.ai
    def test_extract_record_references__returns_fields_outside_records_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        result = _json_text_result(
            {
                "results": [
                    {"title": "Budget", "url": "https://wiki.example.test/budget"},
                ],
                "next_page_token": "page-2",
            }
        )

        chunks, references, remainder = mcp_tool_wrapper._extract_record_references(
            result
        )

        assert len(chunks) == 1
        assert len(references) == 1
        assert remainder is not None
        assert json.loads(remainder) == {"next_page_token": "page-2"}

    @pytest.mark.ai
    def test_extract_record_references__single_record_has_no_remainder_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        result = _json_text_result(
            {
                "subject": "Board meeting",
                "web_link": "https://outlook.office.com/calendar/item/1",
                "join_url": "https://teams.microsoft.com/l/meetup-join/1",
            }
        )

        chunks, _, _ = mcp_tool_wrapper._extract_record_references(result)

        assert [(c.title, c.url) for c in chunks] == [
            ("Board meeting", "https://outlook.office.com/calendar/item/1")
        ]

    @pytest.mark.ai
    def test_extract_record_references__cites_untitled_text_as_one_source_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        result = {"content": [{"type": "text", "text": "Mailbox is 80% full."}]}

        chunks, references, _ = mcp_tool_wrapper._extract_record_references(result)

        assert len(chunks) == 1
        assert chunks[0].text == "Mailbox is 80% full."
        assert chunks[0].url is None
        assert chunks[0].title == "test_mcp_tool"
        assert references[0].name == "test_mcp_tool"
        assert references[0].url is None

    @pytest.mark.ai
    def test_extract_record_references__does_not_repeat_untitled_blocks_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        result = {
            "content": [
                {"type": "text", "text": "Mailbox is 80% full."},
                {"type": "text", "text": "Archive old items."},
            ]
        }

        chunks, _, _ = mcp_tool_wrapper._extract_record_references(result)

        assert [c.text for c in chunks] == [
            "Mailbox is 80% full.\n\nArchive old items."
        ]

    @pytest.mark.ai
    def test_extract_record_references__reads_nodes_after_a_preamble_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        issues = {
            "issues": {
                "nodes": [
                    {
                        "key": "PROJ-1",
                        "summary": "Fix login",
                        "webUrl": "https://example.atlassian.net/browse/PROJ-1",
                    }
                ],
                "webUrl": "https://example.atlassian.net/issues/?jql=x",
            }
        }
        result = {
            "content": [
                {
                    "type": "text",
                    "text": "[IMPORTANT: cite issues]\n" + json.dumps(issues),
                }
            ]
        }

        chunks, _, remainder = mcp_tool_wrapper._extract_record_references(result)

        assert [(c.title, c.url) for c in chunks] == [
            ("Fix login", "https://example.atlassian.net/browse/PROJ-1"),
        ]
        assert remainder is not None
        assert "PROJ-1" not in remainder
        assert remainder.startswith("[IMPORTANT: cite issues]\n")

    @pytest.mark.ai
    def test_extract_record_references__applies_reference_mapping_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
        mock_mcp_tool: McpTool,
    ) -> None:
        mock_mcp_tool.reference_mapping = McpReferenceMapping(
            list_path="rows", title_template="{id} {label}"
        )
        result = _json_text_result({"rows": [{"id": "7", "label": "Fund A"}]})

        chunks, _, _ = mcp_tool_wrapper._extract_record_references(result)

        assert chunks[0].title == "7 Fund A"

    @pytest.mark.ai
    def test_extract_record_references__reads_link_from_url_path_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
        mock_mcp_tool: McpTool,
    ) -> None:
        mock_mcp_tool.reference_mapping = McpReferenceMapping(
            list_path="rows", title_path="label", url_path="links.web"
        )
        result = _json_text_result(
            {
                "rows": [
                    {
                        "id": "7",
                        "label": "Fund A",
                        "links": {"web": "https://example.test/funds/7"},
                    }
                ]
            }
        )

        chunks, references, _ = mcp_tool_wrapper._extract_record_references(result)

        assert chunks[0].url == "https://example.test/funds/7"
        assert references[0].url == "https://example.test/funds/7"

    @pytest.mark.ai
    @pytest.mark.parametrize(
        "result",
        [
            {"isError": True, "content": [{"type": "text", "text": "denied"}]},
            {"content": [{"type": "text", "text": "  "}]},
            {"result": "success"},
            {
                "content": [
                    {"type": "text", "text": "chart"},
                    {"type": "image", "data": "iVBORw0KGgo=", "mimeType": "image/png"},
                ]
            },
        ],
        ids=["error", "blank", "no-content", "image"],
    )
    def test_extract_record_references__skips_results_it_cannot_cite_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
        result: dict[str, object],
    ) -> None:
        assert mcp_tool_wrapper._extract_record_references(result) == ([], [], None)

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_run__routes_records_through_content_chunks_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        tool_call = LanguageModelFunction(
            id="call_records", name="test_mcp_tool", arguments={"query": "plan"}
        )
        result = _json_text_result(
            {"items": [{"title": "Plan", "url": "https://example.test/plan"}]}
        )

        with (
            patch("unique_sdk.MCP.call_tool_async") as mock_sdk_call,
            patch.object(mcp_tool_wrapper, "_create_or_update_message_log") as mock_log,
        ):
            mock_sdk_call.return_value = result
            response = await mcp_tool_wrapper.run(tool_call)

        assert response.content == ""
        assert response.content_chunks is not None
        assert [c.url for c in response.content_chunks] == ["https://example.test/plan"]
        completed = [
            c
            for c in mock_log.call_args_list
            if c.kwargs.get("status") == MessageLogStatus.COMPLETED
        ]
        assert [r.url for r in completed[0].kwargs["references"]] == [
            "https://example.test/plan"
        ]

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_run__sends_paging_and_warning_as_system_reminder_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        tool_call = LanguageModelFunction(
            id="call_outlook", name="test_mcp_tool", arguments={"query": "mail"}
        )
        result = _json_text_result(
            {
                "results": [
                    {"title": "Offsite", "url": "https://outlook.test/mail/1"},
                    {"title": "Budget", "url": "https://outlook.test/mail/2"},
                ],
                "hasMore": True,
                "next_cursor": "c2",
                "syncWarning": "Mailbox sync is 2 hours behind.",
            }
        )

        with (
            patch("unique_sdk.MCP.call_tool_async") as mock_sdk_call,
            patch.object(mcp_tool_wrapper, "_create_or_update_message_log") as mock_log,
        ):
            mock_sdk_call.return_value = result
            response = await mcp_tool_wrapper.run(tool_call)

        assert response.content_chunks is not None
        assert [c.title for c in response.content_chunks] == ["Offsite", "Budget"]
        assert "c2" in response.system_reminder
        assert "Mailbox sync is 2 hours behind." in response.system_reminder
        completed = [
            c
            for c in mock_log.call_args_list
            if c.kwargs.get("status") == MessageLogStatus.COMPLETED
        ]
        assert len(completed[0].kwargs["references"]) == 2

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_run__keeps_flat_text_when_citation_extraction_fails_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        tool_call = LanguageModelFunction(
            id="call_nested", name="test_mcp_tool", arguments={"query": "plan"}
        )
        nested = "[" * 100_000 + "]" * 100_000
        result = {"content": [{"type": "text", "text": nested}]}

        with (
            patch("unique_sdk.MCP.call_tool_async") as mock_sdk_call,
            patch.object(mcp_tool_wrapper, "_create_or_update_message_log") as mock_log,
        ):
            mock_sdk_call.return_value = result
            response = await mcp_tool_wrapper.run(tool_call)

        assert response.error_message == ""
        assert response.content == nested
        assert response.content_chunks is None
        assert any(
            c.kwargs.get("status") == MessageLogStatus.COMPLETED
            for c in mock_log.call_args_list
        )

    @pytest.mark.ai
    def test_extract_record_references__keeps_a_link_without_description_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        url = "https://example.test/docs/auth"
        result = {
            "content": [
                {"type": "text", "text": "Found one page."},
                {"type": "resource_link", "name": "Auth overview", "uri": url},
            ]
        }

        chunks, references, remainder = mcp_tool_wrapper._extract_record_references(
            result
        )

        assert [(c.title, c.url, c.text) for c in chunks] == [
            ("Auth overview", url, f"Auth overview\n{url}"),
        ]
        assert [r.url for r in references] == [url]
        assert remainder == "Found one page."

    @pytest.mark.ai
    def test_extract_record_references__keeps_a_field_equal_to_a_record_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
        mock_mcp_tool: McpTool,
    ) -> None:
        mock_mcp_tool.reference_mapping = McpReferenceMapping(
            list_path="rows", title_from_text=True
        )
        result = _json_text_result({"rows": ["page-2"], "next_page_token": "page-2"})

        chunks, _, remainder = mcp_tool_wrapper._extract_record_references(result)

        assert [(c.title, c.text) for c in chunks] == [("page-2", "page-2")]
        assert remainder is not None
        assert json.loads(remainder)["next_page_token"] == "page-2"

    @pytest.mark.ai
    def test_extract_record_references__keeps_a_paging_list_equal_to_a_record_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
        mock_mcp_tool: McpTool,
    ) -> None:
        mock_mcp_tool.reference_mapping = McpReferenceMapping(
            list_path="rows", title_from_text=True
        )
        result = _json_text_result({"next_cursors": ["page-2"], "rows": ["page-2"]})

        chunks, _, remainder = mcp_tool_wrapper._extract_record_references(result)

        assert [(c.title, c.text) for c in chunks] == [("page-2", "page-2")]
        assert remainder is not None
        parsed = json.loads(remainder)
        assert parsed["next_cursors"] == ["page-2"]
        assert "rows" not in parsed

    @pytest.mark.ai
    def test_extract_record_references__keeps_a_block_found_inside_a_record_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        records = {
            "results": [
                {
                    "title": "Budget",
                    "url": "https://wiki.example.test/budget",
                    "status": "ok",
                }
            ]
        }
        result = {
            "content": [
                {"type": "text", "text": json.dumps(records)},
                {"type": "text", "text": "ok"},
            ]
        }

        chunks, _, remainder = mcp_tool_wrapper._extract_record_references(result)

        assert [c.title for c in chunks] == ["Budget"]
        assert remainder is not None
        assert remainder.endswith("ok")

    @pytest.mark.ai
    def test_extract_record_references__keeps_text_around_the_json_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        record = {"title": "Budget", "url": "https://wiki.example.test/budget"}
        text = f"Results:\n{json.dumps(record)}\nShowing 1 of 9."
        result = {"content": [{"type": "text", "text": text}]}

        _, _, remainder = mcp_tool_wrapper._extract_record_references(result)

        assert remainder == "Results:\nShowing 1 of 9."

    @pytest.mark.ai
    def test_extract_record_references__keeps_an_explicit_end_of_pages_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        result = _json_text_result(
            {
                "results": [
                    {"title": "Budget", "url": "https://wiki.example.test/budget"},
                ],
                "next_page_token": None,
            }
        )

        _, _, remainder = mcp_tool_wrapper._extract_record_references(result)

        assert remainder is not None
        assert json.loads(remainder) == {"next_page_token": None}

    @pytest.mark.ai
    def test_extract_record_references__cites_a_link_without_text_blocks_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        url = "https://example.test/docs/auth"
        result = {
            "content": [{"type": "resource_link", "name": "Auth overview", "uri": url}]
        }

        chunks, _, remainder = mcp_tool_wrapper._extract_record_references(result)

        assert [(c.title, c.url) for c in chunks] == [("Auth overview", url)]
        assert remainder is None

    @pytest.mark.ai
    def test_extract_record_references__prunes_records_under_an_indexed_list_path_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
        mock_mcp_tool: McpTool,
    ) -> None:
        mock_mcp_tool.reference_mapping = McpReferenceMapping(
            list_path="groups.0.rows", title_from_text=True
        )
        result = _json_text_result(
            {"groups": [{"rows": ["Budget memo"]}], "next_page_token": "p2"}
        )

        chunks, _, remainder = mcp_tool_wrapper._extract_record_references(result)

        assert [c.text for c in chunks] == ["Budget memo"]
        assert remainder is not None
        assert json.loads(remainder) == {"next_page_token": "p2"}


def _uncited_link_logs(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if "are uncited" in r.getMessage()]


async def _run_with_result(
    mcp_tool_wrapper: MCPToolWrapper,
    result: dict[str, object],
    caplog: pytest.LogCaptureFixture,
) -> ToolCallResponse:
    tool_call = LanguageModelFunction(
        id="call_links", name="test_mcp_tool", arguments={"query": "plan"}
    )
    with (
        caplog.at_level(logging.INFO),
        patch("unique_sdk.MCP.call_tool_async") as mock_sdk_call,
        patch.object(mcp_tool_wrapper, "_create_or_update_message_log"),
    ):
        mock_sdk_call.return_value = result
        return await mcp_tool_wrapper.run(tool_call)


class TestMCPToolWrapperUncitedLinks:
    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_run__does_not_log_links_inside_a_linked_record_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        result = _json_text_result(
            {
                "files": [
                    {
                        "name": "Quarterly Plan.xlsx",
                        "web_url": "https://contoso.sharepoint.com/sites/a/plan",
                        "download_url": "https://download.contoso.test/plan",
                    }
                ]
            }
        )

        await _run_with_result(mcp_tool_wrapper, result, caplog)

        assert _uncited_link_logs(caplog) == []

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_run__logs_unsupported_schemes_with_server_and_tool_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        result = _json_text_result(
            {
                "items": [
                    {"title": "Plan", "url": "ftp://files.contoso.test/plan"},
                    {"title": "Folder", "url": "unique://folder/scope_1"},
                ]
            }
        )

        await _run_with_result(mcp_tool_wrapper, result, caplog)

        logs = _uncited_link_logs(caplog)
        assert len(logs) == 1
        assert "test_mcp_tool" in logs[0]
        assert "Test MCP Server" in logs[0]
        assert "2 of 2 links" in logs[0]
        assert "schemes Unique cannot open (ftp: 1, unique://folder: 1)" in logs[0]
        assert "contoso" not in logs[0]
        assert "scope_1" not in logs[0]

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_run__logs_openable_and_unsupported_links_separately_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        text = (
            "Results: https://contoso.test/a, https://contoso.test/b "
            "unique://content/cont_1 and ftp://files.contoso.test/c"
        )
        result = {"content": [{"type": "text", "text": text}]}

        await _run_with_result(mcp_tool_wrapper, result, caplog)

        logs = _uncited_link_logs(caplog)
        assert len(logs) == 2
        assert "3 of 4 links are uncited although Unique can open them" in logs[0]
        assert "(https: 2, unique://content: 1)" in logs[0]
        assert "1 of 4 links are uncited and use schemes Unique cannot open" in logs[1]
        assert "(ftp: 1)" in logs[1]

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_run__logs_links_in_a_result_it_does_not_cite_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        nested = "[" * 100_000 + "]" * 100_000 + " https://contoso.test/a"
        result = {"content": [{"type": "text", "text": nested}]}

        response = await _run_with_result(mcp_tool_wrapper, result, caplog)

        assert response.content_chunks is None
        assert len(_uncited_link_logs(caplog)) == 1

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_run__does_not_log_links_of_an_error_result_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        result = {
            "isError": True,
            "content": [{"type": "text", "text": "See https://status.contoso.test"}],
        }

        await _run_with_result(mcp_tool_wrapper, result, caplog)

        assert _uncited_link_logs(caplog) == []

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_run__logs_only_the_resource_type_of_a_unique_link_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        result = {
            "content": [
                {
                    "type": "text",
                    "text": "Open unique://folder?access_token=secret-123 to continue.",
                }
            ]
        }

        await _run_with_result(mcp_tool_wrapper, result, caplog)

        logs = _uncited_link_logs(caplog)
        assert len(logs) == 1
        assert "unique://folder: 1" in logs[0]
        assert "secret-123" not in logs[0]
        assert "access_token" not in logs[0]

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_run__logs_an_unknown_scheme_or_unique_type_as_other_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        text = (
            "See unique://acme-merger-project/notes and "
            "jane-doe-crm://record/1 for details."
        )
        result = {"content": [{"type": "text", "text": text}]}

        await _run_with_result(mcp_tool_wrapper, result, caplog)

        logs = _uncited_link_logs(caplog)
        assert len(logs) == 1
        assert "(other: 1, unique://other: 1)" in logs[0]
        assert "acme" not in logs[0]
        assert "jane" not in logs[0]

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_run__scans_a_long_run_without_a_scheme_in_linear_time_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        # Before the lookbehind this run took several seconds; now it is milliseconds.
        token = "a1" * 50_000
        result = {
            "content": [{"type": "text", "text": f"{token} see https://contoso.test/a"}]
        }

        started = time.perf_counter()
        await _run_with_result(mcp_tool_wrapper, result, caplog)

        assert time.perf_counter() - started < 1.0
        assert len(_uncited_link_logs(caplog)) == 1


class TestMCPToolWrapperRecordIds:
    @pytest.mark.ai
    def test_extract_record_references__records_sharing_a_link_get_their_own_ids_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        result = _json_text_result(
            {
                "results": [
                    {"title": "Plan", "url": "https://example.test/a"},
                    {"title": "Notes", "url": "https://example.test/a"},
                ]
            }
        )

        chunks, references, _ = mcp_tool_wrapper._extract_record_references(
            result, call_id="call_1"
        )

        assert [c.id for c in chunks] == [
            "mcp:Test MCP Server:test_mcp_tool:call_1:0",
            "mcp:Test MCP Server:test_mcp_tool:call_1:1",
        ]
        assert [c.url for c in chunks] == ["https://example.test/a"] * 2
        assert [r.source_id for r in references] == [c.id for c in chunks]
        assert [r.url for r in references] == ["https://example.test/a"] * 2

    @pytest.mark.ai
    def test_extract_record_references__unlinked_records_with_one_title_get_their_own_ids_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        result = _json_text_result(
            {
                "results": [
                    {"title": "Weekly sync", "body": "Agenda A"},
                    {"title": "Weekly sync", "body": "Agenda B"},
                ]
            }
        )

        chunks, references, _ = mcp_tool_wrapper._extract_record_references(
            result, call_id="call_1"
        )

        assert [c.title for c in chunks] == ["Weekly sync", "Weekly sync"]
        assert len({c.id for c in chunks}) == 2
        assert len({r.source_id for r in references}) == 2
        assert all(c.url is None for c in chunks)

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_run__the_same_record_in_two_calls_gets_two_ids_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        result = _json_text_result(
            {"results": [{"title": "Weekly sync", "body": "Agenda"}]}
        )

        first = await _run_with_result(mcp_tool_wrapper, result, caplog)
        with (
            patch("unique_sdk.MCP.call_tool_async") as mock_sdk_call,
            patch.object(mcp_tool_wrapper, "_create_or_update_message_log"),
        ):
            mock_sdk_call.return_value = result
            second = await mcp_tool_wrapper.run(
                LanguageModelFunction(
                    id="call_other", name="test_mcp_tool", arguments={"q": "x"}
                )
            )

        assert first.content_chunks is not None
        assert second.content_chunks is not None
        assert first.content_chunks[0].id.endswith(":call_links:0")
        assert second.content_chunks[0].id.endswith(":call_other:0")


class TestMCPToolWrapperReminderBound:
    @pytest.mark.ai
    def test_extract_record_references__bounds_a_long_reminder_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        result = _json_text_result(
            {
                "results": [{"title": "Budget", "url": "https://wiki.test/budget"}],
                "debug_dump": "x" * 20_000,
            }
        )

        chunks, _, remainder = mcp_tool_wrapper._extract_record_references(result)

        assert [c.title for c in chunks] == ["Budget"]
        assert remainder is not None
        assert len(remainder) <= 4000
        debug_dump = json.loads(remainder)["debug_dump"]
        assert debug_dump == "x" * 2000 + "[... truncated]"

    @pytest.mark.ai
    def test_extract_record_references__keeps_a_cursor_after_a_bulky_field_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        cursor = "https://graph.test/v1.0/messages?$skiptoken=" + "a" * 1200
        result = _json_text_result(
            {
                "results": [{"title": "Budget", "url": "https://wiki.test/budget"}],
                "debug_dump": "x" * 20_000,
                "next_page_token": cursor,
                "syncWarning": "Mailbox sync is 2 hours behind.",
            }
        )

        _, _, remainder = mcp_tool_wrapper._extract_record_references(result)

        assert remainder is not None
        assert len(remainder) <= 4000
        fields = json.loads(remainder)
        assert fields["next_page_token"] == cursor
        assert fields["syncWarning"] == "Mailbox sync is 2 hours behind."
        assert fields["debug_dump"].endswith("[... truncated]")

    @pytest.mark.ai
    def test_extract_record_references__cuts_long_plain_text_from_the_end_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        records = json.dumps(
            {"results": [{"title": "Budget", "url": "https://wiki.test/budget"}]}
        )
        result = {
            "content": [
                {"type": "text", "text": records},
                {"type": "text", "text": "Note. " * 2000},
            ]
        }

        _, _, remainder = mcp_tool_wrapper._extract_record_references(result)

        assert remainder is not None
        assert len(remainder) == 4000
        assert remainder.startswith("Note. Note.")
        assert remainder.endswith("\n[... truncated]")

    @pytest.mark.ai
    def test_extract_record_references__keeps_a_short_reminder_whole_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        result = _json_text_result(
            {
                "results": [{"title": "Budget", "url": "https://wiki.test/budget"}],
                "next_page_token": "page-2",
            }
        )

        _, _, remainder = mcp_tool_wrapper._extract_record_references(result)

        assert remainder is not None
        assert json.loads(remainder) == {"next_page_token": "page-2"}


_STRUCTURED_EMAILS = {
    "results": [
        {"title": "Offsite", "url": "https://outlook.test/mail/1", "body": "Room 2"},
        {"title": "Budget", "url": "https://outlook.test/mail/2", "body": "Q3 plan"},
    ]
}


class TestMCPToolWrapperStructuredContent:
    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_run__cites_records_that_are_only_in_structured_content_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        result = {"content": [], "structuredContent": _STRUCTURED_EMAILS}

        response = await _run_with_result(mcp_tool_wrapper, result, caplog)

        assert response.content_chunks is not None
        assert [(c.title, c.url) for c in response.content_chunks] == [
            ("Offsite", "https://outlook.test/mail/1"),
            ("Budget", "https://outlook.test/mail/2"),
        ]
        assert "Room 2" in (response.content_chunks[0].text or "")

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_run__cites_structured_records_next_to_a_summary_line_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        result = {
            "content": [{"type": "text", "text": "Found 2 emails."}],
            "structuredContent": _STRUCTURED_EMAILS,
        }

        response = await _run_with_result(mcp_tool_wrapper, result, caplog)

        assert response.content_chunks is not None
        assert [c.title for c in response.content_chunks] == ["Offsite", "Budget"]
        assert "Found 2 emails." in response.system_reminder

    @pytest.mark.ai
    @pytest.mark.parametrize(
        "copy_text",
        [
            json.dumps(_STRUCTURED_EMAILS),
            json.dumps(_STRUCTURED_EMAILS, indent=2),
            "[NOTICE: results may be cached]\n" + json.dumps(_STRUCTURED_EMAILS),
        ],
        ids=["compact", "pretty", "prefixed"],
    )
    def test_extract_content_items__does_not_add_a_second_copy_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
        copy_text: str,
    ) -> None:
        result = {
            "content": [{"type": "text", "text": copy_text}],
            "structuredContent": _STRUCTURED_EMAILS,
        }

        items = mcp_tool_wrapper._extract_content_items(result)
        chunks, _, _ = mcp_tool_wrapper._extract_record_references(result)

        assert items == result["content"]
        assert [c.title for c in chunks] == ["Offsite", "Budget"]

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_run__keeps_a_long_document_as_the_source_next_to_a_small_structured_content_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        document = "# Report\n\n" + "A finding. " * 1_000 + "The last fact."
        result = {
            "content": [{"type": "text", "text": document}],
            "structuredContent": {"title": "Report", "url": "https://wiki.test/r"},
        }

        response = await _run_with_result(mcp_tool_wrapper, result, caplog)

        assert mcp_tool_wrapper._extract_content_items(result) == result["content"]
        assert response.content_chunks is not None
        assert len(response.content_chunks) == 1
        assert "The last fact." in (response.content_chunks[0].text or "")

    @pytest.mark.ai
    @pytest.mark.parametrize(
        "result",
        [
            {"content": [{"type": "text", "text": "plain"}]},
            {"content": [{"type": "text", "text": "plain"}], "structuredContent": {}},
            {
                "isError": True,
                "content": [{"type": "text", "text": "failed"}],
                "structuredContent": {"error": "quota"},
            },
        ],
        ids=["no-structured", "empty-structured", "error"],
    )
    def test_extract_content_items__leaves_other_results_unchanged_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
        result: dict[str, object],
    ) -> None:
        assert mcp_tool_wrapper._extract_content_items(result) == result["content"]

    @pytest.mark.ai
    def test_extract_content_items__reads_structured_content_of_a_wrapped_result_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        result = {"result": {"content": [], "structuredContent": _STRUCTURED_EMAILS}}

        items = mcp_tool_wrapper._extract_content_items(result)

        assert items == [{"type": "text", "text": json.dumps(_STRUCTURED_EMAILS)}]

    @pytest.mark.ai
    @pytest.mark.asyncio
    async def test_run__succeeds_when_a_text_block_is_too_deep_to_parse_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        nested = "[" * 100_000 + "]" * 100_000
        result = {
            "content": [{"type": "text", "text": nested}],
            "structuredContent": _STRUCTURED_EMAILS,
        }

        response = await _run_with_result(mcp_tool_wrapper, result, caplog)

        assert response.error_message == ""
        # Longer than a note, so the text stays as it is, without a copy.
        assert json.dumps(_STRUCTURED_EMAILS) not in response.content

    @pytest.mark.ai
    def test_extract_content_items__does_not_add_a_copy_next_to_records_in_markdown_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
    ) -> None:
        records = [
            {"title": f"Email {i}", "url": f"https://outlook.test/mail/{i}"}
            for i in range(12)
        ]
        markdown = "\n".join(
            f"- [{r['title']}]({r['url']}): Room {i}" for i, r in enumerate(records)
        )
        result = {
            "content": [{"type": "text", "text": markdown}],
            "structuredContent": {"results": records},
        }

        assert mcp_tool_wrapper._extract_content_items(result) == result["content"]

    @pytest.mark.ai
    @pytest.mark.parametrize(
        ("note_chars", "adds_copy"),
        [(500, True), (501, False)],
        ids=["note", "longer-than-a-note"],
    )
    def test_extract_content_items__adds_the_copy_only_next_to_a_short_note_AI(
        self,
        mcp_tool_wrapper: MCPToolWrapper,
        note_chars: int,
        adds_copy: bool,
    ) -> None:
        result = {
            "content": [{"type": "text", "text": "n" * note_chars}],
            "structuredContent": _STRUCTURED_EMAILS,
        }

        items = mcp_tool_wrapper._extract_content_items(result)

        copy = {"type": "text", "text": json.dumps(_STRUCTURED_EMAILS)}
        assert (copy in items) is adds_copy
