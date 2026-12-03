from unittest.mock import AsyncMock, MagicMock

import pytest
from unique_chat_history_search import ChatHistorySearchConfig, ChatHistorySearchTool
from unique_toolkit.agentic.tools.tool_manager import ToolManagerConfig

from unique_orchestrator import unique_ai_builder
from unique_orchestrator.config import ChatHistorySearchToolConfig, UniqueAIConfig
from unique_orchestrator.unique_ai_builder import (
    _build_completions,
    _build_responses,
    _CommonComponents,
    _configure_chat_history_search_tool,
)


def _make_common_components() -> _CommonComponents:
    return _CommonComponents(
        chat_service=MagicMock(),
        content_service=MagicMock(),
        llm_service=MagicMock(),
        uploaded_documents=[],
        uploaded_images=[],
        thinking_manager=MagicMock(),
        reference_manager=MagicMock(),
        evaluation_manager=MagicMock(),
        postprocessor_manager=MagicMock(),
        message_step_logger=MagicMock(),
        response_watcher=MagicMock(),
        tool_progress_reporter=MagicMock(),
        tool_manager_config=ToolManagerConfig(tools=[]),
        mcp_manager=MagicMock(),
        a2a_manager=MagicMock(),
        mcp_servers=[],
        user_memory_text="",
        project_memory_text=None,
        chat_title_generator=None,
    )


def _make_event(project_id: str | None) -> MagicMock:
    event = MagicMock()
    event.user_id = "user_1"
    event.company_id = "company_1"
    event.payload.chat_id = "chat_1"
    event.payload.project_id = project_id
    event.payload.tool_choices = []
    return event


def _tool_names(common: _CommonComponents) -> list[str]:
    return [tool.name for tool in common.tool_manager_config.tools]


class TestConfigureChatHistorySearchTool:
    def _run(
        self,
        project_id: str | None,
        config: ChatHistorySearchToolConfig | None = None,
    ) -> tuple[_CommonComponents, MagicMock]:
        common = _make_common_components()
        event = _make_event(project_id)
        _configure_chat_history_search_tool(
            event=event,
            logger=MagicMock(),
            common_components=common,
            config=config or ChatHistorySearchToolConfig(),
        )
        return common, event

    @pytest.mark.ai
    def test_added_in_a_project_chat(self) -> None:
        """
        Purpose: A project chat event gets the ChatHistorySearch tool.
        Why this matters: the tool is injected, not configured in the space, so
        this is the only way it reaches the agent.
        Setup summary: Event with a project_id; default config.
        """
        common, _ = self._run("custom_space_1")
        assert _tool_names(common) == [ChatHistorySearchTool.name]

    @pytest.mark.ai
    @pytest.mark.parametrize("project_id", [None, ""])
    def test_not_added_outside_a_project(self, project_id: str | None) -> None:
        """
        Purpose: Chats outside a project don't get the tool.
        Why this matters: the tool has nothing to search without a project and
        would only fail when called.
        Setup summary: Event without a project_id, or with an empty one.
        """
        common, _ = self._run(project_id)
        assert _tool_names(common) == []

    @pytest.mark.ai
    def test_not_added_when_disabled(self) -> None:
        """
        Purpose: `enabled=False` turns the injection off.
        Why this matters: a space must be able to opt out.
        Setup summary: Event with a project_id; config with enabled=False.
        """
        common, _ = self._run(
            "custom_space_1", ChatHistorySearchToolConfig(enabled=False)
        )
        assert _tool_names(common) == []

    @pytest.mark.ai
    def test_uses_the_configured_tool_config(self) -> None:
        """
        Purpose: The tool is built with the space's ChatHistorySearch settings.
        Why this matters: settings such as the chat link template must reach
        the tool.
        Setup summary: Config with a custom chat_url_template.
        """
        tool_config = ChatHistorySearchConfig(
            chat_url_template="https://example.test/chat/{chat_id}"
        )
        common, _ = self._run(
            "custom_space_1", ChatHistorySearchToolConfig(tool_config=tool_config)
        )
        [build_config] = common.tool_manager_config.tools
        assert build_config.configuration == tool_config

    @pytest.mark.ai
    def test_not_forced_and_tool_choices_untouched(self) -> None:
        """
        Purpose: The tool is offered, never forced or added to tool choices.
        Why this matters: the model decides when earlier chats are relevant,
        and a user's explicit tool choice still applies.
        Setup summary: Event with a project_id and no tool choices.
        """
        _, event = self._run("custom_space_1")
        assert event.payload.tool_choices == []


def _patch_builder(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """Stub everything the build paths construct after configuring tools."""
    tool_manager_cls = MagicMock()
    for name in ("ToolManager", "ResponsesApiToolManager"):
        monkeypatch.setattr(unique_ai_builder, name, tool_manager_cls)
    for name in (
        "build_history_manager",
        "_add_sub_agents_postprocessor",
        "_add_sub_agents_evaluation",
        "UniqueAI",
        "get_async_openai_client",
    ):
        monkeypatch.setattr(unique_ai_builder, name, MagicMock())
    monkeypatch.setattr(
        unique_ai_builder.OpenAIBuiltInToolManager,
        "build_manager",
        AsyncMock(return_value=MagicMock()),
    )
    return tool_manager_cls


class TestBuildPathsInjectChatHistorySearch:
    @pytest.mark.ai
    @pytest.mark.parametrize("build", [_build_completions, _build_responses])
    @pytest.mark.parametrize(
        ("project_id", "expected"), [("custom_space_1", True), (None, False)]
    )
    async def test_both_build_paths(
        self,
        monkeypatch: pytest.MonkeyPatch,
        build,
        project_id: str | None,
        expected: bool,
    ) -> None:
        """
        Purpose: Both the completions and the Responses API path inject the
        tool in project chats, and only there.
        Why this matters: a space can run on either path.
        Setup summary: Stub the managers each path builds; run the path with
        and without a project_id; inspect the tool manager config.
        """
        _patch_builder(monkeypatch)
        common = _make_common_components()
        event = _make_event(project_id)
        event.payload.additional_parameters = None

        await build(
            event=event,
            logger=MagicMock(),
            config=UniqueAIConfig(),
            common_components=common,
            debug_info_manager=MagicMock(),
        )

        assert (ChatHistorySearchTool.name in _tool_names(common)) is expected


@pytest.mark.ai
def test_settings_live_under_services_not_experimental() -> None:
    """
    Purpose: The tool's settings sit at agent.services.chat_history_search_config.
    Why this matters: space configs store this path; the tool is not an
    experimental feature, so it must not live under agent.experimental.
    Setup summary: Validate a space config that turns the tool off by that path.
    """
    config = UniqueAIConfig.model_validate(
        {"agent": {"services": {"chat_history_search_config": {"enabled": False}}}}
    )

    assert config.agent.services.chat_history_search_config.enabled is False
    assert (
        "chat_history_search_config" not in type(config.agent.experimental).model_fields
    )
