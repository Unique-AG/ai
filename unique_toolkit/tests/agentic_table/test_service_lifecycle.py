"""Unit tests for AgenticTableService lifecycle methods (create/import/export/wait helpers).

The SDK layer is patched with AsyncMocks; these tests cover parameter mapping,
model validation, error propagation, and the polling logic of the wait helpers.
"""

from unittest.mock import AsyncMock, patch

import pytest
from unique_sdk import (
    AgenticTableSheetState,
    MagicTableArtifactState,
    MagicTableArtifactType,
)

from unique_toolkit.agentic_table.schemas import SheetMetadataEntryInput
from unique_toolkit.agentic_table.service import (
    AgenticTableArtifactError,
    AgenticTableRunNotStartedError,
    AgenticTableRunTimeoutError,
    AgenticTableService,
)

pytestmark = pytest.mark.ai

USER_ID = "user_1"
COMPANY_ID = "company_1"
TABLE_ID = "sheet_123"

CREATED_SHEET_RESPONSE = {
    "sheetId": TABLE_ID,
    "dueDiligenceId": "dd_1",
    "name": "UBP RFP",
    "state": "IDLE",
    "chatId": "chat_1",
    "createdBy": USER_ID,
    "companyId": COMPANY_ID,
    "createdAt": "2026-01-01T00:00:00.000Z",
    "dueAt": None,
}


@pytest.fixture
def service() -> AgenticTableService:
    return AgenticTableService(
        user_id=USER_ID, company_id=COMPANY_ID, table_id=TABLE_ID
    )


def _patch(method: str, **kwargs) -> patch:
    return patch(
        f"unique_toolkit.agentic_table.service.AgenticTable.{method}",
        new_callable=AsyncMock,
        **kwargs,
    )


class TestCreateSheet:
    async def test_returns_service_bound_to_new_sheet(self):
        with _patch("create_sheet", return_value=CREATED_SHEET_RESPONSE) as mock:
            service = await AgenticTableService.create_sheet(
                user_id=USER_ID,
                company_id=COMPANY_ID,
                assistant_id="assistant_1",
                name="UBP RFP",
            )

        mock.assert_awaited_once_with(
            user_id=USER_ID,
            company_id=COMPANY_ID,
            assistantId="assistant_1",
            name="UBP RFP",
        )
        assert service.table_id == TABLE_ID
        assert service.created_sheet is not None
        assert service.created_sheet.due_diligence_id == "dd_1"
        assert service.created_sheet.state == AgenticTableSheetState.IDLE

    async def test_omits_optional_fields_when_not_given(self):
        with _patch("create_sheet", return_value=CREATED_SHEET_RESPONSE) as mock:
            await AgenticTableService.create_sheet(
                user_id=USER_ID,
                company_id=COMPANY_ID,
                assistant_id="assistant_1",
            )

        mock.assert_awaited_once_with(
            user_id=USER_ID,
            company_id=COMPANY_ID,
            assistantId="assistant_1",
        )


class TestImportQuestionsAndSources:
    async def test_passes_only_provided_fields(self, service):
        with _patch("add_metadata", return_value={"status": True}) as mock:
            await service.import_questions_and_sources(
                question_file_ids=["cont_q1"],
                source_file_ids=["cont_s1"],
            )

        mock.assert_awaited_once_with(
            user_id=USER_ID,
            company_id=COMPANY_ID,
            tableId=TABLE_ID,
            questionFileIds=["cont_q1"],
            sourceFileIds=["cont_s1"],
        )

    async def test_raises_on_failure_status(self, service):
        with _patch(
            "add_metadata",
            return_value={"status": False, "message": "Sheet is processing"},
        ):
            with pytest.raises(Exception, match="Sheet is processing"):
                await service.import_questions_and_sources(question_texts=["Q1?"])


class TestGenerateArtifacts:
    async def test_triggers_generation(self, service):
        with (
            _patch("generate_artifact", return_value={"status": True}) as mock,
            _patch("list_artifacts", return_value=[]),
        ):
            await service.generate_artifacts([MagicTableArtifactType.FULL_REPORT])

        mock.assert_awaited_once_with(
            user_id=USER_ID,
            company_id=COMPANY_ID,
            tableId=TABLE_ID,
            artifactTypes=[MagicTableArtifactType.FULL_REPORT],
        )

    async def test_raises_on_failure_status(self, service):
        with (
            _patch("generate_artifact", return_value={"status": False}),
            _patch("list_artifacts", return_value=[]),
        ):
            with pytest.raises(Exception, match="Failed to trigger"):
                await service.generate_artifacts([MagicTableArtifactType.QUESTIONS])

    async def test_failed_trigger_does_not_arm_the_baseline(self, service):
        with (
            _patch("generate_artifact", return_value={"status": False}),
            _patch("list_artifacts", return_value=[]),
        ):
            with pytest.raises(Exception, match="Failed to trigger"):
                await service.generate_artifacts([MagicTableArtifactType.QUESTIONS])
        assert service._artifact_baselines == {}


class TestRerunRow:
    async def test_triggers_rerun(self, service):
        with _patch("rerun_row", return_value={"status": True}) as mock:
            await service.rerun_row(4)

        mock.assert_awaited_once_with(
            user_id=USER_ID,
            company_id=COMPANY_ID,
            tableId=TABLE_ID,
            rowOrder=4,
        )

    async def test_raises_on_failure_status(self, service):
        """A locked or final row is declined in a 200 body, not an HTTP error."""
        with _patch(
            "rerun_row", return_value={"status": False, "message": "row locked"}
        ):
            with pytest.raises(Exception, match="row locked"):
                await service.rerun_row(4)


class TestListArtifacts:
    async def test_validates_models(self, service):
        with _patch(
            "list_artifacts",
            return_value=[
                {
                    "id": "artifact_1",
                    "artifactType": "FULL_REPORT",
                    "artifactState": "DONE",
                    "contentId": "cont_export",
                    "mimeType": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    "createdAt": "2026-01-01T00:00:00.000Z",
                    "updatedAt": "2026-01-01T00:01:00.000Z",
                }
            ],
        ):
            artifacts = await service.list_artifacts()

        assert len(artifacts) == 1
        assert artifacts[0].content_id == "cont_export"
        assert artifacts[0].artifact_type == MagicTableArtifactType.FULL_REPORT


class TestSheetMetadata:
    async def test_create_serializes_entries_with_aliases(self, service):
        with _patch("create_sheet_metadata", return_value={"status": True}) as mock:
            await service.create_sheet_metadata(
                [SheetMetadataEntryInput(key="client", value="UBP", exact_filter=True)]
            )

        mock.assert_awaited_once_with(
            user_id=USER_ID,
            company_id=COMPANY_ID,
            tableId=TABLE_ID,
            entries=[{"key": "client", "value": "UBP", "exactFilter": True}],
        )

    async def test_delete_passes_metadata_id(self, service):
        with _patch("delete_sheet_metadata", return_value={"status": True}) as mock:
            await service.delete_sheet_metadata("meta_1")

        mock.assert_awaited_once_with(
            user_id=USER_ID,
            company_id=COMPANY_ID,
            tableId=TABLE_ID,
            metadataId="meta_1",
        )

    async def test_create_raises_on_failure(self, service):
        with _patch(
            "create_sheet_metadata",
            return_value={"status": False, "message": "not a member"},
        ):
            with pytest.raises(Exception, match="not a member"):
                await service.create_sheet_metadata(
                    [SheetMetadataEntryInput(key="k", value="v")]
                )


def _sheet(state, processing_rows=None):
    sheet = {"state": state}
    if processing_rows is not None:
        sheet["processingRows"] = [
            {"rowOrder": row_order, "runId": "run_1", "action": "RerunRow"}
            for row_order in processing_rows
        ]
    return sheet


class TestWaitForRun:
    async def test_waits_for_processing_then_idle(self, service):
        sheets = [
            _sheet(AgenticTableSheetState.IDLE, []),
            _sheet(AgenticTableSheetState.PROCESSING, []),
            _sheet(AgenticTableSheetState.PROCESSING, []),
            _sheet(AgenticTableSheetState.IDLE, []),
        ]
        with _patch("get_sheet_data", side_effect=sheets) as mock:
            final = await service.wait_for_run(
                start_timeout=10, completion_timeout=10, poll_interval=0
            )
        assert final == AgenticTableSheetState.IDLE
        mock.assert_awaited_with(
            user_id=USER_ID, company_id=COMPANY_ID, tableId=TABLE_ID, includeCells=False
        )

    async def test_waits_for_a_row_rerun_while_the_sheet_stays_idle(self, service):
        sheets = [
            _sheet(AgenticTableSheetState.IDLE, []),
            _sheet(AgenticTableSheetState.IDLE, [1]),
            _sheet(AgenticTableSheetState.IDLE, [1]),
            _sheet(AgenticTableSheetState.IDLE, []),
        ]
        with _patch("get_sheet_data", side_effect=sheets) as mock:
            final = await service.wait_for_run(
                start_timeout=10, completion_timeout=10, poll_interval=0
            )
        assert final == AgenticTableSheetState.IDLE
        assert mock.await_count == 4

    async def test_works_with_a_backend_that_omits_processing_rows(self, service):
        sheets = [
            _sheet(AgenticTableSheetState.PROCESSING),
            _sheet(AgenticTableSheetState.IDLE),
        ]
        with _patch("get_sheet_data", side_effect=sheets):
            final = await service.wait_for_run(
                start_timeout=10, completion_timeout=10, poll_interval=0
            )
        assert final == AgenticTableSheetState.IDLE

    async def test_returns_stopped_by_user(self, service):
        sheets = [
            _sheet(AgenticTableSheetState.PROCESSING, []),
            _sheet(AgenticTableSheetState.STOPPED_BY_USER, []),
        ]
        with _patch("get_sheet_data", side_effect=sheets):
            final = await service.wait_for_run(
                start_timeout=10, completion_timeout=10, poll_interval=0
            )
        assert final == AgenticTableSheetState.STOPPED_BY_USER

    async def test_ignores_stopped_state_left_over_from_previous_run(self, service):
        sheets = [
            _sheet(AgenticTableSheetState.STOPPED_BY_USER, []),
            _sheet(AgenticTableSheetState.PROCESSING, []),
            _sheet(AgenticTableSheetState.IDLE, []),
        ]
        with _patch("get_sheet_data", side_effect=sheets):
            final = await service.wait_for_run(
                start_timeout=10, completion_timeout=10, poll_interval=0
            )
        assert final == AgenticTableSheetState.IDLE

    async def test_raises_when_run_never_starts(self, service):
        with _patch(
            "get_sheet_data", return_value=_sheet(AgenticTableSheetState.IDLE, [])
        ):
            with pytest.raises(AgenticTableRunNotStartedError):
                await service.wait_for_run(
                    start_timeout=0, completion_timeout=10, poll_interval=0
                )

    async def test_raises_when_stopped_state_never_enters_processing(self, service):
        with _patch(
            "get_sheet_data",
            return_value=_sheet(AgenticTableSheetState.STOPPED_BY_USER, []),
        ):
            with pytest.raises(AgenticTableRunNotStartedError):
                await service.wait_for_run(
                    start_timeout=0, completion_timeout=10, poll_interval=0
                )

    async def test_raises_when_run_never_completes(self, service):
        with _patch(
            "get_sheet_data", return_value=_sheet(AgenticTableSheetState.PROCESSING, [])
        ):
            with pytest.raises(AgenticTableRunTimeoutError):
                await service.wait_for_run(
                    start_timeout=10, completion_timeout=0, poll_interval=0
                )

    async def test_raises_when_row_rerun_never_completes(self, service):
        with _patch(
            "get_sheet_data", return_value=_sheet(AgenticTableSheetState.IDLE, [2])
        ):
            with pytest.raises(AgenticTableRunTimeoutError):
                await service.wait_for_run(
                    start_timeout=10, completion_timeout=0, poll_interval=0
                )


class TestWaitForRunOnOneRow:
    async def test_ignores_another_row_and_returns_when_ours_ends(self, service):
        sheets = [
            _sheet(AgenticTableSheetState.IDLE, [9]),  # someone else's rerun
            _sheet(AgenticTableSheetState.IDLE, [9, 4]),  # ours started
            _sheet(AgenticTableSheetState.IDLE, [9]),  # ours ended, theirs goes on
        ]
        with _patch("get_sheet_data", side_effect=sheets) as mock:
            final = await service.wait_for_run(
                start_timeout=10, completion_timeout=10, poll_interval=0, row_order=4
            )
        assert final == AgenticTableSheetState.IDLE
        assert mock.await_count == 3

    async def test_does_not_finish_when_another_row_ends_before_ours_starts(
        self, service
    ):
        sheets = [
            _sheet(AgenticTableSheetState.IDLE, [9]),
            _sheet(AgenticTableSheetState.IDLE, []),
            _sheet(AgenticTableSheetState.IDLE, [4]),
            _sheet(AgenticTableSheetState.IDLE, []),
        ]
        with _patch("get_sheet_data", side_effect=sheets) as mock:
            final = await service.wait_for_run(
                start_timeout=10, completion_timeout=10, poll_interval=0, row_order=4
            )
        assert final == AgenticTableSheetState.IDLE
        assert mock.await_count == 4

    async def test_raises_when_only_other_rows_run(self, service):
        with _patch(
            "get_sheet_data", return_value=_sheet(AgenticTableSheetState.IDLE, [9])
        ):
            with pytest.raises(AgenticTableRunNotStartedError):
                await service.wait_for_run(
                    start_timeout=0, completion_timeout=10, poll_interval=0, row_order=4
                )

    async def test_falls_back_to_state_on_a_backend_without_processing_rows(
        self, service
    ):
        sheets = [
            _sheet(AgenticTableSheetState.PROCESSING),
            _sheet(AgenticTableSheetState.IDLE),
        ]
        with _patch("get_sheet_data", side_effect=sheets):
            final = await service.wait_for_run(
                start_timeout=10, completion_timeout=10, poll_interval=0, row_order=4
            )
        assert final == AgenticTableSheetState.IDLE


class TestWaitForArtifacts:
    @staticmethod
    def _artifact(
        artifact_type: str,
        state: str,
        artifact_id: str = "artifact_1",
        updated_at: str = "2026-01-01T00:01:00.000Z",
    ):
        return {
            "id": artifact_id,
            "artifactType": artifact_type,
            "artifactState": state,
            "contentId": "cont_export" if state == "DONE" else None,
            "createdAt": "2026-01-01T00:00:00.000Z",
            "updatedAt": updated_at,
        }

    async def test_returns_when_all_types_done(self, service):
        responses = [
            [self._artifact("FULL_REPORT", "IN_PROGRESS")],
            [self._artifact("FULL_REPORT", "DONE")],
        ]
        with _patch("list_artifacts", side_effect=responses):
            artifacts = await service.wait_for_artifacts(
                [MagicTableArtifactType.FULL_REPORT], timeout=10, poll_interval=0
            )
        assert len(artifacts) == 1
        assert artifacts[0].content_id == "cont_export"

    async def test_ignores_artifacts_of_other_types(self, service):
        responses = [
            [
                self._artifact("QUESTIONS", "IN_PROGRESS", "artifact_q"),
                self._artifact("FULL_REPORT", "IN_PROGRESS"),
            ],
            [
                self._artifact("QUESTIONS", "DONE", "artifact_q"),
                self._artifact("FULL_REPORT", "DONE"),
            ],
        ]
        with _patch("list_artifacts", side_effect=responses):
            artifacts = await service.wait_for_artifacts(
                [MagicTableArtifactType.FULL_REPORT], timeout=10, poll_interval=0
            )
        assert len(artifacts) == 1
        assert artifacts[0].artifact_type == MagicTableArtifactType.FULL_REPORT

    async def test_ignores_done_artifact_left_over_from_previous_generation(
        self, service
    ):
        responses = [
            [self._artifact("FULL_REPORT", "DONE")],
            [self._artifact("FULL_REPORT", "IN_PROGRESS")],
            [self._artifact("FULL_REPORT", "DONE")],
        ]
        with _patch("list_artifacts", side_effect=responses):
            artifacts = await service.wait_for_artifacts(
                [MagicTableArtifactType.FULL_REPORT], timeout=10, poll_interval=0
            )
        assert len(artifacts) == 1
        assert artifacts[0].artifact_state == MagicTableArtifactState.DONE

    async def test_ignores_error_artifact_left_over_from_previous_generation(
        self, service
    ):
        responses = [
            [self._artifact("FULL_REPORT", "ERROR")],
            [self._artifact("FULL_REPORT", "IN_PROGRESS")],
            [self._artifact("FULL_REPORT", "DONE")],
        ]
        with _patch("list_artifacts", side_effect=responses):
            artifacts = await service.wait_for_artifacts(
                [MagicTableArtifactType.FULL_REPORT], timeout=10, poll_interval=0
            )
        assert len(artifacts) == 1
        assert artifacts[0].artifact_state == MagicTableArtifactState.DONE

    async def test_tolerates_stale_in_progress_duplicate_from_export_trigger(
        self, service
    ):
        # First export on a sheet: the trigger's nameless IN_PROGRESS record is not
        # the one the worker completes, so a stale IN_PROGRESS row remains next to
        # the DONE result (observed on QA, sheet with two FULL_REPORT records).
        stale = self._artifact(
            "FULL_REPORT",
            "IN_PROGRESS",
            "artifact_stale",
            updated_at="2026-01-01T00:01:00.000Z",
        )
        done = self._artifact(
            "FULL_REPORT",
            "DONE",
            "artifact_done",
            updated_at="2026-01-01T00:01:02.000Z",
        )
        responses = [
            [stale],
            [done, stale],  # API returns newest-first
        ]
        with _patch("list_artifacts", side_effect=responses):
            artifacts = await service.wait_for_artifacts(
                [MagicTableArtifactType.FULL_REPORT], timeout=10, poll_interval=0
            )
        assert len(artifacts) == 1
        assert artifacts[0].id == "artifact_done"
        assert artifacts[0].content_id == "cont_export"

    async def test_newest_record_decides_regardless_of_list_order(self, service):
        stale = self._artifact(
            "FULL_REPORT",
            "IN_PROGRESS",
            "artifact_stale",
            updated_at="2026-01-01T00:01:00.000Z",
        )
        done = self._artifact(
            "FULL_REPORT",
            "DONE",
            "artifact_done",
            updated_at="2026-01-01T00:01:02.000Z",
        )
        responses = [
            [stale],
            [stale, done],  # oldest-first order must give the same result
        ]
        with _patch("list_artifacts", side_effect=responses):
            artifacts = await service.wait_for_artifacts(
                [MagicTableArtifactType.FULL_REPORT], timeout=10, poll_interval=0
            )
        assert artifacts[0].id == "artifact_done"

    async def test_returns_when_generation_finishes_before_first_poll(self, service):
        # Fast exports can complete before the first poll: the stale IN_PROGRESS
        # duplicate still proves the run started, and the newest record is DONE.
        stale = self._artifact(
            "FULL_REPORT",
            "IN_PROGRESS",
            "artifact_stale",
            updated_at="2026-01-01T00:01:00.000Z",
        )
        done = self._artifact(
            "FULL_REPORT",
            "DONE",
            "artifact_done",
            updated_at="2026-01-01T00:01:02.000Z",
        )
        with _patch("list_artifacts", return_value=[done, stale]):
            artifacts = await service.wait_for_artifacts(
                [MagicTableArtifactType.FULL_REPORT], timeout=10, poll_interval=0
            )
        assert artifacts[0].id == "artifact_done"

    async def test_raises_on_error_state(self, service):
        with _patch(
            "list_artifacts",
            side_effect=[
                [self._artifact("FULL_REPORT", "IN_PROGRESS")],
                [self._artifact("FULL_REPORT", "ERROR")],
            ],
        ):
            with pytest.raises(AgenticTableArtifactError):
                await service.wait_for_artifacts(
                    [MagicTableArtifactType.FULL_REPORT], timeout=10, poll_interval=0
                )

    async def test_raises_on_timeout(self, service):
        with _patch(
            "list_artifacts",
            return_value=[self._artifact("FULL_REPORT", "IN_PROGRESS")],
        ):
            with pytest.raises(AgenticTableRunTimeoutError):
                await service.wait_for_artifacts(
                    [MagicTableArtifactType.FULL_REPORT], timeout=0, poll_interval=0
                )


class TestWaitForArtifactsWithBaseline:
    """generate_artifacts + wait_for_artifacts on the same instance: the wait
    is fenced by the pre-trigger snapshot instead of the IN_PROGRESS heuristic."""

    _artifact = staticmethod(TestWaitForArtifacts._artifact)

    @staticmethod
    def _stale_pair():
        # A completed earlier export: the durable nameless IN_PROGRESS marker
        # plus the DONE report it produced.
        return [
            TestWaitForArtifactsWithBaseline._artifact(
                "FULL_REPORT",
                "DONE",
                "artifact_old_done",
                updated_at="2026-01-01T00:01:02.000Z",
            ),
            TestWaitForArtifactsWithBaseline._artifact(
                "FULL_REPORT",
                "IN_PROGRESS",
                "artifact_old_marker",
                updated_at="2026-01-01T00:01:00.000Z",
            ),
        ]

    async def _generate_and_wait(self, service, list_responses, timeout=10):
        with (
            _patch("generate_artifact", return_value={"status": True}),
            _patch("list_artifacts", side_effect=list_responses),
        ):
            await service.generate_artifacts([MagicTableArtifactType.FULL_REPORT])
            return await service.wait_for_artifacts(
                [MagicTableArtifactType.FULL_REPORT], timeout=timeout, poll_interval=0
            )

    async def test_leftovers_from_earlier_generation_are_fenced_out(self, service):
        stale = self._stale_pair()
        new_done = self._artifact(
            "FULL_REPORT",
            "DONE",
            "artifact_new_done",
            updated_at="2026-01-01T00:02:05.000Z",
        )
        artifacts = await self._generate_and_wait(
            service,
            [
                stale,  # snapshot taken by generate_artifacts
                stale,  # first poll: only leftovers -> keep waiting
                [new_done, *stale],
            ],
        )
        assert artifacts[0].id == "artifact_new_done"

    async def test_stale_marker_does_not_open_the_gate(self, service):
        # Bugbot scenario: the durable IN_PROGRESS marker of an earlier export
        # must not let the wait return that export's DONE record.
        stale = self._stale_pair()
        with pytest.raises(AgenticTableRunTimeoutError):
            await self._generate_and_wait(service, [stale, stale, stale], timeout=0)

    async def test_accepts_export_finishing_before_first_poll(self, service):
        # No IN_PROGRESS phase is ever observed; freshness alone accepts it.
        new_done = self._artifact(
            "FULL_REPORT",
            "DONE",
            "artifact_new_done",
            updated_at="2026-01-01T00:02:05.000Z",
        )
        artifacts = await self._generate_and_wait(service, [[], [new_done]])
        assert artifacts[0].id == "artifact_new_done"

    async def test_accepts_record_refreshed_in_place(self, service):
        before = self._artifact(
            "FULL_REPORT",
            "DONE",
            "artifact_reused",
            updated_at="2026-01-01T00:01:02.000Z",
        )
        after = self._artifact(
            "FULL_REPORT",
            "DONE",
            "artifact_reused",
            updated_at="2026-01-01T00:02:05.000Z",
        )
        artifacts = await self._generate_and_wait(service, [[before], [after]])
        assert artifacts[0].id == "artifact_reused"
        assert artifacts[0].updated_at == "2026-01-01T00:02:05.000Z"

    async def test_raises_on_fresh_error_record(self, service):
        stale = self._stale_pair()
        new_error = self._artifact(
            "FULL_REPORT",
            "ERROR",
            "artifact_new_error",
            updated_at="2026-01-01T00:02:05.000Z",
        )
        with pytest.raises(AgenticTableArtifactError):
            await self._generate_and_wait(service, [stale, [new_error, *stale]])

    async def test_later_trigger_for_other_type_keeps_earlier_fence(self, service):
        # A FULL_REPORT export completes, then QUESTIONS is triggered: the second
        # snapshot must not fence out the already-completed FULL_REPORT record.
        report_done = self._artifact(
            "FULL_REPORT",
            "DONE",
            "artifact_report_done",
            updated_at="2026-01-01T00:02:05.000Z",
        )
        questions_done = self._artifact(
            "QUESTIONS",
            "DONE",
            "artifact_questions_done",
            updated_at="2026-01-01T00:03:05.000Z",
        )
        with (
            _patch("generate_artifact", return_value={"status": True}),
            _patch(
                "list_artifacts",
                side_effect=[
                    [],  # snapshot for the FULL_REPORT trigger
                    [report_done],  # snapshot for the QUESTIONS trigger
                    [report_done],  # wait poll: FULL_REPORT must count as fresh
                    [report_done, questions_done],
                ],
            ),
        ):
            await service.generate_artifacts([MagicTableArtifactType.FULL_REPORT])
            await service.generate_artifacts([MagicTableArtifactType.QUESTIONS])
            artifacts = await service.wait_for_artifacts(
                [MagicTableArtifactType.FULL_REPORT, MagicTableArtifactType.QUESTIONS],
                timeout=10,
                poll_interval=0,
            )
        assert [a.id for a in artifacts] == [
            "artifact_report_done",
            "artifact_questions_done",
        ]
