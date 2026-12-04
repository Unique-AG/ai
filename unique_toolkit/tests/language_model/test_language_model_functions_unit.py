import logging
from unittest.mock import patch

import pytest
import unique_sdk

from unique_toolkit.content.schemas import ContentChunk
from unique_toolkit.language_model.functions import (
    _add_tools_to_options,
    _prepare_all_completions_params_util,
    _prepare_completion_params_util,
    _to_search_context,
    complete,
    complete_async,
    complete_with_references,
    complete_with_references_async,
)
from unique_toolkit.language_model.infos import LanguageModelInfo, LanguageModelName
from unique_toolkit.language_model.schemas import (
    LanguageModelMessages,
    LanguageModelTool,
    LanguageModelToolParameterProperty,
    LanguageModelToolParameters,
)

# Mock tool for testing
mock_tool = LanguageModelTool(
    name="get_weather",
    description="Get the current weather for a location",
    parameters=LanguageModelToolParameters(
        type="object",
        properties={
            "location": LanguageModelToolParameterProperty(
                type="string", description="The city and state, e.g. San Francisco, CA"
            ),
            "unit": LanguageModelToolParameterProperty(
                type="string",
                description="The unit system to use. Either 'celsius' or 'fahrenheit'.",
                enum=["celsius", "fahrenheit"],
            ),
        },
        required=["location"],
    ),
)


def test_prepare_completion_params_util_basic():
    messages = LanguageModelMessages([])
    model_name = LanguageModelName.AZURE_GPT_4_0613
    temperature = 0.5

    options, model, messages_dict, search_context = _prepare_completion_params_util(
        messages=messages,
        model_name=model_name,
        temperature=temperature,
    )

    assert options == {"temperature": 0.5}
    assert model == model_name.name
    assert messages_dict == []
    assert search_context is None


def test_prepare_completion_params_util_with_tools_and_other_options():
    messages = LanguageModelMessages([])
    other_options = {"max_tokens": 100, "top_p": 0.9}

    options, model, messages_dict, search_context = _prepare_completion_params_util(
        messages=messages,
        model_name="custom_model",
        temperature=0.7,
        tools=[mock_tool],
        other_options=other_options,
    )

    expected_options = {
        "temperature": 0.7,
        "max_tokens": 100,
        "top_p": 0.9,
        "tools": [
            {
                "type": "function",
                "function": mock_tool.model_dump(exclude_none=True),
            }
        ],
    }

    assert options == expected_options
    assert model == "custom_model"
    assert messages_dict == []
    assert search_context is None


def test_add_tools_to_options():
    options = {"existing": "option"}
    result = _add_tools_to_options(options, [mock_tool])

    assert result["existing"] == "option"
    assert "tools" in result
    assert len(result["tools"]) == 1
    assert result["tools"][0]["type"] == "function"
    assert result["tools"][0]["function"]["name"] == "get_weather"


def test_to_search_context():
    chunks = [
        ContentChunk(id="1", chunk_id="1", key="test", order=1, text="test"),
        ContentChunk(id="2", chunk_id="2", key="test2", order=2, text="test2"),
    ]

    result = _to_search_context(chunks)

    assert result is not None
    assert len(result) == 2
    assert result[0]["id"] == "1"
    assert result[0]["chunkId"] == "1"
    assert result[1]["id"] == "2"


def test_to_search_context_sends_a_string_chunk_id_when_unset():
    result = _to_search_context(
        [ContentChunk(id="mcp:srv:content_tree:readme", key="readme", text="tree")]
    )

    assert result is not None
    assert result[0]["chunkId"] == ""


def test_to_search_context_sends_a_description_only_when_set():
    card = '{"mcp": {"connectorName": "Outlook"}}'

    result = _to_search_context(
        [
            ContentChunk(id="mcp:srv:tool:call_1:0", key="a", description=card),
            ContentChunk(id="cont_abc", chunk_id="chunk_1", key="b"),
        ]
    )

    assert result is not None
    assert result[0].get("description") == card
    assert "description" not in result[1]


@patch.object(unique_sdk.ChatCompletion, "create")
def test_complete_basic(mock_create):
    mock_create.return_value = {
        "choices": [
            {
                "index": 0,
                "finishReason": "completed",
                "message": {
                    "content": "Test response",
                    "role": "assistant",
                },
            }
        ]
    }

    messages = LanguageModelMessages([])
    result = complete(
        company_id="test_company",
        messages=messages,
        model_name=LanguageModelName.AZURE_GPT_4_0613,
    )

    assert result.choices[0].message.content == "Test response"
    mock_create.assert_called_once()
    assert "headers" not in mock_create.call_args.kwargs


@pytest.mark.ai
@patch.object(unique_sdk.ChatCompletion, "create")
def test_complete__forwards_non_empty_attribution_ids_as_headers(mock_create) -> None:
    """Purpose: Verify sync completion forwards chat attribution as HTTP headers.
    Why this matters: Model usage must link to chat and assistant without JSON leakage.
    Setup summary: Complete with both IDs and inspect the SDK call arguments.
    """
    mock_create.return_value = {"choices": []}

    complete(
        company_id="test_company",
        user_id="test_user",
        messages=LanguageModelMessages([]),
        model_name=LanguageModelName.AZURE_GPT_4_0613,
        chat_id="chat_1",
        assistant_id="assistant_1",
    )

    assert mock_create.call_args.kwargs["headers"] == {
        "x-chat-id": "chat_1",
        "x-assistant-id": "assistant_1",
    }


@pytest.mark.ai
@patch.object(unique_sdk.ChatCompletion, "create")
def test_complete__forwards_assistant_message_id_as_header(mock_create) -> None:
    """Purpose: Verify sync completion forwards the message id as an HTTP header.
    Why this matters: Model usage must be attributable to the individual message.
    Setup summary: Complete with all three IDs and inspect the SDK call arguments.
    """
    mock_create.return_value = {"choices": []}

    complete(
        company_id="test_company",
        user_id="test_user",
        messages=LanguageModelMessages([]),
        model_name=LanguageModelName.AZURE_GPT_4_0613,
        chat_id="chat_1",
        assistant_id="assistant_1",
        assistant_message_id="message_1",
    )

    assert mock_create.call_args.kwargs["headers"] == {
        "x-chat-id": "chat_1",
        "x-assistant-id": "assistant_1",
        "x-assistant-message-id": "message_1",
    }


@pytest.mark.asyncio
@patch.object(unique_sdk.ChatCompletion, "create_async")
async def test_complete_async_basic(mock_create):
    mock_create.return_value = {
        "choices": [
            {
                "index": 0,
                "finishReason": "completed",
                "message": {
                    "content": "Test response",
                    "role": "assistant",
                },
            }
        ]
    }

    messages = LanguageModelMessages([])
    result = await complete_async(
        company_id="test_company",
        user_id="test_user",
        messages=messages,
        model_name=LanguageModelName.AZURE_GPT_4_0613,
    )

    assert result.choices[0].message.content == "Test response"
    mock_create.assert_called_once()
    assert "headers" not in mock_create.call_args.kwargs


@pytest.mark.ai
@pytest.mark.asyncio
@patch.object(unique_sdk.ChatCompletion, "create_async")
async def test_complete_async__omits_empty_attribution_ids(mock_create) -> None:
    """Purpose: Verify async completion forwards only non-empty attribution IDs.
    Why this matters: Empty identifiers must not become misleading usage headers.
    Setup summary: Complete with one empty ID and inspect the SDK headers.
    """
    mock_create.return_value = {"choices": []}

    await complete_async(
        company_id="test_company",
        user_id="test_user",
        messages=LanguageModelMessages([]),
        model_name=LanguageModelName.AZURE_GPT_4_0613,
        chat_id="chat_1",
        assistant_id="",
    )

    assert mock_create.call_args.kwargs["headers"] == {"x-chat-id": "chat_1"}


@pytest.mark.ai
@patch.object(unique_sdk.ChatCompletion, "create")
def test_complete_with_references__forwards_attribution_ids(mock_create) -> None:
    """Purpose: Verify referenced sync completions retain usage attribution.
    Why this matters: Reference rendering must not drop chat and assistant headers.
    Setup summary: Complete with references and inspect the SDK request headers.
    """
    mock_create.return_value = {
        "choices": [
            {
                "index": 0,
                "finishReason": "completed",
                "message": {"content": "Test response", "role": "assistant"},
            }
        ]
    }

    complete_with_references(
        company_id="test_company",
        user_id="test_user",
        messages=LanguageModelMessages([]),
        model_name=LanguageModelName.AZURE_GPT_4_0613,
        chat_id="chat_1",
        assistant_id="assistant_1",
        assistant_message_id="message_1",
    )

    assert mock_create.call_args.kwargs["headers"] == {
        "x-chat-id": "chat_1",
        "x-assistant-id": "assistant_1",
        "x-assistant-message-id": "message_1",
    }


@pytest.mark.ai
@pytest.mark.asyncio
@patch.object(unique_sdk.ChatCompletion, "create_async")
async def test_complete_with_references_async__forwards_attribution_ids(
    mock_create,
) -> None:
    """Purpose: Verify referenced async completions retain usage attribution.
    Why this matters: Async reference rendering must preserve attribution headers.
    Setup summary: Complete with references and inspect the async SDK request headers.
    """
    mock_create.return_value = {
        "choices": [
            {
                "index": 0,
                "finishReason": "completed",
                "message": {"content": "Test response", "role": "assistant"},
            }
        ]
    }

    await complete_with_references_async(
        company_id="test_company",
        user_id="test_user",
        messages=LanguageModelMessages([]),
        model_name=LanguageModelName.AZURE_GPT_4_0613,
        chat_id="chat_1",
        assistant_id="assistant_1",
        assistant_message_id="message_1",
    )

    assert mock_create.call_args.kwargs["headers"] == {
        "x-chat-id": "chat_1",
        "x-assistant-id": "assistant_1",
        "x-assistant-message-id": "message_1",
    }


def test_resolve_temp_and_reasoning_clamps_temperature():
    """Test that temperature is clamped to the model's declared bounds when no reasoning."""
    # AZURE_GPT_51 has temperature_bounds min=0.0, max=1.0 and default effort "none"
    model = LanguageModelInfo.from_name(LanguageModelName.AZURE_GPT_51_2025_1113)

    assert model.resolve_temp_and_reasoning(0.12345, None) == (0.12, "none")
    assert model.resolve_temp_and_reasoning(0.996, None) == (1.0, "none")
    assert model.resolve_temp_and_reasoning(2.0, None) == (1.0, "none")
    assert model.resolve_temp_and_reasoning(-0.5, None) == (0.0, "none")


def test_resolve_temp_and_reasoning_boundless_known_model_no_upper_clamp():
    """Models without declared temperature_bounds fall back to [0, inf) — only negatives
    are rejected."""
    model = LanguageModelInfo.from_name(LanguageModelName.AZURE_GPT_4o_2024_1120)
    assert model.resolve_temp_and_reasoning(1.5, None) == (1.5, None)
    assert model.resolve_temp_and_reasoning(2.5, None) == (2.5, None)
    assert model.resolve_temp_and_reasoning(10.0, None) == (10.0, None)
    assert model.resolve_temp_and_reasoning(-0.1, None) == (0.0, None)


def test_resolve_temp_and_reasoning_forces_1_when_reasoning_active():
    """Test that active reasoning forces temperature to 1.0."""
    thinking_model = LanguageModelInfo.from_name(
        LanguageModelName.AZURE_GPT_54_PRO_2026_0305
    )
    assert thinking_model.resolve_temp_and_reasoning(0.0, "medium") == (1.0, "medium")
    assert thinking_model.resolve_temp_and_reasoning(0.5, "high") == (1.0, "high")

    # Switchable model with active reasoning also gets temperature=1.0
    switchable_model = LanguageModelInfo.from_name(
        LanguageModelName.AZURE_GPT_51_2025_1113
    )
    assert switchable_model.resolve_temp_and_reasoning(0.0, "low") == (1.0, "low")

    # reasoning_effort='none' on switchable model → clamping applies
    assert switchable_model.resolve_temp_and_reasoning(0.5, "none") == (0.5, "none")


def test_resolve_temp_and_reasoning_fixes_thinking_only_model_with_none_effort():
    """Scenario 3 catches 'none' for thinking-only models and falls back to first supported effort.

    reasoning_effort=None means "not provided" — scenario 2 applies the model default instead.
    """
    # AZURE_GPT_54_PRO supports ["medium", "high", "xhigh"] and has default "medium"
    thinking_model = LanguageModelInfo.from_name(
        LanguageModelName.AZURE_GPT_54_PRO_2026_0305
    )

    # Passing "none" → not in supported list, falls back to first supported effort ("medium")
    temp, effort = thinking_model.resolve_temp_and_reasoning(0.0, "none")
    assert temp == 1.0
    assert effort == "medium"

    # Passing None → scenario 2 applies the model default ("medium")
    temp, effort = thinking_model.resolve_temp_and_reasoning(0.5, None)
    assert temp == 1.0
    assert effort == "medium"


def test_resolve_temp_and_reasoning_applies_model_default_when_no_effort_supplied():
    """Scenario 2: when no effort is passed, the model default from default_options is used."""
    # AZURE_GPT_54_PRO has default_options={"reasoning_effort": "medium"}
    thinking_model = LanguageModelInfo.from_name(
        LanguageModelName.AZURE_GPT_54_PRO_2026_0305
    )
    temp, effort = thinking_model.resolve_temp_and_reasoning(0.5, None)
    assert effort == "medium"
    assert temp == 1.0

    # GPT-5.1 has default_options={"reasoning_effort": "none"} → default is applied
    switchable_model = LanguageModelInfo.from_name(
        LanguageModelName.AZURE_GPT_51_2025_1113
    )
    temp, effort = switchable_model.resolve_temp_and_reasoning(0.5, None)
    assert effort == "none"
    assert (
        temp == 0.5
    )  # "none" → no active reasoning → temperature is clamped, not forced


def test_resolve_temp_and_reasoning_drops_effort_for_non_reasoning_model(caplog):
    """Scenario 1: model with supported_reasoning_efforts=[] warns and drops the effort."""
    model = LanguageModelInfo.from_name(LanguageModelName.AZURE_GPT_4o_2024_1120)

    with caplog.at_level(logging.WARNING, logger="unique_toolkit.language_model.infos"):
        temp, effort = model.resolve_temp_and_reasoning(0.7, "medium")

    assert "does not support reasoning_effort" in caplog.text
    assert effort is None
    assert temp == 0.7


def test_resolve_temp_and_reasoning_warns_on_unsupported_effort(caplog):
    """Scenario 2: unsupported effort is warned about and corrected to first supported effort."""
    # gpt-5.4-pro supports ["medium", "high", "xhigh"] — "minimal" is not in the list
    thinking_model = LanguageModelInfo.from_name(
        LanguageModelName.AZURE_GPT_54_PRO_2026_0305
    )

    with caplog.at_level(logging.WARNING, logger="unique_toolkit.language_model.infos"):
        temp, effort = thinking_model.resolve_temp_and_reasoning(0.5, "minimal")

    assert "not supported" in caplog.text
    # Falls back to the first (lightest) supported effort; active reasoning forces temp to 1.0
    assert temp == 1.0
    assert effort == "medium"


def test_resolve_temp_and_reasoning_warns_on_out_of_bounds_temperature(caplog):
    """Warning is logged when temperature is outside model bounds (no reasoning)."""
    # AZURE_GPT_51 has temperature_bounds [0.0, 1.0]
    model = LanguageModelInfo.from_name(LanguageModelName.AZURE_GPT_51_2025_1113)

    with caplog.at_level(logging.WARNING, logger="unique_toolkit.language_model.infos"):
        temp, effort = model.resolve_temp_and_reasoning(2.5, None)

    assert "out of bounds" in caplog.text
    assert temp == 1.0  # clamped to max
    assert effort == "none"  # model default applied


def test_resolve_temp_and_reasoning_keeps_xhigh_for_codex(caplog):
    """Regression for UN-25265: xhigh must not be downgraded (previously fell back
    to the first supported effort, "none", silently disabling reasoning)."""
    for codex_name in (
        LanguageModelName.AZURE_GPT_51_CODEX_2025_1113,
        LanguageModelName.AZURE_GPT_51_CODEX_MINI_2025_1113,
    ):
        codex = LanguageModelInfo.from_name(codex_name)
        with caplog.at_level(
            logging.WARNING, logger="unique_toolkit.language_model.infos"
        ):
            temp, effort = codex.resolve_temp_and_reasoning(0.5, "xhigh")

        assert "not supported" not in caplog.text
        assert effort == "xhigh"
        assert temp == 1.0


def test_resolve_temp_and_reasoning_no_warning_for_valid_effort(caplog):
    """No warning is logged when reasoning_effort is valid for the model."""
    # gpt-5.4-pro supports ["medium", "high", "xhigh"]
    thinking_model = LanguageModelInfo.from_name(
        LanguageModelName.AZURE_GPT_54_PRO_2026_0305
    )

    with caplog.at_level(logging.WARNING, logger="unique_toolkit.language_model.infos"):
        temp, effort = thinking_model.resolve_temp_and_reasoning(0.0, "high")

    assert "not supported" not in caplog.text
    assert temp == 1.0
    assert effort == "high"


def test_supported_reasoning_efforts_set_correctly():
    """Verify that supported_reasoning_efforts is assigned correctly for key models."""
    # gpt-5 family (original) supports minimal
    gpt5 = LanguageModelInfo.from_name(LanguageModelName.AZURE_GPT_5_2025_0807)
    assert gpt5.supported_reasoning_efforts == ["minimal", "low", "medium", "high"]

    # gpt-5-pro only supports high
    gpt5_pro = LanguageModelInfo.from_name(LanguageModelName.AZURE_GPT_5_PRO_2025_1006)
    assert gpt5_pro.supported_reasoning_efforts == ["high"]

    # gpt-5.1 and greater support none but not minimal
    gpt51 = LanguageModelInfo.from_name(LanguageModelName.AZURE_GPT_51_2025_1113)
    assert gpt51.supported_reasoning_efforts == ["none", "low", "medium", "high"]
    assert "minimal" not in gpt51.supported_reasoning_efforts

    # gpt-5.1 codex family additionally supports xhigh (UN-25265)
    for codex_name in (
        LanguageModelName.AZURE_GPT_51_CODEX_2025_1113,
        LanguageModelName.AZURE_GPT_51_CODEX_MINI_2025_1113,
    ):
        codex = LanguageModelInfo.from_name(codex_name)
        assert codex.supported_reasoning_efforts == [
            "none",
            "low",
            "medium",
            "high",
            "xhigh",
        ]

    # Thinking-only variants do not include none or low
    gpt54_pro = LanguageModelInfo.from_name(
        LanguageModelName.AZURE_GPT_54_PRO_2026_0305
    )
    assert gpt54_pro.supported_reasoning_efforts == ["medium", "high", "xhigh"]
    assert "none" not in gpt54_pro.supported_reasoning_efforts
    assert "low" not in gpt54_pro.supported_reasoning_efforts

    # o-series
    o3 = LanguageModelInfo.from_name(LanguageModelName.AZURE_o3_2025_0416)
    assert o3.supported_reasoning_efforts == ["low", "medium", "high"]

    # o1-mini has no reasoning_effort support
    o1_mini = LanguageModelInfo.from_name(LanguageModelName.AZURE_o1_MINI_2024_0912)
    assert o1_mini.supported_reasoning_efforts == []

    # Extended-thinking Claude models have no effort parameter
    haiku = LanguageModelInfo.from_name(LanguageModelName.ANTHROPIC_CLAUDE_HAIKU_4_5)
    assert haiku.supported_reasoning_efforts == []

    opus_45 = LanguageModelInfo.from_name(LanguageModelName.ANTHROPIC_CLAUDE_OPUS_4_5)
    assert opus_45.supported_reasoning_efforts == ["low", "medium", "high"]
    assert "reasoning_effort" not in opus_45.default_options
    _, effort = opus_45.resolve_temp_and_reasoning(0.0, None)
    assert effort is None

    opus_46 = LanguageModelInfo.from_name(LanguageModelName.ANTHROPIC_CLAUDE_OPUS_4_6)
    assert opus_46.supported_reasoning_efforts == ["low", "medium", "high", "max"]

    sonnet_5 = LanguageModelInfo.from_name(LanguageModelName.ANTHROPIC_CLAUDE_SONNET_5)
    assert sonnet_5.supported_reasoning_efforts == [
        "low",
        "medium",
        "high",
        "xhigh",
        "max",
    ]
    vertex_sonnet_5 = LanguageModelInfo.from_name(
        LanguageModelName.VERTEX_CLAUDE_SONNET_5
    )
    assert (
        vertex_sonnet_5.supported_reasoning_efforts
        == sonnet_5.supported_reasoning_efforts
    )

    gemini_31 = LanguageModelInfo.from_name(LanguageModelName.GEMINI_3_1_PRO_PREVIEW)
    assert gemini_31.supported_reasoning_efforts == ["low", "medium", "high"]

    gemini_3_pro = LanguageModelInfo.from_name(LanguageModelName.GEMINI_3_PRO_PREVIEW)
    assert gemini_3_pro.supported_reasoning_efforts == ["low", "high"]

    deepseek_v4 = LanguageModelInfo.from_name(LanguageModelName.LITELLM_DEEPSEEK_V4_PRO)
    assert deepseek_v4.supported_reasoning_efforts == ["high", "max"]
    assert deepseek_v4.default_options["reasoning_effort"] == "high"

    kimi = LanguageModelInfo.from_name(LanguageModelName.LITELLM_KIMI_K3)
    assert kimi.supported_reasoning_efforts == ["low", "medium", "high", "max"]
    assert kimi.default_options["reasoning_effort"] == "medium"
    _, effort = kimi.resolve_temp_and_reasoning(0.0, "medium")
    assert effort == "medium"

    kimi_k31_pro = LanguageModelInfo.from_name(LanguageModelName.LITELLM_KIMI_K3_1_PRO)
    assert kimi_k31_pro.supported_reasoning_efforts == ["low", "high", "max"]
    assert kimi_k31_pro.default_options["reasoning_effort"] == "max"
    _, effort = kimi_k31_pro.resolve_temp_and_reasoning(0.0, None)
    assert effort == "max"

    deepseek_v41_flash = LanguageModelInfo.from_name(
        LanguageModelName.LITELLM_DEEPSEEK_V4_1_FLASH
    )
    assert deepseek_v41_flash.supported_reasoning_efforts == []
    assert "reasoning_effort" not in deepseek_v41_flash.default_options
    _, effort = deepseek_v41_flash.resolve_temp_and_reasoning(0.0, None)
    assert effort is None

    # DeepSeek R1 has no reasoning_effort parameter
    deepseek = LanguageModelInfo.from_name(LanguageModelName.LITELLM_DEEPSEEK_R1)
    assert deepseek.supported_reasoning_efforts == []


def test_resolve_unknown_model_passes_effort_through():
    """Scenario 0: unknown model (supported_reasoning_efforts=None) passes any
    effort through unchanged, including values not in ReasoningEffort."""
    model = LanguageModelInfo(
        name="unknown-model",
        version="v1",
        token_limits={"token_limit_input": 128000, "token_limit_output": 16384},
    )
    assert model.supported_reasoning_efforts is None

    temp, effort = model.resolve_temp_and_reasoning(0.7, "medium")
    assert effort == "medium"
    assert temp == 1.0

    temp, effort = model.resolve_temp_and_reasoning(0.7, "ultra_custom_effort")
    assert effort == "ultra_custom_effort"
    assert temp == 1.0

    temp, effort = model.resolve_temp_and_reasoning(0.7, "xhigh")
    assert effort == "xhigh"
    assert temp == 1.0


def test_resolve_unknown_model_applies_default():
    """Scenario 0 + default: unknown model applies default_options effort
    when none is supplied."""
    model = LanguageModelInfo(
        name="unknown-model",
        version="v1",
        token_limits={"token_limit_input": 128000, "token_limit_output": 16384},
        default_options={"reasoning_effort": "high"},
    )

    temp, effort = model.resolve_temp_and_reasoning(0.5, None)
    assert effort == "high"
    assert temp == 1.0


def test_resolve_unknown_model_effort_none_does_not_force_temp():
    """Scenario 0: unknown model with effort="none" does not force temp to 1.0."""
    model = LanguageModelInfo(
        name="unknown-model",
        version="v1",
        token_limits={"token_limit_input": 128000, "token_limit_output": 16384},
    )

    temp, effort = model.resolve_temp_and_reasoning(0.7, "none")
    assert effort == "none"
    assert temp == 0.7


def test_resolve_unknown_model_no_upper_temp_clamp():
    """Scenario 0: unknown model without temperature_bounds allows temp > 2."""
    model = LanguageModelInfo(
        name="unknown-model",
        version="v1",
        token_limits={"token_limit_input": 128000, "token_limit_output": 16384},
    )

    temp, effort = model.resolve_temp_and_reasoning(5.0, None)
    assert temp == 5.0
    assert effort is None

    temp, effort = model.resolve_temp_and_reasoning(-1.0, None)
    assert temp == 0.0
    assert effort is None


def test_resolve_unknown_model_respects_declared_bounds():
    """Scenario 0: unknown model WITH declared temperature_bounds respects them."""
    model = LanguageModelInfo(
        name="unknown-model",
        version="v1",
        token_limits={"token_limit_input": 128000, "token_limit_output": 16384},
        temperature_bounds={"min_temperature": 0.0, "max_temperature": 1.5},
    )

    temp, effort = model.resolve_temp_and_reasoning(2.0, None)
    assert temp == 1.5

    temp, effort = model.resolve_temp_and_reasoning(1.0, None)
    assert temp == 1.0


def _prepare_options_for_model(
    model_name: LanguageModelName | str,
    other_options: dict,
) -> dict:
    options, _, _, _ = _prepare_all_completions_params_util(
        messages=LanguageModelMessages([]),
        model_name=model_name,
        temperature=0.5,
        other_options=other_options,
    )
    return options


def test_max_tokens_translated_for_openai_reasoning_model():
    """GPT-5 rejects `max_tokens` on the Chat Completions API; the toolkit must
    rename it to `max_completion_tokens`."""
    options = _prepare_options_for_model(
        LanguageModelName.AZURE_GPT_5_2025_0807,
        {"max_tokens": 100},
    )

    assert "max_tokens" not in options
    assert options["max_completion_tokens"] == 100


def test_max_tokens_untouched_for_openai_non_reasoning_model():
    options = _prepare_options_for_model(
        LanguageModelName.AZURE_GPT_4o_2024_1120,
        {"max_tokens": 100},
    )

    assert options["max_tokens"] == 100
    assert "max_completion_tokens" not in options


def test_max_tokens_untouched_for_non_openai_reasoning_model():
    options = _prepare_options_for_model(
        LanguageModelName.ANTHROPIC_CLAUDE_3_7_SONNET_THINKING,
        {"max_tokens": 100},
    )

    assert options["max_tokens"] == 100
    assert "max_completion_tokens" not in options


def test_max_tokens_untouched_for_unknown_string_model():
    options = _prepare_options_for_model(
        "custom_model",
        {"max_tokens": 100},
    )

    assert options["max_tokens"] == 100
    assert "max_completion_tokens" not in options


def test_caller_supplied_max_completion_tokens_wins_over_max_tokens():
    options = _prepare_options_for_model(
        LanguageModelName.AZURE_GPT_5_2025_0807,
        {"max_tokens": 100, "max_completion_tokens": 200},
    )

    assert "max_tokens" not in options
    assert options["max_completion_tokens"] == 200


@pytest.mark.ai
@pytest.mark.parametrize(
    "model_name",
    [
        LanguageModelName.AZURE_GPT_62_ASTRA_2026_1117,
        LanguageModelName.AZURE_GPT_62_SOL_2026_1117,
        LanguageModelName.LITELLM_OPENAI_GPT_62_ASTRA,
        LanguageModelName.LITELLM_OPENAI_GPT_62_SOL,
    ],
)
def test_gpt_62_chat_completions_options_omit_unsupported_params(
    model_name: LanguageModelName,
) -> None:
    """
    Purpose: GPT-6.2 Chat Completions requests omit temperature, top_p, logprobs and top_logprobs.
    Why this matters: The GPT-6.2 migration guide lists these as unsupported parameters.
    Setup summary: Pass all four through other_options and temperature; assert none are forwarded.
    """
    options = _prepare_options_for_model(
        model_name,
        {"top_p": 0.9, "logprobs": True, "top_logprobs": 3},
    )

    for key in ("temperature", "top_p", "logprobs", "top_logprobs"):
        assert key not in options


@pytest.mark.ai
def test_other_models_chat_completions_keep_temperature() -> None:
    """
    Purpose: Models without the flag still receive temperature.
    Why this matters: The omission must not leak to other models.
    Setup summary: Prepare options for GPT-4o and assert temperature is set.
    """
    options = _prepare_options_for_model(LanguageModelName.AZURE_GPT_4o_2024_1120, {})

    assert "temperature" in options


@pytest.mark.ai
def test_gpt_62_chat_completions_options_omit_temperature_for_string_model_name() -> (
    None
):
    """
    Purpose: A registered GPT-6.2 name passed as a plain string still omits temperature.
    Why this matters: The public functions accept ``LanguageModelName | str``.
    Setup summary: Pass the enum value as a string and assert temperature is not forwarded.
    """
    options = _prepare_options_for_model(
        LanguageModelName.AZURE_GPT_62_SOL_2026_1117.value, {"top_p": 0.9}
    )

    assert "temperature" not in options
    assert "top_p" not in options
