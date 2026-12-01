""":class:`ProjectMemories`: read a project's memory as its owner."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Self

import unique_sdk

from unique_toolkit.project_memory.schemas import ProjectMemory

if TYPE_CHECKING:
    from unique_toolkit.app.schemas import ChatEvent
    from unique_toolkit.app.unique_settings import UniqueContext, UniqueSettings


class ProjectMemories:
    """The memory of one project, read as its owner."""

    def __init__(self, *, user_id: str, company_id: str, project_id: str) -> None:
        for name, value in (
            ("user_id", user_id),
            ("company_id", company_id),
            ("project_id", project_id),
        ):
            if not isinstance(value, str) or not value:
                raise ValueError(f"{name} must be a non-empty string.")
        self._user_id = user_id
        self._company_id = company_id
        self._project_id = project_id

    @property
    def project_id(self) -> str:
        return self._project_id

    @classmethod
    def from_context(cls, context: UniqueContext, *, project_id: str) -> Self:
        """Create from a :class:`UniqueContext` (preferred constructor)."""
        return cls(
            user_id=context.auth.get_confidential_user_id(),
            company_id=context.auth.get_confidential_company_id(),
            project_id=project_id,
        )

    @classmethod
    def from_settings(cls, settings: UniqueSettings, *, project_id: str) -> Self:
        """Create from :class:`UniqueSettings`."""
        return cls.from_context(settings.context, project_id=project_id)

    @classmethod
    def from_event(cls, event: ChatEvent) -> Self:
        """Create for the project of a chat event (convenience)."""
        return cls(
            user_id=event.user_id,
            company_id=event.company_id,
            project_id=event.payload.project_id or "",
        )

    def get(self) -> ProjectMemory:
        """The project's memory; fields are ``None`` until it is first written."""
        return _parse(
            unique_sdk.ProjectMemory.retrieve(
                self._user_id, self._company_id, self._project_id
            )
        )

    async def get_async(self) -> ProjectMemory:
        """Async variant of :meth:`get`."""
        return _parse(
            await unique_sdk.ProjectMemory.retrieve_async(
                self._user_id, self._company_id, self._project_id
            )
        )


def _parse(response: Any) -> ProjectMemory:
    return ProjectMemory.model_validate(dict(response))
