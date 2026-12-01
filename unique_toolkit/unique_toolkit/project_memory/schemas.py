"""Typed project memory as read by chats."""

from __future__ import annotations

from datetime import datetime

from humps import camelize
from pydantic import BaseModel, ConfigDict


class ProjectMemory(BaseModel):
    """A project's memory. Every field is ``None`` until it is first written.

    The nightly job's private ``state`` is not part of this model.
    """

    model_config = ConfigDict(
        alias_generator=camelize, populate_by_name=True, extra="ignore"
    )

    id: str | None = None
    project_id: str | None = None
    document: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
