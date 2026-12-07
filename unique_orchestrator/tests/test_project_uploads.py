"""Project uploads are listed in the user prompt, apart from chat uploads."""

from __future__ import annotations

import pytest
from unique_toolkit.app.schemas import ChatEventAdditionalParameters, UploadedFileInfo

from unique_orchestrator.project_uploads import render_project_uploads

_BRIEF = UploadedFileInfo(
    id="cont_brief", title="brief.pdf", mime_type="application/pdf"
)
_UNTITLED = UploadedFileInfo(id="cont_untitled")


@pytest.mark.ai
class TestRenderProjectUploads:
    def test_no_uploads_render_no_block(self) -> None:
        assert render_project_uploads([], internal_search_available=True) is None

    def test_lists_each_upload_and_points_to_internal_search(self) -> None:
        block = render_project_uploads(
            [_BRIEF, _UNTITLED], internal_search_available=True
        )
        assert block == (
            "Files uploaded to this project (not to this chat):\n"
            "- brief.pdf (cont_brief)\n"
            "- cont_untitled (cont_untitled)\n"
            "Search their content with the InternalSearch tool."
        )

    def test_omits_the_search_hint_without_internal_search(self) -> None:
        block = render_project_uploads([_BRIEF], internal_search_available=False)
        assert block == (
            "Files uploaded to this project (not to this chat):\n"
            "- brief.pdf (cont_brief)"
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
