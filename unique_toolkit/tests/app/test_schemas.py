import pytest

from unique_toolkit.app.schemas import (
    ChatEventAdditionalParameters,
    ChatEventAssistantMessage,
    ChatEventPayload,
    ChatEventUserMessage,
    Event,
    EventAssistantMessage,
    EventName,
    EventPayload,
    EventUserMessage,
)
from unique_toolkit.language_model.infos import LanguageModelInfo


def _minimal_chat_event_payload_data() -> dict:
    return {
        "name": "unique.chat.external-module.chosen",
        "description": "Test description",
        "configuration": {"key": "value"},
        "chatId": "chat1",
        "assistantId": "assistant1",
        "userMessage": {
            "id": "msg1",
            "text": "Hello",
            "createdAt": "2023-01-01T00:00:00Z",
            "originalText": "Hello",
            "language": "en",
        },
        "assistantMessage": {
            "id": "msg2",
            "createdAt": "2023-01-01T00:01:00Z",
        },
    }


class TestEventSchemas:
    def test_event_user_message_deserialization(self):
        json_data = '{"id": "msg1", "text": "Hello", "createdAt": "2023-01-01T00:00:00Z", "originalText": "Hello", "language": "en"}'
        user_message = EventUserMessage.model_validate_json(json_data)

        assert user_message.id == "msg1"
        assert user_message.text == "Hello"
        assert user_message.created_at == "2023-01-01T00:00:00Z"

    def test_event_assistant_message_deserialization(self):
        json_data = '{"id": "msg2", "createdAt": "2023-01-01T00:01:00Z"}'
        assistant_message = EventAssistantMessage.model_validate_json(json_data)

        assert assistant_message.id == "msg2"
        assert assistant_message.created_at == "2023-01-01T00:01:00Z"

    def test_event_payload_deserialization(self):
        json_data = """{
            "name": "unique.chat.external-module.chosen",
            "description": "Test description",
            "configuration": {"key": "value"},
            "chatId": "chat1",
            "assistantId": "assistant1",
            "userMessage": {
                "id": "msg1",
                "text": "Hello",
                "createdAt": "2023-01-01T00:00:00Z",
                "originalText": "Hello",
                "language": "en"
            },
            "assistantMessage": {
                "id": "msg2",
                "createdAt": "2023-01-01T00:01:00Z"
            },
            "text": "Optional text",
            "additionalParameters": {"translateToLanguage": "en", "contentIdToTranslate": "content_1234", "userSpaceInstructions": "some instructions"}
        }"""
        payload = EventPayload.model_validate_json(json_data)

        assert payload.name == EventName.EXTERNAL_MODULE_CHOSEN
        assert payload.description == "Test description"
        assert payload.configuration == {"key": "value"}
        assert payload.chat_id == "chat1"
        assert payload.assistant_id == "assistant1"
        assert payload.user_message.id == "msg1"
        assert payload.assistant_message.id == "msg2"
        assert payload.text == "Optional text"
        assert payload.additional_parameters is not None
        assert payload.additional_parameters.translate_to_language == "en"
        assert payload.additional_parameters.content_id_to_translate == "content_1234"
        assert (
            payload.additional_parameters.user_space_instructions == "some instructions"
        )

    def test_event_deserialization(self):
        json_data = """{
            "id": "event1",
            "event": "unique.chat.external-module.chosen",
            "userId": "user1",
            "companyId": "company1",
            "payload": {
                "name": "test_module",
                "description": "Test description",
                "configuration": {"key": "value"},
                "chatId": "chat1",
                "assistantId": "assistant1",
                "userMessage": {
                    "id": "msg1",
                    "text": "Hello",
                    "createdAt": "2023-01-01T00:00:00Z",
                    "originalText": "Hello",
                    "language": "en"
                },
                "assistantMessage": {
                    "id": "msg2",
                    "createdAt": "2023-01-01T00:01:00Z"
                },
                "text": "Optional text",
                "additionalParameters": {"translateToLanguage": "en", "contentIdToTranslate": "content_1234", "userSpaceInstructions": "some instructions"}
            },
            "createdAt": 1672531200,
            "version": "1.0"
        }"""
        event = Event.model_validate_json(json_data)

        assert event.id == "event1"
        assert event.event == EventName.EXTERNAL_MODULE_CHOSEN
        assert event.user_id == "user1"
        assert event.company_id == "company1"
        assert event.payload.name == "test_module"
        assert event.payload.chat_id == "chat1"
        assert event.payload.user_message.text == "Hello"
        assert event.payload.assistant_message.created_at == "2023-01-01T00:01:00Z"
        assert event.payload.text == "Optional text"
        assert event.payload.additional_parameters is not None
        assert event.payload.additional_parameters.translate_to_language == "en"
        assert (
            event.payload.additional_parameters.content_id_to_translate
            == "content_1234"
        )
        assert (
            event.payload.additional_parameters.user_space_instructions
            == "some instructions"
        )
        assert event.created_at == 1672531200
        assert event.version == "1.0"

    def test_snake_case_conversion(self):
        json_data = """{
            "id": "event1",
            "event": "unique.chat.external-module.chosen",
            "userId": "user1",
            "companyId": "company1",
            "payload": {
                "name": "test_module",
                "description": "Test",
                "configuration": {},
                "chatId": "chat1",
                "assistantId": "assistant1",
                "userMessage": {
                    "id": "msg1",
                    "text": "Hello",
                    "createdAt": "2023-01-01T00:00:00Z",
                    "originalText": "Hello",
                    "language": "en"
                },
                "assistantMessage": {
                    "id": "msg2",
                    "createdAt": "2023-01-01T00:01:00Z"
                }
            }
        }"""
        event = Event.model_validate_json(json_data)

        assert hasattr(event, "user_id")
        assert hasattr(event, "company_id")
        assert hasattr(event.payload, "chat_id")
        assert hasattr(event.payload, "assistant_id")
        assert hasattr(event.payload.user_message, "created_at")

    def test_chat_event_user_message_deserialization(self):
        json_data = '{"id": "msg1", "text": "Hello", "createdAt": "2023-01-01T00:00:00Z", "originalText": "Hello", "language": "en"}'
        user_message = ChatEventUserMessage.model_validate_json(json_data)

        assert user_message.id == "msg1"
        assert user_message.text == "Hello"
        assert user_message.created_at == "2023-01-01T00:00:00Z"

    def test_chat_event_assistant_message_deserialization(self):
        json_data = '{"id": "msg2", "createdAt": "2023-01-01T00:01:00Z"}'
        assistant_message = ChatEventAssistantMessage.model_validate_json(json_data)

        assert assistant_message.id == "msg2"
        assert assistant_message.created_at == "2023-01-01T00:01:00Z"

    def test_chat_event_payload_deserialization(self):
        json_data = """{
            "name": "unique.chat.external-module.chosen",
            "description": "Test description",
            "configuration": {"key": "value"},
            "chatId": "chat1",
            "assistantId": "assistant1",
            "userMessage": {
                "id": "msg1",
                "text": "Hello",
                "createdAt": "2023-01-01T00:00:00Z",
                "originalText": "Hello",
                "language": "en"
            },
            "assistantMessage": {
                "id": "msg2",
                "createdAt": "2023-01-01T00:01:00Z"
            },
            "text": "Optional text",
            "additionalParameters": {"translateToLanguage": "en", "contentIdToTranslate": "content_1234", "userSpaceInstructions": "some instructions"}
        }"""
        payload = ChatEventPayload.model_validate_json(json_data)

        assert payload.name == EventName.EXTERNAL_MODULE_CHOSEN
        assert payload.description == "Test description"
        assert payload.configuration == {"key": "value"}
        assert payload.chat_id == "chat1"
        assert payload.assistant_id == "assistant1"
        assert payload.user_message.id == "msg1"
        assert payload.assistant_message.id == "msg2"
        assert payload.text == "Optional text"
        assert payload.additional_parameters is not None
        assert payload.additional_parameters.translate_to_language == "en"
        assert payload.additional_parameters.content_id_to_translate == "content_1234"
        assert (
            payload.additional_parameters.user_space_instructions == "some instructions"
        )

    def test_chat_event_payload_defaults_model_choice_when_omitted(self) -> None:
        payload = ChatEventPayload.model_validate(_minimal_chat_event_payload_data())

        assert isinstance(payload.model_choice, LanguageModelInfo)
        assert payload.has_model_choice_override is False
        assert "modelChoice" not in payload.model_dump(
            mode="json",
            by_alias=True,
            exclude_unset=True,
        )

    def test_chat_event_payload_tracks_explicit_model_choice_alias(self) -> None:
        payload_data = _minimal_chat_event_payload_data()
        payload_data["modelChoice"] = "selected-test-model"

        payload = ChatEventPayload.model_validate(payload_data)

        assert isinstance(payload.model_choice, LanguageModelInfo)
        assert payload.model_choice.display_name == "selected-test-model"
        assert payload.has_model_choice_override is True

    def test_chat_event_payload_tracks_explicit_thinking_level(self) -> None:
        payload_data = _minimal_chat_event_payload_data()
        payload_data["thinkingLevel"] = "high"

        payload = ChatEventPayload.model_validate(payload_data)

        assert payload.thinking_level == "high"
        assert payload.has_thinking_level_override is True

    def test_chat_event_payload_omits_thinking_level_when_absent(self) -> None:
        payload = ChatEventPayload.model_validate(_minimal_chat_event_payload_data())

        assert payload.thinking_level == ""
        assert payload.has_thinking_level_override is False

    def test_chat_event_payload_deserializes_available_skills(self) -> None:
        json_data = """{
            "name": "unique.chat.external-module.chosen",
            "description": "Test description",
            "configuration": {"key": "value"},
            "chatId": "chat1",
            "assistantId": "assistant1",
            "userMessage": {
                "id": "msg1",
                "text": "Hello",
                "createdAt": "2023-01-01T00:00:00Z",
                "originalText": "Hello",
                "language": "en"
            },
            "assistantMessage": {
                "id": "msg2",
                "createdAt": "2023-01-01T00:01:00Z"
            },
            "availableSkills": [
                {"contentId": "cont_a", "scopeId": "scope_b"}
            ]
        }"""
        payload = ChatEventPayload.model_validate_json(json_data)

        assert len(payload.available_skills) == 1
        assert payload.available_skills[0].content_id == "cont_a"
        assert payload.available_skills[0].scope_id == "scope_b"
        assert payload.available_skills[0].name == ""

    def test_additional_parameters__uploaded_files__object_format_deserialization(self):
        json_data = """{
            "userSpaceInstructions": "",
            "uploadedFiles": [
                {"id": "cont_abc", "title": "Q3 Report.pdf", "mimeType": "application/pdf"}
            ],
            "selectedUploadedFiles": [
                {"id": "cont_abc", "title": "Q3 Report.pdf", "mimeType": "application/pdf"}
            ]
        }"""
        params = ChatEventAdditionalParameters.model_validate_json(json_data)

        assert len(params.uploaded_files) == 1
        assert params.uploaded_files[0].id == "cont_abc"
        assert params.uploaded_files[0].title == "Q3 Report.pdf"
        assert params.uploaded_files[0].mime_type == "application/pdf"
        assert params.uploaded_file_ids == ["cont_abc"]

        assert len(params.selected_uploaded_files) == 1
        assert params.selected_uploaded_files[0].id == "cont_abc"
        assert params.selected_uploaded_file_ids == ["cont_abc"]

    def test_additional_parameters__uploaded_files__defaults_to_empty_list(self):
        json_data = '{"userSpaceInstructions": ""}'
        params = ChatEventAdditionalParameters.model_validate_json(json_data)

        assert params.uploaded_files == []
        assert params.selected_uploaded_files == []


def _payload_with_mcp_tool(tool: dict) -> dict:
    payload_data = _minimal_chat_event_payload_data()
    payload_data["mcpServers"] = [
        {"id": "mcp_server1", "name": "Jira", "tools": [tool]},
    ]
    return payload_data


def _mcp_tool_data(**extra: object) -> dict:
    return {
        "name": "mcp_server1_get_issue",
        "inputSchema": {"type": "object"},
        "annotations": {"readOnlyHint": True},
        "isConnected": True,
        **extra,
    }


@pytest.mark.ai
@pytest.mark.parametrize(
    "permission", ["AUTO_APPROVE", "ASK_FOR_CONFIRMATION", "A_FUTURE_VALUE"]
)
def test_chat_event_payload__keeps_mcp_tool_permission__when_sent(
    permission: str,
) -> None:
    """
    Purpose: Ensure an MCP tool keeps the permission node-chat sends with it.
    Why this matters: A module must know whether the space asks the user before a tool runs,
    for example before it runs several calls at once.
    Setup summary: Validate a payload whose MCP tool carries a known, a confirming and an unknown permission.
    """
    # Arrange
    payload_data = _payload_with_mcp_tool(_mcp_tool_data(permission=permission))
    # Act
    payload = ChatEventPayload.model_validate(payload_data)
    # Assert
    tool = payload.mcp_servers[0].tools[0]
    assert tool.permission == permission
    assert tool.annotations == {"readOnlyHint": True}


@pytest.mark.ai
def test_chat_event_payload__reads_no_mcp_tool_permission__when_absent() -> None:
    """
    Purpose: Ensure an MCP tool without a permission validates and reads None.
    Why this matters: Older node-chat versions and synthetic tools send no permission.
    Setup summary: Validate a payload whose MCP tool has no permission key.
    """
    # Arrange
    payload_data = _payload_with_mcp_tool(_mcp_tool_data())
    # Act
    payload = ChatEventPayload.model_validate(payload_data)
    # Assert
    assert payload.mcp_servers[0].tools[0].permission is None
