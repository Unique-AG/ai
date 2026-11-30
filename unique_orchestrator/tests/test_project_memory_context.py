"""Project memory in the system prompt of project chats (UN-29145)."""

from __future__ import annotations

from logging import Logger
from unittest.mock import AsyncMock, MagicMock

import pytest
from jinja2 import ChainableUndefined
from jinja2.sandbox import SandboxedEnvironment
from unique_toolkit._common.pydantic.rjsf_tags import ui_schema_for_model
from unique_toolkit.language_model.default_language_model import DEFAULT_LANGUAGE_MODEL
from unique_toolkit.language_model.infos import LanguageModelInfo

from unique_orchestrator.config import UniqueAIPromptConfig, UniqueAIServices
from unique_orchestrator.project_memory import (
    ProjectMemoryConfig,
    load_project_memory_text,
    project_memory_token_budget,
    render_project_memory,
)

DOCUMENT = "# Project memory\n\n## Decisions\n- Ship the Q4 rollout in two waves.\n"


MODEL = LanguageModelInfo.from_name(DEFAULT_LANGUAGE_MODEL)
CONFIG = ProjectMemoryConfig()


def _small_model(input_tokens: int) -> LanguageModelInfo:
    model = MODEL.model_copy(deep=True)
    model.token_limits.token_limit_input = input_tokens
    return model


def _event(project_id: str | None) -> MagicMock:
    event = MagicMock()
    event.payload.project_id = project_id
    event.user_id = "user_1"
    event.company_id = "company_1"
    return event


@pytest.mark.ai
@pytest.mark.asyncio
async def test_no_project_memory_outside_a_project(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sdk = AsyncMock()
    monkeypatch.setattr("unique_sdk.ProjectMemory.retrieve_async", sdk)

    text = await load_project_memory_text(
        event=_event(None), logger=MagicMock(), language_model=MODEL, config=CONFIG
    )

    assert text == ""
    sdk.assert_not_awaited()


@pytest.mark.ai
@pytest.mark.asyncio
async def test_project_chat_loads_the_document_as_the_owner(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sdk = AsyncMock(return_value={"document": DOCUMENT, "state": "{}"})
    monkeypatch.setattr("unique_sdk.ProjectMemory.retrieve_async", sdk)

    text = await load_project_memory_text(
        event=_event("custom_space_1"),
        logger=MagicMock(),
        language_model=MODEL,
        config=CONFIG,
    )

    assert text == DOCUMENT.strip()
    sdk.assert_awaited_once_with("user_1", "company_1", "custom_space_1")


@pytest.mark.ai
@pytest.mark.asyncio
async def test_a_failed_read_runs_the_turn_without_memory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Forbidden(Exception):
        pass

    monkeypatch.setattr(
        "unique_sdk.ProjectMemory.retrieve_async",
        AsyncMock(side_effect=Forbidden("projects are not enabled for user u-secret")),
    )
    logger = MagicMock(spec=Logger)

    text = await load_project_memory_text(
        event=_event("custom_space_1"),
        logger=logger,
        language_model=MODEL,
        config=CONFIG,
    )

    assert text == ""
    logger.warning.assert_called_once()
    # Only the error type is logged, never its message.
    args = logger.warning.call_args.args
    assert "Forbidden" in args
    assert not any("u-secret" in str(a) for a in args)


@pytest.mark.ai
def test_budget_is_the_job_cap_or_a_quarter_of_the_model_input() -> None:
    cap = CONFIG.max_tokens
    assert project_memory_token_budget(_small_model(1_000_000), max_tokens=cap) == cap
    assert project_memory_token_budget(_small_model(3_276), max_tokens=cap) == 819


@pytest.mark.ai
@pytest.mark.asyncio
async def test_an_oversized_memory_is_cut_to_the_model_budget(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A small-context model must not get a memory larger than its share.
    lines = [
        f"- Decision {i}: ship wave {i} after review secret-{i}." for i in range(400)
    ]
    document = "# Project memory\n\n## Decisions\n" + "\n".join(lines)
    monkeypatch.setattr(
        "unique_sdk.ProjectMemory.retrieve_async",
        AsyncMock(return_value={"document": document}),
    )
    model = _small_model(800)
    logger = MagicMock(spec=Logger)

    text = await load_project_memory_text(
        event=_event("custom_space_1"),
        logger=logger,
        language_model=model,
        config=CONFIG,
    )

    assert text.startswith("# Project memory")
    assert "Decision 0:" in text
    assert "Decision 399:" not in text
    assert "truncated" in text
    logger.warning.assert_called_once()
    # Only token counts are logged, never memory content.
    assert not any("secret" in str(a) for a in logger.warning.call_args.args)


@pytest.mark.ai
@pytest.mark.asyncio
async def test_a_tokenizer_error_runs_the_turn_without_memory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "unique_sdk.ProjectMemory.retrieve_async",
        AsyncMock(return_value={"document": "- note <|endoftext|> secret-1"}),
    )
    monkeypatch.setattr(
        "unique_orchestrator.project_memory.enforce_token_cap",
        MagicMock(side_effect=ValueError("disallowed special token secret-1")),
    )
    logger = MagicMock(spec=Logger)

    text = await load_project_memory_text(
        event=_event("custom_space_1"),
        logger=logger,
        language_model=MODEL,
        config=CONFIG,
    )

    assert text == ""
    args = logger.warning.call_args.args
    assert "ValueError" in args
    assert not any("secret" in str(a) for a in args)


def _render_default(**values: object) -> str:
    # Other context variables are irrelevant here; let them render empty.
    template = UniqueAIPromptConfig().system_prompt_template
    env = SandboxedEnvironment(undefined=ChainableUndefined)
    return env.from_string(template).render(**values)


@pytest.mark.ai
def test_default_system_prompt_has_no_project_memory_section() -> None:
    # Project memory has its own template; the system prompt stays unchanged.
    prompt = _render_default(project_memory=DOCUMENT.strip())

    assert "What I know about this project" not in prompt
    assert "Ship the Q4 rollout" not in prompt


@pytest.mark.ai
def test_project_memory_block_renders_the_memory() -> None:
    block = render_project_memory(DOCUMENT.strip(), config=CONFIG)

    assert block.startswith("# What I know about this project")
    assert block.endswith("- Ship the Q4 rollout in two waves.")


@pytest.mark.ai
def test_no_project_memory_block_without_memory() -> None:
    assert render_project_memory("", config=CONFIG) == ""


@pytest.mark.ai
def test_project_memory_config_fields_are_hidden_in_the_ui() -> None:
    # Same hidden widget as user memory's max_tokens and root_folder.
    ui_schema = ui_schema_for_model(ProjectMemoryConfig)

    assert ui_schema["max_tokens"]["ui:widget"] == "hidden"
    assert ui_schema["prompt_template"]["ui:widget"] == "hidden"


@pytest.mark.ai
def test_project_memory_config_is_left_out_of_the_space_ui() -> None:
    properties = UniqueAIServices.model_json_schema()["properties"]

    assert "projectMemoryConfig" not in properties
    assert "userMemoryConfig" in properties


@pytest.mark.ai
def test_saved_space_config_can_still_set_project_memory() -> None:
    services = UniqueAIServices.model_validate(
        {"projectMemoryConfig": {"maxTokens": 1000}}
    )

    assert services.project_memory_config.max_tokens == 1000


@pytest.mark.ai
def test_project_memory_template_is_sandboxed() -> None:
    with pytest.raises(ValueError, match="Invalid prompt template"):
        ProjectMemoryConfig(
            prompt_template="{{ namespace.__init__.__globals__.os.popen('id').read() }}"
        )
