from enum import StrEnum
from typing import (
    Any,
    Literal,
    NotRequired,
    TypedDict,
    cast,
)
from urllib.parse import quote

from typing_extensions import Unpack

from unique_sdk._api_resource import APIResource
from unique_sdk._error import InvalidRequestError
from unique_sdk._request_options import RequestOptions


class AgenticTableSheetState(StrEnum):
    STOPPED_BY_USER = "STOPPED_BY_USER"
    PROCESSING = "PROCESSING"
    IDLE = "IDLE"


class LogDetail(TypedDict, total=False):
    llmRequest: list[dict[str, Any]] | None


class LogEntry(TypedDict):
    text: str
    createdAt: str
    actorType: Literal["USER", "SYSTEM", "ASSISTANT", "TOOL"]
    messageId: NotRequired[str]
    details: NotRequired[LogDetail]


class FilterTypes(StrEnum):
    VALUE_MATCH_FILTER = "ValueMatchFilter"
    PARTIAL_MATCH_FILTER = "PartialMatchFilter"
    REFERENCE_FILTER = "ReferenceFilter"
    HALLUCINATION_FILTER = "HallucinationFilter"
    REVIEW_STATUS_FILTER = "ReviewStatusFilter"
    ASSIGNEE_FILTER = "AssigneeFilter"


class CellRendererTypes(StrEnum):
    CHECKBOX_LOCK_CELL_RENDERER = "CheckboxLockCellRenderer"
    COLLABORATOR_DROPDOWN = "CollaboratorDropdown"
    REVIEW_STATUS_DROPDOWN = "ReviewStatusDropdown"
    CUSTOM_CELL_RENDERER = "CustomCellRenderer"
    SELECTABLE_CELL_RENDERER = "SelectableCellRenderer"


class MagicTableAction(StrEnum):
    """Workflow action strings for `POST /magic-table/{tableId}/activity` (matches `MagicTableAgenticWorkflowAction`).

    Also used as the webhook payload ``action`` discriminator. Adding a member is
    additive: existing events and activity calls are unchanged until a caller
    sends the new value. ``RERUN_ROWS`` is webhook-only until the backend
    workflow-action enum includes it; do not pass it to ``set_activity`` yet.
    """

    DELETE_ROW = "DeleteRow"
    DELETE_COLUMN = "DeleteColumn"
    INSERT_ROW = "InsertRow"
    UPDATE_CELL = "UpdateCell"
    ADD_QUESTION_TEXT = "AddQuestionText"
    ADD_META_DATA = "AddMetaData"
    GENERATE_ARTIFACT = "GenerateArtifact"
    SHEET_COMPLETED = "SheetCompleted"
    LIBRARY_SHEET_ROW_VERIFIED = "LibrarySheetRowVerified"
    SHEET_CREATED = "SheetCreated"
    GENERATE_OVERVIEW = "GenerateOverview"
    RERUN_ROW = "RerunRow"
    RERUN_ROWS = "RerunRows"


class ActivityStatus(StrEnum):
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class SheetType(StrEnum):
    DEFAULT = "DEFAULT"
    LIBRARY = "LIBRARY"


class SelectionMethod(StrEnum):
    DEFAULT = "DEFAULT"
    MANUAL = "MANUAL"


class AgreementStatus(StrEnum):
    MATCH = "MATCH"
    NO_MATCH = "NO_MATCH"


class RowVerificationStatus(StrEnum):
    """Row verification status for `POST .../rows/bulk-update-status` (matches `MagicTableRowStatus`)."""

    NEEDS_REVIEW = "NEEDS_REVIEW"
    READY_FOR_VERIFICATION = "READY_FOR_VERIFICATION"
    VERIFIED = "VERIFIED"


class MagicTableArtifactType(StrEnum):
    """Artifact type for `POST /magic-table/{tableId}/artifact` (matches `MagicTableArtifactType`)."""

    QUESTIONS = "QUESTIONS"
    FULL_REPORT = "FULL_REPORT"
    AGENTIC_REPORT = "AGENTIC_REPORT"


class MagicTableArtifactState(StrEnum):
    """Artifact generation state (matches `MagicTableArtifactState`)."""

    IN_PROGRESS = "IN_PROGRESS"
    DONE = "DONE"
    ERROR = "ERROR"


class MagicTableMetadataEntry(TypedDict, total=False):
    """Row or sheet metadata entry as returned by the public magic-table API."""

    id: str
    key: str
    value: str
    exactFilter: bool


class AgenticTableCellMetaData(TypedDict, total=False):
    """Per-cell metadata object (`metaData` on `AgenticTableCell`) when `includeCellMetaData` is used."""

    selected: bool
    selectionMethod: SelectionMethod
    agreementStatus: AgreementStatus
    rowOrder: int
    columnOrder: int


class _AgenticTableCellRequired(TypedDict):
    rowOrder: int
    columnOrder: int
    text: str


class AgenticTableCell(_AgenticTableCellRequired, total=False):
    sheetId: str
    rowId: str
    rowLocked: bool
    logEntries: list[LogEntry] | None
    metaData: AgenticTableCellMetaData
    rowMetadata: list[MagicTableMetadataEntry]


class ColumnMetadataUpdateStatus(TypedDict, total=False):
    status: bool
    message: str | None


class MagicTableActivityResponse(TypedDict):
    """Response body from `POST /magic-table/{tableId}/activity` (publish activity)."""

    status: bool


class MagicTableActionResult(TypedDict, total=False):
    """Action response from a magic-table lifecycle mutation.

    ``object`` is ``magic-table-action``. ``id`` is the sheet the action was
    performed on. ``message`` is set when the API sent one.
    """

    object: Literal["magic-table-action"]
    id: str
    status: bool
    message: str | None


class _CreatedAgenticTableSheetRequired(TypedDict):
    sheetId: str
    dueDiligenceId: str
    name: str
    state: AgenticTableSheetState
    createdBy: str
    companyId: str
    createdAt: str


class CreatedAgenticTableSheet(_CreatedAgenticTableSheetRequired, total=False):
    """Response body from `POST /magic-table` (create sheet)."""

    chatId: str | None
    dueAt: str | None


class MagicTableArtifact(TypedDict, total=False):
    """Artifact entry from `GET /magic-table/{tableId}/artifacts`.

    ``contentId`` is only present once ``artifactState`` is ``DONE``; download the
    file via the Content API.
    """

    id: str
    name: str | None
    contentId: str | None
    mimeType: str | None
    artifactType: MagicTableArtifactType
    artifactState: MagicTableArtifactState
    createdAt: str
    updatedAt: str


class MagicTableArtifactList(TypedDict):
    """List envelope returned by `GET /magic-table/{tableId}/artifacts` (`{object: "list", data: [...]}`)."""

    object: Literal["list"]
    data: list[MagicTableArtifact]


class AgenticTableProcessingRow(TypedDict):
    """A row a live row rerun is processing (`processingRows` on GET sheet)."""

    rowOrder: int
    runId: str
    action: str


class _AgenticTableSheetRequired(TypedDict):
    sheetId: str
    name: str
    state: AgenticTableSheetState
    createdBy: str
    companyId: str
    createdAt: str


class AgenticTableSheet(_AgenticTableSheetRequired, total=False):
    chatId: str
    magicTableRowCount: int
    magicTableCells: list[AgenticTableCell]
    magicTableSheetMetadata: list[MagicTableMetadataEntry]
    userAbortedAt: str | None
    processingRows: list[AgenticTableProcessingRow]


class AgenticTable(APIResource["AgenticTable"]):
    """
    This object represents the magic table route. It is used to run complex APIs on the Unique platform
    """

    class SetCell(RequestOptions):
        tableId: str
        rowOrder: int
        columnOrder: int
        text: str
        logEntries: NotRequired[list[LogEntry]]

    class GetCell(RequestOptions):
        tableId: str
        rowOrder: int
        columnOrder: int
        includeRowMetadata: NotRequired[bool]

    class SetActivityStatus(RequestOptions):
        tableId: str
        activity: MagicTableAction
        status: ActivityStatus
        text: str

    class SetArtifact(RequestOptions):
        tableId: str
        contentId: str
        artifactType: MagicTableArtifactType
        name: NotRequired[str]
        mimeType: NotRequired[str]

    class UpdateSheet(RequestOptions):
        tableId: str
        state: NotRequired[AgenticTableSheetState]
        name: NotRequired[str]

    class UpdateSheetResponse(RequestOptions):
        status: bool
        message: str

    class SetColumnMetadata(RequestOptions):
        tableId: str
        columnOrder: int
        columnWidth: NotRequired[int]
        filter: NotRequired[FilterTypes]
        cellRenderer: NotRequired[str]
        editable: NotRequired[bool]

    class GetSheetData(RequestOptions):
        """Query params for `GET /magic-table/{tableId}` (public `2023-12-06`)."""

        tableId: str
        includeCells: NotRequired[bool]
        includeLogHistory: NotRequired[bool]
        includeRowCount: NotRequired[bool]
        includeCellMetaData: NotRequired[bool]
        includeSheetMetadata: NotRequired[bool]
        includeRowMetadata: NotRequired[bool]
        startRow: NotRequired[int]
        endRow: NotRequired[int]
        rowOrders: NotRequired[list[int]]

    class SetCellMetadata(RequestOptions):
        tableId: str
        rowOrder: int
        columnOrder: int
        selected: NotRequired[bool]
        selectionMethod: NotRequired[SelectionMethod]
        agreementStatus: NotRequired[AgreementStatus]

    class BulkUpdateStatus(RequestOptions):
        tableId: str
        rowOrders: list[int]
        status: RowVerificationStatus
        locked: NotRequired[bool]
        emitLibrarySheetVerifiedEvent: NotRequired[bool]

    class CreateSheet(RequestOptions):
        """Body for `POST /magic-table` (create a new sheet in a space)."""

        assistantId: str
        name: NotRequired[str]
        dueAt: NotRequired[str]

    class AddMetaData(RequestOptions):
        """Body for `POST /magic-table/{tableId}/metadata` (import questions/sources).

        Delta semantics: ids/texts already on the sheet are silently skipped. The
        agent run is only triggered when new questions (file ids or texts) are
        provided; adding only sources does not trigger a run.
        """

        tableId: str
        questionFileIds: NotRequired[list[str]]
        questionTexts: NotRequired[list[str]]
        sourceFileIds: NotRequired[list[str]]
        context: NotRequired[str]

    class GenerateArtifact(RequestOptions):
        """Body for `POST /magic-table/{tableId}/generate-artifact` (trigger export)."""

        tableId: str
        artifactTypes: list[MagicTableArtifactType]

    class CreateSheetMetadata(RequestOptions):
        """Body for `POST /magic-table/{tableId}/sheet/metadata` (create sheet metadata entries)."""

        tableId: str
        entries: list[MagicTableMetadataEntry]

    class CreateRowMetadata(RequestOptions):
        """Body for `POST /magic-table/{tableId}/row/{rowId}/metadata` (create row metadata entries).

        The row is addressed by its ``MagicTableRow`` id (not row order); resolve
        the id from a cell first (``get_cell`` returns it as ``rowId``).
        """

        tableId: str
        rowId: str
        entries: list[MagicTableMetadataEntry]

    class UpdateRowMetadata(RequestOptions):
        """Body for `POST /magic-table/{tableId}/row/metadata/{metadataId}` (update one row metadata entry).

        The entry is addressed by its own id (``id`` on a ``rowMetadata`` entry),
        not by row or key.
        """

        tableId: str
        metadataId: str
        key: str
        value: str
        exactFilter: NotRequired[bool]

    @classmethod
    async def set_cell(
        cls,
        user_id: str,
        company_id: str,
        **params: Unpack["AgenticTable.SetCell"],
    ) -> "AgenticTableCell":
        """ """
        url = f"/magic-table/{params['tableId']}/cell"
        return cast(
            "AgenticTableCell",
            await cls._static_request_async(
                "post",
                url,
                user_id,
                company_id,
                params,
            ),
        )

    @classmethod
    async def get_cell(
        cls,
        user_id: str,
        company_id: str,
        **params: Unpack["AgenticTable.GetCell"],
    ) -> "AgenticTableCell":
        """ """
        url = f"/magic-table/{params['tableId']}/cell?rowOrder={params['rowOrder']}&columnOrder={params['columnOrder']}"
        params.pop("tableId")
        params.pop("rowOrder")
        params.pop("columnOrder")
        return cast(
            "AgenticTableCell",
            await cls._static_request_async(
                "get",
                url,
                user_id,
                company_id,
                params=params,
            ),
        )

    @classmethod
    async def set_activity(
        cls,
        user_id: str,
        company_id: str,
        **params: Unpack["AgenticTable.SetActivityStatus"],
    ) -> MagicTableActivityResponse:
        url = f"/magic-table/{params['tableId']}/activity"
        return cast(
            MagicTableActivityResponse,
            await cls._static_request_async(
                "post",
                url,
                user_id,
                company_id,
                params,
            ),
        )

    @classmethod
    async def set_artifact(
        cls,
        user_id: str,
        company_id: str,
        **params: Unpack["AgenticTable.SetArtifact"],
    ) -> ColumnMetadataUpdateStatus:
        url = f"/magic-table/{params['tableId']}/artifact"
        return cast(
            ColumnMetadataUpdateStatus,
            await cls._static_request_async(
                "post",
                url,
                user_id,
                company_id,
                params,
            ),
        )

    @classmethod
    async def update_sheet_state(
        cls,
        user_id: str,
        company_id: str,
        **params: Unpack["AgenticTable.UpdateSheet"],
    ) -> "AgenticTable.UpdateSheetResponse":
        url = f"/magic-table/{params['tableId']}"
        return cast(
            "AgenticTable.UpdateSheetResponse",
            await cls._static_request_async("post", url, user_id, company_id, params),
        )

    @classmethod
    async def set_column_metadata(
        cls,
        user_id: str,
        company_id: str,
        **params: Unpack["AgenticTable.SetColumnMetadata"],
    ) -> ColumnMetadataUpdateStatus:
        url = f"/magic-table/{params['tableId']}/column/metadata"
        # Remove tableId from params
        params.pop("tableId")
        response = await cls._static_request_async(
            "post", url, user_id, company_id, params
        )
        return cast(
            ColumnMetadataUpdateStatus,
            response,
        )

    @classmethod
    async def get_sheet_data(
        cls,
        user_id: str,
        company_id: str,
        **params: Unpack["AgenticTable.GetSheetData"],
    ) -> AgenticTableSheet:
        url = f"/magic-table/{params['tableId']}"
        return cast(
            AgenticTableSheet,
            await cls._static_request_async("get", url, user_id, company_id, params),
        )

    @classmethod
    async def get_sheet_state(
        cls, user_id: str, company_id: str, tableId: str
    ) -> AgenticTableSheetState:
        sheet = await cls.get_sheet_data(
            user_id=user_id,
            company_id=company_id,
            tableId=tableId,
            includeCells=False,
        )
        return sheet["state"]

    @classmethod
    async def set_cell_metadata(
        cls,
        user_id: str,
        company_id: str,
        **params: Unpack["AgenticTable.SetCellMetadata"],
    ) -> ColumnMetadataUpdateStatus:
        url = f"/magic-table/{params['tableId']}/cell/metadata"
        return cast(
            "ColumnMetadataUpdateStatus",
            await cls._static_request_async("post", url, user_id, company_id, params),
        )

    @classmethod
    async def set_multiple_cells(
        cls,
        user_id: str,
        company_id: str,
        tableId: str,
        cells: list[AgenticTableCell],
        overwriteLibraryRows: bool | None = None,
    ) -> ColumnMetadataUpdateStatus:
        """Upsert cells (`POST /magic-table/{tableId}/cells/bulk-upsert`).

        ``overwriteLibraryRows=True`` asks the server to apply updates to existing
        cells on library-sheet rows, which it otherwise drops for assistant
        writes. The server only honors it on library sheets, for rows where the
        caller can read every sheet named in the row's ``sourceSheetId`` metadata.
        ``None`` omits the field; servers that predate it reject it with a 400.
        """
        url = f"/magic-table/{tableId}/cells/bulk-upsert"
        try:
            params_api: dict[str, Any] = {
                "cells": [
                    {
                        "rowOrder": cell["rowOrder"],
                        "columnOrder": cell["columnOrder"],
                        "data": cell["text"],
                    }
                    for cell in cells
                ]
            }
        except Exception as e:
            raise ValueError(f"Invalid data or missing required fields: {e}")
        if overwriteLibraryRows is not None:
            params_api["overwriteLibraryRows"] = overwriteLibraryRows
        return cast(
            "ColumnMetadataUpdateStatus",
            await cls._static_request_async(
                "post", url, user_id, company_id, params=params_api
            ),
        )

    @classmethod
    async def bulk_update_status(
        cls,
        user_id: str,
        company_id: str,
        **params: Unpack["AgenticTable.BulkUpdateStatus"],
    ) -> ColumnMetadataUpdateStatus:
        url = f"/magic-table/{params['tableId']}/rows/bulk-update-status"
        return cast(
            "ColumnMetadataUpdateStatus",
            await cls._static_request_async(
                "post",
                url,
                user_id,
                company_id,
                params,
            ),
        )

    @classmethod
    async def create_sheet(
        cls,
        user_id: str,
        company_id: str,
        **params: Unpack["AgenticTable.CreateSheet"],
    ) -> CreatedAgenticTableSheet:
        """Create a new Agentic Table sheet in a space (`POST /magic-table`).

        The caller must have access to the space (``assistantId``). The response
        includes ``sheetId`` (use it as ``tableId`` for all subsequent calls) and
        ``dueDiligenceId``.
        """
        return cast(
            CreatedAgenticTableSheet,
            await cls._static_request_async(
                "post",
                "/magic-table",
                user_id,
                company_id,
                params,
            ),
        )

    @classmethod
    async def add_metadata(
        cls,
        user_id: str,
        company_id: str,
        **params: Unpack["AgenticTable.AddMetaData"],
    ) -> MagicTableActionResult:
        """Import question files/texts and source files (`POST /magic-table/{tableId}/metadata`).

        Triggers the agent when new questions are included. Rejected with 422 while
        the sheet is ``PROCESSING``.
        """
        url = f"/magic-table/{params['tableId']}/metadata"
        params.pop("tableId")
        return cast(
            MagicTableActionResult,
            await cls._static_request_async(
                "post",
                url,
                user_id,
                company_id,
                params,
            ),
        )

    @classmethod
    async def generate_artifact(
        cls,
        user_id: str,
        company_id: str,
        **params: Unpack["AgenticTable.GenerateArtifact"],
    ) -> MagicTableActionResult:
        """Trigger export generation (`POST /magic-table/{tableId}/generate-artifact`).

        Generation is asynchronous: poll `list_artifacts` until the artifact of the
        requested type reaches state ``DONE``, then download its ``contentId`` via
        the Content API.
        """
        url = f"/magic-table/{params['tableId']}/generate-artifact"
        params.pop("tableId")
        return cast(
            MagicTableActionResult,
            await cls._static_request_async(
                "post",
                url,
                user_id,
                company_id,
                params,
            ),
        )

    @classmethod
    async def rerun_row(
        cls,
        user_id: str,
        company_id: str,
        tableId: str,
        rowOrder: int,
    ) -> MagicTableActionResult:
        """Re-run the agent for a single row (`POST /magic-table/{tableId}/row/{rowOrder}/rerun`).

        The only way to re-answer part of a sheet: importing questions is
        delta-based, so it will not re-answer a row that already exists.

        Asynchronous, like the whole-sheet run — the sheet enters ``PROCESSING``
        and this returns once the trigger is accepted.

        ``rowOrder`` is the sheet's own row numbering, the same one ``get_cell``
        takes: row 0 is the header, so answerable rows start at 1 and row 0 is
        rejected by the API.
        """
        url = f"/magic-table/{tableId}/row/{rowOrder}/rerun"
        return cast(
            MagicTableActionResult,
            await cls._static_request_async(
                "post",
                url,
                user_id,
                company_id,
                {},
            ),
        )

    @classmethod
    async def list_artifacts(
        cls,
        user_id: str,
        company_id: str,
        tableId: str,
    ) -> list[MagicTableArtifact]:
        """List export artifacts of a sheet (`GET /magic-table/{tableId}/artifacts`).

        The route responds with a ``{object: "list", data: [...]}`` envelope; this
        method unwraps it and returns the artifact entries.
        """
        url = f"/magic-table/{tableId}/artifacts"
        response = cast(
            MagicTableArtifactList,
            await cls._static_request_async(
                "get",
                url,
                user_id,
                company_id,
            ),
        )
        return response["data"]

    @classmethod
    async def create_sheet_metadata(
        cls,
        user_id: str,
        company_id: str,
        **params: Unpack["AgenticTable.CreateSheetMetadata"],
    ) -> MagicTableActionResult:
        """Create sheet metadata entries (`POST /magic-table/{tableId}/sheet/metadata`)."""
        url = f"/magic-table/{params['tableId']}/sheet/metadata"
        params.pop("tableId")
        return cast(
            MagicTableActionResult,
            await cls._static_request_async(
                "post",
                url,
                user_id,
                company_id,
                params,
            ),
        )

    @classmethod
    async def create_row_metadata(
        cls,
        user_id: str,
        company_id: str,
        **params: Unpack["AgenticTable.CreateRowMetadata"],
    ) -> MagicTableActionResult:
        """Bulk-create row metadata entries (`POST /magic-table/{tableId}/row/{rowId}/metadata`)."""
        url = f"/magic-table/{params['tableId']}/row/{params['rowId']}/metadata"
        params.pop("tableId")
        params.pop("rowId")
        return cast(
            MagicTableActionResult,
            await cls._static_request_async(
                "post",
                url,
                user_id,
                company_id,
                params,
            ),
        )

    @classmethod
    async def update_row_metadata(
        cls,
        user_id: str,
        company_id: str,
        **params: Unpack["AgenticTable.UpdateRowMetadata"],
    ) -> MagicTableActionResult:
        """Update one row metadata entry (`POST /magic-table/{tableId}/row/metadata/{metadataId}`)."""
        url = f"/magic-table/{params['tableId']}/row/metadata/{params['metadataId']}"
        params.pop("tableId")
        params.pop("metadataId")
        return cast(
            MagicTableActionResult,
            await cls._static_request_async(
                "post",
                url,
                user_id,
                company_id,
                params,
            ),
        )

    @classmethod
    async def delete_row(
        cls,
        user_id: str,
        company_id: str,
        tableId: str,
        rowId: str,
    ) -> MagicTableActionResult:
        """Permanently delete one content row by id.

        Calls ``DELETE /magic-table/{tableId}/row/{rowId}``. ``rowId`` is the
        id on a cell from ``get_sheet_data(..., includeCells=True)`` or
        ``get_cell``, not the row order.
        The header row, a locked row, and a row in a final review status are
        rejected. A caller who is not a member of the sheet is rejected. A
        row on a completed sheet can be deleted; the sheet status is then
        recomputed. A missing sheet or row is not found.

        Args:
            user_id (str): Caller user id.
            company_id (str): Caller company id.
            tableId (str): Agentic Table sheet id.
            rowId (str): Row id (``mt_row_...``), not the row order.

        Returns:
            MagicTableActionResult: ``object`` is ``magic-table-action``,
            ``id`` is the sheet id, ``status`` says whether the delete was
            accepted, and ``message`` is optional.

        Raises:
            InvalidRequestError: When ``rowId`` is ``.`` or ``..``. Those
                segments are resolved by the HTTP client and would not address
                the row.
            UniqueError: On HTTP failure, including 400 for a rejected row and
                404 when the sheet or row does not exist.
        """
        # Quote both segments. A raw slash in rowId would select
        # DELETE /magic-table/{tableId}/row/metadata/{metadataId}.
        # "." and ".." are not encoded by quote, and the HTTP client resolves
        # them, so "." becomes DELETE .../row and ".." becomes DELETE .../{tableId}.
        if rowId in {".", ".."}:
            raise InvalidRequestError(
                "rowId must be a row id, not '.' or '..'",
                "rowId",
            )
        url = f"/magic-table/{quote(tableId, safe='')}/row/{quote(rowId, safe='')}"
        return cast(
            MagicTableActionResult,
            await cls._static_request_async(
                "delete",
                url,
                user_id,
                company_id,
            ),
        )

    @classmethod
    async def delete_row_metadata(
        cls,
        user_id: str,
        company_id: str,
        tableId: str,
        metadataId: str,
    ) -> MagicTableActionResult:
        """Delete one row metadata entry (`DELETE /magic-table/{tableId}/row/metadata/{metadataId}`)."""
        url = f"/magic-table/{tableId}/row/metadata/{metadataId}"
        return cast(
            MagicTableActionResult,
            await cls._static_request_async(
                "delete",
                url,
                user_id,
                company_id,
            ),
        )

    @classmethod
    async def delete_sheet_metadata(
        cls,
        user_id: str,
        company_id: str,
        tableId: str,
        metadataId: str,
    ) -> MagicTableActionResult:
        """Delete a sheet metadata entry (`DELETE /magic-table/{tableId}/sheet/metadata/{metadataId}`)."""
        url = f"/magic-table/{tableId}/sheet/metadata/{metadataId}"
        return cast(
            MagicTableActionResult,
            await cls._static_request_async(
                "delete",
                url,
                user_id,
                company_id,
            ),
        )
