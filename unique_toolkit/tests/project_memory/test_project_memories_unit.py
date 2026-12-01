"""Unit tests for :mod:`unique_toolkit.project_memory`.

The SDK is patched at the ``unique_sdk.ProjectMemory`` boundary, so drift in
method names or arguments between toolkit and SDK shows up here.
"""

from __future__ import annotations

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

from unique_toolkit.app.schemas import ChatEvent
from unique_toolkit.project_memory import ProjectMemories, ProjectMemory

USER_ID = "user_1"
COMPANY_ID = "company_1"
PROJECT_ID = "custom_space_1"
DOCUMENT = "# Project memory\n\n## Decisions\n- Ship in two waves.\n"
RESPONSE = {
    "id": "project_memory_1",
    "projectId": PROJECT_ID,
    "document": DOCUMENT,
    "state": '{"ledger": {}}',
    "createdAt": "2026-11-26T09:20:53.351Z",
    "updatedAt": "2026-11-27T04:00:12.000Z",
    "object": "project-memory",
}


def _chat_event(payload_extra: dict) -> ChatEvent:
    return ChatEvent.model_validate(
        {
            "id": "event1",
            "event": "unique.chat.external-module.chosen",
            "userId": USER_ID,
            "companyId": COMPANY_ID,
            "payload": {
                "name": "test_module",
                "description": "Test description",
                "configuration": {},
                "chatId": "chat_current",
                "assistantId": "assistant1",
                "userMessage": {
                    "id": "msg1",
                    "text": "Hello",
                    "createdAt": "2023-01-01T00:00:00Z",
                    "originalText": "Hello",
                    "language": "en",
                },
                "assistantMessage": {"id": "msg2", "createdAt": "2023-01-01T00:01:00Z"},
                **payload_extra,
            },
        }
    )


@pytest.mark.ai
def test_chat_event_reads_project_id_from_the_wire() -> None:
    assert _chat_event({"projectId": PROJECT_ID}).payload.project_id == PROJECT_ID


@pytest.mark.ai
def test_chat_event_without_project_id_defaults_to_none() -> None:
    assert _chat_event({}).payload.project_id is None


@pytest.mark.ai
@pytest.mark.parametrize(
    "ids",
    [
        {"user_id": "", "company_id": COMPANY_ID, "project_id": PROJECT_ID},
        {"user_id": USER_ID, "company_id": "", "project_id": PROJECT_ID},
        {"user_id": USER_ID, "company_id": COMPANY_ID, "project_id": ""},
        {"user_id": None, "company_id": COMPANY_ID, "project_id": PROJECT_ID},
    ],
    ids=["empty-user", "empty-company", "empty-project", "none-user"],
)
def test_constructor_requires_non_empty_ids(ids: dict) -> None:
    with pytest.raises(ValueError, match="must be a non-empty string"):
        ProjectMemories(**ids)


@pytest.mark.ai
def test_from_event_outside_a_project_raises() -> None:
    with pytest.raises(ValueError, match="project_id"):
        ProjectMemories.from_event(_chat_event({}))


@pytest.mark.ai
def test_from_context_uses_the_context_identity() -> None:
    context = MagicMock()
    context.auth.get_confidential_user_id.return_value = USER_ID
    context.auth.get_confidential_company_id.return_value = COMPANY_ID

    memories = ProjectMemories.from_context(context, project_id=PROJECT_ID)

    assert memories.project_id == PROJECT_ID
    assert memories._user_id == USER_ID  # pyright: ignore[reportPrivateUsage]
    assert memories._company_id == COMPANY_ID  # pyright: ignore[reportPrivateUsage]


@pytest.mark.ai
@pytest.mark.asyncio
async def test_get_async_returns_the_typed_memory_as_the_owner(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sdk = AsyncMock(return_value=RESPONSE)
    monkeypatch.setattr("unique_sdk.ProjectMemory.retrieve_async", sdk)

    memory = await ProjectMemories.from_event(
        _chat_event({"projectId": PROJECT_ID})
    ).get_async()

    sdk.assert_awaited_once_with(USER_ID, COMPANY_ID, PROJECT_ID)
    assert isinstance(memory, ProjectMemory)
    assert memory.document == DOCUMENT
    assert memory.project_id == PROJECT_ID
    assert isinstance(memory.updated_at, datetime)
    # The job's private state is not exposed to chats.
    assert not hasattr(memory, "state")


@pytest.mark.ai
def test_get_before_the_first_write_has_no_document(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sdk = MagicMock(
        return_value={"id": None, "document": None, "state": None, "updatedAt": None}
    )
    monkeypatch.setattr("unique_sdk.ProjectMemory.retrieve", sdk)

    memory = ProjectMemories(
        user_id=USER_ID, company_id=COMPANY_ID, project_id=PROJECT_ID
    ).get()

    assert memory.document is None
    sdk.assert_called_once_with(USER_ID, COMPANY_ID, PROJECT_ID)
