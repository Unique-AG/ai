"""The project context names the knowledge base next to the project uploads."""

from __future__ import annotations

import pytest
from unique_toolkit.app.schemas import ChatEventAdditionalParameters, UploadedFileInfo

from unique_orchestrator.project_uploads import (
    MAX_LISTED_PROJECT_UPLOADS,
    render_project_context,
)

_BRIEF = UploadedFileInfo(
    id="cont_brief", title="brief.pdf", mime_type="application/pdf"
)
_UNTITLED = UploadedFileInfo(id="cont_untitled")

_KNOWLEDGE_BASE_LINE = (
    "- Knowledge base: the space's and project's knowledge base. "
    "Search it with the InternalSearch tool; its files cannot be listed."
)
_SEARCHABLE_UPLOADS_HEADING = (
    "- Files uploaded to this project (in addition to the Knowledge base; "
    "also searchable with InternalSearch):"
)


@pytest.mark.ai
class TestRenderProjectContext:
    def test_lists_the_knowledge_base_and_each_upload(self) -> None:
        block = render_project_context([_BRIEF, _UNTITLED], searchable=True)
        assert block == (
            "This project's context:\n"
            f"{_KNOWLEDGE_BASE_LINE}\n"
            f"{_SEARCHABLE_UPLOADS_HEADING}\n"
            "  - brief.pdf (cont_brief)\n"
            "  - cont_untitled (cont_untitled)"
        )

    def test_says_so_when_nothing_was_uploaded(self) -> None:
        block = render_project_context([], searchable=True)
        assert block == (
            "This project's context:\n"
            f"{_KNOWLEDGE_BASE_LINE}\n"
            "- No files were uploaded to this project."
        )

    def test_makes_no_claim_about_uploads_that_were_not_reported(self) -> None:
        block = render_project_context(None, searchable=True)
        assert block == f"This project's context:\n{_KNOWLEDGE_BASE_LINE}"

    def test_leaves_out_search_when_it_does_not_reach_the_project(self) -> None:
        block = render_project_context([_BRIEF], searchable=False)
        assert block == (
            "This project's context:\n"
            "- Files uploaded to this project:\n"
            "  - brief.pdf (cont_brief)"
        )

    def test_renders_nothing_without_search_or_reported_uploads(self) -> None:
        assert render_project_context(None, searchable=False) is None

    def test_caps_the_listed_uploads(self) -> None:
        uploads = [
            UploadedFileInfo(id=f"cont_{index}", title=f"file-{index}.pdf")
            for index in range(MAX_LISTED_PROJECT_UPLOADS + 3)
        ]
        block = render_project_context(uploads, searchable=True)
        assert block is not None
        lines = block.splitlines()
        assert lines[-1] == "  - and 3 more"
        assert lines[-2] == (
            f"  - file-{MAX_LISTED_PROJECT_UPLOADS - 1}.pdf "
            f"(cont_{MAX_LISTED_PROJECT_UPLOADS - 1})"
        )


@pytest.mark.ai
class TestProjectUploadsPayload:
    def test_keeps_project_uploads_apart_from_chat_uploads(self) -> None:
        parameters = ChatEventAdditionalParameters.model_validate(
            {
                "userSpaceInstructions": "",
                "uploadedFiles": [{"id": "cont_chat", "title": "notes.txt"}],
                "selectedUploadedFiles": [{"id": "cont_chat", "title": "notes.txt"}],
                "projectUploads": [{"id": "cont_brief", "title": "brief.pdf"}],
            }
        )
        assert parameters.uploaded_file_ids == ["cont_chat"]
        assert parameters.selected_uploaded_file_ids == ["cont_chat"]
        assert parameters.project_uploads is not None
        assert [file.id for file in parameters.project_uploads] == ["cont_brief"]

    def test_tells_an_omitted_list_from_an_empty_one(self) -> None:
        omitted = ChatEventAdditionalParameters.model_validate(
            {"userSpaceInstructions": ""}
        )
        empty = ChatEventAdditionalParameters.model_validate(
            {"userSpaceInstructions": "", "projectUploads": []}
        )
        assert omitted.project_uploads is None
        assert empty.project_uploads == []
