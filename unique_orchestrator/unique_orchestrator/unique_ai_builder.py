import asyncio
from collections.abc import Callable, Sequence
from logging import Logger
from typing import Any, NamedTuple, cast

from openai import AsyncOpenAI
from openai.types.responses import ResponseIncludable
from typing_extensions import override
from unique_chat_history_search import ChatHistorySearchTool
from unique_follow_up_questions.follow_up_postprocessor import (
    FollowUpPostprocessor,
)
from unique_internal_search.uploaded_search.service import (
    UploadedSearchTool,
)
from unique_stock_ticker.stock_ticker_postprocessor import (
    StockTickerPostprocessor,
)
from unique_toolkit import LanguageModelService, get_async_openai_client
from unique_toolkit.agentic.chat_title import ChatTitleGenerator
from unique_toolkit.agentic.debug_info_manager.debug_info_manager import (
    DebugInfoManager,
)
from unique_toolkit.agentic.evaluation.evaluation_manager import (
    Evaluation,
    EvaluationManager,
)
from unique_toolkit.agentic.evaluation.hallucination.hallucination_evaluation import (
    HallucinationEvaluation,
)
from unique_toolkit.agentic.evaluation.schemas import EvaluationMetricName
from unique_toolkit.agentic.history_manager.history_manager import HistoryManager
from unique_toolkit.agentic.history_manager.utils import (
    get_selected_uploaded_content_ids,
)
from unique_toolkit.agentic.message_log_manager.service import MessageStepLogger
from unique_toolkit.agentic.postprocessor.postprocessor_manager import (
    PostprocessorManager,
)
from unique_toolkit.agentic.reference_manager.reference_manager import ReferenceManager
from unique_toolkit.agentic.thinking_manager.thinking_manager import (
    ThinkingManager,
    ThinkingManagerConfig,
)
from unique_toolkit.agentic.tools.a2a import (
    A2AManager,
    ExtendedSubAgentToolConfig,
    SubAgentDisplaySpec,
    SubAgentEvaluationService,
    SubAgentEvaluationSpec,
    SubAgentReferencesPostprocessor,
    SubAgentResponsesDisplayPostprocessor,
    SubAgentResponsesPostprocessorConfig,
    SubAgentResponseWatcher,
)
from unique_toolkit.agentic.tools.config import ToolBuildConfig
from unique_toolkit.agentic.tools.mcp.manager import MCPManager
from unique_toolkit.agentic.tools.openai_builtin.base import OpenAIBuiltInToolName
from unique_toolkit.agentic.tools.openai_builtin.code_interpreter import (
    DisplayCodeInterpreterFilesPostProcessor,
    ShowExecutedCodePostprocessor,
)
from unique_toolkit.agentic.tools.openai_builtin.code_interpreter.config import (
    CodeInterpreterExtendedConfig,
)
from unique_toolkit.agentic.tools.tool_manager import (
    OpenAIBuiltInToolManager,
    ResponsesApiToolManager,
    ToolManager,
    ToolManagerConfig,
)
from unique_toolkit.agentic.tools.tool_progress_reporter import ToolProgressReporter
from unique_toolkit.app.schemas import ChatEvent, McpServer
from unique_toolkit.app.unique_settings import UniqueSettings
from unique_toolkit.chat.service import ChatService
from unique_toolkit.content import Content
from unique_toolkit.content.service import ContentService
from unique_toolkit.experimental.integrations.openai.streaming.event_routing import (
    ResponsesCompleteWithReferences,
)
from unique_toolkit.language_model.infos import LanguageModelInfo, ModelCapabilities
from unique_toolkit.protocols.support import ResponsesSupportCompleteWithReferences
from unique_user_memory.user_memory import load_user_memory, profile_body
from unique_user_memory.user_memory_message_log import UserMemoryMessageLogger
from unique_user_memory.user_memory_postprocessor import UserMemoryPostprocessor

from unique_orchestrator._builders import (
    build_loop_iteration_runner,
    build_responses_loop_iteration_runner,
)
from unique_orchestrator._builders.history_manager import build_history_manager
from unique_orchestrator._builders.open_file_setup import (
    configure_file_payload,
    handle_uploaded_file_tool_choices,
)
from unique_orchestrator._builders.skill_setup import (
    configure_skill_tool,
    normalize_available_skills_for_tool,
)
from unique_orchestrator.config import (
    ChatHistorySearchToolConfig,
    SwitchableLanguageModelConfig,
    UniqueAIConfig,
    UploadedSearchToolConfig,
)
from unique_orchestrator.project_memory import (
    ProjectMemoryLoad,
    load_project_memory,
)
from unique_orchestrator.unique_ai import UniqueAI
from unique_orchestrator.utils import filter_uploaded_documents_by_selection


def _configure_follow_up_questions(
    *,
    config: UniqueAIConfig,
    event: ChatEvent,
    logger: Logger,
    history_manager: HistoryManager,
    postprocessor_manager: PostprocessorManager,
) -> None:
    follow_up_config = config.agent.services.follow_up_questions_config
    if follow_up_config and follow_up_config.number_of_questions > 0:
        postprocessor_manager.set_last_postprocessor(
            FollowUpPostprocessor(
                logger=logger,
                config=follow_up_config,
                event=event,
                historyManager=history_manager,
                llm_service=LanguageModelService.from_event(event),
            )
        )


class ResponsesStreamingHandler(ResponsesSupportCompleteWithReferences):
    """Streaming handler for Responses API runs."""

    _INCLUDE: list[ResponseIncludable] = ["code_interpreter_call.outputs"]

    def __init__(
        self,
        inner: ResponsesSupportCompleteWithReferences,
    ) -> None:
        self._inner: ResponsesSupportCompleteWithReferences = inner

    @override
    def complete_with_references(self, *args: Any, **kwargs: Any) -> Any:
        kwargs["include"] = self._INCLUDE
        return self._inner.complete_with_references(*args, **kwargs)

    @override
    async def complete_with_references_async(self, *args: Any, **kwargs: Any) -> Any:
        kwargs["include"] = self._INCLUDE
        return await self._inner.complete_with_references_async(*args, **kwargs)


class _ChatServiceResponsesStreaming(ResponsesSupportCompleteWithReferences):
    def __init__(self, chat_service: ChatService) -> None:
        self._chat_service: ChatService = chat_service

    @override
    def complete_with_references(self, *args: Any, **kwargs: Any) -> Any:
        return self._chat_service.complete_responses_with_references(*args, **kwargs)

    @override
    async def complete_with_references_async(self, *args: Any, **kwargs: Any) -> Any:
        return await self._chat_service.complete_responses_with_references_async(
            *args, **kwargs
        )


class EvaluationBuildContext(NamedTuple):
    """Turn components an evaluation factory may wire into its evaluation."""

    chat_service: ChatService
    reference_manager: ReferenceManager


EvaluationFactory = Callable[[EvaluationBuildContext], Evaluation]
"""Builds one evaluation per turn.

The evaluation runs like the built-in ones: only on turns where a tool that ran
lists its name. One named ``EvaluationMetricName.HALLUCINATION`` replaces the
built-in hallucination check, which is then not created.
"""


async def build_unique_ai(
    event: ChatEvent,
    logger: Logger,
    config: UniqueAIConfig,
    debug_info_manager: DebugInfoManager,
    enable_chat_title_generation: bool = False,
    *,
    evaluation_factories: Sequence[EvaluationFactory] = (),
) -> UniqueAI:
    config = _apply_model_choice_override(event=event, logger=logger, config=config)
    _record_language_model_debug_info(
        debug_info_manager=debug_info_manager,
        config=config,
    )
    common_components = await _build_common(
        event,
        logger,
        config,
        enable_chat_title_generation=enable_chat_title_generation,
        evaluation_factories=evaluation_factories,
    )

    if (
        config.agent.experimental.responses_api_config.use_responses_api
        or config.agent.experimental.use_responses_api
    ):
        return await _build_responses(
            event=event,
            logger=logger,
            config=config,
            debug_info_manager=debug_info_manager,
            common_components=common_components,
        )
    else:
        return await _build_completions(
            event=event,
            logger=logger,
            config=config,
            debug_info_manager=debug_info_manager,
            common_components=common_components,
        )


class _CommonComponents(NamedTuple):
    chat_service: ChatService
    content_service: ContentService
    llm_service: LanguageModelService
    uploaded_documents: list[Content]
    uploaded_images: list[Content]
    thinking_manager: ThinkingManager
    reference_manager: ReferenceManager
    evaluation_manager: EvaluationManager
    postprocessor_manager: PostprocessorManager
    message_step_logger: MessageStepLogger
    response_watcher: SubAgentResponseWatcher
    # Tool Manager Components
    tool_progress_reporter: ToolProgressReporter
    tool_manager_config: ToolManagerConfig
    mcp_manager: MCPManager
    a2a_manager: A2AManager
    mcp_servers: list[McpServer]
    user_memory_text: str
    project_memory: ProjectMemoryLoad | None
    chat_title_generator: ChatTitleGenerator | None


def _apply_model_choice_override(
    *,
    event: ChatEvent,
    logger: Logger,
    config: UniqueAIConfig,
) -> UniqueAIConfig:
    if (
        not config.space.allow_model_switching
        or not event.payload.has_model_choice_override
    ):
        return config

    selected_model = event.payload.model_choice
    if (
        config.space.switchable_language_models
        and not _is_switchable_language_model_choice(
            selected_model=selected_model,
            switchable_language_models=config.space.switchable_language_models,
        )
    ):
        raise ValueError(
            f"User model choice {selected_model.display_name!r} is not "
            "allowed for this space."
        )

    config_data = config.model_dump()
    config_data["space"]["language_model"] = selected_model

    switchable_entry = _find_switchable_language_model_entry(
        selected_model=selected_model,
        switchable_language_models=config.space.switchable_language_models,
    )
    if switchable_entry is not None and switchable_entry.temperature is not None:
        config_data.setdefault("agent", {})
        config_data["agent"].setdefault("experimental", {})
        config_data["agent"]["experimental"]["temperature"] = (
            switchable_entry.temperature
        )

    if switchable_entry is not None and switchable_entry.additional_llm_options:
        config_data.setdefault("agent", {})
        config_data["agent"].setdefault("experimental", {})
        experimental = config_data["agent"]["experimental"]
        experimental["additional_llm_options"] = {
            **experimental.get("additional_llm_options", {}),
            **switchable_entry.additional_llm_options,
        }

    validated_config = UniqueAIConfig.model_validate(config_data)

    logger.info(
        "Using user model choice %s.",
        selected_model.display_name,
    )

    return validated_config


def _record_language_model_debug_info(
    *,
    debug_info_manager: DebugInfoManager,
    config: UniqueAIConfig,
) -> None:
    debug_info_manager.add(
        "language_model",
        config.space.language_model.model_dump(
            mode="json",
            include={"name", "provider", "family"},
        ),
    )


def _find_switchable_language_model_entry(
    *,
    selected_model: LanguageModelInfo,
    switchable_language_models: list[SwitchableLanguageModelConfig],
) -> SwitchableLanguageModelConfig | None:
    for switchable_model in switchable_language_models:
        if selected_model == switchable_model.language_model:
            return switchable_model
    return None


def _is_switchable_language_model_choice(
    *,
    selected_model: LanguageModelInfo,
    switchable_language_models: list[SwitchableLanguageModelConfig],
) -> bool:
    return any(
        selected_model == switchable_model.language_model
        for switchable_model in switchable_language_models
    )


async def _load_user_memory(
    *,
    event: ChatEvent,
    config: UniqueAIConfig,
    logger: Logger,
    message_step_logger: MessageStepLogger,
    postprocessor_manager: PostprocessorManager,
) -> str:
    """Load the user memory for the system prompt and register its postprocessor."""
    user_memory_text = ""
    if config.space.allow_user_memory:
        user_memory_config = config.agent.services.user_memory_config
        # The postprocessor consolidates memory with the orchestrator model or the
        # configured one depending on this flag. Token capping at load time must use
        # the same model so the loaded baseline matches what consolidation expects;
        # otherwise a mismatched tokenizer can truncate memory.md differently.
        memory_language_model = (
            config.space.language_model
            if user_memory_config.use_orchestrator_language_model
            else user_memory_config.language_model
        )
        memory_message_step_logger = UserMemoryMessageLogger(
            message_step_logger,
            logger=logger,
        )
        await memory_message_step_logger.log_loading_start()
        user_memory_state = None
        load_succeeded = False
        try:
            user_memory_state = await load_user_memory(
                event=event,
                config=user_memory_config,
                language_model=memory_language_model,
                logger=logger,
            )
            load_succeeded = True
        except Exception as exc:
            # Soft-fail like a None return: keep the turn running without
            # memory, but always close the RUNNING loading Step first.
            logger.warning(
                "[user-memory] load raised - running without memory: [%s] %s",
                type(exc).__name__,
                exc,
            )
        finally:
            if not load_succeeded:
                await memory_message_step_logger.log_loading_failed()

        if load_succeeded and user_memory_state is not None:
            await memory_message_step_logger.log_loading_complete(
                with_settings_entry=True
            )
            # The postprocessor keeps the full file (it needs the frontmatter to
            # carry turn_count forward); the prompt only gets the Markdown body.
            user_memory_text = profile_body(user_memory_state.text)
            postprocessor_manager.add_postprocessor(
                UserMemoryPostprocessor(
                    config=user_memory_config,
                    language_model=memory_language_model,
                    event=event,
                    state=user_memory_state,
                    logger=logger,
                    message_step_logger=memory_message_step_logger,
                )
            )
        elif load_succeeded:
            await memory_message_step_logger.log_loading_complete(
                with_settings_entry=False
            )
    return user_memory_text


async def _build_common(
    event: ChatEvent,
    logger: Logger,
    config: UniqueAIConfig,
    *,
    enable_chat_title_generation: bool = False,
    evaluation_factories: Sequence[EvaluationFactory] = (),
) -> _CommonComponents:
    chat_service = ChatService(event)
    message_step_logger = MessageStepLogger(chat_service)

    llm_service = LanguageModelService.from_event(event)

    content_service = ContentService.from_event(event)

    (
        uploaded_images,
        uploaded_documents,
    ) = await chat_service.download_chat_images_and_documents_async()

    uploaded_documents = filter_uploaded_documents_by_selection(
        documents=uploaded_documents,
        additional_parameters=event.payload.additional_parameters,
        company_id=event.company_id,
    )

    uploaded_images = filter_uploaded_documents_by_selection(
        documents=uploaded_images,
        additional_parameters=event.payload.additional_parameters,
        company_id=event.company_id,
    )

    response_watcher = SubAgentResponseWatcher()

    tool_progress_reporter = ToolProgressReporter(
        chat_service=chat_service,
        config=config.agent.services.tool_progress_reporter_config,
    )
    thinking_manager_config = ThinkingManagerConfig(
        thinking_steps_display=config.agent.experimental.thinking_steps_display
    )
    thinking_manager = ThinkingManager(
        logger=logger,
        config=thinking_manager_config,
        tool_progress_reporter=tool_progress_reporter,
        chat_service=chat_service,
    )

    reference_manager = ReferenceManager()

    evaluation_build_context = EvaluationBuildContext(
        chat_service=chat_service,
        reference_manager=reference_manager,
    )
    supplied_evaluations = [
        build_evaluation(evaluation_build_context)
        for build_evaluation in evaluation_factories
    ]
    supplied_names = {evaluation.get_name() for evaluation in supplied_evaluations}

    evaluation_manager = EvaluationManager(logger=logger, chat_service=chat_service)
    if (
        config.agent.services.evaluation_config
        and EvaluationMetricName.HALLUCINATION not in supplied_names
    ):
        evaluation_manager.add_evaluation(
            HallucinationEvaluation(
                config.agent.services.evaluation_config.hallucination_config,
                event,
                reference_manager,
            )
        )
    for evaluation in supplied_evaluations:
        evaluation_manager.add_evaluation(evaluation)

    mcp_manager = MCPManager(
        mcp_servers=event.payload.mcp_servers,
        event=event,
        tool_progress_reporter=tool_progress_reporter,
        chat_service=chat_service,
        language_model_service=llm_service,
    )
    a2a_manager = A2AManager(
        logger=logger,
        tool_progress_reporter=tool_progress_reporter,
        response_watcher=response_watcher,
        chat_service=chat_service,
        language_model_service=llm_service,
    )

    tool_manager_config = ToolManagerConfig(
        tools=config.space.tools,
        max_tool_calls=config.agent.experimental.loop_configuration.max_tool_calls_per_iteration,
    )

    postprocessor_manager = PostprocessorManager(
        logger=logger,
        chat_service=chat_service,
    )

    if config.agent.services.stock_ticker_config is not None:
        postprocessor_manager.add_postprocessor(
            StockTickerPostprocessor(
                config=config.agent.services.stock_ticker_config,
                event=event,
            )
        )

    # User and project memory are read concurrently.
    async with asyncio.TaskGroup() as task_group:
        user_memory = task_group.create_task(
            _load_user_memory(
                event=event,
                config=config,
                logger=logger,
                message_step_logger=message_step_logger,
                postprocessor_manager=postprocessor_manager,
            )
        )
        project_memory = (
            task_group.create_task(
                load_project_memory(
                    event=event,
                    logger=logger,
                    language_model=config.space.language_model,
                    config=config.agent.services.project_memory_config,
                )
            )
            if event.payload.project_id
            else None
        )
    user_memory_text = user_memory.result()
    project_memory_load = project_memory.result() if project_memory else None

    chat_title_generator = (
        ChatTitleGenerator(
            logger=logger,
            chat_service=chat_service,
            llm_service=llm_service,
            language_model=config.space.language_model,
        )
        if enable_chat_title_generation
        else None
    )

    return _CommonComponents(
        chat_service=chat_service,
        content_service=content_service,
        llm_service=llm_service,
        uploaded_documents=uploaded_documents,
        uploaded_images=uploaded_images,
        thinking_manager=thinking_manager,
        reference_manager=reference_manager,
        evaluation_manager=evaluation_manager,
        tool_progress_reporter=tool_progress_reporter,
        mcp_manager=mcp_manager,
        a2a_manager=a2a_manager,
        tool_manager_config=tool_manager_config,
        mcp_servers=event.payload.mcp_servers,
        user_memory_text=user_memory_text,
        project_memory=project_memory_load,
        postprocessor_manager=postprocessor_manager,
        response_watcher=response_watcher,
        message_step_logger=message_step_logger,
        chat_title_generator=chat_title_generator,
    )


def _register_code_interpreter_postprocessors(
    tools: list[ToolBuildConfig],
    postprocessor_manager: PostprocessorManager,
    client: AsyncOpenAI,
    content_service: ContentService,
    user_id: str,
    company_id: str,
    chat_id: str,
    chat_service: ChatService,
) -> None:
    """Find the first enabled Code Interpreter tool and register its postprocessors.

    When a CODE_INTERPRETER tool is present and enabled, both the executed-code
    display postprocessor and the generated-files postprocessor are unconditionally
    registered so that all Code Interpreter output is surfaced to the user.
    """
    code_interpreter_config = None
    for tool in tools:
        if tool.is_enabled and tool.name == OpenAIBuiltInToolName.CODE_INTERPRETER:
            code_interpreter_config = cast(
                CodeInterpreterExtendedConfig, tool.configuration
            )
            break

    if code_interpreter_config is None:
        return

    postprocessor_manager.add_postprocessor(
        ShowExecutedCodePostprocessor(
            config=code_interpreter_config.executed_code_display_config,
        )
    )
    postprocessor_manager.add_postprocessor(
        DisplayCodeInterpreterFilesPostProcessor(
            client=client,
            content_service=content_service,
            config=code_interpreter_config.generated_files_config,
            user_id=user_id,
            company_id=company_id,
            chat_id=chat_id,
            chat_service=chat_service,
            code_execution_fence_enabled=(
                code_interpreter_config.executed_code_display_config.enable_code_execution_fence
            ),
            html_with_fence_enabled=(
                code_interpreter_config.executed_code_display_config.enable_html_with_fence
            ),
        )
    )


async def _build_responses(
    event: ChatEvent,
    logger: Logger,
    config: UniqueAIConfig,
    common_components: _CommonComponents,
    debug_info_manager: DebugInfoManager,
) -> UniqueAI:
    client = get_async_openai_client().copy(
        default_headers={
            "x-model": config.space.language_model.name,
            "x-user-id": event.user_id,
            "x-company-id": event.company_id,
            "x-assistant-id": event.payload.assistant_id,
            "x-chat-id": event.payload.chat_id,
            "x-assistant-message-id": event.payload.assistant_message.id,
        }
    )

    postprocessor_manager = common_components.postprocessor_manager

    _register_code_interpreter_postprocessors(
        tools=config.space.tools,
        postprocessor_manager=postprocessor_manager,
        client=client,
        content_service=common_components.content_service,
        user_id=event.user_id,
        company_id=event.company_id,
        chat_id=event.payload.chat_id,
        chat_service=common_components.chat_service,
    )

    force_auto_container = (
        ModelCapabilities.AUTO_CONTAINER_ONLY
        in config.space.language_model.capabilities
    )

    force_uploaded_search = False
    if config.agent.experimental.open_file_tool_config.enabled:
        handle_uploaded_file_tool_choices(
            config,
            event,
            common_components.uploaded_documents,
            logger,
        )
    else:
        force_uploaded_search = _configure_uploaded_search_tool(
            event=event,
            logger=logger,
            common_components=common_components,
            config=config.agent.experimental.uploaded_search_tool_config,
        )
    _configure_chat_history_search_tool(
        event=event,
        logger=logger,
        common_components=common_components,
        config=config.agent.services.chat_history_search_config,
    )

    builtin_tool_manager = await OpenAIBuiltInToolManager.build_manager(
        uploaded_files=common_components.uploaded_documents
        + common_components.uploaded_images,
        content_service=common_components.content_service,
        user_id=event.user_id,
        company_id=event.company_id,
        chat_id=event.payload.chat_id,
        client=client,
        tool_configs=config.space.tools,
        force_auto_container=force_auto_container,
    )

    tool_manager = ResponsesApiToolManager(
        logger=logger,
        config=common_components.tool_manager_config,
        event=event,
        tool_progress_reporter=common_components.tool_progress_reporter,
        mcp_manager=common_components.mcp_manager,
        a2a_manager=common_components.a2a_manager,
        builtin_tool_manager=builtin_tool_manager,
        chat_service=common_components.chat_service,
        language_model_service=common_components.llm_service,
    )
    if (
        not config.agent.experimental.open_file_tool_config.enabled
        and force_uploaded_search
    ):
        tool_manager.add_forced_tool(UploadedSearchTool.name)

    agent_file_registry: list[str] = []
    if config.agent.experimental.open_file_tool_config.enabled:
        agent_file_registry = configure_file_payload(
            config,
            event,
            tool_manager,
        )

    history_manager = build_history_manager(
        event=event,
        logger=logger,
        config=config,
        reference_manager=common_components.reference_manager,
        tool_manager=tool_manager,
    )
    _configure_follow_up_questions(
        config=config,
        event=event,
        logger=logger,
        history_manager=history_manager,
        postprocessor_manager=postprocessor_manager,
    )

    await configure_skill_tool(
        config=config,
        logger=logger,
        content_service=common_components.content_service,
        tool_manager=tool_manager,
        selectable_skills=normalize_available_skills_for_tool(
            event.payload.available_skills
        ),
        user_id=event.user_id,
        company_id=event.company_id,
        space_id=event.payload.assistant_id,
        debug_info_manager=debug_info_manager,
    )

    loop_iteration_runner = build_responses_loop_iteration_runner(
        config=config,
        history_manager=history_manager,
        openai_client=client,
    )

    if config.agent.experimental.use_experimental_python_streaming:
        inner: ResponsesSupportCompleteWithReferences = ResponsesCompleteWithReferences(
            UniqueSettings.from_chat_event(event),
            additional_headers={
                "x-model": config.space.language_model.name,
                "x-user-id": event.user_id,
                "x-company-id": event.company_id,
                "x-assistant-id": event.payload.assistant_id,
                "x-chat-id": event.payload.chat_id,
                "x-assistant-message-id": event.payload.assistant_message.id,
            },
        )
    else:
        inner = _ChatServiceResponsesStreaming(common_components.chat_service)

    streaming_handler = ResponsesStreamingHandler(
        inner=inner,
    )

    _add_sub_agents_postprocessor(
        postprocessor_manager=postprocessor_manager,
        tool_manager=tool_manager,
        config=config,
        response_watcher=common_components.response_watcher,
    )
    _add_sub_agents_evaluation(
        evaluation_manager=common_components.evaluation_manager,
        tool_manager=tool_manager,
        config=config,
        event=event,
        response_watcher=common_components.response_watcher,
    )

    selected_uploaded_content_ids = (
        await get_selected_uploaded_content_ids(event)
        if config.agent.experimental.open_file_tool_config.enabled
        else None
    )

    return UniqueAI(
        event=event,
        config=config,
        logger=logger,
        chat_service=common_components.chat_service,
        content_service=common_components.content_service,
        uploaded_documents=common_components.uploaded_documents,
        tool_manager=tool_manager,
        thinking_manager=common_components.thinking_manager,
        streaming_handler=streaming_handler,
        history_manager=history_manager,
        reference_manager=common_components.reference_manager,
        evaluation_manager=common_components.evaluation_manager,
        postprocessor_manager=postprocessor_manager,
        debug_info_manager=debug_info_manager,
        message_step_logger=common_components.message_step_logger,
        mcp_servers=event.payload.mcp_servers,
        loop_iteration_runner=loop_iteration_runner,
        agent_file_registry=agent_file_registry,
        user_memory_text=common_components.user_memory_text,
        project_memory=common_components.project_memory,
        selected_uploaded_content_ids=(
            frozenset(selected_uploaded_content_ids)
            if selected_uploaded_content_ids is not None
            else None
        ),
        chat_title_generator=common_components.chat_title_generator,
    )


async def _build_completions(
    event: ChatEvent,
    logger: Logger,
    config: UniqueAIConfig,
    common_components: _CommonComponents,
    debug_info_manager: DebugInfoManager,
) -> UniqueAI:
    force_uploaded_search = _configure_uploaded_search_tool(
        event=event,
        logger=logger,
        common_components=common_components,
        config=config.agent.experimental.uploaded_search_tool_config,
    )
    _configure_chat_history_search_tool(
        event=event,
        logger=logger,
        common_components=common_components,
        config=config.agent.services.chat_history_search_config,
    )

    tool_manager = ToolManager(
        logger=logger,
        config=common_components.tool_manager_config,
        event=event,
        tool_progress_reporter=common_components.tool_progress_reporter,
        mcp_manager=common_components.mcp_manager,
        a2a_manager=common_components.a2a_manager,
        chat_service=common_components.chat_service,
        language_model_service=common_components.llm_service,
    )
    if force_uploaded_search:
        tool_manager.add_forced_tool(UploadedSearchTool.name)

    history_manager = build_history_manager(
        event=event,
        logger=logger,
        config=config,
        reference_manager=common_components.reference_manager,
        tool_manager=tool_manager,
    )
    _configure_follow_up_questions(
        config=config,
        event=event,
        logger=logger,
        history_manager=history_manager,
        postprocessor_manager=common_components.postprocessor_manager,
    )

    await configure_skill_tool(
        config=config,
        logger=logger,
        content_service=common_components.content_service,
        tool_manager=tool_manager,
        selectable_skills=normalize_available_skills_for_tool(
            event.payload.available_skills
        ),
        user_id=event.user_id,
        company_id=event.company_id,
        space_id=event.payload.assistant_id,
        debug_info_manager=debug_info_manager,
    )

    postprocessor_manager = common_components.postprocessor_manager

    _add_sub_agents_postprocessor(
        postprocessor_manager=postprocessor_manager,
        tool_manager=tool_manager,
        config=config,
        response_watcher=common_components.response_watcher,
    )
    _add_sub_agents_evaluation(
        evaluation_manager=common_components.evaluation_manager,
        tool_manager=tool_manager,
        config=config,
        event=event,
        response_watcher=common_components.response_watcher,
    )

    loop_iteration_runner = build_loop_iteration_runner(
        config=config,
        history_manager=history_manager,
        llm_service=common_components.llm_service,
        chat_service=common_components.chat_service,
    )

    return UniqueAI(
        event=event,
        config=config,
        logger=logger,
        chat_service=common_components.chat_service,
        content_service=common_components.content_service,
        uploaded_documents=common_components.uploaded_documents,
        tool_manager=tool_manager,
        thinking_manager=common_components.thinking_manager,
        history_manager=history_manager,
        reference_manager=common_components.reference_manager,
        streaming_handler=common_components.chat_service,
        evaluation_manager=common_components.evaluation_manager,
        postprocessor_manager=postprocessor_manager,
        debug_info_manager=debug_info_manager,
        mcp_servers=event.payload.mcp_servers,
        message_step_logger=common_components.message_step_logger,
        loop_iteration_runner=loop_iteration_runner,
        user_memory_text=common_components.user_memory_text,
        project_memory=common_components.project_memory,
        chat_title_generator=common_components.chat_title_generator,
    )


def _configure_uploaded_search_tool(
    event: ChatEvent,
    logger: Logger,
    common_components: _CommonComponents,
    config: UploadedSearchToolConfig,
) -> bool:
    """Add the uploaded search tool when documents are present and return whether it should be forced."""
    valid_uploaded_documents: list[Content] = []
    expired_uploaded_documents: list[Content] = []
    for doc in common_components.uploaded_documents:
        if not doc.is_ingested(default_if_unknown=True):
            continue
        if doc.is_expired():
            expired_uploaded_documents.append(doc)
        else:
            valid_uploaded_documents.append(doc)

    if expired_uploaded_documents:
        logger.info(
            f"Number of expired uploaded documents: {len(expired_uploaded_documents)}"
        )

    if not valid_uploaded_documents:
        return False

    logger.info(f"Number of valid uploaded documents: {len(valid_uploaded_documents)}")

    common_components.tool_manager_config.tools.append(
        ToolBuildConfig(
            name=UploadedSearchTool.name,
            display_name=UploadedSearchTool.name,
            configuration=config.tool_config,
        )
    )

    if len(event.payload.tool_choices) > 0 and config.force:
        event.payload.tool_choices.append(str(UploadedSearchTool.name))
        return False

    return config.force


def _configure_chat_history_search_tool(
    event: ChatEvent,
    logger: Logger,
    common_components: _CommonComponents,
    config: ChatHistorySearchToolConfig,
) -> None:
    """Add the ChatHistorySearch tool when the event comes from a project chat.

    Like UploadedSearch, the tool is not configured in the space: it is added
    here when the event carries a ``project_id``. It is never forced. The tool
    is a capability (``ChatHistorySearchTool.is_capability``), so the tool
    manager keeps it when the user picks tools explicitly.
    """
    if not config.enabled or not event.payload.project_id:
        return

    logger.info("Project chat: adding the ChatHistorySearch tool")
    common_components.tool_manager_config.tools.append(
        ToolBuildConfig(
            name=ChatHistorySearchTool.name,
            display_name=ChatHistorySearchTool.default_display_name,
            configuration=config.tool_config,
        )
    )


def _add_sub_agents_postprocessor(
    postprocessor_manager: PostprocessorManager,
    tool_manager: ToolManager | ResponsesApiToolManager,
    config: UniqueAIConfig,
    response_watcher: SubAgentResponseWatcher,
) -> None:
    sub_agents = tool_manager.sub_agents
    if len(sub_agents) > 0:
        display_config = SubAgentResponsesPostprocessorConfig(
            sleep_time_before_update=config.agent.experimental.sub_agents_config.sleep_time_before_update,
        )
        display_specs = []
        for tool in sub_agents:
            tool_config = cast(
                ExtendedSubAgentToolConfig, tool.settings.configuration
            )  # (BeforeValidator of ToolBuildConfig)

            display_specs.append(
                SubAgentDisplaySpec(
                    assistant_id=tool_config.assistant_id,
                    display_name=tool.display_name(),
                    display_config=tool_config.response_display_config,
                )
            )
        reference_postprocessor = SubAgentReferencesPostprocessor(
            response_watcher=response_watcher,
        )
        sub_agent_responses_postprocessor = SubAgentResponsesDisplayPostprocessor(
            config=display_config,
            response_watcher=response_watcher,
            display_specs=display_specs,
        )
        postprocessor_manager.add_postprocessor(reference_postprocessor)
        postprocessor_manager.add_postprocessor(sub_agent_responses_postprocessor)


def _add_sub_agents_evaluation(
    evaluation_manager: EvaluationManager,
    tool_manager: ToolManager | ResponsesApiToolManager,
    config: UniqueAIConfig,
    event: ChatEvent,
    response_watcher: SubAgentResponseWatcher,
) -> None:
    sub_agents = tool_manager.sub_agents
    if (
        len(sub_agents) > 0
        and config.agent.experimental.sub_agents_config.evaluation_config is not None
    ):
        evaluation_specs = []
        for tool in sub_agents:
            tool_config = cast(
                ExtendedSubAgentToolConfig, tool.settings.configuration
            )  # (BeforeValidator of ToolBuildConfig)

            evaluation_specs.append(
                SubAgentEvaluationSpec(
                    assistant_id=tool_config.assistant_id,
                    display_name=tool.display_name(),
                    config=tool_config.evaluation_config,
                )
            )

        sub_agent_evaluation = SubAgentEvaluationService(
            config=config.agent.experimental.sub_agents_config.evaluation_config,
            language_model_service=LanguageModelService.from_event(event),
            evaluation_specs=evaluation_specs,
            response_watcher=response_watcher,
        )
        evaluation_manager.add_evaluation(sub_agent_evaluation)
