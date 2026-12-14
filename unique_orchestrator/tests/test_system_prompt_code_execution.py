from pathlib import Path
from types import SimpleNamespace

import pytest
from unique_toolkit._common.utils.jinja.sandbox import sandboxed_template

import unique_orchestrator

_PROMPT_PATH = (
    Path(unique_orchestrator.__file__).parent / "prompts" / "system_prompt.jinja2"
)
_PYTHON_LINE = "- **python**: Not available with this model."
_MESSAGE = "This model cannot execute code"


def _render(tool_names: list[str]) -> str:
    tools = [
        SimpleNamespace(
            name=name,
            display_name=name,
            tool_description="desc",
            tool_system_prompt="",
            tool_format_information_for_system_prompt="",
            mcp_server_name="",
        )
        for name in tool_names
    ]
    return sandboxed_template(_PROMPT_PATH.read_text()).render(
        model_info={"name": "test-model"},
        date_string="Friday",
        tool_descriptions=tools,
        used_tools=[],
        max_tools_per_iteration=10,
        user_metadata={},
        custom_instructions="",
        mcp_server_system_prompts=[],
        use_sub_agent_references=False,
        sub_agent_referencing_instructions="",
        project_name="Unique AI",
    )


def test_prompt_says_this_model_cannot_execute_code_when_no_code_tool_is_available() -> (
    None
):
    rendered = _render(["WebSearch"])

    assert _PYTHON_LINE in rendered
    assert _MESSAGE in rendered
    assert "even if code execution works with other models" in rendered
    assert "**python**: Not activated." not in rendered


@pytest.mark.parametrize("tool_name", ["python", "ActivatePython"])
def test_prompt_does_not_say_code_is_unavailable_when_a_code_tool_is_available(
    tool_name: str,
) -> None:
    rendered = _render([tool_name])

    assert "**python**" not in rendered
    assert _MESSAGE not in rendered


def test_prompt_keeps_listing_other_inactive_tools() -> None:
    rendered = _render(["python"])

    assert "# Not Activated Tools" in rendered
    assert "**Web Search**: Not activated." in rendered
