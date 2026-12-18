"""InternalSearchTool's default system prompt must ask for the call shape that ``search_string`` takes."""

import pytest
from unique_toolkit.app.schemas import (
    ChatEvent,
    ChatEventAssistantMessage,
    ChatEventPayload,
    ChatEventUserMessage,
    EventName,
)

from unique_internal_search.config import InternalSearchConfig
from unique_internal_search.service import InternalSearchTool

ONE_CALL_RULE = "Prefer one tool call with all search strings"
CALL_PER_STRING_RULE = "Perform for each search string an individual tool call."


def _system_prompt(config: InternalSearchConfig) -> str:
    event = ChatEvent(
        id="event_1",
        event=EventName.EXTERNAL_MODULE_CHOSEN,
        user_id="user_1",
        company_id="company_1",
        payload=ChatEventPayload(
            name="UniqueAi",
            description="",
            configuration={},
            chat_id="chat_1",
            assistant_id="assistant_1",
            user_message=ChatEventUserMessage(
                id="user_message_1",
                text="question",
                original_text="question",
                created_at="2026-01-01T00:00:00Z",
                language="EN",
            ),
            assistant_message=ChatEventAssistantMessage(
                id="assistant_message_1",
                created_at="2026-01-01T00:00:00Z",
            ),
        ),
    )
    tool = InternalSearchTool(configuration=config, event=event)
    return tool.tool_description_for_system_prompt()


@pytest.mark.ai
@pytest.mark.parametrize(
    ("list_enabled", "expected_rule", "absent_rule"),
    [
        (True, ONE_CALL_RULE, CALL_PER_STRING_RULE),
        (False, CALL_PER_STRING_RULE, ONE_CALL_RULE),
    ],
)
def test_tool_description_for_system_prompt__matches_search_string_shape__with_default_prompt(
    list_enabled: bool, expected_rule: str, absent_rule: str
) -> None:
    """
    Purpose: The default prompt recommends one call when search_string takes a list, and one call per string when it takes a single string.
    Why this matters: A prompt that contradicts the tool schema makes the model join several questions into one search string, or run parallel calls that each return a full source budget.
    Setup summary: Default prompt with the list setting on and off; assert the matching rule is in the prompt and the other is not.
    """
    # Arrange
    config = InternalSearchConfig(enable_multiple_search_strings_execution=list_enabled)

    # Act
    prompt = _system_prompt(config)

    # Assert
    assert expected_rule in prompt
    assert absent_rule not in prompt


@pytest.mark.ai
def test_tool_description_for_system_prompt__keeps_configured_prompt__when_multiple_search_strings_disabled() -> (
    None
):
    """
    Purpose: A prompt written by an admin is returned unchanged.
    Why this matters: Only the default prompt may be swapped; a space's own wording must never be replaced.
    Setup summary: Disable multiple search strings and set a custom prompt; assert the custom prompt is returned.
    """
    # Arrange
    config = InternalSearchConfig(
        enable_multiple_search_strings_execution=False,
        tool_description_for_system_prompt="Search the handbook.",
    )

    # Act
    prompt = _system_prompt(config)

    # Assert
    assert prompt == "Search the handbook."
