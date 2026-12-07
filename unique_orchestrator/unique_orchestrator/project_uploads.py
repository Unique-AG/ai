"""Project uploads for project chat turns, listed in the user prompt (UN-30950)."""

from __future__ import annotations

from collections.abc import Sequence

from unique_internal_search.service import InternalSearchTool
from unique_toolkit.app.schemas import UploadedFileInfo


def render_project_uploads(
    project_uploads: Sequence[UploadedFileInfo],
    *,
    internal_search_available: bool,
) -> str | None:
    """The project uploads block for the user prompt, or ``None`` without uploads."""
    if not project_uploads:
        return None
    lines = ["Files uploaded to this project (not to this chat):"]
    lines.extend(f"- {file.title or file.id} ({file.id})" for file in project_uploads)
    if internal_search_available:
        lines.append(f"Search their content with the {InternalSearchTool.name} tool.")
    return "\n".join(lines)
