from enum import StrEnum
from pathlib import Path
from typing import Annotated, Any, Generic, Literal, TypeVar

from pydantic import (
    AliasChoices,
    BaseModel,
    Field,
    ValidationInfo,
    field_validator,
    model_validator,
)
from pydantic.json_schema import SkipJsonSchema
from unique_chat_history_search import ChatHistorySearchConfig
from unique_deep_research.config import DeepResearchToolConfig
from unique_deep_research.service import DeepResearchTool
from unique_follow_up_questions.config import FollowUpQuestionsConfig
from unique_internal_search.config import InternalSearchConfig
from unique_internal_search.service import InternalSearchTool
from unique_internal_search.uploaded_search.config import (
    UploadedSearchConfig,
)
from unique_skill_tool.service import SkillTool
from unique_stock_ticker.config import StockTickerConfig
from unique_swot import SwotAnalysisTool, SwotAnalysisToolConfig
from unique_toolkit._common.pydantic.rjsf_tags import RJSFMetaTag
from unique_toolkit._common.pydantic_helpers import get_configuration_dict
from unique_toolkit._common.utils.jinja.sandbox import (
    TemplateError,
    sandboxed_template,
    validate_sandboxed_template,
)
from unique_toolkit._common.validators import (
    LMI,
    ClipInt,
    get_LMI_default_field,
)
from unique_toolkit.agentic.evaluation.hallucination.constants import (
    HallucinationConfig,
)
from unique_toolkit.agentic.history_manager.history_manager import (
    UploadedContentConfig,
)
from unique_toolkit.agentic.loop_runner import (
    QWEN_FORCED_TOOL_CALL_INSTRUCTION,
    QWEN_LAST_ITERATION_INSTRUCTION,
    QWEN_MAX_LOOP_ITERATIONS,
    PlanningConfig,
)
from unique_toolkit.agentic.tools.a2a import (
    REFERENCING_INSTRUCTIONS_FOR_SYSTEM_PROMPT,
    REFERENCING_INSTRUCTIONS_FOR_USER_PROMPT,
)
from unique_toolkit.agentic.tools.a2a.evaluation import SubAgentEvaluationServiceConfig
from unique_toolkit.agentic.tools.experimental.ask_user_tool import (
    AskUserTool,
)
from unique_toolkit.agentic.tools.experimental.ask_user_tool import (
    AskUserToolConfig as BaseAskUserToolConfig,
)
from unique_toolkit.agentic.tools.experimental.open_file_tool.config import (
    OpenFileToolConfig,
)
from unique_toolkit.agentic.tools.experimental.retrieve_search_scope_tool import (
    RetrieveSearchScopeConfig,
    RetrieveSearchScopeTool,
)
from unique_toolkit.agentic.tools.experimental.todo import (
    TodoConfig,
    TodoWriteTool,
)
from unique_toolkit.agentic.tools.openai_builtin.base import OpenAIBuiltInToolName
from unique_toolkit.agentic.tools.schemas import BaseToolConfig
from unique_toolkit.agentic.tools.tool import ToolBuildConfig
from unique_toolkit.agentic.tools.tool_progress_reporter import (
    ToolProgressReporterConfig,
)
from unique_toolkit.language_model.default_language_model import DEFAULT_GPT_4o
from unique_toolkit.language_model.infos import LanguageModelName, ModelCapabilities
from unique_toolkit.log_redaction import redact_text
from unique_user_memory.config import UserMemoryConfig
from unique_web_search.config import WebSearchConfig
from unique_web_search.service import WebSearchTool

from unique_orchestrator.settings import env_settings

DeactivatedNone = Annotated[
    None,
    Field(title="Deactivated", description="None"),
]


class SpaceType(StrEnum):
    UNIQUE_CUSTOM = "unique_custom"
    UNIQUE_AI = "unique_ai"
    UNIQUE_TRANSLATION = "unique_translation"
    UNIQUE_MAGIC_TABLE = ""


T = TypeVar("T", bound=SpaceType)


class SwitchableLanguageModelConfig(BaseToolConfig):
    """A language model that chat users may select for a single message."""

    display_name: str = Field(
        description="Human-readable label shown to chat users in the model picker.",
    )
    language_model: LMI = Field(
        description=(
            "Language-model configuration accepted from the platform payload as "
            "`languageModel`."
        ),
    )
    temperature: float | None = Field(
        default=None,
        ge=0.0,
        le=10.0,
        description=(
            "Optional per-model temperature override applied when chat users "
            "select this model. Bounds mirror agent.experimental.temperature so "
            "the value validates when copied on model choice."
        ),
    )
    additional_llm_options: dict[str, Any] | None = Field(
        default=None,
        # Explicit aliases skip `to_camel`; keep the schema camelCase while also
        # accepting the node key `additionalLLMOptions` (LLM uppercase).
        validation_alias=AliasChoices(
            "additionalLlmOptions",
            "additionalLLMOptions",
            "additional_llm_options",
        ),
        serialization_alias="additionalLlmOptions",
        description=(
            "Optional per-model provider-specific request options (e.g. "
            "`reasoning_effort`) shallow-merged into "
            "agent.experimental.additional_llm_options when chat users select "
            "this model. Per-model keys win over the space-level options."
        ),
    )


class SpaceConfigBase(BaseToolConfig, Generic[T]):
    """Base class for space configuration."""

    type: T = Field(description="The type of the space.")

    project_name: str = Field(
        default="Unique AI",
        description="The project name as optained from spaces 2.0",
    )

    language_model: LMI = get_LMI_default_field(DEFAULT_GPT_4o)

    allow_model_switching: bool = Field(
        default=False,
        description=(
            "Whether chat users may override the language model for a single message"
        ),
    )

    allow_user_memory: bool = Field(
        default=False,
        description=("Whether persistent per-user memory is active for this space."),
    )

    switchable_language_models: list[SwitchableLanguageModelConfig] = Field(
        default_factory=list,
        description=("Language models selectable by chat users for a single message."),
    )

    custom_instructions: str = Field(
        default="",
        description="A custom instruction provided by the system admin.",
    )

    user_space_instructions: str | None = Field(
        default=None,
        description="User instructions for the space provided by the user.",
    )

    user_space_type: Literal["PROJECT", "CUSTOMIZED"] | None = Field(
        default=None,
        description=(
            "Which kind of user space wrote user_space_instructions: a project "
            "or a customized space. Labels the instructions for the model."
        ),
    )

    tools: list[ToolBuildConfig] = Field(
        default=[
            ToolBuildConfig(
                name=InternalSearchTool.name,
                configuration=InternalSearchConfig(
                    exclude_uploaded_files=True,
                ),
            ),
            ToolBuildConfig(
                name=WebSearchTool.name,
                configuration=WebSearchConfig(),
            ),
            ToolBuildConfig(
                name=DeepResearchTool.name,
                configuration=DeepResearchToolConfig(),
            ),
            ToolBuildConfig(
                name=SwotAnalysisTool.name,
                configuration=SwotAnalysisToolConfig(),
            ),
        ],
    )

    @field_validator("tools", mode="after")
    @classmethod
    def set_input_context_size(
        cls, tools: list[ToolBuildConfig], info: ValidationInfo
    ) -> list[ToolBuildConfig]:
        for tool in tools:
            if not tool.is_enabled:
                continue
            if tool.name in (
                InternalSearchTool.name,
                WebSearchTool.name,
                RetrieveSearchScopeTool.name,
                SkillTool.name,
            ):
                tool.configuration.language_model_max_input_tokens = (  # type: ignore
                    info.data["language_model"].token_limits.token_limit_input
                )
        return tools


class UniqueAISpaceConfig(SpaceConfigBase):
    """Contains configuration for the entities that a space provides."""

    type: Literal[SpaceType.UNIQUE_AI] = SpaceType.UNIQUE_AI


UniqueAISpaceConfig.model_rebuild()


_MODEL_FAMILIES = ("qwen", "mistral")


def get_model_family(model_name: str) -> str | None:
    name = model_name.lower()
    for family in _MODEL_FAMILIES:
        if family in name:
            return family
    return None


class QwenConfig(BaseToolConfig):
    """Qwen specific configuration."""

    max_loop_iterations: Annotated[
        int, *ClipInt(min_value=1, max_value=env_settings.limit_max_loop_iterations)
    ] = Field(
        default=QWEN_MAX_LOOP_ITERATIONS,
        description="Maximum number of agentic loop iterations for Qwen models.",
    )

    forced_tool_call_instruction: str = Field(
        default=QWEN_FORCED_TOOL_CALL_INSTRUCTION,
        description="This instruction is appended to the user message for every forced tool call.",
    )

    last_iteration_instruction: str = Field(
        default=QWEN_LAST_ITERATION_INSTRUCTION,
        description="An assistant message with this instruction is generated once the maximum number of loop iterations is reached.",
    )


class ModelSpecificConfig(BaseToolConfig):
    """Model-specific loop configurations."""

    qwen: QwenConfig = QwenConfig()


class LoopConfiguration(BaseToolConfig):
    max_tool_calls_per_iteration: Annotated[
        int,
        *ClipInt(
            min_value=1, max_value=env_settings.limit_max_tool_calls_per_iteration
        ),
    ] = 10

    planning_config: (
        Annotated[PlanningConfig, Field(title="Active")] | DeactivatedNone
    ) = Field(default=None, description="Planning configuration.")

    model_specific: ModelSpecificConfig = ModelSpecificConfig()


class ContradictionCheckConfig(BaseToolConfig):
    """Space setting for Conduct's contradiction check."""

    enabled: bool = Field(
        default=True,
        description=(
            "Run the check on answers from this space. By default it uses the "
            "space model."
        ),
    )
    language_model: Annotated[
        LanguageModelName | None,
        RJSFMetaTag(
            {
                "ui:field": "nullableActive",
                "ui:fieldReplacesAnyOrOneOf": True,
                "ui:options": {
                    "activeLabel": "Use a different model",
                    "activeValue": LanguageModelName.AZURE_GPT_51_2025_1113.value,
                },
            }
        ),
    ] = Field(
        default=None,
        title="Model",
        description=(
            "The model that judges the answer. When unset, the space's "
            "chat model is used."
        ),
    )


class EvaluationConfig(BaseToolConfig):
    hallucination_config: HallucinationConfig = HallucinationConfig()
    contradiction_check_config: ContradictionCheckConfig = Field(
        default_factory=ContradictionCheckConfig,
        title="Hallucination check",
        description=(
            "Checks cited search answers for statements that contradict a source."
        ),
    )


# ------------------------------------------------------------
# Space 2.0 Config
# ------------------------------------------------------------


class UniqueAIPromptConfig(BaseToolConfig):
    model_config = get_configuration_dict(hide_input_in_errors=True)

    system_prompt_template: Annotated[
        str,
        RJSFMetaTag.StringWidget.textarea(rows=25),
    ] = Field(
        default_factory=lambda: (
            Path(__file__).parent / "prompts" / "system_prompt.jinja2"
        ).read_text(),
        description="The system prompt template as a Jinja2 template string.",
    )

    user_message_prompt_template: Annotated[
        str,
        RJSFMetaTag.StringWidget.textarea(rows=4),
    ] = Field(
        default_factory=lambda: (
            Path(__file__).parent / "prompts" / "user_message_prompt.jinja2"
        ).read_text(),
        description="The user message prompt template as a Jinja2 template string.",
    )

    user_metadata: list[str] = Field(
        default=[],
        title="User Metadata",
        description="User metadata fields to be ingested in the system prompt.",
    )

    @field_validator("system_prompt_template", "user_message_prompt_template")
    @classmethod
    def validate_prompt_template(cls, value: str) -> str:
        try:
            return validate_sandboxed_template(value)
        except TemplateError as exc:
            redacted = redact_text(value, label="prompt")
            raise ValueError(
                f"Invalid prompt template {redacted} ({type(exc).__name__})."
            ) from None


# Rendered in place of the memory to check and measure the project memory template.
PROJECT_MEMORY_PLACEHOLDER = "PROJECT-MEMORY-PLACEHOLDER-3f9c2a"


class ProjectMemoryConfig(BaseModel):
    """Project memory settings. Hidden from the space UI, like user memory's."""

    model_config = get_configuration_dict(hide_input_in_errors=True)

    max_tokens: Annotated[int, RJSFMetaTag.SpecialWidget.hidden()] = Field(
        default=4000,
        ge=500,
        le=8000,
        # The nightly job keeps a memory at about this size.
        description="Maximum size of the project memory block in the system prompt, in tokens.",
    )
    prompt_template: Annotated[str, RJSFMetaTag.SpecialWidget.hidden()] = Field(
        default_factory=lambda: (
            Path(__file__).parent / "prompts" / "project_memory.jinja2"
        ).read_text(),
        description="Jinja2 template appended to the system prompt; inserts `{{ project_memory }}` exactly once.",
    )

    @field_validator("prompt_template")
    @classmethod
    def validate_project_memory_template(cls, value: str) -> str:
        try:
            validate_sandboxed_template(value)
            rendered = sandboxed_template(value).render(
                project_memory=PROJECT_MEMORY_PLACEHOLDER
            )
        except Exception as exc:  # TemplateError, or an error raised while rendering
            redacted = redact_text(value, label="prompt")
            raise ValueError(
                f"Invalid prompt template {redacted} ({type(exc).__name__})."
            ) from None
        # Exactly one unchanged insertion; repeats (loops) or changes (filters
        # like |upper) fail here, and the render budget check is the backstop.
        if (
            PROJECT_MEMORY_PLACEHOLDER in value
            or rendered.count(PROJECT_MEMORY_PLACEHOLDER) != 1
        ):
            raise ValueError(
                "Project memory template must insert {{ project_memory }} exactly once."
            )
        return value


class ChatHistorySearchToolConfig(BaseToolConfig):
    """The ChatHistorySearch tool, which the agent gets in project chats."""

    enabled: bool = Field(
        default=True,
        title="Enable tool",
        description=(
            "If set, the ChatHistorySearch tool is added in project chats, so the "
            "agent can search and read the user's earlier chats in the project."
        ),
    )
    tool_config: ChatHistorySearchConfig = ChatHistorySearchConfig()


class UniqueAIServices(BaseToolConfig):
    """Determine the services the agent is using

    All services are optional and can be disabled by setting them to None.
    """

    follow_up_questions_config: FollowUpQuestionsConfig = FollowUpQuestionsConfig()

    stock_ticker_config: StockTickerConfig = StockTickerConfig()

    evaluation_config: EvaluationConfig = EvaluationConfig(
        hallucination_config=HallucinationConfig(),
    )

    uploaded_content_config: SkipJsonSchema[UploadedContentConfig] = (
        UploadedContentConfig()
    )

    tool_progress_reporter_config: SkipJsonSchema[ToolProgressReporterConfig] = (
        ToolProgressReporterConfig()
    )

    user_memory_config: UserMemoryConfig = Field(
        title="User Memory",
        description="Configuration for persistent user memory.",
        default_factory=UserMemoryConfig,
    )

    project_memory_config: Annotated[
        ProjectMemoryConfig, RJSFMetaTag.SpecialWidget.hidden()
    ] = Field(
        title="Project Memory",
        description="Configuration for the project memory added to project chats.",
        default_factory=ProjectMemoryConfig,
    )

    chat_history_search_config: ChatHistorySearchToolConfig = Field(
        title="Chat History Search",
        description=(
            "The tool that searches and reads the user's earlier chats. It is "
            "added in project chats."
        ),
        default_factory=ChatHistorySearchToolConfig,
    )

    @field_validator("stock_ticker_config", mode="before")
    @classmethod
    def check_if_stock_ticker_config_is_none(cls, stock_ticker_config):
        """Check if the stock ticker config is none and return a default config. Required for backward compatibility."""
        if not stock_ticker_config:
            return StockTickerConfig(
                enabled=False,
            )
        return stock_ticker_config

    @field_validator("follow_up_questions_config", mode="before")
    @classmethod
    def check_if_follow_up_questions_config_is_none(cls, follow_up_questions_config):
        """Check if the follow up questions config is none and return a default config. Required for backward compatibility."""
        if not follow_up_questions_config:
            return FollowUpQuestionsConfig(
                number_of_questions=0,
            )
        return follow_up_questions_config

    @field_validator("evaluation_config", mode="before")
    @classmethod
    def check_if_evaluation_config_is_none(cls, evaluation_config):
        """Check if the evaluation config is none and return a default config. Required for backward compatibility."""
        if not evaluation_config:
            return EvaluationConfig()
        return evaluation_config


class HistoryConfig(BaseToolConfig):
    percent_for_history: float = Field(
        default=0.2,
        ge=0.0,
        lt=1.0,
        description="The fraction of the max input tokens that will be reserved for the history.",
    )

    enable_tool_call_persistence: bool = Field(
        default=False,
        description="Persist tool calls and reconstruct tool call history across turns.",
    )

    serialize_uploaded_files_in_user_message: bool = Field(
        default=True,
        description="Include an indication of each uploaded file in the user message.",
    )

    def max_history_tokens(self, max_input_token: int) -> int:
        return int(self.percent_for_history * max_input_token)


class SubAgentsReferencingConfig(BaseToolConfig):
    referencing_instructions_for_system_prompt: str = Field(
        default=REFERENCING_INSTRUCTIONS_FOR_SYSTEM_PROMPT,
        description="Referencing instructions for the main agent's system prompt.",
    )
    referencing_instructions_for_user_prompt: str = Field(
        default=REFERENCING_INSTRUCTIONS_FOR_USER_PROMPT,
        description="Referencing instructions for the main agent's user prompt. Should correspond to a short reminder.",
    )


class SubAgentsConfig(BaseToolConfig):
    referencing_config: (
        Annotated[SubAgentsReferencingConfig, Field(title="Active")] | DeactivatedNone
    ) = SubAgentsReferencingConfig()
    evaluation_config: (
        Annotated[SubAgentEvaluationServiceConfig, Field(title="Active")]
        | DeactivatedNone
    ) = SubAgentEvaluationServiceConfig()

    sleep_time_before_update: float = Field(
        default=0.5,
        description="Time to sleep before updating the main agent message to display the subspace responses. Temporary fix to avoid rendering issues.",
    )


class ResponsesApiConfig(BaseToolConfig):
    use_responses_api: bool = Field(
        default=False,
        description="If set, the main agent will use the Responses API from OpenAI",
    )


class UploadedSearchToolConfig(BaseToolConfig):
    force: bool = Field(
        default=True,
        title="Force tool",
        description="If set, the tool will be forced when the user uploads a file",
    )
    tool_config: UploadedSearchConfig = UploadedSearchConfig()

    @model_validator(mode="after")
    def validate_tool_config(self) -> "UploadedSearchToolConfig":
        self.tool_config.enable_tool_call_system_reminder = self.force
        return self


class AskUserToolConfig(BaseAskUserToolConfig):
    enabled: bool = Field(
        default=False,
        description="Enable the AskUser elicitation tool.",
    )


class ExperimentalConfig(BaseToolConfig):
    """Experimental features this part of the configuration might evolve in the future continuously"""

    thinking_steps_display: SkipJsonSchema[bool] = False

    # TODO: The temperature should be used via the additional_llm_options
    # then the additional_llm_options migth should eventually be closer to the LangaugeModelInfo
    temperature: float = Field(
        default=0.0,
        ge=0.0,
        le=10.0,
        description="The temperature to use for the LLM.",
    )

    additional_llm_options: dict[str, Any] = Field(
        default={},
        description="Additional options to pass to the LLM.",
    )

    loop_configuration: LoopConfiguration = LoopConfiguration(
        max_tool_calls_per_iteration=10
    )

    sub_agents_config: SubAgentsConfig = Field(
        default=SubAgentsConfig(),
        title="Subspaces Config",
    )

    responses_api_config: SkipJsonSchema[ResponsesApiConfig] = ResponsesApiConfig()

    open_file_tool_config: OpenFileToolConfig = OpenFileToolConfig()

    retrieve_search_scope_config: RetrieveSearchScopeConfig = (
        RetrieveSearchScopeConfig()
    )
    todo_config: TodoConfig = Field(
        title="Todo Tool",
        description="Configuration for the todo tool",
        default_factory=TodoConfig,
    )

    uploaded_search_tool_config: UploadedSearchToolConfig = UploadedSearchToolConfig()

    ask_user_tool_config: AskUserToolConfig = Field(
        title="Ask User Tool (Elicitation)",
        description="Configuration for the AskUser tool",
        default_factory=AskUserToolConfig,
    )

    use_responses_api: bool = Field(
        default=False,
        description="If set, the main agent will use the Responses API from OpenAI",
    )

    use_experimental_python_streaming: bool = Field(
        default=False,
    )


class UniqueAIAgentConfig(BaseToolConfig):
    max_loop_iterations: Annotated[
        int, *ClipInt(min_value=1, max_value=env_settings.limit_max_loop_iterations)
    ] = 20

    input_token_distribution: HistoryConfig = Field(
        default=HistoryConfig(),
        title="Loop History",
        description="Configuration for loop history.",
    )

    prompt_config: UniqueAIPromptConfig = UniqueAIPromptConfig()

    services: UniqueAIServices = UniqueAIServices()

    experimental: ExperimentalConfig = ExperimentalConfig()


# GPT frontier models (GPT-5.5 and newer) that must be served via the Responses API.
# TEMP FIX, see `UniqueAIConfig.enable_responses_api_for_gpt_frontier_models`.
GPT_FRONTIER_MODELS: frozenset[LanguageModelName] = frozenset(
    {
        LanguageModelName.AZURE_GPT_55_2026_0424,
        LanguageModelName.AZURE_GPT_55_PRO_2026_0424,
        LanguageModelName.AZURE_GPT_56_SOL_2026_0709,
        LanguageModelName.AZURE_GPT_56_TERRA_2026_0709,
        LanguageModelName.AZURE_GPT_56_LUNA_2026_0709,
        LanguageModelName.AZURE_GPT_6_ASTRA_2026_0903,
        LanguageModelName.AZURE_GPT_6_LUNA_2026_0922,
        LanguageModelName.AZURE_GPT_6_SOL_2026_0922,
        LanguageModelName.AZURE_GPT_61_SOL_2026_0929,
        LanguageModelName.AZURE_GPT_61_TERRA_2026_1026,
        LanguageModelName.AZURE_GPT_62_ASTRA_2026_1117,
        LanguageModelName.AZURE_GPT_62_SOL_2026_1117,
        LanguageModelName.AZURE_GPT_63_ASTRA_2026_1211,
        LanguageModelName.LITELLM_OPENAI_GPT_55,
        LanguageModelName.LITELLM_OPENAI_GPT_55_PRO,
        LanguageModelName.LITELLM_OPENAI_GPT_56_SOL,
        LanguageModelName.LITELLM_OPENAI_GPT_56_TERRA,
        LanguageModelName.LITELLM_OPENAI_GPT_56_LUNA,
        LanguageModelName.LITELLM_OPENAI_GPT_6_ASTRA,
        LanguageModelName.LITELLM_OPENAI_GPT_6_LUNA,
        LanguageModelName.LITELLM_OPENAI_GPT_6_SOL,
        LanguageModelName.LITELLM_OPENAI_GPT_61_SOL,
        LanguageModelName.LITELLM_OPENAI_GPT_61_TERRA,
        LanguageModelName.LITELLM_OPENAI_GPT_62_ASTRA,
        LanguageModelName.LITELLM_OPENAI_GPT_62_SOL,
    }
)


class UniqueAIConfig(BaseToolConfig):
    model_config = get_configuration_dict(hide_input_in_errors=True)

    space: UniqueAISpaceConfig = UniqueAISpaceConfig()

    agent: UniqueAIAgentConfig = UniqueAIAgentConfig()

    @model_validator(mode="after")
    def disable_sub_agent_referencing_if_not_used(self) -> "UniqueAIConfig":
        if not any(tool.is_sub_agent for tool in self.space.tools):
            self.agent.experimental.sub_agents_config.referencing_config = None
        return self

    @model_validator(mode="after")
    def remove_tools_with_unsupported_model_capabilities(self) -> "UniqueAIConfig":
        if ModelCapabilities.RESPONSES_API in self.space.language_model.capabilities:
            return self

        self.space.tools = [
            tool
            for tool in self.space.tools
            if tool.name != OpenAIBuiltInToolName.CODE_INTERPRETER
        ]
        return self

    @model_validator(mode="after")
    def disable_responses_api_when_model_does_not_support_it(self) -> "UniqueAIConfig":
        if ModelCapabilities.RESPONSES_API in self.space.language_model.capabilities:
            return self

        self.agent.experimental.responses_api_config.use_responses_api = False
        self.agent.experimental.use_responses_api = False
        return self

    @model_validator(mode="after")
    def enable_responses_api_for_code_interpreter_tool(self) -> "UniqueAIConfig":
        """Auto-enable the Responses API when Code Interpreter is added directly as a tool.

        When Code Interpreter is configured via the UI tool selector (i.e. as an entry in
        space.tools), neither `use_responses_api` nor `responses_api_config.code_interpreter`
        are set.  This validator detects that combination and fills in the required defaults so
        that `unique_ai_builder` routes the request correctly and registers all postprocessors.

        The validator only activates when the selected model actually supports the Responses API;
        models that do not support it are left untouched so that an invalid configuration is not
        silently promoted.
        """
        # Only consider enabled tools — a disabled entry (toggle off) means the user
        # has not intentionally activated Code Interpreter via the UI toggle.
        tool_names = [tool.name for tool in self.space.tools if tool.is_enabled]
        model_supports_responses_api = (
            ModelCapabilities.RESPONSES_API in self.space.language_model.capabilities
        )

        if (
            OpenAIBuiltInToolName.CODE_INTERPRETER in tool_names
            and model_supports_responses_api
        ):
            self.agent.experimental.responses_api_config.use_responses_api = True

        return self

    @model_validator(mode="after")
    def enable_responses_api_for_gpt_frontier_models(self) -> "UniqueAIConfig":
        """Auto-enable the Responses API for GPT frontier models (GPT-5.5 and newer).

        TEMP FIX: these models reject requests that combine `tools` with
        `reasoning_effort` on /v1/chat/completions and demand /v1/responses.
        Forcing the Responses API here avoids the OpenAI 400 error until the
        runner can pick the right transport based on model capabilities.
        Tracked in Jira: UN-20123.
        """
        if self.space.language_model.name in GPT_FRONTIER_MODELS:
            self.agent.experimental.responses_api_config.use_responses_api = True
        return self

    @model_validator(mode="after")
    def validate_open_file_tool_requires_responses_api(self) -> "UniqueAIConfig":
        uses_responses_api = (
            self.agent.experimental.responses_api_config.use_responses_api
            or self.agent.experimental.use_responses_api
        )
        if (
            self.agent.experimental.open_file_tool_config.enabled
            and not uses_responses_api
        ):
            raise ValueError(
                "open_file_tool_config.enabled requires the Responses API to be enabled."
            )
        return self

    @model_validator(mode="after")
    def inject_retrieve_search_scope_tool(self) -> "UniqueAIConfig":
        tool_names = [t.name for t in self.space.tools]
        has_tool = RetrieveSearchScopeTool.name in tool_names
        config = self.agent.experimental.retrieve_search_scope_config

        if config.enabled and not has_tool:
            config.language_model_max_input_tokens = (
                self.space.language_model.token_limits.token_limit_input
            )
            self.space.tools.append(
                ToolBuildConfig(
                    name=RetrieveSearchScopeTool.name,
                    display_name=RetrieveSearchScopeTool.default_display_name,
                    configuration=config,
                )
            )
        elif not config.enabled and has_tool:
            self.space.tools = [
                t for t in self.space.tools if t.name != RetrieveSearchScopeTool.name
            ]

        return self

    @model_validator(mode="after")
    def inject_todo_tool(self) -> "UniqueAIConfig":
        tool_names = [t.name for t in self.space.tools]
        has_tool = TodoWriteTool.name in tool_names
        config = self.agent.experimental.todo_config

        if config.enabled and not has_tool:
            self.space.tools.append(
                ToolBuildConfig(
                    name=TodoWriteTool.name,
                    display_name=config.display_name,
                    configuration=config,
                )
            )
        elif not config.enabled and has_tool:
            self.space.tools = [
                t for t in self.space.tools if t.name != TodoWriteTool.name
            ]

        return self

    @model_validator(mode="after")
    def inject_ask_user_tool(self) -> "UniqueAIConfig":
        tool_names = [t.name for t in self.space.tools]
        has_tool = AskUserTool.name in tool_names
        config = self.agent.experimental.ask_user_tool_config

        if config.enabled and not has_tool:
            self.space.tools.append(
                ToolBuildConfig(
                    name=AskUserTool.name,
                    display_name=AskUserTool.DISPLAY_NAME,
                    configuration=config,
                )
            )
        elif not config.enabled and has_tool:
            self.space.tools = [
                t for t in self.space.tools if t.name != AskUserTool.name
            ]

        return self

    @property
    def effective_max_loop_iterations(self) -> int:
        """Effective max loop iterations, accounting for model-specific overrides."""
        family = get_model_family(str(self.space.language_model))
        if family == "qwen":
            return self.agent.experimental.loop_configuration.model_specific.qwen.max_loop_iterations
        return self.agent.max_loop_iterations
