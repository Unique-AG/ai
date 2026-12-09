import asyncio
import logging
import time
from collections.abc import Collection
from datetime import datetime
from typing import Any, NamedTuple, cast

from typing_extensions import deprecated
from unique_sdk import (
    AgenticTable,
    AgenticTableSheetState,
    AgreementStatus,
    CellRendererTypes,
    FilterTypes,
    MagicTableArtifactState,
    MagicTableArtifactType,
    RowVerificationStatus,
    SelectionMethod,
)
from unique_sdk import AgenticTableCell as SDKAgenticTableCell
from unique_sdk.api_resources._agentic_table import (
    ActivityStatus,
    MagicTableMetadataEntry,
)

from .schemas import (
    CreatedMagicTableSheet,
    LogEntry,
    MagicTableAction,
    MagicTableArtifact,
    MagicTableCell,
    MagicTableSheet,
    RowMetadataEntry,
    RowMetadataEntryInput,
    SheetMetadataEntryInput,
)


def _sheet_batch_cells_include_row_metadata_from_api(
    cells: list[SDKAgenticTableCell],
) -> bool:
    """True when `get_sheet_data` already returned per-cell ``rowMetadata`` (UN-19884+).

    Used to skip N+1 ``get_cell`` hydration. If the batch is empty, there is nothing
    to hydrate, so we treat that as satisfied.

    When the gateway does not yet populate ``rowMetadata`` on sheet payloads, the
    first cell typically omits the key entirely — then callers fall back to
    ``get_cell`` per distinct row (legacy compat; removable after deprecation).
    """
    if not cells:
        return True
    first = cells[0]
    rm = first.get("rowMetadata")
    return "rowMetadata" in first and isinstance(rm, list)


def _artifact_timestamp(value: str) -> datetime:
    """Parse an artifact ISO-8601 timestamp (e.g. ``2026-07-31T16:26:36.344Z``)."""
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


class _ArtifactBaseline(NamedTuple):
    """What a sheet's artifacts of one type looked like just before an export of
    that type was triggered.

    ``ids`` are the records of the type that already existed; ``latest`` is
    their newest ``updated_at``. Two signals because either can carry the
    result: a finished report normally arrives as a new record (the trigger's
    nameless IN_PROGRESS marker and the named report are separate rows), but a
    re-export can also refresh an existing record in place.

    Kept per artifact type so that triggering one type does not fence out an
    already-completed export of another type.

    Mirrors the ``_ArtifactBaseline`` used by the SDK CLI's export wait.
    """

    ids: frozenset[str]
    latest: datetime | None


def _snapshot_artifacts(
    artifacts: list[MagicTableArtifact],
    artifact_types: list[MagicTableArtifactType],
) -> dict[MagicTableArtifactType, _ArtifactBaseline]:
    baselines: dict[MagicTableArtifactType, _ArtifactBaseline] = {}
    for artifact_type in artifact_types:
        records = [a for a in artifacts if a.artifact_type == artifact_type]
        timestamps = [_artifact_timestamp(a.updated_at) for a in records]
        baselines[artifact_type] = _ArtifactBaseline(
            ids=frozenset(a.id for a in records),
            latest=max(timestamps) if timestamps else None,
        )
    return baselines


def _is_fresh(artifact: MagicTableArtifact, baseline: _ArtifactBaseline) -> bool:
    """Whether *artifact* came out of a generation triggered after *baseline*."""
    if artifact.id not in baseline.ids:
        return True
    return (
        baseline.latest is not None
        and _artifact_timestamp(artifact.updated_at) > baseline.latest
    )


class LockedAgenticTableError(Exception):
    pass


class AgenticTableRunNotStartedError(TimeoutError):
    """Raised by ``wait_for_run`` when the sheet never became busy within the start timeout."""


class AgenticTableRunTimeoutError(TimeoutError):
    """Raised by ``wait_for_run``/``wait_for_artifacts`` when the operation did not complete in time."""


class AgenticTableArtifactError(Exception):
    """Raised by ``wait_for_artifacts`` when an artifact ends up in the ERROR state."""


class AgenticTableService:
    """
    Provides methods to interact with the Agentic Table.

    Attributes:
        #event (ChatEvent): The ChatEvent object.
        logger (Optional[logging.Logger]): The logger object. Defaults to None.
    """

    def __init__(
        self,
        user_id: str,
        company_id: str,
        table_id: str,
        event_id: str | None = None,
        logger: logging.Logger = logging.getLogger(__name__),
    ):
        self._event_id = event_id
        self._user_id = user_id
        self._company_id = company_id
        self.table_id = table_id
        self.logger = logger
        self.created_sheet: CreatedMagicTableSheet | None = None
        # Per-type snapshots taken by generate_artifacts so wait_for_artifacts can
        # tell a new export apart from records left by earlier generations.
        self._artifact_baselines: dict[MagicTableArtifactType, _ArtifactBaseline] = {}

    @classmethod
    async def create_sheet(
        cls,
        user_id: str,
        company_id: str,
        assistant_id: str,
        name: str | None = None,
        due_at: str | None = None,
        logger: logging.Logger = logging.getLogger(__name__),
    ) -> "AgenticTableService":
        """Create a new Agentic Table sheet in a space and return a service bound to it.

        Args:
            user_id: The user creating the sheet (must have access to the space).
            company_id: The company id.
            assistant_id: The space (assistant) to create the sheet in.
            name: Optional sheet name.
            due_at: Optional due date (ISO 8601 string).

        Returns:
            AgenticTableService: A service bound to the new sheet. The full creation
            response (including ``due_diligence_id``) is available on ``created_sheet``.
        """
        params: dict[str, str] = {"assistantId": assistant_id}
        if name is not None:
            params["name"] = name
        if due_at is not None:
            params["dueAt"] = due_at
        # ``Unpack[CreateSheet]`` + dynamic keys: basedpyright cannot tie ``params`` to optional fields.
        created = await AgenticTable.create_sheet(
            user_id=user_id,
            company_id=company_id,
            **cast(Any, params),
        )
        sheet = CreatedMagicTableSheet.model_validate(created)
        service = cls(
            user_id=user_id,
            company_id=company_id,
            table_id=sheet.sheet_id,
            logger=logger,
        )
        service.created_sheet = sheet
        return service

    async def set_cell(
        self,
        row: int,
        column: int,
        text: str,
        log_entries: list[LogEntry] | None = None,
    ):
        """
        Sets the value of a cell in the Agentic Table.

        Args:
            row (int): The row index.
            column (int): The column index.
            text (str): The text to set.
            log_entries (Optional[list[LogEntry]]): The log entries to set.
        """
        if log_entries is None:
            log_entries_new = []
        else:
            log_entries_new = [
                log_entry.to_sdk_log_entry() for log_entry in log_entries
            ]
        try:
            await AgenticTable.set_cell(
                user_id=self._user_id,
                company_id=self._company_id,
                tableId=self.table_id,
                rowOrder=row,
                columnOrder=column,
                text=text,
                logEntries=log_entries_new,
            )
        except Exception as e:
            self.logger.error(f"Error setting cell {row}, {column}: {e}.")

    async def get_cell(
        self, row: int, column: int, include_row_metadata: bool = True
    ) -> MagicTableCell:
        """
        Gets the value of a cell in the Agentic Table.

        Args:
            row (int): The row index.
            column (int): The column index.
            include_row_metadata (bool): Whether to include the row metadata. Defaults to True.

        Returns:
            MagicTableCell: The MagicTableCell object.

        """
        cell_data = await AgenticTable.get_cell(
            user_id=self._user_id,
            company_id=self._company_id,
            tableId=self.table_id,
            rowOrder=row,
            columnOrder=column,
            includeRowMetadata=include_row_metadata,
        )
        return MagicTableCell.model_validate(cell_data)

    async def set_multiple_cells(
        self,
        cells: list[MagicTableCell],
        batch_size: int = 4000,
        *,
        overwrite_library_rows: bool | None = None,
    ):
        """
        Sets the values of multiple cells in the Agentic Table.

        Args:
            cells (list[MagicTableCell]): The cells to set sorted by row and column.
            batch_size (int): Number of cells to set in a single request.
            overwrite_library_rows (bool | None): When set, forwarded as
                ``overwriteLibraryRows``. ``True`` lets updates to existing cells on
                library-sheet rows go through instead of being dropped; the server
                only honors it on library sheets, for rows where the caller can read
                every sheet named in the row's ``sourceSheetId`` metadata. Locked rows still
                need unlocking first (``update_row_verification_status`` with
                ``locked=False``). ``None`` omits the field; servers that predate
                it reject it with a 400.
        """
        for i in range(0, len(cells), batch_size):
            batch = cells[i : i + batch_size]
            await AgenticTable.set_multiple_cells(
                user_id=self._user_id,
                company_id=self._company_id,
                tableId=self.table_id,
                cells=[
                    SDKAgenticTableCell(
                        rowOrder=cell.row_order,
                        columnOrder=cell.column_order,
                        text=cell.text,
                    )
                    for cell in batch
                ],
                overwriteLibraryRows=overwrite_library_rows,
            )

    async def set_activity(
        self,
        text: str,
        activity: MagicTableAction,
        status: ActivityStatus = ActivityStatus.IN_PROGRESS,
    ):
        """
        Sets the activity of the Agentic Table.

        Args:
            activity (str): The activity to set.
        """
        await AgenticTable.set_activity(
            user_id=self._user_id,
            company_id=self._company_id,
            tableId=self.table_id,
            activity=activity.value,  # pyright: ignore[reportArgumentType]
            status=status.value,  # pyright: ignore[reportArgumentType]
            text=text,
        )

    async def register_agent(self) -> None:
        """
        Registers the agent for the Agentic Table by updating the sheet state to PROCESSING.

        Raises:
            LockedAgenticTableError: If the Agentic Table is busy.
        """
        state = await AgenticTable.get_sheet_state(
            user_id=self._user_id,
            company_id=self._company_id,
            tableId=self.table_id,
        )
        if state == AgenticTableSheetState.IDLE:
            await AgenticTable.update_sheet_state(
                user_id=self._user_id,
                company_id=self._company_id,
                tableId=self.table_id,
                state=AgenticTableSheetState.PROCESSING,
            )
            return
        # If the sheet is not idle, we cannot register the agent
        raise LockedAgenticTableError(
            f"Agentic Table is busy. Cannot register agent {self._event_id or self.table_id}."
        )

    async def deregister_agent(self):
        """
        Deregisters the agent for the Agentic Table by updating the sheet state to IDLE.

        Raises:
            LockedAgenticTableError: If the Agentic Table is busy.
        """
        await AgenticTable.update_sheet_state(
            user_id=self._user_id,
            company_id=self._company_id,
            tableId=self.table_id,
            state=AgenticTableSheetState.IDLE,
        )

    async def set_artifact(
        self,
        artifact_type: MagicTableArtifactType,
        content_id: str,
        mime_type: str | None = None,
        name: str | None = None,
    ):
        """Upload/set report files to the Agentic Table.

        Args:
            artifact_type: The type of artifact to set (``MagicTableArtifactType`` / public API).
            content_id: The content ID of the artifact.
            mime_type: The MIME type of the artifact (optional on the wire; include when known).
            name: The display name of the artifact (optional on the wire; include when known).
        """
        extras: dict[str, str] = {}
        if mime_type is not None:
            extras["mimeType"] = mime_type
        if name is not None:
            extras["name"] = name
        # ``Unpack[SetArtifact]`` + dynamic keys: basedpyright cannot tie ``extras`` to optional fields.
        await AgenticTable.set_artifact(
            user_id=self._user_id,
            company_id=self._company_id,
            tableId=self.table_id,
            artifactType=artifact_type,
            contentId=content_id,
            **cast(Any, extras),
        )

    @deprecated("Use set_column_style instead.")
    async def set_column_width(self, column: int, width: int):
        await self.set_column_style(column=column, width=width)

    async def set_column_style(
        self,
        column: int,
        width: int | None = None,
        cell_renderer: CellRendererTypes | None = None,
        filter: FilterTypes | None = None,
        editable: bool | None = None,
    ):
        """
        Sets the style of a column in the Agentic Table.

        Args:
            column (int): The column index.
            width (int | None, optional): The width of the column. Defaults to None.
            cell_renderer (CellRenderer | None, optional): The cell renderer of the column. Defaults to None.
            filter (FilterComponents | None, optional): The filter of the column. Defaults to None.
            editable (bool | None, optional): Whether the column is editable. Defaults to None.

        Raises:
            Exception: If the column style is not set.
        """
        # Convert the input to the correct format
        params = {}
        if width is not None:
            params["columnWidth"] = width
        if cell_renderer is not None:
            params["cellRenderer"] = cell_renderer.value
        if filter is not None:
            params["filter"] = filter.value
        if editable is not None:
            params["editable"] = editable
        status, message = await AgenticTable.set_column_metadata(
            user_id=self._user_id,
            company_id=self._company_id,
            tableId=self.table_id,
            columnOrder=column,
            **params,
        )
        if status:
            return
        raise Exception(message)

    async def get_num_rows(self) -> int:
        """
        Gets the number of rows in the Agentic Table.

        Returns:
            int: The number of rows in the Agentic Table.
        """
        sheet_info = await AgenticTable.get_sheet_data(
            user_id=self._user_id,
            company_id=self._company_id,
            tableId=self.table_id,
            includeRowCount=True,
            includeCells=False,
            includeLogHistory=False,
        )
        row_count = sheet_info.get("magicTableRowCount")
        if row_count is None:
            raise RuntimeError(
                "Expected magicTableRowCount in sheet response when includeRowCount=True"
            )
        return row_count

    async def get_sheet(
        self,
        start_row: int = 0,
        end_row: int | None = None,
        batch_size: int = 100,
        include_log_history: bool = False,
        include_cell_meta_data: bool = False,
        include_row_metadata: bool = False,
        row_orders: list[int] | None = None,
    ) -> MagicTableSheet:
        """
        Gets the sheet data from the Agentic Table paginated by batch_size.

        Args:
            start_row (int): The start row (inclusive).
            end_row (int | None): The end row (not inclusive).
            batch_size (int): The batch size.
            include_log_history (bool): Whether to include the log history.
            include_cell_meta_data (bool): Whether to include the cell metadata (renderer, selection, agreement status).
            include_row_metadata (bool): Whether to include the row metadata (key value pairs).
            row_orders (list[int] | None): Sparse, 1-based content row indices to
                fetch, using the same numbering as get_cell and rerun events. Row 0
                is the header; non-positive values are discarded. An empty list
                returns a header-only sheet. This cannot be combined with a
                non-default start_row or with end_row.
        Returns:
            MagicTableSheet: The sheet data.
        """
        if batch_size <= 0:
            raise ValueError("Batch size must be greater than zero")
        if row_orders is not None and (start_row != 0 or end_row is not None):
            raise ValueError("row_orders cannot be combined with start_row or end_row")

        # Find the total number of rows
        sheet_info = await AgenticTable.get_sheet_data(
            user_id=self._user_id,
            company_id=self._company_id,
            tableId=self.table_id,
            includeRowCount=True,
            includeCells=False,
            includeLogHistory=False,
            includeCellMetaData=False,
        )
        total_rows = sheet_info.get("magicTableRowCount")
        if total_rows is None:
            raise RuntimeError(
                "Expected magicTableRowCount in sheet response when includeRowCount=True"
            )

        # Get the cells
        cells = []
        batch_params: list[AgenticTable.GetSheetData] = []
        if row_orders is not None:
            normalized_row_orders = list(
                dict.fromkeys(row_order for row_order in row_orders if row_order > 0)
            )
            for offset in range(0, len(normalized_row_orders), batch_size):
                batch_params.append(
                    {
                        "tableId": self.table_id,
                        "rowOrders": normalized_row_orders[
                            offset : offset + batch_size
                        ],
                    }
                )
        else:
            if end_row is None or end_row > total_rows:
                end_row = total_rows
            if start_row > end_row:
                raise Exception("Start row is greater than end row")
            if start_row < 0 or end_row < 0:
                raise Exception("Start row or end row is negative")
            for row in range(start_row, end_row, batch_size):
                batch_params.append(
                    {
                        "tableId": self.table_id,
                        "startRow": row,
                        "endRow": min(row + batch_size, end_row) - 1,
                    }
                )

        for request_params in batch_params:
            request_params.update(
                {
                    "includeCells": True,
                    "includeLogHistory": include_log_history,
                    "includeRowCount": False,
                    "includeCellMetaData": include_cell_meta_data,
                }
            )
            if include_row_metadata:
                request_params["includeRowMetadata"] = True
            sheet_partial = await AgenticTable.get_sheet_data(
                user_id=self._user_id,
                company_id=self._company_id,
                **request_params,
            )
            if "magicTableCells" in sheet_partial:
                batch_cells = sheet_partial["magicTableCells"]
                requested_row_orders = request_params.get("rowOrders")
                if requested_row_orders is not None:
                    requested = set(requested_row_orders)
                    returned = {cell["rowOrder"] for cell in batch_cells}
                    unexpected = returned - requested
                    missing = requested - returned
                    if unexpected or missing:
                        self.logger.warning(
                            "Sparse magic-table sheet response did not match the "
                            "requested rows; filtering response. requested=%s "
                            "unexpected=%s missing=%s",
                            sorted(requested),
                            sorted(unexpected),
                            sorted(missing),
                        )
                    batch_cells = [
                        cell
                        for cell in batch_cells
                        if cell.get("rowOrder") in requested
                    ]
                if (
                    include_row_metadata
                    and not _sheet_batch_cells_include_row_metadata_from_api(
                        batch_cells
                    )
                ):
                    # Legacy: gateways before UN-19884 omit rowMetadata on sheet cells; hydrate
                    # via get_cell until all environments expose rowMetadata on GET sheet. This
                    # branch can be removed after an agreed deprecation window.
                    self.logger.debug(
                        "Magic table sheet cells lack rowMetadata; hydrating row metadata via get_cell."
                    )
                    row_metadata_map: dict[int, list[RowMetadataEntry]] = {}
                    for cell in batch_cells:
                        row_order = cell.get("rowOrder")  # type: ignore[assignment]
                        if row_order is not None and row_order not in row_metadata_map:  # pyright: ignore[reportUnnecessaryComparison]
                            column_order = cell.get("columnOrder")  # type: ignore[assignment]
                            cell_with_row_metadata = await self.get_cell(
                                row_order,
                                column_order,
                            )
                            if cell_with_row_metadata.row_metadata:
                                row_metadata_map[cell_with_row_metadata.row_order] = (
                                    cell_with_row_metadata.row_metadata
                                )
                                cell["rowMetadata"] = (  # pyright: ignore[reportGeneralTypeIssues]
                                    cell_with_row_metadata.row_metadata
                                )
                    for cell in batch_cells:
                        row_order = cell.get("rowOrder")  # type: ignore[assignment]
                        if row_order is not None and row_order in row_metadata_map:  # pyright: ignore[reportUnnecessaryComparison]
                            cell["rowMetadata"] = row_metadata_map[  # pyright: ignore[reportGeneralTypeIssues]
                                row_order
                            ]

                cells.extend(batch_cells)

        sheet_info["magicTableCells"] = cells
        return MagicTableSheet.model_validate(sheet_info)

    async def get_sheet_metadata(self) -> list[RowMetadataEntry]:
        """
        Gets the sheet metadata from the Agentic Table.

        Returns:
            list[RowMetadataEntry]: The sheet metadata.
        """
        sheet_info = await AgenticTable.get_sheet_data(
            user_id=self._user_id,
            company_id=self._company_id,
            tableId=self.table_id,
            includeSheetMetadata=True,
        )
        raw_metadata = sheet_info.get("magicTableSheetMetadata") or []
        return [RowMetadataEntry.model_validate(metadata) for metadata in raw_metadata]

    async def set_cell_metadata(
        self,
        row: int,
        column: int,
        selected: bool | None = None,
        selection_method: SelectionMethod | None = None,
        agreement_status: AgreementStatus | None = None,
    ) -> None:
        """
        Sets the cell metadata for the Agentic Table.
        NOTE: This is not to be confused with the sheet metadata and is associated rather with selection and agreement status, row locking etc.

        Args:
            row (int): The row index.
            column (int): The column index.
            selected (bool | None): Whether the cell is selected.
            selection_method (SelectionMethod | None): The method of selection.
            agreement_status (AgreementStatus | None): The agreement status.
        """
        params = {}
        if selected is not None:
            params["selected"] = selected
        if selection_method is not None:
            params["selectionMethod"] = selection_method
        if agreement_status is not None:
            params["agreementStatus"] = agreement_status
        result = await AgenticTable.set_cell_metadata(
            user_id=self._user_id,
            company_id=self._company_id,
            tableId=self.table_id,
            rowOrder=row,
            columnOrder=column,
            **params,
        )
        if result["status"]:  # pyright: ignore[reportTypedDictNotRequiredAccess]
            return
        raise Exception(result["message"])  # pyright: ignore[reportTypedDictNotRequiredAccess]

    async def update_row_verification_status(
        self,
        row_orders: list[int],
        status: RowVerificationStatus,
        locked: bool | None = None,
        *,
        emit_library_sheet_verified_event: bool | None = None,
    ):
        """Update the verification status of multiple rows at once.

        Args:
            row_orders: The row indexes to update.
            status: The verification status to set (``NEEDS_REVIEW``, etc.; matches public API).
            locked: When set, forwarded as ``locked`` on ``POST .../rows/bulk-update-status``.
            emit_library_sheet_verified_event: When set, forwarded as
                ``emitLibrarySheetVerifiedEvent``. ``False`` marks the rows without
                starting a ``LIBRARY_SHEET_ROW_VERIFIED`` run on library sheets; use it
                when the caller has already ingested the rows. ``None`` omits the field
                and keeps the server default (``True``). Servers that predate the field
                reject it with a 400, so only set it against a backend that supports it.
        """
        params: AgenticTable.BulkUpdateStatus = {
            "tableId": self.table_id,
            "rowOrders": row_orders,
            "status": status,
        }
        if locked is not None:
            params["locked"] = locked
        if emit_library_sheet_verified_event is not None:
            params["emitLibrarySheetVerifiedEvent"] = emit_library_sheet_verified_event
        await AgenticTable.bulk_update_status(
            user_id=self._user_id,
            company_id=self._company_id,
            **params,
        )

    async def import_questions_and_sources(
        self,
        question_file_ids: list[str] | None = None,
        question_texts: list[str] | None = None,
        source_file_ids: list[str] | None = None,
        context: str | None = None,
    ) -> None:
        """Import questions and source files into the sheet (`POST .../metadata`).

        Delta semantics: ids/texts already on the sheet are silently skipped. The
        agent run is only triggered when new questions (file ids or texts) are
        provided; adding only sources does not trigger a run. Rejected while the
        sheet is PROCESSING.

        Args:
            question_file_ids: Content ids of questionnaire files to import.
            question_texts: Question texts to import directly.
            source_file_ids: Content ids of source (knowledge) files to answer from.
            context: Optional free-text context passed to the agent.

        Raises:
            Exception: If the API reports a non-success status.
        """
        params: dict[str, Any] = {}
        if question_file_ids is not None:
            params["questionFileIds"] = question_file_ids
        if question_texts is not None:
            params["questionTexts"] = question_texts
        if source_file_ids is not None:
            params["sourceFileIds"] = source_file_ids
        if context is not None:
            params["context"] = context
        result = await AgenticTable.add_metadata(
            user_id=self._user_id,
            company_id=self._company_id,
            tableId=self.table_id,
            **cast(Any, params),
        )
        if not result.get("status"):
            raise Exception(result.get("message") or "Failed to import metadata")

    async def generate_artifacts(
        self,
        artifact_types: list[MagicTableArtifactType],
    ) -> None:
        """Trigger export generation (`POST .../generate-artifact`).

        Generation is asynchronous: this only initiates it. Use ``wait_for_artifacts``
        (or poll ``list_artifacts``) to detect completion, then download the artifact's
        ``content_id`` via the Content API.

        Snapshots the sheet's artifacts of the requested types before
        triggering, so a following ``wait_for_artifacts`` on this instance can
        tell the new export apart from records left over from earlier
        generations. Only the requested types' snapshots are replaced; a
        baseline armed by an earlier trigger for another type is kept, so its
        completed export stays recognisable.

        Raises:
            Exception: If the API reports a non-success status.
        """
        baselines = _snapshot_artifacts(await self.list_artifacts(), artifact_types)
        result = await AgenticTable.generate_artifact(
            user_id=self._user_id,
            company_id=self._company_id,
            tableId=self.table_id,
            artifactTypes=artifact_types,
        )
        if not result.get("status"):
            raise Exception(
                result.get("message") or "Failed to trigger artifact generation"
            )
        self._artifact_baselines.update(baselines)

    async def rerun_row(self, row_order: int) -> None:
        """Re-run the agent for a single row (`POST .../row/{rowOrder}/rerun`).

        The only way to re-answer part of a sheet: ``import_questions_and_sources``
        is delta-based and will not re-answer a row that already exists.

        Asynchronous, like the whole-sheet run: this triggers it and returns.
        Follow with ``wait_for_run(row_order=row_order)`` to block until it finishes.

        Args:
            row_order: Row position in the sheet's own numbering, where row 0 is
                the header — so answerable rows start at 1, and row 0 is
                rejected. Same numbering as ``get_cell``.

        Raises:
            Exception: If the API reports a non-success status, which includes a
                locked or final row and a sheet that is already PROCESSING.
        """
        result = await AgenticTable.rerun_row(
            user_id=self._user_id,
            company_id=self._company_id,
            tableId=self.table_id,
            rowOrder=row_order,
        )
        if not result.get("status"):
            raise Exception(result.get("message") or "Failed to trigger row rerun")

    async def list_artifacts(self) -> list[MagicTableArtifact]:
        """List export artifacts of the sheet (`GET .../artifacts`)."""
        artifacts = await AgenticTable.list_artifacts(
            user_id=self._user_id,
            company_id=self._company_id,
            tableId=self.table_id,
        )
        return [MagicTableArtifact.model_validate(artifact) for artifact in artifacts]

    async def create_sheet_metadata(
        self,
        entries: list[SheetMetadataEntryInput],
    ) -> None:
        """Create sheet metadata entries (key/value pairs) on the sheet.

        Raises:
            Exception: If the API reports a non-success status.
        """
        result = await AgenticTable.create_sheet_metadata(
            user_id=self._user_id,
            company_id=self._company_id,
            tableId=self.table_id,
            entries=[
                cast(
                    Any,
                    entry.model_dump(by_alias=True, exclude_none=True),
                )
                for entry in entries
            ],
        )
        if not result.get("status"):
            raise Exception(result.get("message") or "Failed to create sheet metadata")

    async def create_row_metadata(
        self,
        row: int,
        entries: list[RowMetadataEntryInput],
        row_id: str | None = None,
    ) -> None:
        """Create key/value row metadata for a single row, addressed by row order.

        Row metadata is the per-row key/value store surfaced by the agentic
        table's row-metadata UI and forwarded onto knowledge-base content at
        add-to-library time. The backend endpoint addresses rows by their id, not
        their order, so unless ``row_id`` is given the id is resolved from column
        ``0`` of the row first (mirrors ``get_row_metadata`` read helpers).

        NOTE: not to be confused with ``set_cell_metadata`` (selection /
        agreement status) or ``create_sheet_metadata`` (sheet-level metadata).

        Args:
            row (int): The row index (row order).
            entries (list[RowMetadataEntryInput]): Key/value entries to create.
                Empty is a no-op.
            row_id (str | None): The backend row id, when the caller already has
                it. Callers writing many rows should read the range once (cells
                carry ``rowId``) and pass it, rather than paying a ``get_cell``
                round trip per row.

        Raises:
            ValueError: If the row id cannot be resolved from the row.
            Exception: If the API reports a non-success status.
        """
        if not entries:
            return
        if row_id is None:
            cell = await self.get_cell(row, 0, include_row_metadata=False)
            row_id = cell.row_id
        if not row_id:
            raise ValueError(
                f"Cannot write row metadata: row {row} has no resolvable row id "
                f"on table {self.table_id}."
            )
        result = await AgenticTable.create_row_metadata(
            user_id=self._user_id,
            company_id=self._company_id,
            tableId=self.table_id,
            rowId=row_id,
            entries=[
                MagicTableMetadataEntry(
                    key=entry.key,
                    value=entry.value,
                    exactFilter=entry.exact_filter,
                )
                for entry in entries
            ],
        )
        if not result.get("status"):
            raise Exception(result.get("message") or "Failed to create row metadata")

    async def update_row_metadata(
        self,
        metadata_id: str,
        entry: RowMetadataEntryInput,
    ) -> None:
        """Update a single row metadata entry, addressed by its id.

        Args:
            metadata_id (str): The ``id`` of the row metadata entry to update.
            entry (RowMetadataEntryInput): The new key, value and filter flag.

        Raises:
            Exception: If the API reports a non-success status.
        """
        result = await AgenticTable.update_row_metadata(
            user_id=self._user_id,
            company_id=self._company_id,
            tableId=self.table_id,
            metadataId=metadata_id,
            key=entry.key,
            value=entry.value,
            exactFilter=entry.exact_filter,
        )
        if not result.get("status"):
            raise Exception(result.get("message") or "Failed to update row metadata")

    async def delete_row_metadata(self, metadata_id: str) -> None:
        """Delete a single row metadata entry, addressed by its id.

        Raises:
            Exception: If the API reports a non-success status.
        """
        result = await AgenticTable.delete_row_metadata(
            user_id=self._user_id,
            company_id=self._company_id,
            tableId=self.table_id,
            metadataId=metadata_id,
        )
        if not result.get("status"):
            raise Exception(result.get("message") or "Failed to delete row metadata")

    async def set_row_metadata_by_key(
        self,
        row: int,
        entries: list[RowMetadataEntryInput],
        row_id: str | None = None,
        existing: list[RowMetadataEntry] | None = None,
        managed_keys: Collection[str] | None = None,
    ) -> None:
        """Merge row metadata by key, and optionally remove keys the caller owns.

        For each entry: a key the row lacks is created; a key the row holds with
        a different value or filter flag is updated in place; a key that already
        matches is left alone. If the row holds the key more than once, one entry
        is kept and the others are deleted, so the key ends up with exactly the
        given value.

        Keys not in ``entries`` are only removed when listed in ``managed_keys``.
        This is not a full replace: rows also carry metadata the caller does not
        own (e.g. the ``sourceSheetId`` stamp that library overwrites are checked
        against), which must survive.

        Args:
            row (int): The row index (row order).
            entries (list[RowMetadataEntryInput]): Key/value entries to set. Keys
                must be unique.
            row_id (str | None): The backend row id, used when creating keys.
            existing (list[RowMetadataEntry] | None): The row's current metadata,
                when the caller already read it (e.g. ``get_sheet`` with
                ``include_row_metadata=True``). When ``None``, the row's metadata
                and id are read with ``get_cell``.
            managed_keys (Collection[str] | None): Keys the caller owns. Every
                entry key must be in it. Any of these keys missing from
                ``entries`` is deleted from the row, duplicates included. ``None``
                deletes nothing beyond duplicates of keys in ``entries``.

        Raises:
            ValueError: If ``entries`` repeats a key, an entry key is not in
                ``managed_keys``, or a key must be created and the row id cannot
                be resolved.
            Exception: If the API reports a non-success status.
        """
        keys = [entry.key for entry in entries]
        if len(set(keys)) != len(keys):
            raise ValueError(f"Duplicate row metadata keys in {keys}")
        if managed_keys is not None:
            unmanaged = sorted(set(keys) - set(managed_keys))
            if unmanaged:
                raise ValueError(f"Row metadata keys {unmanaged} not in managed_keys")
        if not entries and not managed_keys:
            return
        if existing is None:
            cell = await self.get_cell(row, 0, include_row_metadata=True)
            existing = cell.row_metadata
            row_id = row_id or cell.row_id

        existing_by_key: dict[str, list[RowMetadataEntry]] = {}
        for current in existing:
            existing_by_key.setdefault(current.key, []).append(current)

        to_create: list[RowMetadataEntryInput] = []
        for entry in entries:
            matches = existing_by_key.get(entry.key)
            if not matches:
                to_create.append(entry)
                continue
            keep = next(
                (
                    m
                    for m in matches
                    if m.value == entry.value and m.exact_filter == entry.exact_filter
                ),
                None,
            )
            if keep is None:
                keep = matches[0]
                await self.update_row_metadata(keep.id, entry)
            for duplicate in matches:
                if duplicate.id != keep.id:
                    await self.delete_row_metadata(duplicate.id)

        for key in set(managed_keys or ()) - set(keys):
            for stale in existing_by_key.get(key, []):
                await self.delete_row_metadata(stale.id)

        await self.create_row_metadata(row, to_create, row_id=row_id)

    async def delete_sheet_metadata(self, metadata_id: str) -> None:
        """Delete a sheet metadata entry by its id.

        Raises:
            Exception: If the API reports a non-success status.
        """
        result = await AgenticTable.delete_sheet_metadata(
            user_id=self._user_id,
            company_id=self._company_id,
            tableId=self.table_id,
            metadataId=metadata_id,
        )
        if not result.get("status"):
            raise Exception(result.get("message") or "Failed to delete sheet metadata")

    async def wait_for_run(
        self,
        start_timeout: float = 120.0,
        completion_timeout: float = 3600.0,
        poll_interval: float = 5.0,
        row_order: int | None = None,
    ) -> AgenticTableSheetState:
        """Wait for an agent run to start and complete, by polling the sheet.

        Busy means state PROCESSING or a non-empty ``processingRows`` (a row
        rerun leaves the state IDLE). With ``row_order``, only that row in
        ``processingRows`` counts, so other callers' row reruns are ignored.

        Two-phase poll:
        1. Wait until the sheet is busy (the agent picked up the trigger).
           Terminal state left over from an earlier run is not treated as a new
           run. If the sheet is never busy within ``start_timeout``, raise
           ``AgenticTableRunNotStartedError`` — most likely the trigger did not
           start a run (e.g. no new questions were imported).
        2. Wait until the sheet is no longer busy, up to ``completion_timeout``.

        Because the API exposes only the current state, a run that starts and
        finishes between two polls cannot be observed. Keep ``poll_interval``
        shorter than the expected minimum run duration. Without ``row_order``
        the check is sheet-wide, so it also reacts to other callers' runs.

        Args:
            start_timeout: Max seconds to wait for the run to start (phase 1).
            completion_timeout: Max seconds to wait for the run to finish (phase 2).
            poll_interval: Seconds between polls.
            row_order: The row a ``rerun_row`` call reran; pass it to wait for
                that row only.

        Returns:
            AgenticTableSheetState: The sheet state once it is no longer busy
            (IDLE or STOPPED_BY_USER).

        Raises:
            AgenticTableRunNotStartedError: The sheet never became busy in phase 1.
            AgenticTableRunTimeoutError: The run did not finish within ``completion_timeout``.
        """
        deadline = time.monotonic() + start_timeout
        while True:
            state, busy = await self._read_run_status(row_order)
            if busy:
                break
            if time.monotonic() >= deadline:
                raise AgenticTableRunNotStartedError(
                    f"Sheet {self.table_id} never started a run within {start_timeout}s. "
                    "Did the trigger start a run (e.g. were new questions imported)?"
                )
            await asyncio.sleep(poll_interval)

        self.logger.debug("Sheet %s run started (state=%s)", self.table_id, state)

        deadline = time.monotonic() + completion_timeout
        while busy:
            if time.monotonic() >= deadline:
                raise AgenticTableRunTimeoutError(
                    f"Sheet {self.table_id} still busy after {completion_timeout}s."
                )
            await asyncio.sleep(poll_interval)
            state, busy = await self._read_run_status(row_order)

        self.logger.debug("Sheet %s run finished (state=%s)", self.table_id, state)
        return state

    async def _read_run_status(
        self, row_order: int | None
    ) -> tuple[AgenticTableSheetState, bool]:
        sheet = await AgenticTable.get_sheet_data(
            user_id=self._user_id,
            company_id=self._company_id,
            tableId=self.table_id,
            includeCells=False,
        )
        state = sheet["state"]
        processing_rows = sheet.get("processingRows") or []
        rows_busy = (
            bool(processing_rows)
            if row_order is None
            else any(row["rowOrder"] == row_order for row in processing_rows)
        )
        busy = state == AgenticTableSheetState.PROCESSING or rows_busy
        return state, busy

    async def wait_for_artifacts(
        self,
        artifact_types: list[MagicTableArtifactType],
        timeout: float = 600.0,
        poll_interval: float = 5.0,
    ) -> list[MagicTableArtifact]:
        """Wait until artifacts of the given types are DONE, by polling ``list_artifacts``.

        A sheet can hold several records of the same type: the export trigger
        records a nameless IN_PROGRESS marker that is not always the record the
        worker completes, so a stale IN_PROGRESS row can sit next to the DONE
        result, and reports from earlier generations remain listed. Two fences
        keep the wait from mistaking leftovers for the new export:

        - For a type that ``generate_artifacts`` was called for on this
          instance, only records that are *fresh* relative to that trigger's
          snapshot count: a record id that did not exist before, or an
          ``updated_at`` newer than the snapshot. This also accepts exports
          that finish before the first poll.
        - For a type without a snapshot (export triggered elsewhere), a
          terminal state is accepted only after IN_PROGRESS has been observed
          for that type, and the newest record (by ``updated_at``) decides the
          state. This cannot distinguish a result of an earlier generation
          whose trigger marker is still IN_PROGRESS — prefer triggering and
          waiting on the same service instance.

        Because the API exposes only the current artifact state, keep
        ``poll_interval`` shorter than the expected minimum generation time.

        Args:
            artifact_types: The artifact types to wait for (as passed to ``generate_artifacts``).
            timeout: Max seconds to wait for all requested artifacts to be DONE.
            poll_interval: Seconds between polls.

        Returns:
            list[MagicTableArtifact]: The DONE artifacts, one per requested type.

        Raises:
            AgenticTableArtifactError: An artifact of a requested type is in the ERROR state.
            AgenticTableRunTimeoutError: Not all artifacts were DONE within ``timeout``.
        """
        wanted = set(artifact_types)
        baselines = {
            artifact_type: baseline
            for artifact_type, baseline in self._artifact_baselines.items()
            if artifact_type in wanted
        }
        started: set[MagicTableArtifactType] = set()
        deadline = time.monotonic() + timeout
        while True:
            artifacts = await self.list_artifacts()
            relevant = [a for a in artifacts if a.artifact_type in wanted]
            candidates: list[MagicTableArtifact] = []
            for artifact in relevant:
                baseline = baselines.get(artifact.artifact_type)
                if baseline is None:
                    candidates.append(artifact)
                    if artifact.artifact_state == MagicTableArtifactState.IN_PROGRESS:
                        started.add(artifact.artifact_type)
                elif _is_fresh(artifact, baseline):
                    candidates.append(artifact)
            gate = started | {
                a.artifact_type for a in candidates if a.artifact_type in baselines
            }
            # Newest record per type decides the state; older duplicates (e.g. the
            # stale nameless IN_PROGRESS row from the export trigger) are ignored.
            current: dict[MagicTableArtifactType, MagicTableArtifact] = {}
            for artifact in candidates:
                newest = current.get(artifact.artifact_type)
                if newest is None or _artifact_timestamp(
                    artifact.updated_at
                ) > _artifact_timestamp(newest.updated_at):
                    current[artifact.artifact_type] = artifact
            failed = [
                artifact
                for artifact_type, artifact in current.items()
                if artifact_type in gate
                and artifact.artifact_state == MagicTableArtifactState.ERROR
            ]
            if failed:
                raise AgenticTableArtifactError(
                    f"Artifact generation failed for {[a.artifact_type for a in failed]} "
                    f"on sheet {self.table_id}."
                )
            done = {
                artifact_type: artifact
                for artifact_type, artifact in current.items()
                if artifact_type in gate
                and artifact.artifact_state == MagicTableArtifactState.DONE
            }
            if wanted <= set(done.keys()):
                return [done[t] for t in artifact_types]
            if time.monotonic() >= deadline:
                missing = sorted(t.value for t in wanted - set(done.keys()))
                raise AgenticTableRunTimeoutError(
                    f"Artifacts {missing} not DONE within {timeout}s on sheet {self.table_id}."
                )
            await asyncio.sleep(poll_interval)
