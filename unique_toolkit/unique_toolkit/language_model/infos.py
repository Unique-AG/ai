import json
import logging
import os
from datetime import date
from enum import StrEnum
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, Callable, ClassVar, Optional, Self

import tiktoken
from pydantic import BaseModel, Field
from pydantic.json_schema import SkipJsonSchema
from tokenizers import Tokenizer
from typing_extensions import deprecated

from unique_toolkit._common.pydantic_helpers import get_configuration_dict
from unique_toolkit.language_model.schemas import (
    LanguageModelTokenLimits,
    ReasoningEffort,
    to_reasoning_effort,
)
from unique_toolkit.language_model.settings import ModelFamily, env_settings

_LOGGER = logging.getLogger(__name__)


TypeEncoder = Callable[[str], list[int]]
TypeDecoder = Callable[[list[int]], str]


@lru_cache(maxsize=10)
def get_tokenizer_from_path(path: Path) -> Tokenizer:
    if not path.exists():
        raise FileNotFoundError(f"Tokenizer not found: {path}")
    return Tokenizer.from_file(str(path))


@lru_cache(maxsize=10)
def get_tokenizer_from_tiktoken(tokenizer_name: str) -> tiktoken.Encoding:
    return tiktoken.get_encoding(tokenizer_name)


class LanguageModelName(StrEnum):
    AZURE_GPT_35_TURBO_0125 = "AZURE_GPT_35_TURBO_0125"
    AZURE_GPT_4_0613 = "AZURE_GPT_4_0613"
    AZURE_GPT_4_32K_0613 = "AZURE_GPT_4_32K_0613"
    AZURE_GPT_4_TURBO_2024_0409 = "AZURE_GPT_4_TURBO_2024_0409"
    AZURE_GPT_5_2025_0807 = "AZURE_GPT_5_2025_0807"
    AZURE_GPT_5_MINI_2025_0807 = "AZURE_GPT_5_MINI_2025_0807"
    AZURE_GPT_5_NANO_2025_0807 = "AZURE_GPT_5_NANO_2025_0807"
    AZURE_GPT_5_CHAT_2025_0807 = "AZURE_GPT_5_CHAT_2025_0807"
    AZURE_GPT_5_PRO_2025_1006 = "AZURE_GPT_5_PRO_2025_1006"
    AZURE_GPT_51_2025_1113 = "AZURE_GPT_51_2025_1113"
    AZURE_GPT_51_THINKING_2025_1113 = "AZURE_GPT_51_THINKING_2025_1113"
    AZURE_GPT_51_CHAT_2025_1113 = "AZURE_GPT_51_CHAT_2025_1113"
    AZURE_GPT_51_CODEX_2025_1113 = "AZURE_GPT_51_CODEX_2025_1113"
    AZURE_GPT_51_CODEX_MINI_2025_1113 = "AZURE_GPT_51_CODEX_MINI_2025_1113"
    AZURE_GPT_52_2025_1211 = "AZURE_GPT_52_2025_1211"
    AZURE_GPT_52_CHAT_2025_1211 = "AZURE_GPT_52_CHAT_2025_1211"
    AZURE_GPT_54_2026_0305 = "AZURE_GPT_54_2026_0305"
    AZURE_GPT_54_MINI_2026_0317 = "AZURE_GPT_54_MINI_2026_0317"
    AZURE_GPT_54_PRO_2026_0305 = "AZURE_GPT_54_PRO_2026_0305"
    AZURE_GPT_55_2026_0424 = "AZURE_GPT_55_2026_0424"
    AZURE_GPT_55_PRO_2026_0424 = "AZURE_GPT_55_PRO_2026_0424"
    AZURE_GPT_56_SOL_2026_0709 = "AZURE_GPT_56_SOL_2026_0709"
    AZURE_GPT_56_TERRA_2026_0709 = "AZURE_GPT_56_TERRA_2026_0709"
    AZURE_GPT_56_LUNA_2026_0709 = "AZURE_GPT_56_LUNA_2026_0709"
    AZURE_GPT_6_ASTRA_2026_0903 = "AZURE_GPT_6_ASTRA_2026_0903"
    AZURE_GPT_6_LUNA_2026_0922 = "AZURE_GPT_6_LUNA_2026_0922"
    AZURE_GPT_6_SOL_2026_0922 = "AZURE_GPT_6_SOL_2026_0922"
    AZURE_GPT_61_SOL_2026_0929 = "AZURE_GPT_61_SOL_2026_0929"
    AZURE_GPT_61_TERRA_2026_1026 = "AZURE_GPT_61_TERRA_2026_1026"
    AZURE_GPT_62_ASTRA_2026_1117 = "AZURE_GPT_62_ASTRA_2026_1117"
    AZURE_GPT_62_SOL_2026_1117 = "AZURE_GPT_62_SOL_2026_1117"
    AZURE_GPT_63_ASTRA_2026_1211 = "AZURE_GPT_63_ASTRA_2026_1211"
    AZURE_GPT_4o_2024_0513 = "AZURE_GPT_4o_2024_0513"
    AZURE_GPT_4o_2024_0806 = "AZURE_GPT_4o_2024_0806"
    AZURE_GPT_4o_2024_1120 = "AZURE_GPT_4o_2024_1120"
    AZURE_GPT_4o_MINI_2024_0718 = "AZURE_GPT_4o_MINI_2024_0718"
    AZURE_o1_MINI_2024_0912 = "AZURE_o1_MINI_2024_0912"
    AZURE_o1_2024_1217 = "AZURE_o1_2024_1217"
    AZURE_o3_MINI_2025_0131 = "AZURE_o3_MINI_2025_0131"
    AZURE_GPT_45_PREVIEW_2025_0227 = "AZURE_GPT_45_PREVIEW_2025_0227"
    AZURE_GPT_41_2025_0414 = "AZURE_GPT_41_2025_0414"
    AZURE_GPT_41_MINI_2025_0414 = "AZURE_GPT_41_MINI_2025_0414"
    AZURE_GPT_41_NANO_2025_0414 = "AZURE_GPT_41_NANO_2025_0414"
    AZURE_o3_2025_0416 = "AZURE_o3_2025_0416"
    AZURE_o4_MINI_2025_0416 = "AZURE_o4_MINI_2025_0416"
    AZURE_MODEL_ROUTER_2025_1118 = "AZURE_MODEL_ROUTER_2025_1118"
    ANTHROPIC_CLAUDE_3_7_SONNET = "litellm:anthropic-claude-3-7-sonnet"
    ANTHROPIC_CLAUDE_3_7_SONNET_THINKING = (
        "litellm:anthropic-claude-3-7-sonnet-thinking"
    )
    ANTHROPIC_CLAUDE_HAIKU_4_5 = "litellm:anthropic-claude-haiku-4-5"
    ANTHROPIC_CLAUDE_HAIKU_5_5 = "litellm:anthropic-claude-haiku-5-5"
    ANTHROPIC_CLAUDE_SONNET_4 = "litellm:anthropic-claude-sonnet-4"
    ANTHROPIC_CLAUDE_SONNET_4_5 = "litellm:anthropic-claude-sonnet-4-5"
    ANTHROPIC_CLAUDE_SONNET_4_6 = "litellm:anthropic-claude-sonnet-4-6"
    ANTHROPIC_CLAUDE_SONNET_5 = "litellm:anthropic-claude-sonnet-5"
    ANTHROPIC_CLAUDE_SONNET_5_5 = "litellm:anthropic-claude-sonnet-5-5"
    ANTHROPIC_CLAUDE_SONNET_5_6 = "litellm:anthropic-claude-sonnet-5-6"
    ANTHROPIC_CLAUDE_OPUS_4 = "litellm:anthropic-claude-opus-4"
    ANTHROPIC_CLAUDE_OPUS_4_1 = "litellm:anthropic-claude-opus-4-1"
    ANTHROPIC_CLAUDE_OPUS_4_5 = "litellm:anthropic-claude-opus-4-5"
    ANTHROPIC_CLAUDE_OPUS_4_6 = "litellm:anthropic-claude-opus-4-6"
    ANTHROPIC_CLAUDE_OPUS_4_7 = "litellm:anthropic-claude-opus-4-7"
    ANTHROPIC_CLAUDE_OPUS_4_8 = "litellm:anthropic-claude-opus-4-8"
    ANTHROPIC_CLAUDE_OPUS_5 = "litellm:anthropic-claude-opus-5"
    ANTHROPIC_CLAUDE_OPUS_5_5 = "litellm:anthropic-claude-opus-5-5"
    ANTHROPIC_CLAUDE_OPUS_5_6 = "litellm:anthropic-claude-opus-5-6"
    ANTHROPIC_CLAUDE_FABLE_5 = "litellm:anthropic-claude-fable-5"
    # Upstream Anthropic model ids. LiteLLM serves them next to the anthropic-
    # and vertex- aliases because the Claude Agent SDK calls models by these ids.
    NATIVE_CLAUDE_HAIKU_4_5_20251001 = "litellm:claude-haiku-4-5-20251001"
    NATIVE_CLAUDE_HAIKU_5_5 = "litellm:claude-haiku-5-5"
    NATIVE_CLAUDE_SONNET_4_6 = "litellm:claude-sonnet-4-6"
    NATIVE_CLAUDE_SONNET_5 = "litellm:claude-sonnet-5"
    NATIVE_CLAUDE_SONNET_5_5 = "litellm:claude-sonnet-5-5"
    NATIVE_CLAUDE_SONNET_5_6 = "litellm:claude-sonnet-5-6"
    NATIVE_CLAUDE_OPUS_4_5_20251101 = "litellm:claude-opus-4-5-20251101"
    NATIVE_CLAUDE_OPUS_4_6 = "litellm:claude-opus-4-6"
    NATIVE_CLAUDE_OPUS_4_7 = "litellm:claude-opus-4-7"
    NATIVE_CLAUDE_OPUS_4_8 = "litellm:claude-opus-4-8"
    NATIVE_CLAUDE_OPUS_5 = "litellm:claude-opus-5"
    NATIVE_CLAUDE_OPUS_5_5 = "litellm:claude-opus-5-5"
    NATIVE_CLAUDE_OPUS_5_6 = "litellm:claude-opus-5-6"
    NATIVE_CLAUDE_FABLE_5 = "litellm:claude-fable-5"
    GEMINI_2_0_FLASH = "litellm:gemini-2-0-flash"
    GEMINI_2_5_FLASH = "litellm:gemini-2-5-flash"
    GEMINI_2_5_FLASH_LITE = "litellm:gemini-2-5-flash-lite"
    GEMINI_2_5_FLASH_LITE_PREVIEW_0617 = "litellm:gemini-2-5-flash-lite-preview-06-17"
    GEMINI_2_5_FLASH_PREVIEW_0520 = "litellm:gemini-2-5-flash-preview-05-20"
    GEMINI_2_5_PRO = "litellm:gemini-2-5-pro"
    GEMINI_2_5_PRO_EXP_0325 = "litellm:gemini-2-5-pro-exp-03-25"
    GEMINI_2_5_PRO_PREVIEW_0605 = "litellm:gemini-2-5-pro-preview-06-05"
    GEMINI_3_1_PRO_PREVIEW = "litellm:gemini-3-1-pro-preview"
    GEMINI_3_6_FLASH = "litellm:gemini-3-6-flash"
    GEMINI_3_8_FLASH = "litellm:gemini-3-8-flash"
    GEMINI_3_FLASH_PREVIEW = "litellm:gemini-3-flash-preview"
    GEMINI_3_PRO_PREVIEW = "litellm:gemini-3-pro-preview"
    GEMINI_4_ARGON = "litellm:gemini-4-argon"
    GEMINI_4_CARBON = "litellm:gemini-4-carbon"
    GEMINI_4_HYDROGEN = "litellm:gemini-4-hydrogen"
    GROK_4_1_FAST_NON_REASONING = "litellm:grok-4-1-fast-non-reasoning"
    GROK_4_1_FAST_REASONING = "litellm:grok-4-1-fast-reasoning"
    GROK_4_5 = "litellm:grok-4-5"
    GROK_4_6 = "litellm:grok-4-6"
    GROK_4_7 = "litellm:grok-4-7"
    LITELLM_OPENAI_GPT_5 = "litellm:openai-gpt-5"
    LITELLM_OPENAI_GPT_5_MINI = "litellm:openai-gpt-5-mini"
    LITELLM_OPENAI_GPT_5_NANO = "litellm:openai-gpt-5-nano"
    LITELLM_OPENAI_GPT_5_CHAT = "litellm:openai-gpt-5-chat"
    LITELLM_OPENAI_GPT_5_PRO = "litellm:openai-gpt-5-pro"
    LITELLM_OPENAI_GPT_51 = "litellm:openai-gpt-5-1"
    LITELLM_OPENAI_GPT_51_THINKING = "litellm:openai-gpt-5-1-thinking"
    LITELLM_OPENAI_GPT_52 = "litellm:openai-gpt-5-2"
    LITELLM_OPENAI_GPT_52_THINKING = "litellm:openai-gpt-5-2-thinking"
    LITELLM_OPENAI_GPT_54 = "litellm:openai-gpt-5-4"
    LITELLM_OPENAI_GPT_54_THINKING = "litellm:openai-gpt-5-4-thinking"
    LITELLM_OPENAI_GPT_55 = "litellm:openai-gpt-5-5"
    LITELLM_OPENAI_GPT_55_PRO = "litellm:openai-gpt-5-5-pro"
    LITELLM_OPENAI_GPT_56_SOL = "litellm:openai-gpt-5-6-sol"
    LITELLM_OPENAI_GPT_56_TERRA = "litellm:openai-gpt-5-6-terra"
    LITELLM_OPENAI_GPT_56_LUNA = "litellm:openai-gpt-5-6-luna"
    LITELLM_OPENAI_GPT_6_ASTRA = "litellm:openai-gpt-6-astra"
    LITELLM_OPENAI_GPT_6_LUNA = "litellm:openai-gpt-6-luna"
    LITELLM_OPENAI_GPT_6_SOL = "litellm:openai-gpt-6-sol"
    LITELLM_OPENAI_GPT_61_SOL = "litellm:openai-gpt-6.1-sol"
    LITELLM_OPENAI_GPT_61_TERRA = "litellm:openai-gpt-6.1-terra"
    LITELLM_OPENAI_GPT_62_ASTRA = "litellm:openai-gpt-6.2-astra"
    LITELLM_OPENAI_GPT_62_SOL = "litellm:openai-gpt-6.2-sol"
    LITELLM_OPENAI_O1 = "litellm:openai-o1"
    LITELLM_OPENAI_O3 = "litellm:openai-o3"
    LITELLM_OPENAI_O3_DEEP_RESEARCH = "litellm:openai-o3-deep-research"
    LITELLM_OPENAI_O3_PRO = "litellm:openai-o3-pro"
    LITELLM_OPENAI_O4_MINI = "litellm:openai-o4-mini"
    LITELLM_OPENAI_O4_MINI_DEEP_RESEARCH = "litellm:openai-o4-mini-deep-research"
    LITELLM_OPENAI_GPT_4_1_MINI = "litellm:openai-gpt-4-1-mini"
    LITELLM_OPENAI_GPT_4_1_NANO = "litellm:openai-gpt-4-1-nano"
    LITELLM_DEEPSEEK_R1 = "litellm:deepseek-r1"
    LITELLM_DEEPSEEK_V3 = "litellm:deepseek-v3-1"
    LITELLM_DEEPSEEK_V4_PRO = "litellm:deepseek-v4-pro"
    LITELLM_DEEPSEEK_V4_1_FLASH = "litellm:deepseek-v4-1-flash"
    LITELLM_DEEPSEEK_V4_1_FLASH_1017 = "litellm:deepseek-v4-1-flash-1017"
    LITELLM_GLM_5_1 = "litellm:glm-5.1"
    LITELLM_GLM_5_2 = "litellm:glm-5.2"
    LITELLM_PHOENIQS_DEEPSEEK_V4_FLASH = "litellm:phoeniqs-deepseek-v4-flash"
    LITELLM_PHOENIQS_GEMMA_4_31B = "litellm:phoeniqs-gemma-4-31b"
    LITELLM_PHOENIQS_GLM_5_2 = "litellm:phoeniqs-glm-5.2"
    LITELLM_PHOENIQS_GLM_5_3_FLASH = "litellm:phoeniqs-glm-5.3-flash"
    LITELLM_PHOENIQS_LLAMA_4_MAVERICK = "litellm:phoeniqs-llama-4-maverick"
    LITELLM_KIMI_K2_6 = "litellm:kimi-k2.6"
    LITELLM_KIMI_K3 = "litellm:kimi-k3"
    LITELLM_KIMI_K3_1_PRO = "litellm:kimi-k3.1-pro"
    LITELLM_AMAZON_ERGO_1_0 = "litellm:bedrock-amazon-ergo-1-0"
    LITELLM_QWEN_3 = "litellm:qwen-3-235B-A22B"
    LITELLM_QWEN_3_THINKING = "litellm:qwen-3-235B-A22B-thinking"
    VERTEX_CLAUDE_HAIKU_5_5 = "litellm:vertex-claude-haiku-5-5"
    VERTEX_CLAUDE_SONNET_4_6 = "litellm:vertex-claude-sonnet-4-6"
    VERTEX_CLAUDE_SONNET_5 = "litellm:vertex-claude-sonnet-5"
    VERTEX_CLAUDE_SONNET_5_5 = "litellm:vertex-claude-sonnet-5-5"
    VERTEX_CLAUDE_SONNET_5_6 = "litellm:vertex-claude-sonnet-5-6"
    VERTEX_CLAUDE_OPUS_4_6 = "litellm:vertex-claude-opus-4-6"
    VERTEX_CLAUDE_OPUS_4_7 = "litellm:vertex-claude-opus-4-7"
    VERTEX_CLAUDE_OPUS_4_8 = "litellm:vertex-claude-opus-4-8"
    VERTEX_CLAUDE_OPUS_5 = "litellm:vertex-claude-opus-5"
    VERTEX_CLAUDE_OPUS_5_5 = "litellm:vertex-claude-opus-5-5"
    VERTEX_CLAUDE_OPUS_5_6 = "litellm:vertex-claude-opus-5-6"
    VERTEX_CLAUDE_FABLE_5 = "litellm:vertex-claude-fable-5"
    VERTEX_GEMINI_3_8_FLASH = "litellm:vertex-gemini-3-8-flash"
    VERTEX_GEMINI_4_ARGON = "litellm:vertex-gemini-4-argon"
    VERTEX_GEMINI_4_CARBON = "litellm:vertex-gemini-4-carbon"
    VERTEX_GEMINI_4_HYDROGEN = "litellm:vertex-gemini-4-hydrogen"


class EncoderName(StrEnum):
    O200K_BASE = "o200k_base"
    CL100K_BASE = "cl100k_base"
    QWEN = "qwen"
    DEEPSEEK = "deepseek"

    @property
    def tokenizer_path(self) -> Path:
        base_path = Path(__file__).parent.parent / "_common" / "token" / "tokenizers"
        return base_path / self.value / "tokenizer.json"

    def get_encoder(self) -> TypeEncoder:
        if self.value in {"cl100k_base", "o200k_base"}:
            tokenizer = get_tokenizer_from_tiktoken(self.value)
            return tokenizer.encode

        tokenizer = get_tokenizer_from_path(self.tokenizer_path)
        return lambda text: tokenizer.encode(text).ids

    def get_decoder(self) -> TypeDecoder:
        if self.value in {"cl100k_base", "o200k_base"}:
            tokenizer = get_tokenizer_from_tiktoken(self.value)
            return tokenizer.decode

        tokenizer = get_tokenizer_from_path(self.tokenizer_path)
        return tokenizer.decode


def get_encoder_name(model_name: LanguageModelName) -> EncoderName:
    LMN = LanguageModelName
    match model_name:
        case LMN.AZURE_GPT_35_TURBO_0125:
            return EncoderName.CL100K_BASE
        case (
            LMN.AZURE_GPT_4_0613
            | LMN.AZURE_GPT_4_32K_0613
            | LMN.AZURE_GPT_4_TURBO_2024_0409
        ):
            return EncoderName.CL100K_BASE
        case (
            LMN.AZURE_GPT_4o_2024_0513
            | LMN.AZURE_GPT_4o_2024_0806
            | LMN.AZURE_GPT_4o_MINI_2024_0718
            | LMN.AZURE_GPT_4o_2024_1120
            | LMN.AZURE_GPT_5_2025_0807
            | LMN.AZURE_GPT_5_MINI_2025_0807
            | LMN.AZURE_GPT_5_NANO_2025_0807
            | LMN.AZURE_GPT_5_CHAT_2025_0807
            | LMN.AZURE_GPT_5_PRO_2025_1006
            | LMN.AZURE_GPT_51_2025_1113
            | LMN.AZURE_GPT_51_THINKING_2025_1113
            | LMN.AZURE_GPT_51_CHAT_2025_1113
            | LMN.AZURE_GPT_51_CODEX_2025_1113
            | LMN.AZURE_GPT_51_CODEX_MINI_2025_1113
            | LMN.AZURE_GPT_52_2025_1211
            | LMN.AZURE_GPT_52_CHAT_2025_1211
            | LMN.AZURE_GPT_54_2026_0305
            | LMN.AZURE_GPT_54_MINI_2026_0317
            | LMN.AZURE_GPT_54_PRO_2026_0305
            | LMN.AZURE_GPT_55_2026_0424
            | LMN.AZURE_GPT_55_PRO_2026_0424
            | LMN.AZURE_GPT_56_SOL_2026_0709
            | LMN.AZURE_GPT_56_TERRA_2026_0709
            | LMN.AZURE_GPT_56_LUNA_2026_0709
            | LMN.AZURE_GPT_6_ASTRA_2026_0903
            | LMN.AZURE_GPT_6_LUNA_2026_0922
            | LMN.AZURE_GPT_6_SOL_2026_0922
            | LMN.AZURE_GPT_61_SOL_2026_0929
            | LMN.AZURE_GPT_61_TERRA_2026_1026
            | LMN.AZURE_GPT_62_ASTRA_2026_1117
            | LMN.AZURE_GPT_62_SOL_2026_1117
            | LMN.AZURE_GPT_63_ASTRA_2026_1211
            | LMN.AZURE_MODEL_ROUTER_2025_1118
            | LMN.LITELLM_OPENAI_GPT_5
            | LMN.LITELLM_OPENAI_GPT_5_MINI
            | LMN.LITELLM_OPENAI_GPT_5_NANO
            | LMN.LITELLM_OPENAI_GPT_5_CHAT
            | LMN.LITELLM_OPENAI_GPT_5_PRO
            | LMN.LITELLM_OPENAI_GPT_51
            | LMN.LITELLM_OPENAI_GPT_51_THINKING
            | LMN.LITELLM_OPENAI_GPT_52
            | LMN.LITELLM_OPENAI_GPT_52_THINKING
            | LMN.LITELLM_OPENAI_GPT_54
            | LMN.LITELLM_OPENAI_GPT_54_THINKING
            | LMN.LITELLM_OPENAI_GPT_55
            | LMN.LITELLM_OPENAI_GPT_55_PRO
            | LMN.LITELLM_OPENAI_GPT_56_SOL
            | LMN.LITELLM_OPENAI_GPT_56_TERRA
            | LMN.LITELLM_OPENAI_GPT_56_LUNA
            | LMN.LITELLM_OPENAI_GPT_6_ASTRA
            | LMN.LITELLM_OPENAI_GPT_6_LUNA
            | LMN.LITELLM_OPENAI_GPT_6_SOL
            | LMN.LITELLM_OPENAI_GPT_61_SOL
            | LMN.LITELLM_OPENAI_GPT_61_TERRA
            | LMN.LITELLM_OPENAI_GPT_62_ASTRA
            | LMN.LITELLM_OPENAI_GPT_62_SOL
            | LMN.LITELLM_OPENAI_O1
            | LMN.LITELLM_OPENAI_O3
            | LMN.LITELLM_OPENAI_O3_DEEP_RESEARCH
            | LMN.LITELLM_OPENAI_O4_MINI
            | LMN.LITELLM_OPENAI_O4_MINI_DEEP_RESEARCH
            | LMN.LITELLM_OPENAI_GPT_4_1_MINI
            | LMN.LITELLM_OPENAI_GPT_4_1_NANO
            | LMN.LITELLM_OPENAI_O3_PRO
        ):
            return EncoderName.O200K_BASE
        case _:
            print(
                f"{model_name} is not supported. Please add encoder information. Using default"
            )
            return EncoderName.CL100K_BASE


class LanguageModelProvider(StrEnum):
    AZURE = "AZURE"
    CUSTOM = "CUSTOM"
    LITELLM = "LITELLM"


class ModelCapabilities(StrEnum):
    AUTO_CONTAINER_ONLY = "auto_container_only"
    CHAT_COMPLETIONS_API = "chat_completions_api"
    FUNCTION_CALLING = "function_calling"
    PARALLEL_FUNCTION_CALLING = "parallel_function_calling"
    REASONING = "reasoning"
    REPRODUCIBLE_OUTPUT = "reproducible_output"
    RESPONSES_API = "responses_api"
    STRUCTURED_OUTPUT = "structured_output"
    STREAMING = "streaming"
    VISION = "vision"


_SAMPLING_OPTION_KEYS = (
    "temperature",
    "top_p",
    "topP",
    "logprobs",
    "top_logprobs",
    "topLogprobs",
)
_LOGPROBS_INCLUDE = "message.output_text.logprobs"


class TemperatureBounds(BaseModel):
    min_temperature: float
    max_temperature: float


def _load_custom_encoder(tokenizer_name: str) -> TypeEncoder:
    """Load a custom tokenizer from UNIQUE_CUSTOM_TOKENIZERS_PATH."""
    custom_path = os.getenv("UNIQUE_CUSTOM_TOKENIZERS_PATH")
    if not custom_path:
        raise ValueError(
            "UNIQUE_CUSTOM_TOKENIZERS_PATH must be set to use custom tokenizers"
        )

    tokenizer_path = Path(custom_path) / tokenizer_name / "tokenizer.json"

    tokenizer = get_tokenizer_from_path(tokenizer_path)
    return lambda text: tokenizer.encode(text).ids


def _load_custom_decoder(tokenizer_name: str) -> TypeDecoder:
    """Load a custom tokenizer from UNIQUE_CUSTOM_TOKENIZERS_PATH."""
    custom_path = os.getenv("UNIQUE_CUSTOM_TOKENIZERS_PATH")
    if not custom_path:
        raise ValueError(
            "UNIQUE_CUSTOM_TOKENIZERS_PATH must be set to use custom tokenizers"
        )
    tokenizer_path = Path(custom_path) / tokenizer_name / "tokenizer.json"
    tokenizer = get_tokenizer_from_path(tokenizer_path)
    return tokenizer.decode


_CLAUDE_CONTEXT_WINDOWS = {
    "claude-3-7-sonnet": 200_000,
    "claude-3-7-sonnet-thinking": 200_000,
    "claude-haiku-4-5": 200_000,
    "claude-opus-4": 200_000,
    "claude-opus-4-1": 200_000,
    "claude-opus-4-5": 200_000,
    "claude-opus-4-6": 200_000,
    "claude-sonnet-4": 200_000,
    "claude-sonnet-4-5": 200_000,
    "claude-sonnet-4-6": 200_000,
    "claude-fable-5": 1_000_000,
    "claude-haiku-5-5": 1_000_000,
    "claude-opus-4-7": 1_000_000,
    "claude-opus-4-8": 1_000_000,
    "claude-opus-5": 1_000_000,
    "claude-opus-5-5": 1_000_000,
    "claude-opus-5-6": 1_000_000,
    "claude-sonnet-5": 1_000_000,
    "claude-sonnet-5-5": 1_000_000,
    "claude-sonnet-5-6": 1_000_000,
}


class LanguageModelInfo(BaseModel):
    model_config = get_configuration_dict()
    name: (
        Annotated[str, Field(title="Custom Model Name")]
        | SkipJsonSchema[LanguageModelName]
    ) = Field(title="Model Name", default=LanguageModelName.AZURE_GPT_4o_2024_1120)
    provider: LanguageModelProvider = LanguageModelProvider.AZURE
    family: ModelFamily = ModelFamily.UNKNOWN
    version: str = Field(title="Model Version", default="")

    encoder_name: EncoderName | Annotated[str, Field(title="Custom Encoder Name")] = (
        Field(default=EncoderName.CL100K_BASE, union_mode="left_to_right")
    )

    # TODO: Discuss if this is a sensible defaut
    token_limits: LanguageModelTokenLimits = LanguageModelTokenLimits(
        token_limit_input=7_000, token_limit_output=1_000
    )

    capabilities: list[ModelCapabilities] = [ModelCapabilities.STREAMING]

    info_cutoff_at: (
        Annotated[date, Field(title="Info Cutoff")]
        | Annotated[None, Field(title="Info Cutoff Unknown")]
    ) = None

    published_at: (
        Annotated[date, Field(title="Publishing Date")]
        | Annotated[None, Field(title="Publishing Date Unknown")]
    ) = None

    retirement_at: (
        Annotated[date, Field(title="Retirement Date")]
        | Annotated[None, Field(title="Retirement Date Unknown")]
    ) = date(2225, 12, 31)

    deprecated_at: (
        Annotated[date, Field(title="Deprecated Date")]
        | Annotated[None, Field(title="Deprecated Date Unknown")]
    ) = date(2225, 12, 31)

    retirement_text: str = "This model is no longer supported."

    temperature_bounds: (
        TemperatureBounds | Annotated[None, Field(title="Temperature Bounds Unknown")]
    ) = None

    default_options: dict[str, Any] = {}

    supported_reasoning_efforts: list[ReasoningEffort] | None = None

    # False for models that return HTTP 400 when tool_choice is a named tool or
    # "any". Only "auto" and "none" are accepted there.
    supports_forced_tool_choice: bool = True

    # False for models whose API rejects temperature, top_p, logprobs and
    # top_logprobs (GPT-6.2). See ``drop_unsupported_options``.
    supports_sampling_params: bool = True

    _ENV_VAR: ClassVar[str] = "LANGUAGE_MODEL_INFOS"

    def drop_unsupported_options(self, options: dict[str, Any]) -> None:
        """Remove request options this model's API rejects, in place.

        Works for Chat Completions and Responses options, in snake or camel case.

        Args:
            options (dict[str, Any]): Request options. Mutated in place.
        """
        if self.supports_sampling_params:
            return
        for key in _SAMPLING_OPTION_KEYS:
            options.pop(key, None)
        include = options.get("include")
        if include is None:
            return
        kept = [item for item in include if item != _LOGPROBS_INCLUDE]
        if kept:
            options["include"] = kept
        else:
            del options["include"]

    def get_encoder(self) -> TypeEncoder:
        """Get an encode callable for this model's tokenizer."""
        if isinstance(self.encoder_name, EncoderName):
            return self.encoder_name.get_encoder()
        return _load_custom_encoder(self.encoder_name)

    def get_decoder(self) -> TypeDecoder:
        if isinstance(self.encoder_name, EncoderName):
            return self.encoder_name.get_decoder()
        return _load_custom_decoder(self.encoder_name)

    def resolve_temp_and_reasoning(
        self,
        temperature: float,
        reasoning_effort: str | None,
    ) -> tuple[float, str | None]:
        """Resolve temperature and reasoning_effort together for this model.

        Three-state semantics for ``supported_reasoning_efforts``:

        * ``None``  -- unknown capabilities (pass-through): accept any effort,
          apply defaults, clamp temperature.
        * ``[]``    -- model explicitly has no reasoning support: drop any
          caller-provided effort with a warning.
        * ``[...]`` -- validate effort against this specific list.

        Scenarios handled in order:

        0. Unknown model (supported_reasoning_efforts is None):
           - Apply default_options["reasoning_effort"] if no effort supplied.
           - Pass effort through unchanged (no validation).
           - Force temperature to 1.0 if effort is active (non-"none").
           - Temperature is clamped to declared bounds or [0, inf).

        1. Model does not participate in reasoning_effort
           (supported_reasoning_efforts is []):
           - If the caller provided an effort, warn and drop it (return None).
           - Temperature is clamped to declared bounds or [0, inf).

        2. No effort supplied and model has a default_options["reasoning_effort"]:
           - Silently apply the model default.

        3. Effort not in the model's supported_reasoning_efforts list:
           - Warn and fall back to the first (lightest) supported effort.
           - Temperature is forced to 1.0 via scenario 4.

        4. Active reasoning forces temperature to 1.0 (API requirement).

        After scenarios 0–4, temperature is clamped to the model's declared
        bounds.  Models without declared bounds fall back to [0, inf) — only
        negative temperatures are rejected.

        Returns (resolved_temperature, resolved_reasoning_effort).
        """

        is_reasoning_effort_set = reasoning_effort is not None
        wants_active_reasoning = (
            reasoning_effort is not None and reasoning_effort != "none"
        )

        supported_efforts = self.supported_reasoning_efforts
        temperature_bounds = self.temperature_bounds

        # --- Scenario 0: unknown model (pass-through) ---
        if supported_efforts is None:
            if not is_reasoning_effort_set:
                default = self.default_options.get("reasoning_effort")
                if default is not None:
                    reasoning_effort = default
                    wants_active_reasoning = default != "none"

            if wants_active_reasoning:
                return 1.0, reasoning_effort

            return self._clamp_temperature(
                temperature, temperature_bounds
            ), reasoning_effort

        # --- Scenario 1: model has no reasoning_effort concept ---
        if len(supported_efforts) == 0:
            if is_reasoning_effort_set:
                _LOGGER.warning(
                    "reasoning_effort '%s' was provided but model %s does not "
                    "support reasoning_effort; reasoning_effort will be ignored.",
                    reasoning_effort,
                    self.name,
                )
                reasoning_effort = None
                wants_active_reasoning = False
        else:
            if not is_reasoning_effort_set:
                # --- Scenario 2: no effort supplied — apply model default if one exists ---
                default = self.default_options.get("reasoning_effort")
                if default is not None:
                    reasoning_effort = default
                    wants_active_reasoning = default != "none"
            elif reasoning_effort not in supported_efforts:
                # --- Scenario 3: effort not in the model's declared list ---
                fallback_effort = supported_efforts[0]
                _LOGGER.warning(
                    "reasoning_effort '%s' is not supported by %s "
                    "(supported: %s). falling back to '%s'.",
                    reasoning_effort,
                    self.name,
                    supported_efforts,
                    fallback_effort,
                )
                reasoning_effort = fallback_effort
                wants_active_reasoning = fallback_effort != "none"

        resolved = (
            to_reasoning_effort(reasoning_effort)
            if reasoning_effort is not None
            else None
        )

        # --- Scenario 4: active reasoning forces temperature to 1.0 ---
        if wants_active_reasoning:
            return 1.0, resolved

        return self._clamp_temperature(temperature, temperature_bounds), resolved

    @staticmethod
    def _clamp_temperature(
        temperature: float,
        temperature_bounds: "TemperatureBounds | None",
    ) -> float:
        lo = 0.0
        hi = float("inf")
        if temperature_bounds is not None:
            lo = temperature_bounds.min_temperature
            hi = temperature_bounds.max_temperature

        if temperature < lo or temperature > hi:
            _LOGGER.warning(
                "temperature %.2f is out of bounds [%.2f, %.2f]; it will be clamped.",
                temperature,
                lo,
                hi,
            )
        return round(max(lo, min(hi, temperature)), 2)

    @classmethod
    @lru_cache(maxsize=1)
    def _load_from_env(cls) -> dict[str, dict[str, Any]]:
        """
        Load custom language model infos from environment variable.

        The environment variable should contain a JSON string with a dict of
        LanguageModelInfo-compatible dictionaries. The key is used for model lookup.

        Example:
            LANGUAGE_MODEL_INFOS='{"AZURE_GPT_4o_CUSTOM": {"name": "AZURE_GPT_4o_2024_1120",
            "provider": "AZURE", "version": "custom", "capabilities": ["function_calling",
            "streaming", "vision"], "token_limits": {"token_limit_input": 3000,
            "token_limit_output": 150}}}'

        Returns:
            A dictionary mapping model keys to their info dictionaries.
        """
        env_value = os.getenv(cls._ENV_VAR)
        if not env_value:
            return {}

        try:
            model_infos_dict = json.loads(env_value)
            if not isinstance(model_infos_dict, dict):
                _LOGGER.error(
                    f"{cls._ENV_VAR} must be a JSON dict of model info objects. "
                    f"Got {type(model_infos_dict).__name__} instead."
                )
                return {}

            # Validate each entry in the dictionary
            valid_model_infos: dict[str, dict[str, Any]] = {}
            for model_key, model_info in model_infos_dict.items():
                if not isinstance(model_info, dict):
                    _LOGGER.warning(
                        f"Skipping invalid model info entry '{model_key}' in {cls._ENV_VAR}: "
                        f"expected dict, got {type(model_info).__name__}"
                    )
                    continue

                valid_model_infos[model_key] = model_info

            _LOGGER.debug(
                f"Loaded {len(valid_model_infos)} custom language model infos from {cls._ENV_VAR}"
            )
            return valid_model_infos

        except json.JSONDecodeError:
            _LOGGER.error(
                f"Failed to parse {cls._ENV_VAR} as JSON. "
                "The environment variable should contain a valid JSON dict of model info objects.",
                exc_info=True,
            )
            return {}

    @classmethod
    def from_name(cls, model_name: LanguageModelName | str) -> Self:
        """Build a ``LanguageModelInfo`` for ``model_name`` and apply the per-family
        input-token correction exactly once.

        ``token_limits.token_limit_input`` declared in the case branches below is
        the *advertised* limit. The family multiplier (see
        ``settings.token_limit_multiplier``) compensates for tokenizer mismatches
        and is applied here, at the single bottleneck through which every
        ``from_name`` result flows. Other construction paths
        (``cls(...)`` direct, ``cls.model_validate(dump)``) are intentionally
        *not* corrected, so a corrected info round-trips through pydantic
        without re-shrinking when nested inside parent configs.
        """
        info = cls._construct_from_name(model_name)
        multiplier = env_settings.token_limit_multiplier.get(info.family, 1.0)
        if multiplier != 1.0:
            info.token_limits.token_limit_input = int(
                info.token_limits.token_limit_input * multiplier
            )
        return info

    @classmethod
    def _construct_from_name(cls, model_name: LanguageModelName | str) -> Self:
        requested_model_name = (
            model_name.value
            if isinstance(model_name, LanguageModelName)
            else model_name
        )

        if model_name in LanguageModelName.__members__:
            model_name = LanguageModelName[model_name]

        if model_name in [name.value for name in LanguageModelName]:
            model_name = LanguageModelName(model_name)

        # Check environment variable first - env definitions take precedence
        env_model_infos = cls._load_from_env()
        model_name_str = (
            model_name.value
            if isinstance(model_name, LanguageModelName)
            else model_name
        )
        env_model_name = (
            requested_model_name
            if requested_model_name in env_model_infos
            else model_name_str
        )
        if env_model_name in env_model_infos:
            try:
                return cls.model_validate(env_model_infos[env_model_name])
            except Exception:
                _LOGGER.warning(
                    f"Failed to parse model info for '{env_model_name}' from "
                    f"{cls._ENV_VAR}. Falling back to default definition.",
                    exc_info=True,
                )

        match model_name:
            case LanguageModelName.AZURE_GPT_35_TURBO_0125:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REPRODUCIBLE_OUTPUT,
                    ],
                    version="0125",
                    encoder_name=EncoderName.CL100K_BASE,
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=16385, token_limit_output=4096
                    ),
                    info_cutoff_at=date(2021, 9, 1),
                    published_at=date(2023, 1, 25),
                    retirement_at=date(5, 3, 31),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.AZURE_GPT_4_0613:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="0613",
                    encoder_name=EncoderName.CL100K_BASE,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                    ],
                    token_limits=LanguageModelTokenLimits(token_limit=8192),  # pyright: ignore[reportCallIssue]
                    info_cutoff_at=date(2021, 9, 1),
                    published_at=date(2023, 6, 13),
                    deprecated_at=date(2024, 10, 1),
                    retirement_at=date(2025, 6, 6),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.AZURE_GPT_4_32K_0613:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="1106-preview",
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                    ],
                    encoder_name=EncoderName.CL100K_BASE,
                    token_limits=LanguageModelTokenLimits(token_limit=32768),  # pyright: ignore[reportCallIssue]
                    info_cutoff_at=date(2021, 9, 1),
                    published_at=date(2023, 6, 13),
                    deprecated_at=date(2024, 10, 1),
                    retirement_at=date(2025, 6, 6),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.AZURE_GPT_5_2025_0807:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2025-08-07",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=272000, token_limit_output=128000
                    ),
                    info_cutoff_at=date(2024, 10, 24),
                    published_at=date(2025, 8, 7),
                    deprecated_at=date(2026, 8, 7),
                    retirement_at=date(2026, 8, 7),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=1.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "minimal",
                    },
                    supported_reasoning_efforts=["minimal", "low", "medium", "high"],
                )
            case LanguageModelName.AZURE_GPT_5_MINI_2025_0807:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2025-08-07",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=272000, token_limit_output=128000
                    ),
                    info_cutoff_at=date(2024, 6, 24),
                    published_at=date(2025, 8, 7),
                    deprecated_at=date(2026, 8, 7),
                    retirement_at=date(2026, 8, 7),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=1.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "minimal",
                    },
                    supported_reasoning_efforts=["minimal", "low", "medium", "high"],
                )
            case LanguageModelName.AZURE_GPT_5_NANO_2025_0807:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2025-08-07",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=272000, token_limit_output=128000
                    ),
                    info_cutoff_at=date(2024, 5, 31),
                    published_at=date(2025, 8, 7),
                    deprecated_at=date(2026, 8, 7),
                    retirement_at=date(2026, 8, 7),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=1.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "minimal",
                    },
                    supported_reasoning_efforts=["minimal", "low", "medium", "high"],
                )
            case LanguageModelName.AZURE_GPT_5_CHAT_2025_0807:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2025-08-07",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=128000, token_limit_output=16384
                    ),
                    info_cutoff_at=date(2024, 10, 24),
                    published_at=date(2025, 8, 7),
                    deprecated_at=date(2026, 8, 7),
                    retirement_at=date(2026, 8, 7),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.AZURE_GPT_5_PRO_2025_1006:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2025-10-06",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=272000, token_limit_output=128000
                    ),
                    info_cutoff_at=date(2024, 10, 30),
                    published_at=date(2025, 10, 6),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=1.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "high",
                    },
                    supported_reasoning_efforts=["high"],
                )
            case LanguageModelName.AZURE_GPT_51_2025_1113:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2025-11-13",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=272000, token_limit_output=128000
                    ),
                    info_cutoff_at=date(2024, 9, 30),
                    published_at=date(2025, 11, 13),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=0.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "none",
                    },
                    # Do NOT add "xhigh": xhigh is Codex-only in the GPT-5.1
                    # family. Verified on QA (switzerlandnorth, 2026-09-04):
                    # the deployment accepts reasoning_effort=xhigh on the
                    # wire but returns 0 reasoning tokens (vs ~2'200-2'400 at
                    # "high"), i.e. it silently runs without reasoning.
                    # See UN-25265.
                    supported_reasoning_efforts=["none", "low", "medium", "high"],
                )
            case LanguageModelName.AZURE_GPT_51_THINKING_2025_1113:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2025-11-13",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=272000, token_limit_output=128000
                    ),
                    info_cutoff_at=date(2024, 9, 30),
                    published_at=date(2025, 11, 13),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=1.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "medium",
                    },
                    supported_reasoning_efforts=["low", "medium", "high"],
                )
            case LanguageModelName.AZURE_GPT_51_CHAT_2025_1113:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2025-11-13",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=128_000, token_limit_output=16_384
                    ),
                    info_cutoff_at=date(2024, 9, 30),
                    published_at=date(2025, 11, 13),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=1.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "medium",
                    },
                    supported_reasoning_efforts=["low", "medium", "high"],
                )
            # The GPT-5.1 Codex family supports reasoning_effort="xhigh"
            # (unlike base GPT-5.1, see comment there / UN-25265). No Azure
            # deployment of the Codex models exists yet (as of 2026-09), so
            # the server side could not be verified end-to-end.
            case LanguageModelName.AZURE_GPT_51_CODEX_2025_1113:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2025-11-13",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=272_000, token_limit_output=128_000
                    ),
                    info_cutoff_at=date(2024, 9, 30),
                    published_at=date(2025, 11, 13),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=1.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "medium",
                    },
                    supported_reasoning_efforts=[
                        "none",
                        "low",
                        "medium",
                        "high",
                        "xhigh",
                    ],
                )
            case LanguageModelName.AZURE_GPT_51_CODEX_MINI_2025_1113:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2025-11-13",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=272_000, token_limit_output=128_000
                    ),
                    info_cutoff_at=date(2024, 9, 30),
                    published_at=date(2025, 11, 13),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=1.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "medium",
                    },
                    supported_reasoning_efforts=[
                        "none",
                        "low",
                        "medium",
                        "high",
                        "xhigh",
                    ],
                )
            case LanguageModelName.AZURE_GPT_52_2025_1211:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2025-12-11",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=272_000, token_limit_output=128_000
                    ),
                    info_cutoff_at=date(2024, 9, 30),
                    published_at=date(2025, 12, 11),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=0.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "none",
                    },
                    supported_reasoning_efforts=[
                        "none",
                        "low",
                        "medium",
                        "high",
                        "xhigh",
                    ],
                )
            case LanguageModelName.AZURE_GPT_52_CHAT_2025_1211:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2025-12-11",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=128_000, token_limit_output=16_384
                    ),
                    info_cutoff_at=date(2024, 9, 30),
                    published_at=date(2025, 12, 11),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=1.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "medium",
                    },
                    supported_reasoning_efforts=["low", "medium", "high"],
                )
            case LanguageModelName.AZURE_GPT_54_2026_0305:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2026-03-05",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=922_000, token_limit_output=128_000
                    ),
                    info_cutoff_at=date(2024, 9, 30),
                    published_at=date(2026, 3, 5),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=0.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "none",
                    },
                    supported_reasoning_efforts=[
                        "none",
                        "low",
                        "medium",
                        "high",
                        "xhigh",
                    ],
                )
            case LanguageModelName.AZURE_GPT_54_MINI_2026_0317:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2026-03-17",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=272_000, token_limit_output=128_000
                    ),
                    info_cutoff_at=date(2025, 8, 31),
                    published_at=date(2026, 3, 17),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=0.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "none",
                    },
                    supported_reasoning_efforts=[
                        "none",
                        "low",
                        "medium",
                        "high",
                        "xhigh",
                    ],
                )
            case LanguageModelName.AZURE_GPT_54_PRO_2026_0305:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2026-03-05",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.AUTO_CONTAINER_ONLY,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=922_000, token_limit_output=128_000
                    ),
                    info_cutoff_at=date(2024, 9, 30),
                    published_at=date(2026, 3, 5),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=1.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "medium",
                    },
                    supported_reasoning_efforts=["medium", "high", "xhigh"],
                )
            case LanguageModelName.AZURE_GPT_55_2026_0424:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2026-04-24",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=922_000, token_limit_output=128_000
                    ),
                    info_cutoff_at=date(2025, 12, 1),
                    published_at=date(2026, 4, 24),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=0.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "none",
                    },
                    supported_reasoning_efforts=[
                        "none",
                        "low",
                        "medium",
                        "high",
                        "xhigh",
                    ],
                )
            case LanguageModelName.AZURE_GPT_55_PRO_2026_0424:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2026-04-24",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=922_000, token_limit_output=128_000
                    ),
                    info_cutoff_at=date(2025, 12, 1),
                    published_at=date(2026, 4, 24),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=1.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "medium",
                    },
                    supported_reasoning_efforts=["medium", "high", "xhigh"],
                )
            case (
                LanguageModelName.AZURE_GPT_56_SOL_2026_0709
                | LanguageModelName.AZURE_GPT_56_TERRA_2026_0709
                | LanguageModelName.AZURE_GPT_56_LUNA_2026_0709
            ):
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2026-07-09",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=922_000, token_limit_output=128_000
                    ),
                    info_cutoff_at=date(2026, 2, 16),
                    published_at=date(2026, 7, 9),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=0.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "none",
                    },
                    supported_reasoning_efforts=[
                        "none",
                        "low",
                        "medium",
                        "high",
                        "xhigh",
                    ],
                )
            case LanguageModelName.AZURE_GPT_6_ASTRA_2026_0903:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2026-09-03",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=922_000, token_limit_output=128_000
                    ),
                    info_cutoff_at=date(2026, 4, 30),
                    published_at=date(2026, 9, 3),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=0.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "low",
                    },
                    supported_reasoning_efforts=[
                        "low",
                        "medium",
                        "high",
                        "xhigh",
                    ],
                )
            case (
                LanguageModelName.AZURE_GPT_6_LUNA_2026_0922
                | LanguageModelName.AZURE_GPT_6_SOL_2026_0922
            ):
                info_cutoff_at = {
                    LanguageModelName.AZURE_GPT_6_LUNA_2026_0922: date(2026, 5, 18),
                    LanguageModelName.AZURE_GPT_6_SOL_2026_0922: date(2026, 4, 20),
                }[model_name]
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2026-09-22",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=922_000, token_limit_output=128_000
                    ),
                    info_cutoff_at=info_cutoff_at,
                    published_at=date(2026, 9, 22),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=0.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "medium",
                    },
                    supported_reasoning_efforts=[
                        "none",
                        "low",
                        "medium",
                        "high",
                        "xhigh",
                    ],
                )
            case LanguageModelName.AZURE_GPT_4_TURBO_2024_0409:
                return cls(
                    name=model_name,
                    encoder_name=EncoderName.CL100K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                    ],
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="turbo-2024-04-09",
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=128000, token_limit_output=4096
                    ),
                    info_cutoff_at=date(2023, 12, 1),
                    published_at=date(2024, 4, 9),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.AZURE_GPT_4o_2024_0513:
                return cls(
                    name=model_name,
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                    ],
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2024-05-13",
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=128_000, token_limit_output=4_096
                    ),
                    info_cutoff_at=date(2023, 10, 1),
                    published_at=date(2024, 5, 13),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.AZURE_GPT_4o_2024_0806:
                return cls(
                    name=model_name,
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2024-08-06",
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=128_000, token_limit_output=16_384
                    ),
                    info_cutoff_at=date(2023, 10, 1),
                    published_at=date(2024, 8, 6),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.AZURE_GPT_4o_2024_1120:
                return cls(
                    name=model_name,
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2024-11-20",
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=128_000, token_limit_output=16_384
                    ),
                    info_cutoff_at=date(2023, 10, 1),
                    published_at=date(2024, 11, 20),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.AZURE_GPT_4o_MINI_2024_0718:
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                    ],
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2024-07-18",
                    encoder_name=EncoderName.O200K_BASE,
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=128_000, token_limit_output=16_384
                    ),
                    info_cutoff_at=date(2023, 10, 1),
                    published_at=date(2024, 7, 18),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.AZURE_o1_MINI_2024_0912:
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2024-09-12",
                    encoder_name=EncoderName.O200K_BASE,
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=128_000, token_limit_output=65_536
                    ),
                    info_cutoff_at=date(2023, 10, 1),
                    published_at=date(2024, 9, 12),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=1.0, max_temperature=1.0
                    ),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.AZURE_o1_2024_1217:
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2024-12-17",
                    encoder_name=EncoderName.O200K_BASE,
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=200_000, token_limit_output=100_000
                    ),
                    info_cutoff_at=date(2023, 10, 1),
                    published_at=date(2024, 12, 17),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=1.0, max_temperature=1.0
                    ),
                    supported_reasoning_efforts=["low", "medium", "high"],
                )
            case LanguageModelName.AZURE_o3_MINI_2025_0131:
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                    ],
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2025-01-31",
                    encoder_name=EncoderName.O200K_BASE,
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=200_000, token_limit_output=100_000
                    ),
                    info_cutoff_at=date(2023, 10, 1),
                    published_at=date(2025, 1, 31),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=1.0, max_temperature=1.0
                    ),
                    supported_reasoning_efforts=["low", "medium", "high"],
                )
            case LanguageModelName.AZURE_o3_2025_0416:
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2025-04-16",
                    encoder_name=EncoderName.O200K_BASE,
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=200_000, token_limit_output=100_000
                    ),
                    info_cutoff_at=date(2024, 5, 31),
                    published_at=date(2025, 4, 16),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=1.0, max_temperature=1.0
                    ),
                    supported_reasoning_efforts=["low", "medium", "high"],
                )
            case LanguageModelName.AZURE_o4_MINI_2025_0416:
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2025-04-16",
                    encoder_name=EncoderName.O200K_BASE,
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=200_000, token_limit_output=100_000
                    ),
                    info_cutoff_at=date(2024, 5, 31),
                    published_at=date(2025, 4, 16),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=1.0, max_temperature=1.0
                    ),
                    supported_reasoning_efforts=["low", "medium", "high"],
                )
            case LanguageModelName.AZURE_GPT_45_PREVIEW_2025_0227:
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                    ],
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2025-02-27",
                    encoder_name=EncoderName.O200K_BASE,
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=128_000, token_limit_output=16_384
                    ),
                    info_cutoff_at=date(2023, 10, 1),
                    published_at=date(2025, 2, 27),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.AZURE_GPT_41_2025_0414:
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2025-04-14",
                    encoder_name=EncoderName.O200K_BASE,
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=1_047_576, token_limit_output=32_768
                    ),
                    info_cutoff_at=date(2024, 5, 31),
                    published_at=date(2025, 4, 14),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.AZURE_GPT_41_MINI_2025_0414:
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2025-04-14",
                    encoder_name=EncoderName.O200K_BASE,
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=1_047_576, token_limit_output=32_768
                    ),
                    info_cutoff_at=date(2024, 5, 31),
                    published_at=date(2025, 4, 14),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.AZURE_GPT_41_NANO_2025_0414:
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2025-04-14",
                    encoder_name=EncoderName.O200K_BASE,
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=1_047_576, token_limit_output=32_768
                    ),
                    info_cutoff_at=date(2024, 5, 31),
                    published_at=date(2025, 4, 14),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.AZURE_MODEL_ROUTER_2025_1118:
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2025-11-18",
                    encoder_name=EncoderName.O200K_BASE,
                    token_limits=LanguageModelTokenLimits(
                        # Limit of smallest underlying model; router can route to larger contexts
                        token_limit_input=272_000,
                        token_limit_output=32_768,
                    ),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.ANTHROPIC_CLAUDE_3_7_SONNET:
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.ANTHROPIC,
                    version="claude-3-7-sonnet",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with litellm
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=200_000,
                        token_limit_output=64_000,
                    ),
                    info_cutoff_at=date(2024, 10, 31),
                    published_at=date(2025, 2, 24),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.ANTHROPIC_CLAUDE_3_7_SONNET_THINKING:
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.ANTHROPIC,
                    version="claude-3-7-sonnet-thinking",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with litellm
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=200_000,
                        token_limit_output=64_000,
                    ),
                    info_cutoff_at=date(2024, 10, 31),
                    published_at=date(2025, 2, 24),
                    supported_reasoning_efforts=[],
                )
            case (
                LanguageModelName.ANTHROPIC_CLAUDE_HAIKU_4_5
                | LanguageModelName.NATIVE_CLAUDE_HAIKU_4_5_20251001
            ):
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.ANTHROPIC,
                    version="claude-haiku-4-5",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with litellm
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=200_000,
                        token_limit_output=64_000,
                    ),
                    info_cutoff_at=date(2025, 2, 1),
                    published_at=date(2025, 10, 1),
                    supported_reasoning_efforts=[],
                )
            case (
                LanguageModelName.ANTHROPIC_CLAUDE_HAIKU_5_5
                | LanguageModelName.VERTEX_CLAUDE_HAIKU_5_5
                | LanguageModelName.NATIVE_CLAUDE_HAIKU_5_5
            ):
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.ANTHROPIC,
                    version="claude-haiku-5-5",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with litellm
                    token_limits=LanguageModelTokenLimits(
                        # TODO: Remove the 1.3 adjustment once a proper Claude tokenizer is implemented. UN-24123
                        # 1M context / 128K max output. https://platform.claude.com/docs/en/models/haiku-5-5/overview
                        token_limit_input=int(1_000_000 / 1.3),
                        token_limit_output=int(128_000 / 1.3),
                    ),
                    info_cutoff_at=date(2026, 6, 1),
                    published_at=date(2026, 10, 7),
                    # Effort levels: https://platform.claude.com/docs/en/build-with-claude/effort
                    default_options={"reasoning_effort": "medium"},
                    supported_reasoning_efforts=[
                        "low",
                        "medium",
                        "high",
                        "xhigh",
                        "max",
                    ],
                )
            case LanguageModelName.ANTHROPIC_CLAUDE_SONNET_4:
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.ANTHROPIC,
                    version="claude-sonnet-4",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with litellm
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=200_000,
                        token_limit_output=64_000,
                    ),
                    info_cutoff_at=date(2025, 3, 1),
                    published_at=date(2025, 5, 1),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.ANTHROPIC_CLAUDE_SONNET_4_5:
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.ANTHROPIC,
                    version="claude-sonnet-4-5",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with litellm
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=200_000,
                        token_limit_output=64_000,
                    ),
                    info_cutoff_at=date(2025, 7, 1),
                    published_at=date(2025, 9, 29),
                    supported_reasoning_efforts=[],
                )
            case (
                LanguageModelName.ANTHROPIC_CLAUDE_SONNET_4_6
                | LanguageModelName.VERTEX_CLAUDE_SONNET_4_6
                | LanguageModelName.NATIVE_CLAUDE_SONNET_4_6
            ):
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.ANTHROPIC,
                    version="claude-sonnet-4-6",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with litellm
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=200_000,
                        token_limit_output=64_000,
                    ),
                    info_cutoff_at=date(2026, 1, 1),
                    published_at=date(2026, 2, 17),
                    # Effort includes max. xhigh is not accepted.
                    default_options={"reasoning_effort": "medium"},
                    supported_reasoning_efforts=["low", "medium", "high", "max"],
                )
            case (
                LanguageModelName.ANTHROPIC_CLAUDE_SONNET_5
                | LanguageModelName.VERTEX_CLAUDE_SONNET_5
                | LanguageModelName.NATIVE_CLAUDE_SONNET_5
            ):
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.ANTHROPIC,
                    version="claude-sonnet-5",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with litellm
                    token_limits=LanguageModelTokenLimits(
                        # TODO: Remove the 1.3 adjustment once a proper Claude tokenizer is implemented. UN-24123
                        token_limit_input=int(1_000_000 / 1.3),
                        token_limit_output=int(128_000 / 1.3),
                    ),
                    info_cutoff_at=date(2026, 1, 1),
                    published_at=date(2026, 7, 1),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=1.0, max_temperature=1.0
                    ),
                    # Effort includes xhigh and max.
                    default_options={"reasoning_effort": "medium"},
                    supported_reasoning_efforts=[
                        "low",
                        "medium",
                        "high",
                        "xhigh",
                        "max",
                    ],
                )
            case (
                LanguageModelName.ANTHROPIC_CLAUDE_SONNET_5_5
                | LanguageModelName.VERTEX_CLAUDE_SONNET_5_5
                | LanguageModelName.NATIVE_CLAUDE_SONNET_5_5
            ):
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.ANTHROPIC,
                    version="claude-sonnet-5-5",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with litellm
                    token_limits=LanguageModelTokenLimits(
                        # TODO: Remove the 1.3 adjustment once a proper Claude tokenizer is implemented. UN-24123
                        # 1M context / 128K max output. https://platform.claude.com/docs/en/models/sonnet-5-5/overview
                        token_limit_input=int(1_000_000 / 1.3),
                        token_limit_output=int(128_000 / 1.3),
                    ),
                    info_cutoff_at=date(2026, 6, 1),
                    published_at=date(2026, 9, 28),
                    # Effort includes xhigh and max.
                    default_options={"reasoning_effort": "medium"},
                    supported_reasoning_efforts=[
                        "low",
                        "medium",
                        "high",
                        "xhigh",
                        "max",
                    ],
                    supports_forced_tool_choice=False,
                )
            case (
                LanguageModelName.ANTHROPIC_CLAUDE_SONNET_5_6
                | LanguageModelName.VERTEX_CLAUDE_SONNET_5_6
                | LanguageModelName.NATIVE_CLAUDE_SONNET_5_6
            ):
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.ANTHROPIC,
                    version="claude-sonnet-5-6",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with litellm
                    token_limits=LanguageModelTokenLimits(
                        # TODO: Remove the 1.3 adjustment once a proper Claude tokenizer is implemented. UN-24123
                        # 1M context / 128K max output. https://platform.claude.com/docs/en/models/sonnet-5-6/overview
                        token_limit_input=int(1_000_000 / 1.3),
                        token_limit_output=int(128_000 / 1.3),
                    ),
                    info_cutoff_at=date(2026, 10, 1),
                    published_at=date(2026, 12, 21),
                    # Effort includes xhigh and max. API default is medium.
                    default_options={"reasoning_effort": "medium"},
                    supported_reasoning_efforts=[
                        "low",
                        "medium",
                        "high",
                        "xhigh",
                        "max",
                    ],
                    supports_forced_tool_choice=False,
                )
            case LanguageModelName.ANTHROPIC_CLAUDE_OPUS_4:
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.ANTHROPIC,
                    version="claude-opus-4",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with litellm
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=200_000,
                        token_limit_output=32_000,
                    ),
                    info_cutoff_at=date(2025, 3, 1),
                    published_at=date(2025, 5, 1),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.ANTHROPIC_CLAUDE_OPUS_4_1:
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.ANTHROPIC,
                    version="claude-opus-4-1",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with litellm
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=200_000,
                        token_limit_output=32_000,
                    ),
                    info_cutoff_at=date(2025, 3, 1),
                    published_at=date(2025, 5, 1),
                    supported_reasoning_efforts=[],
                )
            case (
                LanguageModelName.ANTHROPIC_CLAUDE_OPUS_4_5
                | LanguageModelName.NATIVE_CLAUDE_OPUS_4_5_20251101
            ):
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.ANTHROPIC,
                    version="claude-opus-4-5",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with litellm
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=200_000,
                        token_limit_output=64_000,
                    ),
                    info_cutoff_at=date(2025, 8, 1),
                    published_at=date(2025, 11, 13),
                    # No default: a set effort enables thinking, which a forced
                    # tool_choice rejects.
                    # https://platform.claude.com/docs/en/build-with-claude/effort
                    supported_reasoning_efforts=["low", "medium", "high"],
                )
            case (
                LanguageModelName.ANTHROPIC_CLAUDE_OPUS_4_6
                | LanguageModelName.VERTEX_CLAUDE_OPUS_4_6
                | LanguageModelName.NATIVE_CLAUDE_OPUS_4_6
            ):
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.ANTHROPIC,
                    version="claude-opus-4-6",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with litellm
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=200_000,
                        token_limit_output=128_000,
                    ),
                    info_cutoff_at=date(2025, 8, 1),
                    published_at=date(2026, 2, 5),
                    # Effort includes max. xhigh is not accepted.
                    default_options={"reasoning_effort": "medium"},
                    supported_reasoning_efforts=["low", "medium", "high", "max"],
                )
            case (
                LanguageModelName.ANTHROPIC_CLAUDE_OPUS_4_7
                | LanguageModelName.VERTEX_CLAUDE_OPUS_4_7
                | LanguageModelName.NATIVE_CLAUDE_OPUS_4_7
            ):
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.ANTHROPIC,
                    version="claude-opus-4-7",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with litellm
                    token_limits=LanguageModelTokenLimits(
                        # TODO: Remove the 1.3 adjustment once a proper Claude tokenizer is implemented. UN-24123
                        token_limit_input=int(1_000_000 / 1.3),
                        token_limit_output=int(128_000 / 1.3),
                    ),
                    info_cutoff_at=date(2026, 1, 1),
                    published_at=date(2026, 4, 16),
                    # Effort includes xhigh and max.
                    default_options={"reasoning_effort": "medium"},
                    supported_reasoning_efforts=[
                        "low",
                        "medium",
                        "high",
                        "xhigh",
                        "max",
                    ],
                )
            case (
                LanguageModelName.ANTHROPIC_CLAUDE_OPUS_4_8
                | LanguageModelName.VERTEX_CLAUDE_OPUS_4_8
                | LanguageModelName.NATIVE_CLAUDE_OPUS_4_8
            ):
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.ANTHROPIC,
                    version="claude-opus-4-8",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with litellm
                    token_limits=LanguageModelTokenLimits(
                        # TODO: Remove the 1.3 adjustment once a proper Claude tokenizer is implemented. UN-24123
                        token_limit_input=int(1_000_000 / 1.3),
                        token_limit_output=int(128_000 / 1.3),
                    ),
                    info_cutoff_at=date(2026, 1, 1),
                    published_at=date(2026, 5, 28),
                    # Effort includes xhigh and max.
                    default_options={"reasoning_effort": "medium"},
                    supported_reasoning_efforts=[
                        "low",
                        "medium",
                        "high",
                        "xhigh",
                        "max",
                    ],
                )
            case (
                LanguageModelName.ANTHROPIC_CLAUDE_OPUS_5
                | LanguageModelName.VERTEX_CLAUDE_OPUS_5
                | LanguageModelName.NATIVE_CLAUDE_OPUS_5
            ):
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.ANTHROPIC,
                    version="claude-opus-5",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with litellm
                    token_limits=LanguageModelTokenLimits(
                        # TODO: Remove the 1.3 adjustment once a proper Claude tokenizer is implemented. UN-24123
                        token_limit_input=int(1_000_000 / 1.3),
                        token_limit_output=int(128_000 / 1.3),
                    ),
                    info_cutoff_at=date(2026, 5, 1),
                    published_at=date(2026, 7, 24),
                    # Effort includes xhigh and max.
                    default_options={"reasoning_effort": "medium"},
                    supported_reasoning_efforts=[
                        "low",
                        "medium",
                        "high",
                        "xhigh",
                        "max",
                    ],
                )
            case (
                LanguageModelName.ANTHROPIC_CLAUDE_OPUS_5_5
                | LanguageModelName.VERTEX_CLAUDE_OPUS_5_5
                | LanguageModelName.NATIVE_CLAUDE_OPUS_5_5
            ):
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.ANTHROPIC,
                    version="claude-opus-5-5",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with litellm
                    token_limits=LanguageModelTokenLimits(
                        # TODO: Remove the 1.3 adjustment once a proper Claude tokenizer is implemented. UN-24123
                        # 1M context / 128K max output. https://platform.claude.com/docs/en/about-claude/models/overview
                        token_limit_input=int(1_000_000 / 1.3),
                        token_limit_output=int(128_000 / 1.3),
                    ),
                    info_cutoff_at=date(2026, 6, 1),
                    published_at=date(2026, 9, 22),
                    # Effort includes xhigh and max. API default is medium.
                    default_options={"reasoning_effort": "medium"},
                    supported_reasoning_efforts=[
                        "low",
                        "medium",
                        "high",
                        "xhigh",
                        "max",
                    ],
                    supports_forced_tool_choice=False,
                )
            case (
                LanguageModelName.ANTHROPIC_CLAUDE_OPUS_5_6
                | LanguageModelName.VERTEX_CLAUDE_OPUS_5_6
                | LanguageModelName.NATIVE_CLAUDE_OPUS_5_6
            ):
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.ANTHROPIC,
                    version="claude-opus-5-6",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with litellm
                    token_limits=LanguageModelTokenLimits(
                        # TODO: Remove the 1.3 adjustment once a proper Claude tokenizer is implemented. UN-24123
                        # 1M context / 128K max output. https://platform.claude.com/docs/en/models/opus-5-6/overview
                        token_limit_input=int(1_000_000 / 1.3),
                        token_limit_output=int(128_000 / 1.3),
                    ),
                    info_cutoff_at=date(2026, 10, 1),
                    published_at=date(2026, 12, 21),
                    # Effort includes xhigh and max. API default is medium.
                    default_options={"reasoning_effort": "medium"},
                    supported_reasoning_efforts=[
                        "low",
                        "medium",
                        "high",
                        "xhigh",
                        "max",
                    ],
                    supports_forced_tool_choice=False,
                )
            case (
                LanguageModelName.ANTHROPIC_CLAUDE_FABLE_5
                | LanguageModelName.VERTEX_CLAUDE_FABLE_5
                | LanguageModelName.NATIVE_CLAUDE_FABLE_5
            ):
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.ANTHROPIC,
                    version="claude-fable-5",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with litellm
                    token_limits=LanguageModelTokenLimits(
                        # TODO: Remove the 1.3 adjustment once a proper Claude tokenizer is implemented. UN-24123
                        token_limit_input=int(1_000_000 / 1.3),
                        token_limit_output=int(128_000 / 1.3),
                    ),
                    info_cutoff_at=date(2026, 1, 1),
                    published_at=date(2026, 7, 1),
                    # Effort includes xhigh and max.
                    default_options={"reasoning_effort": "medium"},
                    supported_reasoning_efforts=[
                        "low",
                        "medium",
                        "high",
                        "xhigh",
                        "max",
                    ],
                )
            case LanguageModelName.GEMINI_2_0_FLASH:
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.GOOGLE,
                    version="gemini-2-0-flash",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with litellm
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=1_048_576, token_limit_output=8_192
                    ),
                    info_cutoff_at=date(2024, 8, 1),
                    published_at=date(2025, 2, 1),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.GEMINI_2_5_FLASH:
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.GOOGLE,
                    version="gemini-2-5-flash",
                    encoder_name=EncoderName.O200K_BASE,  # TODO:Replace with LLM tokenizer
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=1_048_576, token_limit_output=65_536
                    ),
                    info_cutoff_at=date(2025, 1, day=1),
                    published_at=date(2025, 4, 1),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.GEMINI_2_5_FLASH_LITE:
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.GOOGLE,
                    version="gemini-2-5-flash-lite",
                    encoder_name=EncoderName.O200K_BASE,  # TODO:Replace with LLM tokenizer
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=1_048_576, token_limit_output=65_536
                    ),
                    info_cutoff_at=date(2025, 1, day=1),
                    published_at=date(2025, 7, 1),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.GEMINI_2_5_FLASH_LITE_PREVIEW_0617:
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.GOOGLE,
                    version="gemini-2-5-flash-lite-preview-06-17",
                    encoder_name=EncoderName.O200K_BASE,  # TODO:Replace with LLM tokenizer
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=1_000_000, token_limit_output=64_000
                    ),
                    info_cutoff_at=date(2025, 1, day=1),
                    published_at=date(2025, 6, 17),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.GEMINI_2_5_FLASH_PREVIEW_0520:
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.GOOGLE,
                    version="gemini-2-5-flash-preview-05-20",
                    encoder_name=EncoderName.O200K_BASE,  # TODO:Replace with LLM tokenizer
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=1_048_576, token_limit_output=65_536
                    ),
                    info_cutoff_at=date(2025, 1, day=1),
                    published_at=date(2025, 4, 1),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.GEMINI_2_5_PRO:
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.GOOGLE,
                    version="gemini-2-5-pro",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with litellm
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=1_048_576, token_limit_output=65_536
                    ),
                    info_cutoff_at=date(2025, 1, day=1),
                    published_at=date(2025, 6, 17),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.GEMINI_2_5_PRO_EXP_0325:
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.GOOGLE,
                    version="gemini-2-5-pro-exp-0325",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with litellm
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=1_048_576, token_limit_output=65_536
                    ),
                    info_cutoff_at=date(2025, 1, day=1),
                    published_at=date(2025, 3, 1),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.GEMINI_2_5_PRO_PREVIEW_0605:
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.GOOGLE,
                    version="gemini-2-5-pro-preview-06-05",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with litellm
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=1_048_576, token_limit_output=65_536
                    ),
                    info_cutoff_at=date(2025, 1, day=1),
                    published_at=date(2025, 6, 5),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.GEMINI_3_1_PRO_PREVIEW:
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.GOOGLE,
                    version="gemini-3-1-pro-preview",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with litellm
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=1_048_576, token_limit_output=65_536
                    ),
                    info_cutoff_at=date(2025, 1, day=1),
                    published_at=date(2026, 1, 19),
                    # thinkingLevel is low, medium, or high.
                    default_options={"reasoning_effort": "medium"},
                    supported_reasoning_efforts=["low", "medium", "high"],
                )
            case LanguageModelName.GEMINI_3_6_FLASH:
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.VISION,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.GOOGLE,
                    version="gemini-3-6-flash",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with litellm
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=1_048_576, token_limit_output=65_536
                    ),
                    info_cutoff_at=date(2026, 3, day=1),
                    published_at=date(2026, 7, 21),
                    default_options={"reasoning_effort": "medium"},
                    supported_reasoning_efforts=["minimal", "low", "medium", "high"],
                )
            case (
                LanguageModelName.GEMINI_3_8_FLASH
                | LanguageModelName.VERTEX_GEMINI_3_8_FLASH
            ):
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.GOOGLE,
                    version="gemini-3-8-flash",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with litellm
                    token_limits=LanguageModelTokenLimits(
                        # https://ai.google.dev/gemini-api/docs/models/gemini-3.8-flash
                        token_limit_input=1_048_576,
                        token_limit_output=65_536,
                    ),
                    # https://deepmind.google/models/model-cards/gemini-3-8-flash/
                    info_cutoff_at=date(2026, 3, 1),
                    # https://ai.google.dev/gemini-api/docs/changelog
                    published_at=date(2026, 9, 2),
                    # minimal is rejected; default thinking level is medium when unset.
                    # https://ai.google.dev/gemini-api/docs/models/gemini-3.8-flash
                    default_options={"reasoning_effort": "medium"},
                    supported_reasoning_efforts=["low", "medium", "high"],
                )
            case LanguageModelName.GEMINI_3_FLASH_PREVIEW:
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.GOOGLE,
                    version="gemini-3-flash-preview",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with litellm
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=1_048_576, token_limit_output=65_536
                    ),
                    info_cutoff_at=date(2025, 1, day=1),
                    published_at=date(2025, 12, 17),
                    # thinkingLevel includes minimal. Default when unset is high.
                    default_options={"reasoning_effort": "medium"},
                    supported_reasoning_efforts=["minimal", "low", "medium", "high"],
                )
            case LanguageModelName.GEMINI_3_PRO_PREVIEW:
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.GOOGLE,
                    version="gemini-3-pro-preview",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with litellm
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=1_048_576, token_limit_output=65_536
                    ),
                    info_cutoff_at=date(2025, 1, day=1),
                    published_at=date(2025, 11, 13),
                    # thinkingLevel is low or high.
                    default_options={"reasoning_effort": "low"},
                    supported_reasoning_efforts=["low", "high"],
                )
            case (
                LanguageModelName.GEMINI_4_ARGON
                | LanguageModelName.VERTEX_GEMINI_4_ARGON
            ):
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.GOOGLE,
                    version="gemini-4-argon",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with litellm
                    token_limits=LanguageModelTokenLimits(
                        # Unified 1,048,576 input/output context window; 65,536 single-request output cap.
                        # https://ai.google.dev/gemini-api/docs/models/gemini-4-argon
                        # https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/4-argon
                        token_limit_input=1_048_576,
                        token_limit_output=65_536,
                    ),
                    info_cutoff_at=date(2026, 3, day=1),
                    published_at=date(2026, 10, 13),
                    # Supports thinking_level low, medium (default), and high.
                    # https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-4-argon
                    default_options={"reasoning_effort": "medium"},
                    supported_reasoning_efforts=["low", "medium", "high"],
                )
            case (
                LanguageModelName.GEMINI_4_CARBON
                | LanguageModelName.VERTEX_GEMINI_4_CARBON
            ):
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.GOOGLE,
                    version="gemini-4-carbon",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with litellm
                    token_limits=LanguageModelTokenLimits(
                        # No public model card yet. Limits follow Gemini 4 Argon.
                        # https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-4-carbon/
                        token_limit_input=1_048_576,
                        token_limit_output=65_536,
                    ),
                    published_at=date(2026, 10, 28),
                    # Gemini 4 thinking levels are low, medium (default), and high.
                    # https://ai.google.dev/gemini-api/docs/generate-content/thinking
                    default_options={"reasoning_effort": "medium"},
                    supported_reasoning_efforts=["low", "medium", "high"],
                )
            case (
                LanguageModelName.GEMINI_4_HYDROGEN
                | LanguageModelName.VERTEX_GEMINI_4_HYDROGEN
            ):
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.GOOGLE,
                    version="gemini-4-hydrogen",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with litellm
                    token_limits=LanguageModelTokenLimits(
                        # Unified 1,048,576 context window; 65,536 single-request output cap.
                        # https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/4-hydrogen
                        token_limit_input=1_048_576,
                        token_limit_output=65_536,
                    ),
                    published_at=date(2026, 11, 12),
                    # Google also has xhigh, but LiteLLM can't send it via reasoning_effort yet.
                    # https://docs.litellm.ai/blog/gemini-4-hydrogen
                    default_options={"reasoning_effort": "medium"},
                    supported_reasoning_efforts=["low", "medium", "high"],
                )
            case LanguageModelName.GROK_4_1_FAST_NON_REASONING:
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.XAI,
                    version="grok-4-1-fast-non-reasoning",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with grok tokenizer
                    token_limits=LanguageModelTokenLimits(
                        # Context window is 2_000_000, we leave 200_000 tokens as buffer due to tokenizer mismatch
                        # Assign 90% for input and 10% for output
                        token_limit_input=int(1_800_000 * 0.9),
                        token_limit_output=int(1_800_000 * 0.1),
                    ),
                    info_cutoff_at=date(2024, 11, day=4),
                    published_at=date(2025, 11, 19),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.GROK_4_1_FAST_REASONING:
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.REASONING,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.XAI,
                    version="grok-4-1-fast-reasoning",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with grok tokenizer
                    token_limits=LanguageModelTokenLimits(
                        # Context window is 2_000_000, we leave 200_000 tokens as buffer due to tokenizer mismatch
                        # Assign 90% for input and 10% for output
                        token_limit_input=int(1_800_000 * 0.9),
                        token_limit_output=int(1_800_000 * 0.1),
                    ),
                    info_cutoff_at=date(2024, 11, day=4),
                    published_at=date(2025, 11, 19),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.GROK_4_5:
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.XAI,
                    version="grok-4-5",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with grok tokenizer
                    token_limits=LanguageModelTokenLimits(
                        # Context window is 500_000, we leave 20_000 tokens as buffer due to tokenizer mismatch
                        # Assign 90% for input and 10% for output
                        token_limit_input=int(480_000 * 0.9),
                        token_limit_output=int(480_000 * 0.1),
                    ),
                    info_cutoff_at=date(2026, 2, day=1),
                    published_at=date(2026, 7, 16),
                    default_options={"reasoning_effort": "medium"},
                    supported_reasoning_efforts=["low", "medium", "high"],
                )
            case LanguageModelName.GROK_4_6:
                # Specs from https://docs.x.ai/developers/grok-4-6
                # Announcement date from https://x.ai/news/grok-4-6
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.XAI,
                    version="grok-4-6",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with grok tokenizer
                    token_limits=LanguageModelTokenLimits(
                        # Context window is 500_000, we leave 20_000 tokens as buffer due to tokenizer mismatch
                        # Assign 90% for input and 10% for output
                        token_limit_input=int(480_000 * 0.9),
                        token_limit_output=int(480_000 * 0.1),
                    ),
                    info_cutoff_at=date(2026, 1, day=1),
                    published_at=date(2026, 8, 12),
                    supported_reasoning_efforts=["low", "medium", "high", "xhigh"],
                    default_options={"reasoning_effort": "high"},
                )
            case LanguageModelName.GROK_4_7:
                # Specs from https://docs.x.ai/developers/models/grok-4.7
                # Knowledge cutoff from https://docs.x.ai/developers/models
                # Published 2026-09-21: https://vercel.com/changelog/grok-4-7-now-available-and-40-off-on-ai-gateway-fx-eve
                return cls(
                    name=model_name,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.XAI,
                    version="grok-4.7",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with grok tokenizer
                    token_limits=LanguageModelTokenLimits(
                        # Context window is 500_000, we leave 20_000 tokens as buffer due to tokenizer mismatch
                        # Assign 90% for input and 10% for output
                        token_limit_input=int(480_000 * 0.9),
                        token_limit_output=int(480_000 * 0.1),
                    ),
                    info_cutoff_at=date(2026, 5, day=1),
                    published_at=date(2026, 9, day=21),
                    supported_reasoning_efforts=["low", "medium", "high", "xhigh"],
                    default_options={"reasoning_effort": "high"},
                )
            case LanguageModelName.LITELLM_OPENAI_GPT_5:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.OPENAI,
                    version="gpt-5",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=272000, token_limit_output=128000
                    ),
                    info_cutoff_at=date(2024, 10, 24),
                    published_at=date(2025, 8, 7),
                    deprecated_at=date(2026, 8, 7),
                    retirement_at=date(2026, 8, 7),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=1.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "minimal",
                    },
                    supported_reasoning_efforts=["minimal", "low", "medium", "high"],
                )
            case LanguageModelName.LITELLM_OPENAI_GPT_5_MINI:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.OPENAI,
                    version="gpt-5-mini",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=272000, token_limit_output=128000
                    ),
                    info_cutoff_at=date(2024, 6, 24),
                    published_at=date(2025, 8, 7),
                    deprecated_at=date(2026, 8, 7),
                    retirement_at=date(2026, 8, 7),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=1.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "minimal",
                    },
                    supported_reasoning_efforts=["minimal", "low", "medium", "high"],
                )
            case LanguageModelName.LITELLM_OPENAI_GPT_5_NANO:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.OPENAI,
                    version="gpt-5-nano",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=272000, token_limit_output=128000
                    ),
                    info_cutoff_at=date(2024, 5, 31),
                    published_at=date(2025, 8, 7),
                    deprecated_at=date(2026, 8, 7),
                    retirement_at=date(2026, 8, 7),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=1.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "minimal",
                    },
                    supported_reasoning_efforts=["minimal", "low", "medium", "high"],
                )
            case LanguageModelName.LITELLM_OPENAI_GPT_5_CHAT:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.OPENAI,
                    version="gpt-5-chat",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=128000, token_limit_output=16384
                    ),
                    info_cutoff_at=date(2024, 10, 24),
                    published_at=date(2025, 8, 7),
                    deprecated_at=date(2026, 8, 7),
                    retirement_at=date(2026, 8, 7),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.LITELLM_OPENAI_GPT_5_PRO:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.OPENAI,
                    version="2025-10-06",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=272000, token_limit_output=128000
                    ),
                    info_cutoff_at=date(2024, 10, 30),
                    published_at=date(2025, 10, 6),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=1.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "high",
                    },
                    supported_reasoning_efforts=["high"],
                )
            case LanguageModelName.LITELLM_OPENAI_GPT_51:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.OPENAI,
                    version="2025-11-13",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=272000, token_limit_output=128000
                    ),
                    info_cutoff_at=date(2024, 9, 30),
                    published_at=date(2025, 11, 13),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=0.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "none",
                    },
                    supported_reasoning_efforts=["none", "low", "medium", "high"],
                )
            case LanguageModelName.LITELLM_OPENAI_GPT_51_THINKING:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.OPENAI,
                    version="2025-11-13",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=272000, token_limit_output=128000
                    ),
                    info_cutoff_at=date(2024, 9, 30),
                    published_at=date(2025, 11, 13),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=1.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "medium",
                    },
                    supported_reasoning_efforts=["low", "medium", "high"],
                )
            case LanguageModelName.LITELLM_OPENAI_GPT_52:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.OPENAI,
                    version="2025-12-11",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=272_000, token_limit_output=128_000
                    ),
                    info_cutoff_at=date(2024, 9, 30),
                    published_at=date(2025, 12, 11),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=0.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "none",
                    },
                    supported_reasoning_efforts=[
                        "none",
                        "low",
                        "medium",
                        "high",
                        "xhigh",
                    ],
                )
            case LanguageModelName.LITELLM_OPENAI_GPT_52_THINKING:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.OPENAI,
                    version="2025-12-11",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=272_000, token_limit_output=128_000
                    ),
                    info_cutoff_at=date(2024, 9, 30),
                    published_at=date(2025, 12, 11),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=1.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "medium",
                    },
                    supported_reasoning_efforts=["low", "medium", "high"],
                )
            case LanguageModelName.LITELLM_OPENAI_GPT_54:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.OPENAI,
                    version="2026-03-05",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=922_000, token_limit_output=128_000
                    ),
                    info_cutoff_at=date(2024, 9, 30),
                    published_at=date(2026, 3, 5),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=0.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "none",
                    },
                    supported_reasoning_efforts=[
                        "none",
                        "low",
                        "medium",
                        "high",
                        "xhigh",
                    ],
                )
            case LanguageModelName.LITELLM_OPENAI_GPT_54_THINKING:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.OPENAI,
                    version="2026-03-05",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=922_000, token_limit_output=128_000
                    ),
                    info_cutoff_at=date(2024, 9, 30),
                    published_at=date(2026, 3, 5),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=1.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "medium",
                    },
                    supported_reasoning_efforts=["medium", "high", "xhigh"],
                )
            case LanguageModelName.LITELLM_OPENAI_GPT_55:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.OPENAI,
                    version="2026-04-24",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=922_000, token_limit_output=128_000
                    ),
                    info_cutoff_at=date(2025, 12, 1),
                    published_at=date(2026, 4, 24),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=0.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "none",
                    },
                    supported_reasoning_efforts=[
                        "none",
                        "low",
                        "medium",
                        "high",
                        "xhigh",
                    ],
                )
            case LanguageModelName.LITELLM_OPENAI_GPT_55_PRO:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.OPENAI,
                    version="2026-04-24",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=922_000, token_limit_output=128_000
                    ),
                    info_cutoff_at=date(2025, 12, 1),
                    published_at=date(2026, 4, 24),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=1.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "medium",
                    },
                    supported_reasoning_efforts=["medium", "high", "xhigh"],
                )
            case (
                LanguageModelName.LITELLM_OPENAI_GPT_56_SOL
                | LanguageModelName.LITELLM_OPENAI_GPT_56_TERRA
                | LanguageModelName.LITELLM_OPENAI_GPT_56_LUNA
            ):
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.OPENAI,
                    version="2026-07-09",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=922_000, token_limit_output=128_000
                    ),
                    info_cutoff_at=date(2026, 2, 16),
                    published_at=date(2026, 7, 9),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=0.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "none",
                    },
                    supported_reasoning_efforts=[
                        "none",
                        "low",
                        "medium",
                        "high",
                        "xhigh",
                    ],
                )
            case LanguageModelName.LITELLM_OPENAI_GPT_6_ASTRA:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.OPENAI,
                    version="2026-09-03",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=922_000, token_limit_output=128_000
                    ),
                    info_cutoff_at=date(2026, 4, 30),
                    published_at=date(2026, 9, 3),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=0.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "low",
                    },
                    supported_reasoning_efforts=[
                        "low",
                        "medium",
                        "high",
                        "xhigh",
                    ],
                )
            case (
                LanguageModelName.LITELLM_OPENAI_GPT_6_LUNA
                | LanguageModelName.LITELLM_OPENAI_GPT_6_SOL
            ):
                info_cutoff_at = {
                    LanguageModelName.LITELLM_OPENAI_GPT_6_LUNA: date(2026, 5, 18),
                    LanguageModelName.LITELLM_OPENAI_GPT_6_SOL: date(2026, 4, 20),
                }[model_name]
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.OPENAI,
                    version="2026-09-22",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=922_000, token_limit_output=128_000
                    ),
                    info_cutoff_at=info_cutoff_at,
                    published_at=date(2026, 9, 22),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=0.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "medium",
                    },
                    supported_reasoning_efforts=[
                        "none",
                        "low",
                        "medium",
                        "high",
                        "xhigh",
                    ],
                )
            case (
                LanguageModelName.AZURE_GPT_61_SOL_2026_0929
                | LanguageModelName.LITELLM_OPENAI_GPT_61_SOL
            ):
                # https://developers.openai.com/api/docs/models/gpt-6.1-sol
                # Foundry GA 2026-09-29:
                # https://techcommunity.microsoft.com/blog/azure-ai-foundry-blog/introducing-gpt-6-1-sol-in-microsoft-foundry-advanced-intelligence-optimized-for/4560811
                # Context 1,050,000 with 128,000 max output → 922,000 max input.
                # `none` is not a reasoning effort. `max` is documented.
                provider = (
                    LanguageModelProvider.AZURE
                    if model_name is LanguageModelName.AZURE_GPT_61_SOL_2026_0929
                    else LanguageModelProvider.LITELLM
                )
                return cls(
                    name=model_name,
                    provider=provider,
                    family=ModelFamily.OPENAI,
                    version="2026-09-29",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=922_000, token_limit_output=128_000
                    ),
                    info_cutoff_at=date(2026, 4, 30),
                    published_at=date(2026, 9, 29),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=0.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "medium",
                    },
                    supported_reasoning_efforts=[
                        "low",
                        "medium",
                        "high",
                        "xhigh",
                        "max",
                    ],
                )
            case (
                LanguageModelName.AZURE_GPT_61_TERRA_2026_1026
                | LanguageModelName.LITELLM_OPENAI_GPT_61_TERRA
            ):
                # https://developers.openai.com/api/docs/models/gpt-6.1-terra
                # Foundry GA 2026-10-26, version 2026-10-26:
                # https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure
                # https://techcommunity.microsoft.com/blog/azure-ai-foundry-blog/gpt-6-1-terra-now-generally-available-in-microsoft-foundry-build-agents-that-see/4567769
                # Context 1,050,000 with 128,000 max output → 922,000 max input.
                # `none` and `max` are documented reasoning efforts.
                provider = (
                    LanguageModelProvider.AZURE
                    if model_name is LanguageModelName.AZURE_GPT_61_TERRA_2026_1026
                    else LanguageModelProvider.LITELLM
                )
                return cls(
                    name=model_name,
                    provider=provider,
                    family=ModelFamily.OPENAI,
                    version="2026-10-26",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=922_000, token_limit_output=128_000
                    ),
                    info_cutoff_at=date(2026, 6, 1),
                    published_at=date(2026, 10, 26),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=0.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "medium",
                    },
                    supported_reasoning_efforts=[
                        "none",
                        "low",
                        "medium",
                        "high",
                        "xhigh",
                        "max",
                    ],
                )
            case (
                LanguageModelName.AZURE_GPT_62_ASTRA_2026_1117
                | LanguageModelName.AZURE_GPT_62_SOL_2026_1117
                | LanguageModelName.LITELLM_OPENAI_GPT_62_ASTRA
                | LanguageModelName.LITELLM_OPENAI_GPT_62_SOL
            ):
                # The API rejects `none`; the other efforts mirror GPT-6.1 Sol
                # because OpenAI does not list them for GPT-6.2.
                provider = (
                    LanguageModelProvider.AZURE
                    if model_name
                    in (
                        LanguageModelName.AZURE_GPT_62_ASTRA_2026_1117,
                        LanguageModelName.AZURE_GPT_62_SOL_2026_1117,
                    )
                    else LanguageModelProvider.LITELLM
                )
                info_cutoff_at = (
                    date(2026, 5, 18)
                    if model_name
                    in (
                        LanguageModelName.AZURE_GPT_62_ASTRA_2026_1117,
                        LanguageModelName.LITELLM_OPENAI_GPT_62_ASTRA,
                    )
                    else date(2026, 6, 1)
                )
                return cls(
                    name=model_name,
                    provider=provider,
                    family=ModelFamily.OPENAI,
                    version="2026-11-17",
                    supports_sampling_params=False,
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=922_000, token_limit_output=128_000
                    ),
                    info_cutoff_at=info_cutoff_at,
                    published_at=date(2026, 11, 17),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=0.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "medium",
                    },
                    supported_reasoning_efforts=[
                        "low",
                        "medium",
                        "high",
                        "xhigh",
                        "max",
                    ],
                )
            case LanguageModelName.AZURE_GPT_63_ASTRA_2026_1211:
                # OpenAI's migration guide keeps GPT-6.2 Astra's settings, so the
                # sampling-parameter ban and the default effort mirror it.
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.AZURE,
                    family=ModelFamily.OPENAI,
                    version="2026-12-11",
                    supports_sampling_params=False,
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.PARALLEL_FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=922_000, token_limit_output=128_000
                    ),
                    info_cutoff_at=date(2026, 5, 18),
                    published_at=date(2026, 12, 11),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=0.0, max_temperature=1.0
                    ),
                    default_options={
                        "reasoning_effort": "medium",
                    },
                    supported_reasoning_efforts=[
                        "low",
                        "medium",
                        "high",
                        "xhigh",
                        "max",
                    ],
                )
            case LanguageModelName.LITELLM_OPENAI_O1:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.OPENAI,
                    version="2024-12-17",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=200_000, token_limit_output=100_000
                    ),
                    info_cutoff_at=date(2023, 10, 1),
                    published_at=date(2024, 12, 17),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=1.0, max_temperature=1.0
                    ),
                    supported_reasoning_efforts=["low", "medium", "high"],
                )
            case LanguageModelName.LITELLM_OPENAI_O3:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.OPENAI,
                    version="2025-04-16",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=200_000, token_limit_output=100_000
                    ),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=1.0, max_temperature=1.0
                    ),
                    published_at=date(2025, 4, 16),
                    info_cutoff_at=date(2024, 6, 1),
                    supported_reasoning_efforts=["low", "medium", "high"],
                )
            case LanguageModelName.LITELLM_OPENAI_O3_DEEP_RESEARCH:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.OPENAI,
                    version="2025-06-26",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=200_000, token_limit_output=100_000
                    ),
                    published_at=date(2025, 4, 16),
                    info_cutoff_at=date(2024, 6, 1),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.LITELLM_OPENAI_O3_PRO:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.OPENAI,
                    version="2025-06-10",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=200_000, token_limit_output=100_000
                    ),
                    published_at=date(2025, 6, 10),
                    info_cutoff_at=date(2024, 6, 1),
                    supported_reasoning_efforts=["low", "medium", "high"],
                )
            case LanguageModelName.LITELLM_OPENAI_O4_MINI:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.OPENAI,
                    version="2025-04-16",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=200_000, token_limit_output=100_000
                    ),
                    published_at=date(2025, 4, 16),
                    info_cutoff_at=date(2024, 6, 1),
                    temperature_bounds=TemperatureBounds(
                        min_temperature=1.0, max_temperature=1.0
                    ),
                    supported_reasoning_efforts=["low", "medium", "high"],
                )
            case LanguageModelName.LITELLM_OPENAI_O4_MINI_DEEP_RESEARCH:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.OPENAI,
                    version="2025-06-26",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=200_000, token_limit_output=100_000
                    ),
                    published_at=date(2025, 4, 16),
                    info_cutoff_at=date(2024, 6, 1),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.LITELLM_OPENAI_GPT_4_1_MINI:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.OPENAI,
                    version="2025-04-14",
                    encoder_name=EncoderName.O200K_BASE,
                    published_at=date(2025, 4, 14),
                    info_cutoff_at=date(2024, 6, 1),
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=1_047_576, token_limit_output=32_768
                    ),
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.LITELLM_OPENAI_GPT_4_1_NANO:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.OPENAI,
                    version="2025-04-14",
                    encoder_name=EncoderName.O200K_BASE,
                    published_at=date(2025, 4, 14),
                    info_cutoff_at=date(2024, 6, 1),
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=1_047_576, token_limit_output=32_768
                    ),
                    capabilities=[
                        ModelCapabilities.CHAT_COMPLETIONS_API,
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.RESPONSES_API,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.VISION,
                    ],
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.LITELLM_DEEPSEEK_R1:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.DEEPSEEK,
                    version="deepseek-r1",
                    encoder_name=EncoderName.DEEPSEEK,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.REASONING,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=64_000, token_limit_output=4_000
                    ),
                    published_at=date(2025, 1, 25),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.LITELLM_DEEPSEEK_V3:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.DEEPSEEK,
                    version="deepseek-v3-1",
                    encoder_name=EncoderName.DEEPSEEK,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.REASONING,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=128_000, token_limit_output=4_000
                    ),
                    published_at=date(2025, 8, 1),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.LITELLM_DEEPSEEK_V4_PRO:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.DEEPSEEK,
                    version="deepseek-v4-pro",
                    encoder_name=EncoderName.DEEPSEEK,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.STREAMING,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=1_000_000, token_limit_output=384_000
                    ),
                    published_at=date(2026, 1, 1),
                    # reasoning_effort is high or max.
                    default_options={"reasoning_effort": "high"},
                    supported_reasoning_efforts=["high", "max"],
                )
            case LanguageModelName.LITELLM_DEEPSEEK_V4_1_FLASH:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.DEEPSEEK,
                    version="deepseek-v4-1-flash",
                    encoder_name=EncoderName.DEEPSEEK,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                    ],
                    # 1M context and 384K max output. Alibaba Model Studio lists
                    # max input 1_000_000 and max output 393_216; Together serves
                    # maxTokens 384_000.
                    # https://www.alibabacloud.com/help/en/model-studio/deepseek-v4-1-flash
                    # https://pi.dev/models/together/deepseek-ai-deepseek-v4-1-flash
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=1_000_000, token_limit_output=384_000
                    ),
                    # Together's route rejects reasoning_effort for this model;
                    # it reasons by default.
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.LITELLM_DEEPSEEK_V4_1_FLASH_1017:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.DEEPSEEK,
                    version="deepseek-v4-1-flash-1017",
                    encoder_name=EncoderName.DEEPSEEK,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                    ],
                    # 1M context and 384K max output. Alibaba Model Studio lists
                    # max input 1_000_000 and max output 393_216; Together serves
                    # maxTokens 384_000.
                    # https://www.alibabacloud.com/help/en/model-studio/deepseek-v4-1-flash
                    # https://pi.dev/models/together/deepseek-ai-deepseek-v4-1-flash
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=1_000_000, token_limit_output=384_000
                    ),
                    # Together's route rejects reasoning_effort for this model;
                    # it reasons by default.
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.LITELLM_GLM_5_1:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.ZAI,
                    version="glm-5.1",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.STREAMING,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=200_000, token_limit_output=128_000
                    ),
                    published_at=date(2026, 1, 1),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.LITELLM_GLM_5_2:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.ZAI,
                    version="glm-5.2",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.STREAMING,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=256_000, token_limit_output=128_000
                    ),  # GLM-5.2 supports up to a 1_000_000 token context window. Together AI is supporting however only up to 256_000 tokens.
                    published_at=date(2026, 1, 1),
                    supported_reasoning_efforts=[],
                )
            # Phoeniqs publishes one combined context-window figure (max tokens per API call), not separate input/output limits, so token_limit_input==token_limit_output below — note the deprecated `LanguageModelTokenLimits.token_limit` sums these to 2x Phoeniqs' real per-call cap. https://documentation.phoeniqs.com/maas/active-models/
            case LanguageModelName.LITELLM_PHOENIQS_DEEPSEEK_V4_FLASH:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.DEEPSEEK,
                    version="deepseek-v4-flash-0731",
                    encoder_name=EncoderName.DEEPSEEK,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.STREAMING,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=1_000_000, token_limit_output=1_000_000
                    ),
                    published_at=date(2026, 7, 31),  # HF repo creation date
                    # Phoeniqs accepts low, high, and max.
                    default_options={"reasoning_effort": "low"},
                    supported_reasoning_efforts=["low", "high", "max"],
                )
            case LanguageModelName.LITELLM_PHOENIQS_GEMMA_4_31B:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.GOOGLE,
                    version="gemma-4-31b-it-fp8-block",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.VISION,
                        ModelCapabilities.STREAMING,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=131_072, token_limit_output=131_072
                    ),
                    published_at=date(2026, 4, 3),  # HF repo creation date
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.LITELLM_PHOENIQS_GLM_5_2:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.ZAI,
                    version="glm-5.2",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.STREAMING,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=131_072, token_limit_output=131_072
                    ),
                    published_at=date(
                        2026, 6, 16
                    ),  # HF repo creation date — unlike the
                    # Together AI entry above, not an unsourced placeholder.
                    # Phoeniqs accepts low and high.
                    default_options={"reasoning_effort": "low"},
                    supported_reasoning_efforts=["low", "high"],
                )
            case LanguageModelName.LITELLM_PHOENIQS_GLM_5_3_FLASH:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.ZAI,
                    version="glm-5.3-flash",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        # Context window is 1_000_000, we leave 100_000 tokens as buffer due to tokenizer mismatch
                        # Assign 90% for input and 10% for output
                        token_limit_input=int(900_000 * 0.9),
                        token_limit_output=int(900_000 * 0.1),
                    ),
                    published_at=date(2026, 8, 25),  # HF repo creation date
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.LITELLM_PHOENIQS_LLAMA_4_MAVERICK:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.META,
                    version="llama-4-maverick",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.VISION,
                        ModelCapabilities.STREAMING,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        # Context window is 1_048_576, we leave 100_000 tokens as buffer due to tokenizer mismatch
                        # Assign 90% for input and 10% for output
                        token_limit_input=int(948_576 * 0.9),
                        token_limit_output=int(948_576 * 0.1),
                    ),
                    published_at=date(2025, 6, 12),  # HF repo creation date
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.LITELLM_KIMI_K2_6:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.KIMI,
                    version="kimi-k2.6",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.STREAMING,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=256_000, token_limit_output=32_000
                    ),
                    published_at=date(2026, 1, 1),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.LITELLM_KIMI_K3:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.KIMI,
                    version="kimi-k3",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=1_000_000,
                        token_limit_output=128_000,
                    ),
                    published_at=date(2026, 7, 27),
                    default_options={"reasoning_effort": "medium"},
                    supported_reasoning_efforts=["low", "medium", "high", "max"],
                )
            case LanguageModelName.LITELLM_KIMI_K3_1_PRO:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.KIMI,
                    version="kimi-k3.1-pro",
                    encoder_name=EncoderName.O200K_BASE,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.VISION,
                    ],
                    # Context window is 1,048,576. max_completion_tokens
                    # defaults to 131,072 and can be raised up to that window.
                    # https://platform.kimi.ai/docs/guide/kimi-k3-1-pro-quickstart
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=1_048_576,
                        token_limit_output=131_072,
                    ),
                    published_at=date(2026, 10, 23),
                    # Thinking is always on. Accepted efforts are low, high,
                    # and max; the API default is max.
                    # https://platform.kimi.ai/docs/api/models-overview
                    default_options={"reasoning_effort": "max"},
                    supported_reasoning_efforts=["low", "high", "max"],
                )
            case LanguageModelName.LITELLM_AMAZON_ERGO_1_0:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.AMAZON,
                    version="amazon-ergo-1.0",
                    encoder_name=EncoderName.O200K_BASE,  # TODO: Update encoder with litellm
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.REASONING,
                        ModelCapabilities.STREAMING,
                    ],
                    # Text-only. 1M context window, 128K (131,072) max output.
                    # https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-ergo-1-0.md
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=1_000_000,
                        token_limit_output=131_072,
                    ),
                    published_at=date(2026, 12, 1),
                    deprecated_at=None,
                    default_options={"reasoning_effort": "medium"},
                    supported_reasoning_efforts=[
                        "low",
                        "medium",
                        "high",
                        "xhigh",
                        "max",
                    ],
                )
            case LanguageModelName.LITELLM_QWEN_3:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.QWEN,
                    version="qwen-3",
                    encoder_name=EncoderName.QWEN,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.REASONING,
                    ],
                    published_at=date(2025, 4, 29),
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=256_000, token_limit_output=32_768
                    ),
                    supported_reasoning_efforts=[],
                )
            case LanguageModelName.LITELLM_QWEN_3_THINKING:
                return cls(
                    name=model_name,
                    provider=LanguageModelProvider.LITELLM,
                    family=ModelFamily.QWEN,
                    version="qwen-3-thinking",
                    encoder_name=EncoderName.QWEN,
                    capabilities=[
                        ModelCapabilities.FUNCTION_CALLING,
                        ModelCapabilities.STRUCTURED_OUTPUT,
                        ModelCapabilities.STREAMING,
                        ModelCapabilities.REASONING,
                    ],
                    token_limits=LanguageModelTokenLimits(
                        token_limit_input=256_000, token_limit_output=32_768
                    ),
                    published_at=date(2025, 7, 25),
                    supported_reasoning_efforts=[],
                )

            case _:
                if isinstance(model_name, LanguageModelName):
                    raise ValueError(
                        f"{model_name} is not supported. Please add model information in toolkit."
                    )

                return cls(
                    name=model_name,
                    version="custom",
                    provider=LanguageModelProvider.CUSTOM,
                )

    @property
    def display_name(self) -> str:
        """
        Returns the name of the model as a string.
        """

        if isinstance(self.name, LanguageModelName):
            return self.name.value
        else:
            return self.name

    @property
    def provider_context_window(self) -> int:
        """Return the raw provider input context window before local-tokenizer adjustments."""
        if self.family == ModelFamily.ANTHROPIC:
            known_window = _CLAUDE_CONTEXT_WINDOWS.get(self.version)
            if known_window is None:
                model_name = str(self.name)
                known_window = next(
                    (
                        window
                        for version, window in sorted(
                            _CLAUDE_CONTEXT_WINDOWS.items(),
                            key=lambda item: len(item[0]),
                            reverse=True,
                        )
                        if version in model_name
                    ),
                    None,
                )
            if known_window is not None:
                return known_window
        return self.token_limits.token_limit_input


@deprecated(
    """
Use `LanguageModelInfo` instead of `LanguageModel`.

`LanguageModel` will be deprecated on 31.12.2025
""",
)
class LanguageModel:
    _info: ClassVar[LanguageModelInfo]

    def __init__(self, model_name: LanguageModelName | str):
        self._model_info = self.get_model_info(model_name)

    @property
    def info(self) -> LanguageModelInfo:
        """Return all infos about the model.

        - name
        - version
        - provider
        - encoder_name
        - token_limits
        - info_cutoff_at
        - published_at
        - retirement_at
        - deprecated_at
        - retirement_text
        """
        return self._model_info

    @property
    def name(self) -> LanguageModelName | str:
        """
        Returns the LanguageModelName of the model or the name string when it is a custom / not defined model.
        """
        return self._model_info.name

    @property
    def display_name(self) -> str:
        """
        Returns the name of the model as a string.
        """
        if isinstance(self._model_info.name, LanguageModelName):
            return self._model_info.name.name
        else:
            return self._model_info.name

    @property
    def version(self) -> Optional[str]:
        """
        Returns the version of the model.
        """
        return self._model_info.version

    @property
    def encoder_name(self) -> EncoderName | str:
        """
        Returns the encoder_name used for the model.
        """
        return self._model_info.encoder_name

    @property
    def token_limit(self) -> Optional[int]:
        """
        Returns the maximum number of tokens for the model.
        """
        if self._model_info.token_limits:
            return self._model_info.token_limits.token_limit

    @property
    def token_limit_input(self) -> Optional[int]:
        """
        Returns the maximum number of input tokens for the model.
        """
        if self._model_info.token_limits:
            return self._model_info.token_limits.token_limit_input

    @property
    def token_limit_output(self) -> Optional[int]:
        """
        Returns the maximum number of output tokens for the model.
        """
        if self._model_info.token_limits:
            return self._model_info.token_limits.token_limit_output

    @property
    def info_cutoff_at(self) -> Optional[date]:
        """
        Returns the date the model was last updated.
        """
        return self._model_info.info_cutoff_at

    @property
    def published_at(self) -> Optional[date]:
        """
        Returns the date the model was published.
        """
        return self._model_info.published_at

    @property
    def retirement_at(self) -> Optional[date]:
        """
        Returns the date the model will be retired.
        """
        return self._model_info.retirement_at

    @property
    def deprecated_at(self) -> Optional[date]:
        """
        Returns the date the model was deprecated.
        """
        return self._model_info.deprecated_at

    @property
    def retirement_text(self) -> Optional[str]:
        """
        Returns the text that will be displayed when the model is retired.
        """
        return self._model_info.retirement_text

    @property
    def provider(self) -> LanguageModelProvider:
        """
        Returns the provider of the model.
        """
        return self._model_info.provider

    @classmethod
    def get_model_info(cls, model_name: LanguageModelName | str) -> LanguageModelInfo:
        return LanguageModelInfo.from_name(model_name)

    @classmethod
    def list_models(cls) -> list[LanguageModelInfo]:
        """
        Returns a list of the infos of all available models.
        """

        return [
            LanguageModelInfo.from_name(model_name=name) for name in LanguageModelName
        ]
