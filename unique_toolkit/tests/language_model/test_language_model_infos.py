import json
import os
from datetime import date
from unittest.mock import patch

import pytest

from unique_toolkit.language_model.infos import (
    EncoderName,
    LanguageModel,
    LanguageModelInfo,
    LanguageModelName,
    LanguageModelProvider,
)
from unique_toolkit.language_model.schemas import LanguageModelTokenLimits


class TestLanguageModelInfos:
    def test_can_list_all_defined_models(self):
        models = LanguageModel.list_models()
        expected_models = [
            LanguageModelName.AZURE_GPT_35_TURBO_0125,
            LanguageModelName.AZURE_GPT_4_0613,
            LanguageModelName.AZURE_GPT_4_32K_0613,
            LanguageModelName.AZURE_GPT_4_TURBO_2024_0409,
            LanguageModelName.AZURE_GPT_4o_2024_0513,
            LanguageModelName.AZURE_GPT_4o_2024_0806,
            LanguageModelName.AZURE_GPT_4o_2024_1120,
            LanguageModelName.AZURE_GPT_4o_MINI_2024_0718,
            LanguageModelName.AZURE_o1_MINI_2024_0912,
            LanguageModelName.AZURE_o1_2024_1217,
            LanguageModelName.AZURE_o3_MINI_2025_0131,
            LanguageModelName.AZURE_GPT_45_PREVIEW_2025_0227,
            LanguageModelName.AZURE_GPT_41_2025_0414,
            LanguageModelName.AZURE_GPT_41_MINI_2025_0414,
            LanguageModelName.AZURE_GPT_41_NANO_2025_0414,
            LanguageModelName.AZURE_o3_2025_0416,
            LanguageModelName.AZURE_o4_MINI_2025_0416,
            LanguageModelName.AZURE_MODEL_ROUTER_2025_1118,
            LanguageModelName.ANTHROPIC_CLAUDE_3_7_SONNET,
            LanguageModelName.ANTHROPIC_CLAUDE_3_7_SONNET_THINKING,
            LanguageModelName.ANTHROPIC_CLAUDE_HAIKU_4_5,
            LanguageModelName.ANTHROPIC_CLAUDE_HAIKU_5_5,
            LanguageModelName.ANTHROPIC_CLAUDE_SONNET_4,
            LanguageModelName.ANTHROPIC_CLAUDE_OPUS_4,
            LanguageModelName.ANTHROPIC_CLAUDE_OPUS_4_1,
            LanguageModelName.ANTHROPIC_CLAUDE_OPUS_4_5,
            LanguageModelName.ANTHROPIC_CLAUDE_SONNET_4_5,
            LanguageModelName.ANTHROPIC_CLAUDE_SONNET_4_6,
            LanguageModelName.ANTHROPIC_CLAUDE_SONNET_5,
            LanguageModelName.ANTHROPIC_CLAUDE_SONNET_5_5,
            LanguageModelName.ANTHROPIC_CLAUDE_SONNET_5_6,
            LanguageModelName.ANTHROPIC_CLAUDE_OPUS_4_6,
            LanguageModelName.ANTHROPIC_CLAUDE_OPUS_4_7,
            LanguageModelName.ANTHROPIC_CLAUDE_OPUS_4_8,
            LanguageModelName.ANTHROPIC_CLAUDE_OPUS_5,
            LanguageModelName.ANTHROPIC_CLAUDE_OPUS_5_5,
            LanguageModelName.ANTHROPIC_CLAUDE_OPUS_5_6,
            LanguageModelName.ANTHROPIC_CLAUDE_FABLE_5,
            LanguageModelName.GEMINI_2_0_FLASH,
            LanguageModelName.GEMINI_2_5_FLASH,
            LanguageModelName.GEMINI_2_5_FLASH_LITE,
            LanguageModelName.GEMINI_2_5_FLASH_LITE_PREVIEW_0617,
            LanguageModelName.GEMINI_2_5_FLASH_PREVIEW_0520,
            LanguageModelName.GEMINI_2_5_PRO,
            LanguageModelName.GEMINI_2_5_PRO_EXP_0325,
            LanguageModelName.GEMINI_2_5_PRO_PREVIEW_0605,
            LanguageModelName.GEMINI_3_1_PRO_PREVIEW,
            LanguageModelName.GEMINI_3_6_FLASH,
            LanguageModelName.GEMINI_3_8_FLASH,
            LanguageModelName.GEMINI_3_FLASH_PREVIEW,
            LanguageModelName.GEMINI_3_PRO_PREVIEW,
            LanguageModelName.GEMINI_4_ARGON,
            LanguageModelName.GEMINI_4_CARBON,
            LanguageModelName.GEMINI_4_HYDROGEN,
            LanguageModelName.GROK_4_1_FAST_NON_REASONING,
            LanguageModelName.GROK_4_1_FAST_REASONING,
            LanguageModelName.GROK_4_5,
            LanguageModelName.GROK_4_6,
            LanguageModelName.GROK_4_7,
            LanguageModelName.AZURE_GPT_5_2025_0807,
            LanguageModelName.AZURE_GPT_5_MINI_2025_0807,
            LanguageModelName.AZURE_GPT_5_NANO_2025_0807,
            LanguageModelName.AZURE_GPT_5_CHAT_2025_0807,
            LanguageModelName.AZURE_GPT_5_PRO_2025_1006,
            LanguageModelName.AZURE_GPT_51_2025_1113,
            LanguageModelName.AZURE_GPT_51_THINKING_2025_1113,
            LanguageModelName.AZURE_GPT_51_CHAT_2025_1113,
            LanguageModelName.AZURE_GPT_51_CODEX_2025_1113,
            LanguageModelName.AZURE_GPT_51_CODEX_MINI_2025_1113,
            LanguageModelName.AZURE_GPT_52_2025_1211,
            LanguageModelName.AZURE_GPT_52_CHAT_2025_1211,
            LanguageModelName.AZURE_GPT_54_2026_0305,
            LanguageModelName.AZURE_GPT_54_MINI_2026_0317,
            LanguageModelName.AZURE_GPT_54_PRO_2026_0305,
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
            LanguageModelName.LITELLM_OPENAI_GPT_5,
            LanguageModelName.LITELLM_OPENAI_GPT_5_MINI,
            LanguageModelName.LITELLM_OPENAI_GPT_5_NANO,
            LanguageModelName.LITELLM_OPENAI_GPT_5_CHAT,
            LanguageModelName.LITELLM_OPENAI_GPT_5_PRO,
            LanguageModelName.LITELLM_OPENAI_GPT_51,
            LanguageModelName.LITELLM_OPENAI_GPT_51_THINKING,
            LanguageModelName.LITELLM_OPENAI_GPT_52,
            LanguageModelName.LITELLM_OPENAI_GPT_52_THINKING,
            LanguageModelName.LITELLM_OPENAI_GPT_54,
            LanguageModelName.LITELLM_OPENAI_GPT_54_THINKING,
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
            LanguageModelName.LITELLM_DEEPSEEK_R1,
            LanguageModelName.LITELLM_DEEPSEEK_V3,
            LanguageModelName.LITELLM_DEEPSEEK_V4_PRO,
            LanguageModelName.LITELLM_DEEPSEEK_V4_1_FLASH,
            LanguageModelName.LITELLM_DEEPSEEK_V4_1_FLASH_1017,
            LanguageModelName.LITELLM_GLM_5_1,
            LanguageModelName.LITELLM_GLM_5_2,
            LanguageModelName.LITELLM_PHOENIQS_DEEPSEEK_V4_FLASH,
            LanguageModelName.LITELLM_PHOENIQS_GEMMA_4_31B,
            LanguageModelName.LITELLM_PHOENIQS_GLM_5_2,
            LanguageModelName.LITELLM_PHOENIQS_GLM_5_3_FLASH,
            LanguageModelName.LITELLM_PHOENIQS_LLAMA_4_MAVERICK,
            LanguageModelName.LITELLM_KIMI_K2_6,
            LanguageModelName.LITELLM_KIMI_K3,
            LanguageModelName.LITELLM_KIMI_K3_1_PRO,
            LanguageModelName.LITELLM_AMAZON_ERGO_1_0,
            LanguageModelName.LITELLM_QWEN_3,
            LanguageModelName.LITELLM_QWEN_3_THINKING,
            LanguageModelName.LITELLM_OPENAI_O1,
            LanguageModelName.LITELLM_OPENAI_O3,
            LanguageModelName.LITELLM_OPENAI_O3_DEEP_RESEARCH,
            LanguageModelName.LITELLM_OPENAI_O3_PRO,
            LanguageModelName.LITELLM_OPENAI_O4_MINI,
            LanguageModelName.LITELLM_OPENAI_O4_MINI_DEEP_RESEARCH,
            LanguageModelName.LITELLM_OPENAI_GPT_4_1_MINI,
            LanguageModelName.LITELLM_OPENAI_GPT_4_1_NANO,
            LanguageModelName.VERTEX_CLAUDE_HAIKU_5_5,
            LanguageModelName.VERTEX_CLAUDE_SONNET_4_6,
            LanguageModelName.VERTEX_CLAUDE_SONNET_5,
            LanguageModelName.VERTEX_CLAUDE_SONNET_5_5,
            LanguageModelName.VERTEX_CLAUDE_SONNET_5_6,
            LanguageModelName.VERTEX_CLAUDE_OPUS_4_6,
            LanguageModelName.VERTEX_CLAUDE_OPUS_4_7,
            LanguageModelName.VERTEX_CLAUDE_OPUS_4_8,
            LanguageModelName.VERTEX_CLAUDE_OPUS_5,
            LanguageModelName.VERTEX_CLAUDE_OPUS_5_5,
            LanguageModelName.VERTEX_CLAUDE_OPUS_5_6,
            LanguageModelName.VERTEX_CLAUDE_FABLE_5,
            LanguageModelName.NATIVE_CLAUDE_HAIKU_4_5_20251001,
            LanguageModelName.NATIVE_CLAUDE_HAIKU_5_5,
            LanguageModelName.NATIVE_CLAUDE_SONNET_4_6,
            LanguageModelName.NATIVE_CLAUDE_SONNET_5,
            LanguageModelName.NATIVE_CLAUDE_SONNET_5_5,
            LanguageModelName.NATIVE_CLAUDE_SONNET_5_6,
            LanguageModelName.NATIVE_CLAUDE_OPUS_4_5_20251101,
            LanguageModelName.NATIVE_CLAUDE_OPUS_4_6,
            LanguageModelName.NATIVE_CLAUDE_OPUS_4_7,
            LanguageModelName.NATIVE_CLAUDE_OPUS_4_8,
            LanguageModelName.NATIVE_CLAUDE_OPUS_5,
            LanguageModelName.NATIVE_CLAUDE_OPUS_5_5,
            LanguageModelName.NATIVE_CLAUDE_OPUS_5_6,
            LanguageModelName.NATIVE_CLAUDE_FABLE_5,
            LanguageModelName.VERTEX_GEMINI_3_8_FLASH,
            LanguageModelName.VERTEX_GEMINI_4_ARGON,
            LanguageModelName.VERTEX_GEMINI_4_CARBON,
            LanguageModelName.VERTEX_GEMINI_4_HYDROGEN,
        ]
        assert len(models) == len(expected_models)
        assert all(isinstance(model, LanguageModelInfo) for model in models)
        assert all(model.name for model in models)
        model_names = [model.name for model in models]
        for model_name in expected_models:
            assert model_name in model_names

    def test_get_custom_language_model(self):
        model = LanguageModel("My Custom Model")

        assert model.name == "My Custom Model"
        assert model.provider == LanguageModelProvider.CUSTOM
        assert model.version == "custom"
        assert model.published_at is None
        assert model.info_cutoff_at is None
        assert model.encoder_name == EncoderName.CL100K_BASE
        assert model.token_limit_input == 7_000
        assert model.token_limit_output == 1_000
        assert model.token_limit == 8_000
        assert model.retirement_at == date(2225, 12, 31)
        assert model.deprecated_at == date(2225, 12, 31)
        assert model.retirement_text == "This model is no longer supported."

    def test_get_language_model_returns_custom_model_for_string(self):
        name = "custom"
        assert LanguageModel(name).info == LanguageModelInfo(
            name=name,
            version="custom",
            provider=LanguageModelProvider.CUSTOM,
        )

    @pytest.mark.parametrize(
        "model_name",
        list(LanguageModelName),
        ids=[model_name.name for model_name in LanguageModelName],
    )
    def test_from_name_resolves_enum_member_name_to_same_model(
        self, model_name: LanguageModelName
    ):
        assert LanguageModelInfo.from_name(
            model_name.name
        ) == LanguageModelInfo.from_name(model_name)

    def test_from_name_keeps_unknown_enum_shaped_name_custom(self):
        name = "LITELLM_CUSTOM_CUSTOMER_MODEL"

        model = LanguageModelInfo.from_name(name)

        assert model.name == name
        assert model.provider == LanguageModelProvider.CUSTOM

    # New tests for LanguageModelTokenLimits
    def test_language_model_token_limits_with_input_output(self):
        test_cases = [
            {
                "input": 2000,
                "output": 2000,
                "expected_total": 4000,
                "expected_fraction": 0.5,
            },
            {
                "input": 3000,
                "output": 1000,
                "expected_total": 4000,
                "expected_fraction": 0.75,
            },
            {
                "input": 1000,
                "output": 3000,
                "expected_total": 4000,
                "expected_fraction": 0.25,
            },
        ]

        for case in test_cases:
            limits = LanguageModelTokenLimits(
                token_limit_input=case["input"], token_limit_output=case["output"]
            )
            assert limits.token_limit == case["expected_total"]

    def test_language_model_token_limits_with_total(self):
        limits = LanguageModelTokenLimits(token_limit=10000)  # type: ignore[call-arg]
        assert limits.token_limit_input == 4000
        assert limits.token_limit_output == 6000

    def test_language_model_token_limits_with_total_and_fraction(self):
        limits = LanguageModelTokenLimits(token_limit=10000, fraction_input=0.2)  # type: ignore[call-arg]
        assert isinstance(limits.token_limit_input, int)
        assert isinstance(limits.token_limit_output, int)
        assert limits.token_limit_input == 2000
        assert limits.token_limit_output == 8000

    def test_language_model_token_limits_raises_error_empty(self):
        with pytest.raises(ValueError):
            LanguageModelTokenLimits()  # type: ignore[call-arg]

    def test_rounding_does_not_exceed_token_limit(self):
        limits = LanguageModelTokenLimits(token_limit=2000, fraction_input=0.47)  # type: ignore[call-arg]
        assert isinstance(limits.token_limit_input, int)
        assert isinstance(limits.token_limit_output, int)
        assert isinstance(limits.token_limit, int)
        assert (
            limits.token_limit_input + limits.token_limit_output <= limits.token_limit
        )

    def test_language_model_token_limits_raises_error_for_partial_input(self):
        with pytest.raises(ValueError):
            LanguageModelTokenLimits(token_limit_input=1000)  # type: ignore[call-arg]

        with pytest.raises(ValueError):
            LanguageModelTokenLimits(token_limit_output=1000)  # type: ignore[call-arg]

        with pytest.raises(ValueError):
            LanguageModelTokenLimits(fraction_input=0.5)  # type: ignore[call-arg]

        with pytest.raises(ValueError):
            LanguageModelTokenLimits(token_limit_input=1000, fraction_input=0.5)  # type: ignore[call-arg]

    @pytest.mark.ai
    @pytest.mark.parametrize(
        "model_name",
        [
            LanguageModelName.AZURE_GPT_56_SOL_2026_0709,
            LanguageModelName.AZURE_GPT_56_TERRA_2026_0709,
            LanguageModelName.AZURE_GPT_56_LUNA_2026_0709,
            LanguageModelName.LITELLM_OPENAI_GPT_56_SOL,
            LanguageModelName.LITELLM_OPENAI_GPT_56_TERRA,
            LanguageModelName.LITELLM_OPENAI_GPT_56_LUNA,
        ],
    )
    def test_gpt_56_info_cutoff_matches_openai_knowledge_cutoff(self, model_name):
        """
        Purpose: GPT-5.6 registry cutoff matches OpenAI's knowledge cutoff.
        Why this matters: Unique AI injects info_cutoff_at as Knowledge cutoff;
        Azure's June last-collection date would overstate parametric knowledge.
        Setup summary: Load each GPT-5.6 LanguageModelInfo and assert 2026-02-16.
        """
        model = LanguageModelInfo.from_name(model_name)
        assert model.info_cutoff_at == date(2026, 2, 16)

    @pytest.mark.ai
    def test_gpt_54_mini_token_limits_match_azure_400k_window(self):
        """
        Purpose: GPT-5.4 Mini uses the 272k/128k window, not GPT-5.4's 922k input.
        Why this matters: Azure lists a 400k context with 272k input / 128k output.
        Setup summary: Load AZURE_GPT_54_MINI_2026_0317 and assert token limits.
        """
        model = LanguageModelInfo.from_name(
            LanguageModelName.AZURE_GPT_54_MINI_2026_0317
        )
        assert model.token_limits.token_limit_input == 272_000
        assert model.token_limits.token_limit_output == 128_000
        assert model.info_cutoff_at == date(2025, 8, 31)
        assert model.published_at == date(2026, 3, 17)

    @pytest.mark.ai
    @pytest.mark.parametrize(
        "model_name",
        [
            LanguageModelName.AZURE_GPT_6_ASTRA_2026_0903,
            LanguageModelName.LITELLM_OPENAI_GPT_6_ASTRA,
        ],
    )
    def test_gpt_6_astra_info_cutoff_matches_openai_knowledge_cutoff(self, model_name):
        """
        Purpose: GPT-6 Astra registry cutoff matches OpenAI's published knowledge cutoff.
        Why this matters: Unique AI injects info_cutoff_at as Knowledge cutoff.
        Setup summary: Load each GPT-6 Astra LanguageModelInfo and assert 2026-04-30.
        Source: https://developers.openai.com/api/docs/models/gpt-6-astra
        """
        model = LanguageModelInfo.from_name(model_name)
        assert model.info_cutoff_at == date(2026, 4, 30)
        assert model.token_limits.token_limit_input == 922_000
        assert model.token_limits.token_limit_output == 128_000

    @pytest.mark.ai
    @pytest.mark.parametrize(
        ("model_name", "info_cutoff_at"),
        [
            (LanguageModelName.AZURE_GPT_6_LUNA_2026_0922, date(2026, 5, 18)),
            (LanguageModelName.LITELLM_OPENAI_GPT_6_LUNA, date(2026, 5, 18)),
            (LanguageModelName.AZURE_GPT_6_SOL_2026_0922, date(2026, 4, 20)),
            (LanguageModelName.LITELLM_OPENAI_GPT_6_SOL, date(2026, 4, 20)),
        ],
    )
    def test_gpt_6_luna_and_sol_match_published_limits(
        self, model_name, info_cutoff_at
    ):
        """
        Purpose: GPT-6 Luna and Sol registry facts match the published cards.
        Why this matters: Unique AI injects info_cutoff_at as Knowledge cutoff
        and sizes requests from token_limits.
        Setup summary: Load each Luna and Sol LanguageModelInfo and assert the
        Azure 922k/128k window, the 2026-09-22 version, and the model cutoff.
        Sources:
        https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure
        https://developers.openai.com/api/docs/models/gpt-6-luna
        https://developers.openai.com/api/docs/models/gpt-6-sol
        """
        model = LanguageModelInfo.from_name(model_name)
        assert model.info_cutoff_at == info_cutoff_at
        assert model.published_at == date(2026, 9, 22)
        assert model.version == "2026-09-22"
        assert model.token_limits.token_limit_input == 922_000
        assert model.token_limits.token_limit_output == 128_000
        assert model.default_options["reasoning_effort"] == "medium"
        assert model.supported_reasoning_efforts == [
            "none",
            "low",
            "medium",
            "high",
            "xhigh",
        ]

    @pytest.mark.ai
    def test_gpt_61_sol_matches_published_limits(self):
        """
        Purpose: GPT-6.1 Sol registry facts match the published card.
        Why this matters: Unique AI injects info_cutoff_at as Knowledge cutoff
        and sizes requests from token_limits.
        Setup summary: Load the LiteLLM GPT-6.1 Sol LanguageModelInfo.
        Sources:
        https://developers.openai.com/api/docs/models/gpt-6.1-sol
        https://cdn.openai.com/pdf/38e3efcf-545e-44cd-99ec-2b7eb395f4cc/oai_GPT_6_1_Sol.pdf
        """
        model = LanguageModelInfo.from_name(LanguageModelName.LITELLM_OPENAI_GPT_61_SOL)
        azure = LanguageModelInfo.from_name(
            LanguageModelName.AZURE_GPT_61_SOL_2026_0929
        )
        assert model.info_cutoff_at == date(2026, 4, 30)
        assert azure.info_cutoff_at == date(2026, 4, 30)
        assert model.published_at == date(2026, 9, 29)
        assert azure.published_at == date(2026, 9, 29)
        assert model.version == "2026-09-29"
        assert azure.version == "2026-09-29"
        assert azure.provider == LanguageModelProvider.AZURE
        assert model.provider == LanguageModelProvider.LITELLM
        assert model.token_limits.token_limit_input == 922_000
        assert model.token_limits.token_limit_output == 128_000
        assert model.default_options["reasoning_effort"] == "medium"
        assert model.supported_reasoning_efforts == [
            "low",
            "medium",
            "high",
            "xhigh",
            "max",
        ]

    @pytest.mark.ai
    def test_gpt_61_terra_matches_published_limits(self):
        """
        Purpose: GPT-6.1 Terra registry facts match the published card.
        Why this matters: Unique AI injects info_cutoff_at as Knowledge cutoff
        and sizes requests from token_limits.
        Setup summary: Load the LiteLLM and Azure GPT-6.1 Terra LanguageModelInfo.
        Sources:
        https://developers.openai.com/api/docs/models/gpt-6.1-terra
        https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure
        """
        model = LanguageModelInfo.from_name(
            LanguageModelName.LITELLM_OPENAI_GPT_61_TERRA
        )
        azure = LanguageModelInfo.from_name(
            LanguageModelName.AZURE_GPT_61_TERRA_2026_1026
        )
        assert model.info_cutoff_at == date(2026, 6, 1)
        assert azure.info_cutoff_at == date(2026, 6, 1)
        assert model.published_at == date(2026, 10, 26)
        assert azure.published_at == date(2026, 10, 26)
        assert model.version == "2026-10-26"
        assert azure.version == "2026-10-26"
        assert azure.provider == LanguageModelProvider.AZURE
        assert model.provider == LanguageModelProvider.LITELLM
        assert model.token_limits.token_limit_input == 922_000
        assert model.token_limits.token_limit_output == 128_000
        assert model.default_options["reasoning_effort"] == "medium"
        assert model.supported_reasoning_efforts == [
            "none",
            "low",
            "medium",
            "high",
            "xhigh",
            "max",
        ]

    @pytest.mark.ai
    @pytest.mark.parametrize(
        ("model_name", "provider", "info_cutoff_at"),
        [
            (
                LanguageModelName.AZURE_GPT_62_ASTRA_2026_1117,
                LanguageModelProvider.AZURE,
                date(2026, 5, 18),
            ),
            (
                LanguageModelName.LITELLM_OPENAI_GPT_62_ASTRA,
                LanguageModelProvider.LITELLM,
                date(2026, 5, 18),
            ),
            (
                LanguageModelName.AZURE_GPT_62_SOL_2026_1117,
                LanguageModelProvider.AZURE,
                date(2026, 6, 1),
            ),
            (
                LanguageModelName.LITELLM_OPENAI_GPT_62_SOL,
                LanguageModelProvider.LITELLM,
                date(2026, 6, 1),
            ),
        ],
    )
    def test_gpt_62_matches_published_limits(
        self,
        model_name: LanguageModelName,
        provider: LanguageModelProvider,
        info_cutoff_at: date,
    ):
        """
        Purpose: GPT-6.2 Sol and Astra registry facts match the published cards.
        Why this matters: Unique AI injects info_cutoff_at as Knowledge cutoff,
        sizes requests from token_limits, and must never send effort `none`,
        which the GPT-6.2 API rejects.
        Setup summary: Load each Azure and LiteLLM GPT-6.2 LanguageModelInfo.
        """
        model = LanguageModelInfo.from_name(model_name)
        assert model.provider == provider
        assert model.info_cutoff_at == info_cutoff_at
        assert model.published_at == date(2026, 11, 17)
        assert model.version == "2026-11-17"
        assert model.token_limits.token_limit_input == 922_000
        assert model.token_limits.token_limit_output == 128_000
        assert model.supports_sampling_params is False
        assert model.default_options["reasoning_effort"] == "medium"
        assert model.supported_reasoning_efforts == [
            "low",
            "medium",
            "high",
            "xhigh",
            "max",
        ]

    @pytest.mark.ai
    def test_gpt_63_astra_matches_published_limits(self):
        """
        Purpose: GPT-6.3 Astra registry facts match the OpenAI and Foundry cards.
        Why this matters: Unique AI injects info_cutoff_at as Knowledge cutoff,
        sizes requests from token_limits, and offers only the efforts OpenAI lists.
        Setup summary: Load the Azure GPT-6.3 Astra LanguageModelInfo.
        """
        model = LanguageModelInfo.from_name(
            LanguageModelName.AZURE_GPT_63_ASTRA_2026_1211
        )
        assert model.provider == LanguageModelProvider.AZURE
        assert model.info_cutoff_at == date(2026, 5, 18)
        assert model.published_at == date(2026, 12, 11)
        assert model.version == "2026-12-11"
        assert model.token_limits.token_limit_input == 922_000
        assert model.token_limits.token_limit_output == 128_000
        assert model.supports_sampling_params is False
        assert model.default_options["reasoning_effort"] == "medium"
        assert model.supported_reasoning_efforts == [
            "low",
            "medium",
            "high",
            "xhigh",
            "max",
        ]

    @pytest.mark.ai
    @pytest.mark.parametrize(
        "model_name",
        [
            LanguageModelName.ANTHROPIC_CLAUDE_HAIKU_5_5,
            LanguageModelName.VERTEX_CLAUDE_HAIKU_5_5,
        ],
    )
    def test_claude_haiku_5_5_matches_published_limits(self, model_name):
        """
        Purpose: Claude Haiku 5.5 registry facts match the published model card.
        Why this matters: Unique AI sizes requests from token_limits, validates
        reasoning_effort against supported_reasoning_efforts, and only forces
        tool choice when the model accepts it.
        Setup summary: Load the Anthropic and Vertex LiteLLM LanguageModelInfo.
        Sources:
        https://platform.claude.com/docs/en/models/haiku-5-5/overview
        https://platform.claude.com/docs/en/build-with-claude/effort
        https://platform.claude.com/docs/en/models/haiku-5-5/migration-guide
        """
        model = LanguageModelInfo.from_name(model_name)
        assert model.provider == LanguageModelProvider.LITELLM
        assert model.version == "claude-haiku-5-5"
        assert model.published_at == date(2026, 10, 7)
        assert model.info_cutoff_at == date(2026, 6, 1)
        sonnet = LanguageModelInfo.from_name(
            LanguageModelName.ANTHROPIC_CLAUDE_SONNET_5_5
        )
        # Same published 1M context / 128K output as Sonnet 5.5.
        assert model.token_limits == sonnet.token_limits
        assert model.default_options["reasoning_effort"] == "medium"
        assert model.supported_reasoning_efforts == [
            "low",
            "medium",
            "high",
            "xhigh",
            "max",
        ]
        assert model.supports_forced_tool_choice is True

    @pytest.mark.ai
    @pytest.mark.parametrize("family", ["opus", "sonnet"])
    @pytest.mark.parametrize("route", ["anthropic-", "vertex-", ""])
    def test_claude_5_6__matches_published_facts(self, family: str, route: str):
        """
        Purpose: Every Claude Opus 5.6 and Sonnet 5.6 route carries the published facts.
        Why this matters: Forced tool choice returns a 400 on these models, and an
        unregistered name falls back to a custom model with the wrong limits.
        Setup summary: Load each route from its string value.
        Sources:
        https://platform.claude.com/docs/en/models/opus-5-6/overview
        https://platform.claude.com/docs/en/models/sonnet-5-6/overview
        """
        model = LanguageModelInfo.from_name(
            LanguageModelName(f"litellm:{route}claude-{family}-5-6")
        )
        sonnet = LanguageModelInfo.from_name(
            LanguageModelName.ANTHROPIC_CLAUDE_SONNET_5_5
        )
        assert model.provider == LanguageModelProvider.LITELLM
        assert model.version == f"claude-{family}-5-6"
        assert model.published_at == date(2026, 12, 21)
        assert model.info_cutoff_at == date(2026, 10, 1)
        # Same published 1M context / 128K output as Sonnet 5.5.
        assert model.token_limits == sonnet.token_limits
        assert model.default_options["reasoning_effort"] == "medium"
        assert model.supported_reasoning_efforts == [
            "low",
            "medium",
            "high",
            "xhigh",
            "max",
        ]
        assert model.supports_forced_tool_choice is False

    @pytest.mark.ai
    @pytest.mark.parametrize(
        ("native_name", "alias_name"),
        [
            (
                LanguageModelName.NATIVE_CLAUDE_HAIKU_4_5_20251001,
                LanguageModelName.ANTHROPIC_CLAUDE_HAIKU_4_5,
            ),
            (
                LanguageModelName.NATIVE_CLAUDE_HAIKU_5_5,
                LanguageModelName.ANTHROPIC_CLAUDE_HAIKU_5_5,
            ),
            (
                LanguageModelName.NATIVE_CLAUDE_SONNET_4_6,
                LanguageModelName.ANTHROPIC_CLAUDE_SONNET_4_6,
            ),
            (
                LanguageModelName.NATIVE_CLAUDE_SONNET_5,
                LanguageModelName.ANTHROPIC_CLAUDE_SONNET_5,
            ),
            (
                LanguageModelName.NATIVE_CLAUDE_SONNET_5_5,
                LanguageModelName.ANTHROPIC_CLAUDE_SONNET_5_5,
            ),
            (
                LanguageModelName.NATIVE_CLAUDE_SONNET_5_6,
                LanguageModelName.ANTHROPIC_CLAUDE_SONNET_5_6,
            ),
            (
                LanguageModelName.NATIVE_CLAUDE_OPUS_4_5_20251101,
                LanguageModelName.ANTHROPIC_CLAUDE_OPUS_4_5,
            ),
            (
                LanguageModelName.NATIVE_CLAUDE_OPUS_4_6,
                LanguageModelName.ANTHROPIC_CLAUDE_OPUS_4_6,
            ),
            (
                LanguageModelName.NATIVE_CLAUDE_OPUS_4_7,
                LanguageModelName.ANTHROPIC_CLAUDE_OPUS_4_7,
            ),
            (
                LanguageModelName.NATIVE_CLAUDE_OPUS_4_8,
                LanguageModelName.ANTHROPIC_CLAUDE_OPUS_4_8,
            ),
            (
                LanguageModelName.NATIVE_CLAUDE_OPUS_5,
                LanguageModelName.ANTHROPIC_CLAUDE_OPUS_5,
            ),
            (
                LanguageModelName.NATIVE_CLAUDE_OPUS_5_5,
                LanguageModelName.ANTHROPIC_CLAUDE_OPUS_5_5,
            ),
            (
                LanguageModelName.NATIVE_CLAUDE_OPUS_5_6,
                LanguageModelName.ANTHROPIC_CLAUDE_OPUS_5_6,
            ),
            (
                LanguageModelName.NATIVE_CLAUDE_FABLE_5,
                LanguageModelName.ANTHROPIC_CLAUDE_FABLE_5,
            ),
        ],
    )
    def test_from_name__native_claude_id__matches_anthropic_alias(
        self, native_name, alias_name
    ):
        """
        Purpose: An upstream Claude model id resolves to the same registry facts as
        its anthropic- alias, including the corrected input token limit.
        Why this matters: An unknown id falls back to a custom model, and a space
        that defines the model itself skips the Anthropic token-limit multiplier.
        A turn then keeps far more search context than the same model gets under
        its alias name.
        Setup summary: Load both infos from their string values and compare every
        field except the name.
        """
        native = LanguageModelInfo.from_name(native_name.value)
        alias = LanguageModelInfo.from_name(alias_name.value)

        assert native.name == native_name
        assert native.model_dump(exclude={"name"}) == alias.model_dump(exclude={"name"})


class TestLoadLanguageModelInfosFromEnv:
    """Tests for the _load_from_env classmethod."""

    @pytest.fixture(autouse=True)
    def clear_cache(self):
        """Clear the lru_cache before and after each test."""
        LanguageModelInfo._load_from_env.cache_clear()
        yield
        LanguageModelInfo._load_from_env.cache_clear()

    @patch.dict(os.environ, {}, clear=True)
    def test_returns_empty_dict_when_env_not_set(self):
        result = LanguageModelInfo._load_from_env()
        assert result == {}

    def test_returns_empty_dict_when_env_is_empty(self):
        with patch.dict(os.environ, {LanguageModelInfo._ENV_VAR: ""}):
            result = LanguageModelInfo._load_from_env()
            assert result == {}

    def test_returns_empty_dict_on_invalid_json(self):
        with patch.dict(os.environ, {LanguageModelInfo._ENV_VAR: "not valid json"}):
            result = LanguageModelInfo._load_from_env()
            assert result == {}

    def test_returns_empty_dict_when_json_is_list(self):
        with patch.dict(os.environ, {LanguageModelInfo._ENV_VAR: '["a", "b", "c"]'}):
            result = LanguageModelInfo._load_from_env()
            assert result == {}

    def test_returns_empty_dict_when_json_is_string(self):
        with patch.dict(os.environ, {LanguageModelInfo._ENV_VAR: '"just a string"'}):
            result = LanguageModelInfo._load_from_env()
            assert result == {}

    def test_loads_single_model_info(self):
        model_infos = {
            "AZURE_GPT_4o_CUSTOM": {
                "name": "AZURE_GPT_4o_2024_1120",
                "provider": "AZURE",
                "version": "custom",
                "capabilities": ["function_calling", "streaming", "vision"],
                "token_limits": {"token_limit_input": 3000, "token_limit_output": 150},
            }
        }
        with patch.dict(
            os.environ, {LanguageModelInfo._ENV_VAR: json.dumps(model_infos)}
        ):
            result = LanguageModelInfo._load_from_env()
            assert result == model_infos
            assert "AZURE_GPT_4o_CUSTOM" in result
            assert result["AZURE_GPT_4o_CUSTOM"]["name"] == "AZURE_GPT_4o_2024_1120"

    def test_loads_multiple_model_infos(self):
        model_infos = {
            "AZURE_GPT_4o_CUSTOM": {
                "name": "AZURE_GPT_4o_2024_1120",
                "provider": "AZURE",
                "version": "custom",
                "capabilities": ["function_calling", "streaming", "vision"],
                "token_limits": {"token_limit_input": 3000, "token_limit_output": 150},
            },
            "AZURE_GPT_4o_2024_1120_1234": {
                "name": "AZURE_GPT_4o_2024_1120",
                "provider": "AZURE",
                "version": "custom",
                "capabilities": ["function_calling", "streaming", "vision"],
                "token_limits": {"token_limit_input": 3000, "token_limit_output": 150},
            },
        }
        with patch.dict(
            os.environ, {LanguageModelInfo._ENV_VAR: json.dumps(model_infos)}
        ):
            result = LanguageModelInfo._load_from_env()
            assert len(result) == 2
            assert "AZURE_GPT_4o_CUSTOM" in result
            assert "AZURE_GPT_4o_2024_1120_1234" in result

    def test_skips_invalid_model_info_entries(self):
        model_infos = {
            "VALID_MODEL": {"name": "valid", "provider": "AZURE"},
            "INVALID_MODEL": "not a dict",
        }
        with patch.dict(
            os.environ, {LanguageModelInfo._ENV_VAR: json.dumps(model_infos)}
        ):
            result = LanguageModelInfo._load_from_env()
            assert len(result) == 1
            assert "VALID_MODEL" in result
            assert "INVALID_MODEL" not in result

    def test_key_is_used_for_lookup_not_name_field(self):
        # The key in the dict should be used for lookup, not the "name" field inside
        model_infos = {
            "MY_CUSTOM_KEY": {
                "name": "DIFFERENT_NAME",
                "provider": "AZURE",
            }
        }
        with patch.dict(
            os.environ, {LanguageModelInfo._ENV_VAR: json.dumps(model_infos)}
        ):
            result = LanguageModelInfo._load_from_env()
            assert "MY_CUSTOM_KEY" in result
            assert "DIFFERENT_NAME" not in result


class TestLanguageModelInfoFromEnv:
    """Tests for from_name using environment variable."""

    @pytest.fixture(autouse=True)
    def clear_cache(self):
        """Clear the lru_cache before and after each test."""
        LanguageModelInfo._load_from_env.cache_clear()
        yield
        LanguageModelInfo._load_from_env.cache_clear()

    def test_from_name_uses_env_model_info_when_key_matches(self):
        """Test that LanguageModelInfo.from_name uses env model info when key matches."""
        model_infos = {
            "AZURE_GPT_4o_2024_1120": {
                "name": "AZURE_GPT_4o_2024_1120",
                "provider": "AZURE",
                "version": "custom-version",
                "token_limits": {"token_limit_input": 5000, "token_limit_output": 500},
            }
        }
        with patch.dict(
            os.environ, {LanguageModelInfo._ENV_VAR: json.dumps(model_infos)}
        ):
            model = LanguageModelInfo.from_name(
                LanguageModelName.AZURE_GPT_4o_2024_1120
            )
            assert model.version == "custom-version"
            assert model.token_limits.token_limit_input == 5000
            assert model.token_limits.token_limit_output == 500

    def test_from_name_env_takes_precedence_over_default(self):
        """Test that env model info takes precedence over built-in defaults."""
        # Override a built-in model with custom token limits
        model_infos = {
            "AZURE_GPT_4o_2024_1120": {
                "name": "AZURE_GPT_4o_2024_1120",
                "provider": "AZURE",
                "version": "overridden",
                "token_limits": {"token_limit_input": 1000, "token_limit_output": 100},
            }
        }
        with patch.dict(
            os.environ, {LanguageModelInfo._ENV_VAR: json.dumps(model_infos)}
        ):
            model = LanguageModelInfo.from_name(
                LanguageModelName.AZURE_GPT_4o_2024_1120
            )
            # Should use env values, not defaults
            assert model.version == "overridden"
            assert model.token_limits.token_limit_input == 1000
            assert model.token_limits.token_limit_output == 100

    def test_from_name_preserves_symbolic_env_override(self):
        symbolic_name = "LITELLM_OPENAI_GPT_56_LUNA"
        model_infos = {
            symbolic_name: {
                "name": "customer-luna",
                "provider": "CUSTOM",
                "version": "customer-version",
            }
        }
        with patch.dict(
            os.environ, {LanguageModelInfo._ENV_VAR: json.dumps(model_infos)}
        ):
            model = LanguageModelInfo.from_name(symbolic_name)

        assert model.name == "customer-luna"
        assert model.version == "customer-version"

    def test_from_name_falls_back_to_default_when_key_not_in_env(self):
        """Test that from_name falls back to default when model not in env."""
        model_infos = {
            "SOME_OTHER_MODEL": {
                "name": "SOME_OTHER_MODEL",
                "provider": "AZURE",
                "version": "custom",
            }
        }
        with patch.dict(
            os.environ, {LanguageModelInfo._ENV_VAR: json.dumps(model_infos)}
        ):
            model = LanguageModelInfo.from_name(
                LanguageModelName.AZURE_GPT_4o_2024_1120
            )
            # Should use default values since the key doesn't match
            assert model.version == "2024-11-20"

    def test_language_model_uses_env_model_info(self):
        """Test that LanguageModel wrapper also uses env model info."""
        model_infos = {
            "AZURE_GPT_4o_2024_1120": {
                "name": "AZURE_GPT_4o_2024_1120",
                "provider": "AZURE",
                "version": "env-version",
                "token_limits": {"token_limit_input": 2000, "token_limit_output": 200},
            }
        }
        with patch.dict(
            os.environ, {LanguageModelInfo._ENV_VAR: json.dumps(model_infos)}
        ):
            model = LanguageModel(LanguageModelName.AZURE_GPT_4o_2024_1120)
            assert model.version == "env-version"
            assert model.token_limit_input == 2000
            assert model.token_limit_output == 200

    def test_env_model_with_custom_key(self):
        """Test loading model with a custom key that differs from the name field."""
        model_infos = {
            "MY_CUSTOM_GPT4o": {
                "name": "AZURE_GPT_4o_2024_1120",
                "provider": "AZURE",
                "version": "custom-deployment",
                "token_limits": {"token_limit_input": 3000, "token_limit_output": 300},
            }
        }
        with patch.dict(
            os.environ, {LanguageModelInfo._ENV_VAR: json.dumps(model_infos)}
        ):
            # Looking up by the key, not by the name field inside
            model = LanguageModelInfo.from_name("MY_CUSTOM_GPT4o")
            assert model.name == "AZURE_GPT_4o_2024_1120"
            assert model.version == "custom-deployment"
            assert model.token_limits.token_limit_input == 3000

    def test_env_model_with_all_capabilities(self):
        """Test loading model with full configuration from env."""
        model_infos = {
            "AZURE_GPT_4o_CUSTOM": {
                "name": "AZURE_GPT_4o_2024_1120",
                "provider": "AZURE",
                "version": "custom",
                "capabilities": ["function_calling", "streaming", "vision"],
                "token_limits": {"token_limit_input": 3000, "token_limit_output": 150},
            }
        }
        with patch.dict(
            os.environ, {LanguageModelInfo._ENV_VAR: json.dumps(model_infos)}
        ):
            model = LanguageModelInfo.from_name("AZURE_GPT_4o_CUSTOM")
            assert model.name == "AZURE_GPT_4o_2024_1120"
            assert model.provider == LanguageModelProvider.AZURE
            assert model.version == "custom"
            assert model.token_limits.token_limit_input == 3000
            assert model.token_limits.token_limit_output == 150
