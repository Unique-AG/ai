"""Project context for project chat turns, added to the user prompt (UN-30950)."""

from __future__ import annotations

from collections.abc import Sequence

from unique_internal_search.service import InternalSearchTool
from unique_toolkit.app.schemas import UploadedFileInfo

MAX_LISTED_PROJECT_UPLOADS = 50


def render_project_context(
    project_uploads: Sequence[UploadedFileInfo] | None,
    *,
    searchable: bool,
) -> str | None:
    """The project context block for the user prompt of a project chat.

    Names the knowledge base next to the uploads, so the model does not take
    the uploads for everything it can reach. ``searchable`` is whether search
    reaches the knowledge base and the project uploads this turn; it does not
    in chat-only mode. ``None`` uploads means the sender did not report them,
    so the block makes no claim about them.
    """
    lines = ["This project's context:"]
    if searchable:
        lines.append(
            "- Knowledge base: the space's and project's knowledge base. "
            f"Search it with the {InternalSearchTool.name} tool; "
            "its files cannot be listed."
        )
    if project_uploads is not None:
        lines.extend(_render_uploads(project_uploads, searchable=searchable))
    if len(lines) == 1:
        return None
    return "\n".join(lines)


def _render_uploads(
    project_uploads: Sequence[UploadedFileInfo], *, searchable: bool
) -> list[str]:
    if not project_uploads:
        return ["- No files were uploaded to this project."]
    heading = "- Files uploaded to this project"
    if searchable:
        heading += (
            " (in addition to the Knowledge base; "
            f"also searchable with {InternalSearchTool.name})"
        )
    listed = project_uploads[:MAX_LISTED_PROJECT_UPLOADS]
    lines = [f"{heading}:"]
    lines.extend(f"  - {file.title or file.id} ({file.id})" for file in listed)
    hidden = len(project_uploads) - len(listed)
    if hidden > 0:
        lines.append(f"  - and {hidden} more")
    return lines
