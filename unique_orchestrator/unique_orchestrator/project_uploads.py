"""Project context for project chat turns, added to the user prompt (UN-30950)."""

from __future__ import annotations

from collections.abc import Sequence

from unique_internal_search.service import InternalSearchTool
from unique_toolkit.app.schemas import UploadedFileInfo


def render_project_context(
    project_uploads: Sequence[UploadedFileInfo],
    *,
    internal_search_available: bool,
) -> str:
    """The project context block for the user prompt of a project chat.

    Names the knowledge base next to the uploads, so the model does not take
    the uploads for everything it can reach.
    """
    lines = ["This project's context:"]
    if internal_search_available:
        lines.append(
            "- Knowledge base: the space's and project's knowledge base. "
            f"Search it with the {InternalSearchTool.name} tool; "
            "its files cannot be listed."
        )
    if not project_uploads:
        lines.append("- No files were uploaded to this project.")
        return "\n".join(lines)
    heading = "- Files uploaded to this project"
    if internal_search_available:
        heading += (
            " (in addition to the Knowledge base; "
            f"also searchable with {InternalSearchTool.name})"
        )
    lines.append(f"{heading}:")
    lines.extend(f"  - {file.title or file.id} ({file.id})" for file in project_uploads)
    return "\n".join(lines)
