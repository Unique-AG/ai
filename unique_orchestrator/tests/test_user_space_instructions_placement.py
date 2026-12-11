"""Project and customized-space instructions reach the model as a user message after the system prompt."""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock

import pytest
from unique_toolkit._common.utils.jinja.sandbox import sandboxed_template
from unique_toolkit.language_model.schemas import (
    LanguageModelAssistantMessage,
    LanguageModelMessages,
    LanguageModelSystemMessage,
    LanguageModelUserMessage,
)

from unique_orchestrator.config import UniqueAIPromptConfig
from unique_orchestrator.user_space_instructions import PRECEDENCE_LINE

if TYPE_CHECKING:
    from unique_orchestrator.unique_ai import UniqueAI

ADMIN = "Answer in English."
PROJECT = "Use bullet points."


@pytest.fixture
def unique_ai(monkeypatch: pytest.MonkeyPatch) -> "UniqueAI":
    mock_service_module = MagicMock()
    mock_service_module.MessageStepLogger = MagicMock()
    monkeypatch.setitem(
        sys.modules,
        "unique_toolkit.agentic.message_log_manager.service",
        mock_service_module,
    )

    from unique_orchestrator.unique_ai import UniqueAI

    event = MagicMock()
    event.payload.user_message.text = "Summarise the report."
    event.payload.skill_choices = []
    event.payload.project_id = None

    config = MagicMock()
    config.agent.prompt_config.user_metadata = []
    config.agent.prompt_config.system_prompt_template = "{{ custom_instructions }}"
    config.agent.experimental.sub_agents_config.referencing_config = None
    config.agent.experimental.open_file_tool_config.enabled = False
    config.space.custom_instructions = ADMIN
    config.space.user_space_instructions = PROJECT
    config.space.user_space_type = "PROJECT"
    config.space.project_name = "Unique"
    config.space.language_model.model_dump.return_value = {"name": "model"}

    tool_manager = MagicMock()
    tool_manager.get_tool_prompts.return_value = []
    tool_manager.filter_tool_calls.return_value = []

    history_manager = MagicMock()
    history_manager.get_tool_calls.return_value = []

    return UniqueAI(
        logger=MagicMock(),
        event=event,
        config=config,
        chat_service=MagicMock(),
        content_service=MagicMock(),
        debug_info_manager=MagicMock(),
        streaming_handler=MagicMock(),
        reference_manager=MagicMock(),
        thinking_manager=MagicMock(),
        tool_manager=tool_manager,
        history_manager=history_manager,
        evaluation_manager=MagicMock(),
        postprocessor_manager=MagicMock(),
        message_step_logger=MagicMock(),
        mcp_servers=[],
        loop_iteration_runner=MagicMock(),
    )


def _with_history(ua: "UniqueAI", *history: str) -> None:
    """The history manager returns the system prompt, earlier turns, and the
    current user message last, as it does in production."""

    async def history_for_model_call(
        _original: str, rendered_user: str, rendered_system: str, _remove: object
    ) -> LanguageModelMessages:
        earlier = [
            LanguageModelUserMessage(content=text)
            if index % 2 == 0
            else LanguageModelAssistantMessage(content=text)
            for index, text in enumerate(history)
        ]
        return LanguageModelMessages(
            [
                LanguageModelSystemMessage(content=rendered_system),
                *earlier,
                LanguageModelUserMessage(content=rendered_user),
            ]
        )

    ua._render_user_prompt = AsyncMock(return_value="Summarise the report.")  # type: ignore[method-assign]
    ua._history_manager.get_history_for_model_call = history_for_model_call  # type: ignore[method-assign]
    ua._postprocessor_manager.remove_from_text = MagicMock()


def _text(message: object) -> str:
    content = getattr(message, "content")
    if isinstance(content, str):
        return content
    return "".join(part["text"] for part in content if "text" in part)


@pytest.mark.ai
class TestSystemPrompt:
    @pytest.mark.asyncio
    async def test_end_user_instructions_stay_out_of_the_system_prompt(
        self, unique_ai: "UniqueAI"
    ) -> None:
        prompt = await unique_ai._render_system_prompt()

        assert PROJECT not in prompt
        assert "Additional instructions provided by the user" not in prompt
        assert prompt == f"{ADMIN}\n\n{PRECEDENCE_LINE}"

    @pytest.mark.asyncio
    async def test_the_precedence_line_reaches_a_space_with_its_own_template(
        self, unique_ai: "UniqueAI"
    ) -> None:
        unique_ai._config.agent.prompt_config.system_prompt_template = (
            "# Bank rules\n{{ custom_instructions }}\n## Tool use policy"
        )

        prompt = await unique_ai._render_system_prompt()

        assert prompt == (
            f"# Bank rules\n{ADMIN}\n\n{PRECEDENCE_LINE}\n## Tool use policy"
        )

    @pytest.mark.asyncio
    async def test_a_template_without_custom_instructions_still_gets_the_line_once(
        self, unique_ai: "UniqueAI"
    ) -> None:
        unique_ai._config.agent.prompt_config.system_prompt_template = "# Bank rules"

        prompt = await unique_ai._render_system_prompt()

        assert prompt == f"# Bank rules\n\n{PRECEDENCE_LINE}"
        assert prompt.count(PRECEDENCE_LINE) == 1

    @pytest.mark.asyncio
    async def test_without_end_user_instructions_the_prompt_is_unchanged(
        self, unique_ai: "UniqueAI"
    ) -> None:
        unique_ai._config.space.user_space_instructions = ""

        assert await unique_ai._render_system_prompt() == ADMIN

    @pytest.mark.asyncio
    async def test_end_user_instructions_without_admin_text_still_get_the_line(
        self, unique_ai: "UniqueAI"
    ) -> None:
        unique_ai._config.space.custom_instructions = ""

        assert await unique_ai._render_system_prompt() == PRECEDENCE_LINE

    def test_default_template_labels_the_admin_text_as_the_administrators(
        self,
    ) -> None:
        template = sandboxed_template(UniqueAIPromptConfig().system_prompt_template)

        prompt = template.render(
            custom_instructions=ADMIN, model_info={}, tool_descriptions=[]
        )

        assert "instructions from the user" not in prompt
        assert "space administrator" in prompt


@pytest.mark.ai
class TestMessages:
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("user_space_type", "source"),
        [
            ("PROJECT", "project"),
            ("CUSTOMIZED", "customised space"),
            (None, "user space"),
        ],
    )
    async def test_end_user_instructions_follow_the_system_prompt_as_a_user_message(
        self, unique_ai: "UniqueAI", user_space_type: str | None, source: str
    ) -> None:
        unique_ai._config.space.user_space_type = user_space_type
        _with_history(unique_ai, "earlier question", "earlier answer")

        messages = (await unique_ai._compose_message_plan_execution()).root

        assert [m.role.value for m in messages] == [
            "system",
            "user",
            "user",
            "assistant",
            "user",
        ]
        assert PROJECT not in _text(messages[0])
        assert _text(messages[1]) == (
            f'<project_instructions source="{source}">\n{PROJECT}\n'
            "</project_instructions>"
        )
        assert _text(messages[2]) == "earlier question"
        assert _text(messages[-1]) == "Summarise the report."

    @pytest.mark.asyncio
    async def test_the_token_reducer_counts_the_instructions_with_the_system_prompt(
        self, unique_ai: "UniqueAI"
    ) -> None:
        _with_history(unique_ai)
        counted: list[str] = []
        reduce = unique_ai._history_manager.get_history_for_model_call

        async def recording(
            original: str, user: str, system: str, remove: object
        ) -> LanguageModelMessages:
            counted.append(system)
            return await reduce(original, user, system, remove)

        unique_ai._history_manager.get_history_for_model_call = recording  # type: ignore[method-assign]

        messages = (await unique_ai._compose_message_plan_execution()).root

        assert PROJECT in counted[0]
        assert PROJECT not in _text(messages[0])
        assert _text(messages[0]) == f"{ADMIN}\n\n{PRECEDENCE_LINE}"

    @pytest.mark.asyncio
    async def test_without_end_user_instructions_no_message_is_added(
        self, unique_ai: "UniqueAI"
    ) -> None:
        unique_ai._config.space.user_space_instructions = None
        _with_history(unique_ai)

        messages = (await unique_ai._compose_message_plan_execution()).root

        assert [m.role.value for m in messages] == ["system", "user"]

    @pytest.mark.asyncio
    async def test_tool_reminders_still_land_on_the_current_message(
        self, unique_ai: "UniqueAI"
    ) -> None:
        reminder = MagicMock()
        reminder.tool_system_reminder_for_user_prompt = (
            "<system-reminder>cite sources</system-reminder>"
        )
        unique_ai._tool_manager.get_tool_prompts = MagicMock(return_value=[reminder])
        _with_history(unique_ai)

        messages = (await unique_ai._compose_message_plan_execution()).root

        assert "cite sources" not in _text(messages[1])
        assert "cite sources" in _text(messages[-1])

    @pytest.mark.asyncio
    async def test_the_prefix_is_byte_identical_from_turn_to_turn(
        self, unique_ai: "UniqueAI"
    ) -> None:
        _with_history(unique_ai)
        first = (await unique_ai._compose_message_plan_execution()).root

        _with_history(unique_ai, "Summarise the report.", "Here is the summary.")
        second = (await unique_ai._compose_message_plan_execution()).root

        assert [m.model_dump() for m in first[:2]] == [
            m.model_dump() for m in second[:2]
        ]
