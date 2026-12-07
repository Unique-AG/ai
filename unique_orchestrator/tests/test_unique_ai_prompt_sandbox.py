"""Configurable prompt templates are validated at config load and rendered in a sandbox."""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock

import pytest
from jinja2.exceptions import SecurityError
from pydantic import ValidationError

from unique_orchestrator.config import UniqueAIConfig, UniqueAIPromptConfig

if TYPE_CHECKING:
    from unique_orchestrator.unique_ai import UniqueAI

SSTI_PAYLOAD = "{{ namespace.__init__.__globals__.os.popen('id').read() }}"
MALFORMED_TEMPLATE = "{{ unclosed"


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
    event.payload.user_message.text = "query"
    event.payload.skill_choices = []

    config = MagicMock()
    config.agent.prompt_config.user_metadata = []
    config.agent.experimental.sub_agents_config.referencing_config = None
    config.agent.experimental.open_file_tool_config.enabled = False
    config.space.custom_instructions = "be nice"
    config.space.user_space_instructions = ""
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


@pytest.mark.ai
class TestPromptConfigValidation:
    def test_default_prompt_config_is_valid(self) -> None:
        config = UniqueAIPromptConfig()
        assert config.system_prompt_template
        assert config.user_message_prompt_template

    @pytest.mark.parametrize(
        "field_name",
        ["system_prompt_template", "user_message_prompt_template"],
    )
    @pytest.mark.parametrize(
        "invalid_template",
        [SSTI_PAYLOAD, "{{ self._TemplateReference__context }}", MALFORMED_TEMPLATE],
    )
    def test_prompt_config_rejects_invalid_or_unsafe_templates(
        self, field_name: str, invalid_template: str
    ) -> None:
        secret_marker = "CID_SECRET_PROMPT_CONTENT"
        raw_template = f"{secret_marker} {invalid_template}"
        with pytest.raises(
            ValidationError, match="Invalid prompt template"
        ) as exc_info:
            UniqueAIPromptConfig(**{field_name: raw_template})

        error_text = str(exc_info.value)
        assert secret_marker not in error_text
        assert f"<redacted prompt {len(raw_template)} chars>" in error_text

        with pytest.raises(
            ValidationError, match="Invalid prompt template"
        ) as outer_exc_info:
            UniqueAIConfig(agent={"promptConfig": {field_name: raw_template}})

        assert secret_marker not in str(outer_exc_info.value)


@pytest.mark.ai
class TestPromptTemplatesAreSandboxed:
    @pytest.mark.asyncio
    async def test_system_prompt_rejects_ssti_payload(
        self, unique_ai: "UniqueAI"
    ) -> None:
        unique_ai._config.agent.prompt_config.system_prompt_template = SSTI_PAYLOAD

        with pytest.raises(SecurityError):
            await unique_ai._render_system_prompt()

    @pytest.mark.asyncio
    async def test_user_prompt_rejects_ssti_payload(
        self, unique_ai: "UniqueAI"
    ) -> None:
        unique_ai._config.agent.prompt_config.user_message_prompt_template = (
            SSTI_PAYLOAD
        )

        with pytest.raises(SecurityError):
            await unique_ai._render_user_prompt()

    @pytest.mark.asyncio
    async def test_system_prompt_renders_context_variables(
        self, unique_ai: "UniqueAI"
    ) -> None:
        unique_ai._config.agent.prompt_config.system_prompt_template = (
            "{{ project_name }}: {{ custom_instructions }}"
        )

        assert await unique_ai._render_system_prompt() == "Unique: be nice"

    @pytest.mark.asyncio
    async def test_system_prompt_appends_project_memory_after_the_template(
        self, unique_ai: "UniqueAI"
    ) -> None:
        from unique_toolkit.language_model.default_language_model import (
            DEFAULT_LANGUAGE_MODEL,
        )
        from unique_toolkit.language_model.infos import LanguageModelInfo

        from unique_orchestrator.project_memory import ProjectMemoryConfig

        unique_ai._config.agent.prompt_config.system_prompt_template = (
            "{{ project_name }}: {{ custom_instructions }}"
        )
        unique_ai._config.space.language_model = LanguageModelInfo.from_name(
            DEFAULT_LANGUAGE_MODEL
        )
        unique_ai._config.agent.services.project_memory_config = ProjectMemoryConfig()
        unique_ai._project_memory_text = "## Decisions\n- Ship in two waves."

        prompt = await unique_ai._render_system_prompt()

        assert prompt.startswith("Unique: be nice\n\n# What I know about this project")
        assert prompt.endswith(
            "<project_memory>\n## Decisions\n- Ship in two waves.\n</project_memory>"
        )

    @pytest.mark.asyncio
    async def test_system_prompt_without_project_memory_is_unchanged(
        self, unique_ai: "UniqueAI"
    ) -> None:
        unique_ai._config.agent.prompt_config.system_prompt_template = (
            "{{ project_name }}: {{ custom_instructions }}"
        )

        assert await unique_ai._render_system_prompt() == "Unique: be nice"

    @pytest.mark.asyncio
    async def test_system_prompt_has_no_project_memory_outside_a_project(
        self, unique_ai: "UniqueAI"
    ) -> None:
        unique_ai._config.agent.prompt_config.system_prompt_template = (
            "{{ project_name }}: {{ custom_instructions }}"
        )
        unique_ai._event.payload.project_id = None
        unique_ai._project_memory_text = "## Decisions\n- Ship in two waves."

        assert await unique_ai._render_system_prompt() == "Unique: be nice"

    @pytest.mark.asyncio
    async def test_user_prompt_renders_query(self, unique_ai: "UniqueAI") -> None:
        unique_ai._config.agent.prompt_config.user_message_prompt_template = (
            "Q: {{ query }}"
        )
        unique_ai._event.payload.project_id = None

        assert await unique_ai._render_user_prompt() == "Q: query"

    @pytest.mark.asyncio
    async def test_user_prompt_adds_the_project_context(
        self, unique_ai: "UniqueAI"
    ) -> None:
        from unique_toolkit.app.schemas import UploadedFileInfo

        unique_ai._config.agent.prompt_config.user_message_prompt_template = (
            "Q: {{ query }}"
        )
        unique_ai._event.payload.project_id = "custom_space_project"
        unique_ai._event.payload.additional_parameters.project_uploads = [
            UploadedFileInfo(id="cont_brief", title="brief.pdf")
        ]
        _register_internal_search(unique_ai, chat_only=False)

        assert await unique_ai._render_user_prompt() == (
            "Q: query\n\n"
            "This project's context:\n"
            f"{_KNOWLEDGE_BASE_LINE}\n"
            "- Files uploaded to this project (in addition to the Knowledge base; "
            "also searchable with InternalSearch):\n"
            "  - brief.pdf (cont_brief)"
        )

    @pytest.mark.asyncio
    async def test_user_prompt_claims_no_search_when_search_is_chat_only(
        self, unique_ai: "UniqueAI"
    ) -> None:
        from unique_toolkit.app.schemas import UploadedFileInfo

        unique_ai._config.agent.prompt_config.user_message_prompt_template = (
            "Q: {{ query }}"
        )
        unique_ai._event.payload.project_id = "custom_space_project"
        unique_ai._event.payload.additional_parameters.project_uploads = [
            UploadedFileInfo(id="cont_brief", title="brief.pdf")
        ]
        _register_internal_search(unique_ai, chat_only=True)

        assert await unique_ai._render_user_prompt() == (
            "Q: query\n\n"
            "This project's context:\n"
            "- Files uploaded to this project:\n"
            "  - brief.pdf (cont_brief)"
        )

    @pytest.mark.asyncio
    async def test_user_prompt_has_no_project_context_outside_a_project(
        self, unique_ai: "UniqueAI"
    ) -> None:
        from unique_toolkit.app.schemas import UploadedFileInfo

        unique_ai._config.agent.prompt_config.user_message_prompt_template = (
            "Q: {{ query }}"
        )
        unique_ai._event.payload.project_id = None
        unique_ai._event.payload.additional_parameters.project_uploads = [
            UploadedFileInfo(id="cont_brief", title="brief.pdf")
        ]
        _register_internal_search(unique_ai, chat_only=False)

        assert await unique_ai._render_user_prompt() == "Q: query"

    @pytest.mark.asyncio
    async def test_user_prompt_makes_no_upload_claim_without_additional_parameters(
        self, unique_ai: "UniqueAI"
    ) -> None:
        unique_ai._config.agent.prompt_config.user_message_prompt_template = (
            "Q: {{ query }}"
        )
        unique_ai._event.payload.project_id = "custom_space_project"
        unique_ai._event.payload.additional_parameters = None
        _register_internal_search(unique_ai, chat_only=False)

        assert await unique_ai._render_user_prompt() == (
            f"Q: query\n\nThis project's context:\n{_KNOWLEDGE_BASE_LINE}"
        )


_KNOWLEDGE_BASE_LINE = (
    "- Knowledge base: the space's and project's knowledge base. "
    "Search it with the InternalSearch tool; its files cannot be listed."
)


def _register_internal_search(unique_ai: "UniqueAI", *, chat_only: bool) -> None:
    from unique_internal_search.service import InternalSearchTool

    tool = MagicMock(spec=InternalSearchTool)
    tool.is_chat_only = AsyncMock(return_value=chat_only)
    unique_ai._tool_manager.get_tool_by_name.return_value = tool
