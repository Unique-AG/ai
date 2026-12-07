"""The project context names the knowledge base next to the project uploads."""

from __future__ import annotations

import pytest
from unique_toolkit.app.schemas import ChatEventAdditionalParameters, UploadedFileInfo

from unique_orchestrator.project_uploads import render_project_context

_BRIEF = UploadedFileInfo(
    id="cont_brief", title="brief.pdf", mime_type="application/pdf"
)
_UNTITLED = UploadedFileInfo(id="cont_untitled")

_KNOWLEDGE_BASE_LINE = (
    "- Knowledge base: the space's and project's knowledge base. "
    "Search it with the InternalSearch tool; its files cannot be listed."
)


@pytest.mark.ai
class TestRenderProjectContext:
    def test_lists_the_knowledge_base_and_each_upload(self) -> None:
        block = render_project_context(
            [_BRIEF, _UNTITLED], internal_search_available=True
        )
        assert block == (
            "This project's context:\n"
            f"{_KNOWLEDGE_BASE_LINE}\n"
            "- Files uploaded to this project (in addition to the Knowledge base; also searchable with InternalSearch):\n"
            "  - brief.pdf (cont_brief)\n"
            "  - cont_untitled (cont_untitled)"
        )

    def test_says_so_when_nothing_was_uploaded(self) -> None:
        block = render_project_context([], internal_search_available=True)
        assert block == (
            "This project's context:\n"
            f"{_KNOWLEDGE_BASE_LINE}\n"
            "- No files were uploaded to this project."
        )

    def test_leaves_out_the_knowledge_base_without_internal_search(self) -> None:
        block = render_project_context([_BRIEF], internal_search_available=False)
        assert block == (
            "This project's context:\n"
            "- Files uploaded to this project:\n"
            "  - brief.pdf (cont_brief)"
        )


@pytest.mark.ai
def test_payload_keeps_project_uploads_apart_from_chat_uploads() -> None:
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
    assert [file.id for file in parameters.project_uploads] == ["cont_brief"]
