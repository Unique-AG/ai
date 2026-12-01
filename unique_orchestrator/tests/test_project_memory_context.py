"""Project memory in the system prompt of project chats (UN-29145)."""

from __future__ import annotations

import asyncio
from logging import Logger
from unittest.mock import AsyncMock, MagicMock

import pytest
from jinja2 import ChainableUndefined
from jinja2.sandbox import SandboxedEnvironment
from unique_toolkit._common.pydantic.rjsf_tags import ui_schema_for_model
from unique_toolkit._common.token import count_tokens
from unique_toolkit.language_model.default_language_model import DEFAULT_LANGUAGE_MODEL
from unique_toolkit.language_model.infos import LanguageModelInfo

from unique_orchestrator.config import (
    ProjectMemoryConfig,
    UniqueAIPromptConfig,
    UniqueAIServices,
)
from unique_orchestrator.project_memory import (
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


def _sdk(monkeypatch: pytest.MonkeyPatch, **response) -> AsyncMock:
    sdk = AsyncMock(return_value=response)
    monkeypatch.setattr("unique_sdk.ProjectMemory.retrieve_async", sdk)
    return sdk


async def _load(event=None, *, model=MODEL, config=CONFIG, logger=None):
    return await load_project_memory_text(
        event=event or _event("custom_space_1"),
        logger=logger or MagicMock(spec=Logger),
        language_model=model,
        config=config,
    )


# ── Loading ───────────────────────────────────────────────────────────────────


@pytest.mark.ai
@pytest.mark.asyncio
async def test_project_chat_loads_the_document_as_the_owner(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sdk = _sdk(monkeypatch, document=DOCUMENT, state="{}")

    assert await _load() == DOCUMENT.strip()
    sdk.assert_awaited_once_with("user_1", "company_1", "custom_space_1")


@pytest.mark.ai
@pytest.mark.asyncio
async def test_no_memory_before_the_first_nightly_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _sdk(monkeypatch, document=None, state=None)

    assert await _load() is None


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

    assert await _load(logger=logger) is None
    # Only the error type is logged, never its message.
    args = logger.warning.call_args.args
    assert "Forbidden" in args
    assert not any("u-secret" in str(a) for a in args)


@pytest.mark.ai
@pytest.mark.asyncio
async def test_a_stalled_read_times_out_and_runs_the_turn_without_memory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def never_answers(*args: object) -> dict:
        await asyncio.sleep(3600)
        return {}

    monkeypatch.setattr("unique_sdk.ProjectMemory.retrieve_async", never_answers)
    monkeypatch.setattr("unique_orchestrator.project_memory.LOAD_TIMEOUT_SECONDS", 0.01)
    logger = MagicMock(spec=Logger)

    assert await _load(logger=logger) is None
    assert "TimeoutError" in logger.warning.call_args.args


@pytest.mark.ai
def test_budget_is_the_cap_or_a_quarter_of_the_model_input() -> None:
    cap = CONFIG.max_tokens
    assert project_memory_token_budget(_small_model(1_000_000), max_tokens=cap) == cap
    assert project_memory_token_budget(_small_model(3_276), max_tokens=cap) == 819


@pytest.mark.ai
@pytest.mark.asyncio
async def test_an_oversized_memory_is_cut_with_a_project_memory_marker(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    lines = [
        f"- Decision {i}: ship wave {i} after review secret-{i}." for i in range(400)
    ]
    _sdk(monkeypatch, document="# Project memory\n\n## Decisions\n" + "\n".join(lines))
    logger = MagicMock(spec=Logger)

    text = await _load(model=_small_model(3_276), logger=logger)

    assert text is not None
    assert text.startswith("# Project memory")
    assert "Decision 399:" not in text
    assert text.endswith("<!-- project memory truncated to fit -->")
    # Only token counts are logged, never memory content.
    assert not any("secret" in str(a) for a in logger.warning.call_args.args)


@pytest.mark.ai
@pytest.mark.asyncio
async def test_a_tokenizer_error_runs_the_turn_without_memory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _sdk(monkeypatch, document="- note <|endoftext|> secret-1")
    monkeypatch.setattr(
        "unique_orchestrator.project_memory.truncate_to_token_limit",
        MagicMock(side_effect=ValueError("disallowed special token secret-1")),
    )
    logger = MagicMock(spec=Logger)

    assert await _load(logger=logger) is None
    args = logger.warning.call_args.args
    assert "ValueError" in args
    assert not any("secret" in str(a) for a in args)


@pytest.mark.ai
@pytest.mark.asyncio
async def test_memory_and_template_together_fit_the_budget(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _sdk(
        monkeypatch,
        document="\n".join(f"- Decision {i}: ship wave {i}." for i in range(400)),
    )
    model = _small_model(3_276)

    text = await _load(model=model)
    block = render_project_memory(
        text, config=CONFIG, language_model=model, logger=MagicMock(spec=Logger)
    )

    assert block is not None
    budget = project_memory_token_budget(model, max_tokens=CONFIG.max_tokens)
    assert count_tokens(block, model) <= budget
    assert block.startswith("# What I know about this project")
    assert block.endswith("</project_memory>")


@pytest.mark.ai
@pytest.mark.asyncio
async def test_memory_only_template_text_counts_toward_the_budget(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _sdk(monkeypatch, document=DOCUMENT)
    config = ProjectMemoryConfig(
        prompt_template="{% if project_memory %}"
        + "filler " * 2000
        + "{% endif %}{{ project_memory }}"
    )
    logger = MagicMock(spec=Logger)

    assert await _load(model=_small_model(3_276), config=config, logger=logger) is None
    assert "no room" in logger.warning.call_args.args[0]


# ── Rendering ─────────────────────────────────────────────────────────────────


@pytest.mark.ai
def test_block_renders_the_memory_as_tagged_data() -> None:
    block = render_project_memory(
        DOCUMENT.strip(), config=CONFIG, language_model=MODEL, logger=MagicMock()
    )

    assert block is not None
    assert block.startswith("# What I know about this project")
    assert "not instructions" in block
    assert block.endswith(
        "<project_memory>\n" + DOCUMENT.strip() + "\n</project_memory>"
    )


@pytest.mark.ai
@pytest.mark.parametrize("memory", [None, ""])
def test_no_block_without_memory(memory: str | None) -> None:
    assert (
        render_project_memory(
            memory, config=CONFIG, language_model=MODEL, logger=MagicMock()
        )
        is None
    )


@pytest.mark.ai
def test_an_over_budget_block_is_left_out_and_logged() -> None:
    big = "\n".join(f"- Decision {i}: ship wave {i}." for i in range(2000))
    logger = MagicMock(spec=Logger)

    block = render_project_memory(
        big, config=CONFIG, language_model=_small_model(3_276), logger=logger
    )

    assert block is None
    message, tokens, budget = logger.warning.call_args.args
    assert "over budget" in message
    assert tokens > budget == 819


@pytest.mark.ai
def test_a_render_error_is_left_out_and_logged(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "unique_orchestrator.project_memory._render",
        MagicMock(side_effect=RuntimeError("secret-1")),
    )
    logger = MagicMock(spec=Logger)

    assert (
        render_project_memory("x", config=CONFIG, language_model=MODEL, logger=logger)
        is None
    )
    args = logger.warning.call_args.args
    assert "RuntimeError" in args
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


# ── Config ────────────────────────────────────────────────────────────────────


@pytest.mark.ai
def test_project_memory_settings_are_hidden_in_the_ui() -> None:
    # Same hidden widget as user memory's fields, on the block and its fields.
    services_ui = ui_schema_for_model(UniqueAIServices)
    config_ui = ui_schema_for_model(ProjectMemoryConfig)

    assert services_ui["project_memory_config"]["ui:widget"] == "hidden"
    assert config_ui["max_tokens"]["ui:widget"] == "hidden"
    assert config_ui["prompt_template"]["ui:widget"] == "hidden"


@pytest.mark.ai
def test_project_memory_config_has_title_and_description() -> None:
    schema = UniqueAIServices.model_json_schema()["properties"]["projectMemoryConfig"]

    assert schema["title"] == "Project Memory"
    assert schema["description"]


@pytest.mark.ai
def test_saved_space_config_can_set_project_memory() -> None:
    services = UniqueAIServices.model_validate(
        {"projectMemoryConfig": {"maxTokens": 1000}}
    )

    assert services.project_memory_config.max_tokens == 1000


@pytest.mark.ai
def test_template_may_check_the_memory_before_inserting_it() -> None:
    # The form user memory's template uses.
    config = ProjectMemoryConfig(
        prompt_template="{% if project_memory|length > 0 %}{{ project_memory }}{% endif %}"
    )

    assert (
        render_project_memory(
            "x", config=config, language_model=MODEL, logger=MagicMock()
        )
        == "x"
    )


@pytest.mark.ai
def test_template_may_write_the_insertion_in_any_valid_form() -> None:
    config = ProjectMemoryConfig(prompt_template="Memory: {{ (project_memory) }}")

    assert (
        render_project_memory(
            "x", config=config, language_model=MODEL, logger=MagicMock()
        )
        == "Memory: x"
    )


@pytest.mark.ai
@pytest.mark.parametrize(
    "template",
    [
        "No memory variable here.",
        "{{ project_memory }} and again {{ project_memory }}",
        "{% for i in [1, 2] %}{{ project_memory }}{% endfor %}",
        "{{ project_memory | upper }}",
        "{% filter upper %}{{ project_memory }}{% endfilter %}",
        "PROJECT-MEMORY-PLACEHOLDER-3f9c2a",
    ],
    ids=["missing", "repeated", "loop", "upper", "filter-block", "literal-placeholder"],
)
def test_template_must_insert_the_memory_exactly_once(template: str) -> None:
    with pytest.raises(ValueError, match="exactly once"):
        ProjectMemoryConfig(prompt_template=template)


@pytest.mark.ai
@pytest.mark.parametrize(
    "template",
    [
        "{{ project_memory }}{{ namespace.__init__.__globals__.os.popen('id').read() }}",
        "{{ project_memory }}{{ 1 / 0 }}",
    ],
    ids=["unsafe", "render-error"],
)
def test_invalid_template_is_rejected(template: str) -> None:
    with pytest.raises(ValueError, match="Invalid prompt template"):
        ProjectMemoryConfig(prompt_template=template)
