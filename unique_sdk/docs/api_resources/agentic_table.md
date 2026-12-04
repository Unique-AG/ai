# Agentic Table API

The Agentic Table API (Magic Table) provides functionality for managing AI-powered interactive tables with activity tracking and metadata management.

## Overview

Work with intelligent tables that support:

- Cell-level operations and bulk updates
- Activity and status tracking
- Log history for changes
- Column and cell metadata
- Row verification workflows
- Artifact attachments

## Core Methods

??? example "`unique_sdk.AgenticTable.set_cell` - Set cell content"

    Set content of a specific cell with optional log entries.

    **Parameters:**

    - `tableId` (str, required) - Table/sheet ID
    - `rowOrder` (int, required) - Row index (0-based)
    - `columnOrder` (int, required) - Column index (0-based)
    - `text` (str, required) - Cell content text
    - `logEntries` (List[LogEntry], optional) - Array of log entry objects. See [`LogEntry`](#logentry) for structure.

    **Returns:**

    Returns an [`AgenticTableCell`](#agentictablecell) object.

    **Example:**

    ```python
    cell = await unique_sdk.AgenticTable.set_cell(
        user_id=user_id,
        company_id=company_id,
        tableId="sheet_abc123",
        rowOrder=0,
        columnOrder=1,
        text="Updated cell content",
        logEntries=[
            {
                "text": "Cell updated by automation",
                "createdAt": "2024-01-01T00:00:00.000Z",
                "actorType": "SYSTEM",  # "USER", "SYSTEM", "ASSISTANT", "TOOL"
                "messageId": "msg_123",  # optional
                "details": [  # optional
                    {
                        "text": "Processing completed",
                        "messageId": "msg_456"
                    }
                ]
            }
        ]
    )
    ```

??? example "`unique_sdk.AgenticTable.get_cell` - Retrieve cell content"

    Retrieve content and metadata of a specific cell.

    **Parameters:**

    - `tableId` (str, required) - Table/sheet ID
    - `rowOrder` (int, required) - Row index (0-based)
    - `columnOrder` (int, required) - Column index (0-based)
    - `includeRowMetadata` (bool, optional) - When true, the response may include `rowMetadata` on the cell (public `GET /magic-table/{tableId}/cell`)

    **Returns:**

    Returns an [`AgenticTableCell`](#agentictablecell) object.

    **Example:**

    ```python
    cell = await unique_sdk.AgenticTable.get_cell(
        user_id=user_id,
        company_id=company_id,
        tableId="sheet_abc123",
        rowOrder=0,
        columnOrder=1
    )

    print(f"Text: {cell.text}")
    ```

??? example "`unique_sdk.AgenticTable.set_multiple_cells` - Bulk update cells"

    Bulk update multiple cells in a single operation for better performance.

    **Parameters:**

    - `tableId` (str, required) - Table/sheet ID
    - `cells` (List[AgenticTableCell], required) - List of cell objects to update. Each cell should have `rowOrder`, `columnOrder`, and `text`.
    - `overwriteLibraryRows` (bool, optional) - On library sheets, apply updates to existing cells instead of dropping them. Only honored for rows where the caller can read every sheet named in the row's `sourceSheetId` metadata; rows without that metadata are left unchanged. Locked rows must be unlocked first with `bulk_update_status(locked=False)`. Omitted when `None`; only send it to backends that support the field, since older servers reject it with a 400.

    **Returns:**

    Returns a [`ColumnMetadataUpdateStatus`](#columnmetadataupdatestatus) object.

    **Example:**

    ```python
    result = await unique_sdk.AgenticTable.set_multiple_cells(
        user_id=user_id,
        company_id=company_id,
        tableId="sheet_abc123",
        cells=[
            {
                "rowOrder": 0,
                "columnOrder": 0,
                "text": "Cell A1"
            },
            {
                "rowOrder": 0,
                "columnOrder": 1,
                "text": "Cell B1"
            },
            {
                "rowOrder": 1,
                "columnOrder": 0,
                "text": "Cell A2"
            }
        ]
    )
    ```

## Sheet Operations

??? example "`unique_sdk.AgenticTable.get_sheet_data` - Get sheet data"

    Retrieve comprehensive sheet data including cells, logs, and metadata.

    **Parameters:**

    - `tableId` (str, required) - Table/sheet ID
    - `includeCells` (bool, optional) - Include cell data in response
    - `includeLogHistory` (bool, optional) - Include change logs
    - `includeRowCount` (bool, optional) - Include row count
    - `includeCellMetaData` (bool, optional) - Include cell metadata
    - `includeSheetMetadata` (bool, optional) - Include sheet-level metadata (`magicTableSheetMetadata` on the sheet)
    - `includeRowMetadata` (bool, optional) - When supported by the gateway, include per-row metadata on each cell in `magicTableCells` (same query shape as `includeCellMetaData`; wire-up on `GET /magic-table/{tableId}` may still be rolling out)
    - `startRow` (int, optional) - Start row index for range (0-based)
    - `endRow` (int, optional) - End row index for range (0-based)
    - `rowOrders` (list[int], optional) - Sparse `rowOrder` values to fetch (`rowOrder IN …`), using the same numbering as cells and row events: row 0 is the header and content rows start at 1. Do not combine with `startRow`/`endRow`; omit this field to keep existing range behavior.

    **Returns:**

    Returns an [`AgenticTableSheet`](#agentictablesheet) object.

    **Example:**

    ```python
    sheet = await unique_sdk.AgenticTable.get_sheet_data(
        user_id=user_id,
        company_id=company_id,
        tableId="sheet_abc123",
        includeCells=True,
        includeLogHistory=True,
        includeRowCount=True,
        includeCellMetaData=True,
        includeSheetMetadata=False,
        includeRowMetadata=False,
        startRow=0,
        endRow=10
    )
    ```

??? example "`unique_sdk.AgenticTable.get_sheet_state` - Get sheet state"

    Get the current processing state of a sheet.

    This returns `state` only. A row rerun can leave `state` as `IDLE` while it runs, and only `processingRows` shows it; use `get_sheet_data(includeCells=False)` to read both.

    **Parameters:**

    - `tableId` (str, required) - Table/sheet ID

    **Returns:**

    Returns an [`AgenticTableSheetState`](#agentictablesheetstate) enum value.

    **Example:**

    ```python
    state = await unique_sdk.AgenticTable.get_sheet_state(
        user_id=user_id,
        company_id=company_id,
        tableId="sheet_abc123"
    )

    print(f"State: {state}")  # "PROCESSING", "IDLE", or "STOPPED_BY_USER"
    ```

??? example "`unique_sdk.AgenticTable.update_sheet_state` - Update sheet state"

    Update the name or state of a sheet.

    **Parameters:**

    - `tableId` (str, required) - Table/sheet ID
    - `name` (str, optional) - New sheet name
    - `state` (AgenticTableSheetState, optional) - New state: `"PROCESSING"`, `"IDLE"`, or `"STOPPED_BY_USER"`

    **Returns:**

    Returns an [`UpdateSheetResponse`](#updatesheetresponse) object.

    **Example:**

    ```python
    result = await unique_sdk.AgenticTable.update_sheet_state(
        user_id=user_id,
        company_id=company_id,
        tableId="sheet_abc123",
        name="Updated Sheet Name",  # optional
        state="IDLE"  # optional: "PROCESSING", "IDLE", "STOPPED_BY_USER"
    )
    ```

## Activity & Status Tracking

??? example "`unique_sdk.AgenticTable.set_activity` - Set activity status"

    Set activity status for tracking long-running operations.

    **Parameters:**

    - `tableId` (str, required) - Table/sheet ID
    - `activity` ([`MagicTableAction`](#magictableaction) / str, required) - Workflow action (e.g. `"UpdateCell"`, `"InsertRow"`, `"GenerateOverview"`, …)
    - `status` ([`ActivityStatus`](#activitystatus) / str, required) - Activity status: `"IN_PROGRESS"`, `"COMPLETED"`, or `"FAILED"`
    - `text` (str, required) - Activity description text

    **Returns:**

    Returns a [`MagicTableActivityResponse`](#magictableactivityresponse) object (`{ "status": true | false }`).

    **Example:**

    ```python
    result = await unique_sdk.AgenticTable.set_activity(
        user_id=user_id,
        company_id=company_id,
        tableId="sheet_abc123",
        activity="UpdateCell",
        status="IN_PROGRESS",
        text="Updating cells with AI-generated content"
    )
    ```

??? example "`unique_sdk.AgenticTable.set_artifact` - Attach artifact"

    Attach an artifact (document) to the sheet.

    **Parameters:**

    - `tableId` (str, required) - Table/sheet ID
    - `contentId` (str, required) - Content ID of the artifact document
    - `artifactType` ([`MagicTableArtifactType`](#magictableartifacttype) / str, required) - One of `"QUESTIONS"`, `"FULL_REPORT"`, or `"AGENTIC_REPORT"`
    - `name` (str, optional) - Artifact name
    - `mimeType` (str, optional) - MIME type (e.g. `"application/pdf"`)

    **Returns:**

    Returns a [`ColumnMetadataUpdateStatus`](#columnmetadataupdatestatus) object.

    **Example:**

    ```python
    result = await unique_sdk.AgenticTable.set_artifact(
        user_id=user_id,
        company_id=company_id,
        tableId="sheet_abc123",
        name="Generated Report",
        contentId="cont_xyz789",
        mimeType="application/pdf",
        artifactType="FULL_REPORT"
    )
    ```

## Metadata Management

??? example "`unique_sdk.AgenticTable.set_column_metadata` - Configure column properties"

    Configure column properties including width, filters, and renderers.

    **Parameters:**

    - `tableId` (str, required) - Table/sheet ID
    - `columnOrder` (int, required) - Column index (0-based)
    - `columnWidth` (int, optional) - Column width in pixels
    - `filter` (FilterTypes, optional) - Filter type: `"ValueMatchFilter"`, `"PartialMatchFilter"`, `"ReferenceFilter"`, `"HallucinationFilter"`, `"ReviewStatusFilter"`, or `"AssigneeFilter"`
    - `cellRenderer` (str, optional) - Cell renderer type: `"CheckboxLockCellRenderer"`, `"CollaboratorDropdown"`, `"ReviewStatusDropdown"`, `"CustomCellRenderer"`, or `"SelectableCellRenderer"`
    - `editable` (bool, optional) - Whether column is editable

    **Returns:**

    Returns a [`ColumnMetadataUpdateStatus`](#columnmetadataupdatestatus) object.

    **Example:**

    ```python
    result = await unique_sdk.AgenticTable.set_column_metadata(
        user_id=user_id,
        company_id=company_id,
        tableId="sheet_abc123",
        columnOrder=2,
        columnWidth=200,  # optional
        filter="ValueMatchFilter",  # optional
        cellRenderer="CheckboxLockCellRenderer",  # optional
        editable=True  # optional
    )
    ```

??? example "`unique_sdk.AgenticTable.set_cell_metadata` - Set cell metadata"

    Set metadata for a specific cell.

    **Parameters:**

    - `tableId` (str, required) - Table/sheet ID
    - `rowOrder` (int, required) - Row index (0-based)
    - `columnOrder` (int, required) - Column index (0-based)
    - `selected` (bool, optional) - Whether cell is selected
    - `selectionMethod` (SelectionMethod, optional) - Selection method: `"DEFAULT"` or `"MANUAL"`
    - `agreementStatus` (AgreementStatus, optional) - Agreement status: `"MATCH"` or `"NO_MATCH"`

    **Returns:**

    Returns a [`ColumnMetadataUpdateStatus`](#columnmetadataupdatestatus) object.

    **Example:**

    ```python
    result = await unique_sdk.AgenticTable.set_cell_metadata(
        user_id=user_id,
        company_id=company_id,
        tableId="sheet_abc123",
        rowOrder=0,
        columnOrder=1,
        selected=True,  # optional
        selectionMethod="MANUAL",  # optional
        agreementStatus="MATCH"  # optional
    )
    ```

??? example "`unique_sdk.AgenticTable.update_row_metadata` / `delete_row_metadata` - Change one row metadata entry"

    Update or delete a single row metadata entry, addressed by its `id` (the `id` on a `rowMetadata` entry returned with `includeRowMetadata`).

    **Parameters:**

    - `tableId` (str, required) - Table/sheet ID
    - `metadataId` (str, required) - Row metadata entry ID
    - `key` (str, required for update) - Metadata key
    - `value` (str, required for update) - Metadata value
    - `exactFilter` (bool, optional, update only) - Whether the entry is used for strict filtering

    **Returns:**

    Returns a `{status, message?}` result.

    **Example:**

    ```python
    await unique_sdk.AgenticTable.update_row_metadata(
        user_id=user_id,
        company_id=company_id,
        tableId="sheet_abc123",
        metadataId="meta_xyz",
        key="client",
        value="UBP",
        exactFilter=True,
    )

    await unique_sdk.AgenticTable.delete_row_metadata(
        user_id=user_id,
        company_id=company_id,
        tableId="sheet_abc123",
        metadataId="meta_xyz",
    )
    ```

??? example "`unique_sdk.AgenticTable.delete_row` - Permanently delete one row by id"

    Permanently delete one content row. `rowId` is the id on a cell from `get_sheet_data` with `includeCells=True`, or from `get_cell`, not the row order. The header is `rowOrder` 0, and `delete_row` rejects it, so the example uses the first cell whose `rowOrder` is at least 1. A locked row and a row in a final review status are also rejected. A caller who is not a member of the sheet is rejected. A row on a completed sheet can be deleted; the sheet status is then recomputed. A missing sheet or row is not found.

    **Parameters:**

    - `tableId` (str, required) - Table/sheet ID
    - `rowId` (str, required) - Row id (`mt_row_...`), not the row order

    **Returns:**

    Returns a `{object, id, status, message?}` result. `object` is `magic-table-action`. On success `id` is the sheet id.

    **Example:**

    ```python
    sheet = await unique_sdk.AgenticTable.get_sheet_data(
        user_id=user_id,
        company_id=company_id,
        tableId="sheet_abc123",
        includeCells=True,
    )
    content_cell = next(
        cell for cell in sheet["magicTableCells"] if cell["rowOrder"] >= 1
    )
    row_id = content_cell["rowId"]

    await unique_sdk.AgenticTable.delete_row(
        user_id=user_id,
        company_id=company_id,
        tableId="sheet_abc123",
        rowId=row_id,
    )
    ```

## Bulk Operations

??? example "`unique_sdk.AgenticTable.bulk_update_status` - Bulk update status"

    Update verification status of multiple rows at once.

    **Parameters:**

    - `tableId` (str, required) - Table/sheet ID
    - `rowOrders` (List[int], required) - List of row indices to update (0-based)
    - `status` (RowVerificationStatus, required) - Verification status: `"NEEDS_REVIEW"`, `"READY_FOR_VERIFICATION"`, or `"VERIFIED"`
    - `locked` (bool, optional) - Row lock flag (defaults are applied server-side when omitted)
    - `emitLibrarySheetVerifiedEvent` (bool, optional) - On library sheets, whether marking rows `VERIFIED` starts a `LIBRARY_SHEET_ROW_VERIFIED` run that ingests the rows. Set `False` when the caller has already ingested them. Defaults to `True` server-side when omitted; only send it to backends that support the field, since older servers reject it with a 400.

    **Returns:**

    Returns a [`ColumnMetadataUpdateStatus`](#columnmetadataupdatestatus) object.

    **Example:**

    ```python
    result = await unique_sdk.AgenticTable.bulk_update_status(
        user_id=user_id,
        company_id=company_id,
        tableId="sheet_abc123",
        rowOrders=[0, 1, 2, 3, 4],
        status="VERIFIED"
    )
    ```

## Use Cases

??? example "AI-Powered Table Processing"

    ```python
    async def process_table_with_ai(table_id):
        """Process table cells with AI."""
        
        # Set activity
        await unique_sdk.AgenticTable.set_activity(
            user_id=user_id,
            company_id=company_id,
            tableId=table_id,
            activity="UpdateCell",
            status="IN_PROGRESS",
            text="Processing cells with AI"
        )
        
        # Get table data
        sheet = await unique_sdk.AgenticTable.get_sheet_data(
            user_id=user_id,
            company_id=company_id,
            tableId=table_id,
            includeCells=True
        )
        
        # Process each cell
        for row_idx, row in enumerate(sheet.cells):
            for col_idx, cell in enumerate(row):
                if cell and cell.text:
                    # Process with AI
                    processed = await process_with_ai(cell.text)
                    
                    # Update cell
                    await unique_sdk.AgenticTable.set_cell(
                        user_id=user_id,
                        company_id=company_id,
                        tableId=table_id,
                        rowOrder=row_idx,
                        columnOrder=col_idx,
                        text=processed,
                        logEntries=[{
                            "text": "Processed by AI",
                            "createdAt": datetime.now().isoformat(),
                            "actorType": "SYSTEM"
                        }]
                    )
        
        # Complete activity
        await unique_sdk.AgenticTable.set_activity(
            user_id=user_id,
            company_id=company_id,
            tableId=table_id,
            activity="UpdateCell",
            status="COMPLETED",
            text="All cells processed"
        )
    ```

??? example "Bulk Populate Table"

    ```python
    async def populate_table(table_id, data):
        """Bulk populate table with data."""
        
        cells = []
        for row_idx, row_data in enumerate(data):
            for col_idx, value in enumerate(row_data):
                cells.append({
                    "rowOrder": row_idx,
                    "columnOrder": col_idx,
                    "text": str(value)
                })
        
        # Update all cells at once
        result = await unique_sdk.AgenticTable.set_multiple_cells(
            user_id=user_id,
            company_id=company_id,
            tableId=table_id,
            cells=cells
        )
        
        print(f"Populated {len(cells)} cells")
    ```

??? example "Review Workflow"

    ```python
    async def setup_review_workflow(table_id):
        """Configure table for review workflow."""
        
        # Configure review status column
        await unique_sdk.AgenticTable.set_column_metadata(
            user_id=user_id,
            company_id=company_id,
            tableId=table_id,
            columnOrder=0,
            columnWidth=150,
            filter="ReviewStatusFilter",
            cellRenderer="ReviewStatusDropdown",
            editable=True
        )
        
        # Configure assignee column
        await unique_sdk.AgenticTable.set_column_metadata(
            user_id=user_id,
            company_id=company_id,
            tableId=table_id,
            columnOrder=1,
            filter="AssigneeFilter",
            cellRenderer="CollaboratorDropdown",
            editable=True
        )
        
        # Mark rows for review
        await unique_sdk.AgenticTable.bulk_update_status(
            user_id=user_id,
            company_id=company_id,
            tableId=table_id,
            rowOrders=list(range(10)),  # First 10 rows
            status="NEEDS_REVIEW"
        )
    ```

??? example "Progress Tracking"

    ```python
    async def track_table_progress(table_id, total_rows):
        """Track processing progress."""
        
        await unique_sdk.AgenticTable.set_activity(
            tableId=table_id,
            activity="UpdateCell",
            status="IN_PROGRESS",
            text="Processing rows..."
            ...
        )
        
        for row in range(total_rows):
            # Process row
            process_row(row)
            
            # Update progress
            progress = int((row + 1) / total_rows * 100)
            await unique_sdk.AgenticTable.set_activity(
                tableId=table_id,
                activity="UpdateCell",
                status="IN_PROGRESS",
                text=f"Processing rows... {progress}%"
                ...
            )
        
        await unique_sdk.AgenticTable.set_activity(
            tableId=table_id,
            activity="SheetCompleted",
            status="COMPLETED",
            text="All rows processed"
            ...
        )
    ```

## Best Practices

??? example "Track Activities"

    ```python
    # Always set activity before long operations
    await unique_sdk.AgenticTable.set_activity(
        activity="UpdateCell",
        status="IN_PROGRESS",
        ...
    )

    try:
        # Process
        await process_table()
        
        # Mark completed
        await unique_sdk.AgenticTable.set_activity(
            activity="UpdateCell",
            status="COMPLETED",
            ...
        )
    except Exception as e:
        # Mark failed
        await unique_sdk.AgenticTable.set_activity(
            activity="UpdateCell",
            status="FAILED",
            text=f"Error: {str(e)}"
            ...
        )
    ```

??? example "Log Changes"

    ```python
    # Always log significant changes
    await unique_sdk.AgenticTable.set_cell(
        ...,
        logEntries=[{
            "text": "AI generated response based on source documents",
            "createdAt": datetime.now().isoformat(),
            "actorType": "ASSISTANT",
            "details": [{
                "text": f"Used {len(sources)} sources",
                "messageId": message_id
            }]
        }]
    )
    ```

## Enumerations (public API mirror)

These mirror the public magic-table REST contract (`2023-12-06` / `node-chat`).

#### MagicTableAction {#magictableaction}

??? note "Workflow actions for `set_activity`"

    String values include: `DeleteRow`, `DeleteColumn`, `InsertRow`, `UpdateCell`, `AddQuestionText`, `AddMetaData`, `GenerateArtifact`, `SheetCompleted`, `LibrarySheetRowVerified`, `SheetCreated`, `GenerateOverview`, `RerunRow`.

    `RerunRows` is a webhook payload action only until `MagicTableAgenticWorkflowAction` includes it; do not send it via `set_activity` yet.

#### ActivityStatus {#activitystatus}

??? note "Activity lifecycle for `set_activity`"

    Values: `IN_PROGRESS`, `COMPLETED`, `FAILED`.

#### MagicTableActivityResponse {#magictableactivityresponse}

??? note "JSON body from `POST .../activity`"

    - `status` (bool) - Whether the activity was published (sheet found).

#### MagicTableArtifactType {#magictableartifacttype}

??? note "Artifact kinds for `set_artifact`"

    Values: `QUESTIONS`, `FULL_REPORT`, `AGENTIC_REPORT`.

#### MagicTableMetadataEntry {#magictablemetadataentry}

??? note "Row or sheet metadata entry"

    Fields: `id`, `key`, `value`, and optional `exactFilter` (bool).

#### AgenticTableCellMetaData {#agentictablecellmetadata}

??? note "Cell-level selection metadata"

    Fields may include `selected`, `selectionMethod`, `agreementStatus`, `rowOrder`, `columnOrder`.

## Input Types

#### LogEntry {#logentry}

??? note "The `LogEntry` type defines a log entry for cell changes"

    **Fields:**

    - `text` (str, required) - Log entry text
    - `createdAt` (str, required) - Creation timestamp (ISO 8601)
    - `actorType` (Literal["USER", "SYSTEM", "ASSISTANT", "TOOL"], required) - Actor type
    - `messageId` (str, optional) - Associated message ID
    - `details` (List[LogDetail], optional) - Additional log details

    **LogDetail Fields:**

    - `llmRequest` (List[Dict] | None) - LLM request data

    **Used in:** `AgenticTable.set_cell()` `logEntries` parameter

## Return Types

#### AgenticTableCell {#agentictablecell}

??? note "The `AgenticTableCell` object represents a cell in the table"

    **Fields:**

    - `sheetId` (str) - Sheet ID containing the cell
    - `rowOrder` (int) - Row index (0-based)
    - `columnOrder` (int) - Column index (0-based)
    - `rowLocked` (bool) - Whether row is locked
    - `text` (str) - Cell text content
    - `logEntries` (List[LogEntry]) - List of log entries. See [`LogEntry`](#logentry) for structure.
    - `metaData` ([`AgenticTableCellMetaData`](#agentictablecellmetadata), optional) - Present when sheet data is fetched with `includeCellMetaData=true`
    - `rowMetadata` (List[[`MagicTableMetadataEntry`](#magictablemetadataentry)], optional) - On `get_cell` when `includeRowMetadata=true`; on sheet payloads when `get_sheet_data` is called with `includeRowMetadata=true` once the public `GET /magic-table/{tableId}` supports it

    **Returned by:** `AgenticTable.set_cell()`, `AgenticTable.get_cell()`, and (when `includeCells=true`) cells inside `AgenticTable.get_sheet_data()`

#### AgenticTableSheet {#agentictablesheet}

??? note "The `AgenticTableSheet` object represents a complete sheet/table"

    **Fields:**

    - `sheetId` (str) - Unique sheet identifier
    - `name` (str) - Sheet name
    - `state` (AgenticTableSheetState) - Current state. See [`AgenticTableSheetState`](#agentictablesheetstate).
    - `createdBy` (str) - Creator user ID
    - `companyId` (str) - Company ID
    - `createdAt` (str) - Creation timestamp (ISO 8601)
    - `chatId` (str, optional) - Associated chat ID when present
    - `userAbortedAt` (str | None, optional) - ISO 8601 timestamp when the user stopped an in-progress refresh (`stopMagicTableRefresh`). `null` or omitted when the sheet was not aborted. After stop the sheet state is `IDLE`; poll this field (not `STOPPED_BY_USER`) to detect a user stop.
    - `magicTableRowCount` (int, optional) - Total row count when requested with `includeRowCount=true`
    - `magicTableCells` (List[AgenticTableCell], optional) - Cells when `includeCells=true`
    - `magicTableSheetMetadata` (List[[`MagicTableMetadataEntry`](#magictablemetadataentry)], optional) - When `includeSheetMetadata=true`
    - `processingRows` (List[[`AgenticTableProcessingRow`](#agentictableprocessingrow)], optional) - Rows that live row reruns are processing. A row rerun can leave `state` as `IDLE` while this list is not empty, so treat the sheet as busy while `state` is `PROCESSING` or this list is not empty. Omitted by older backends.

    **Returned by:** `AgenticTable.get_sheet_data()`

#### AgenticTableProcessingRow {#agentictableprocessingrow}

??? note "The `AgenticTableProcessingRow` object is a row a live row rerun is processing"

    **Fields:**

    - `rowOrder` (int) - The row's current row order
    - `runId` (str) - The run that holds the row
    - `action` (str) - The worker action that claimed the row, e.g. `RerunRow`

    **Returned by:** `processingRows` on [`AgenticTableSheet`](#agentictablesheet)

#### AgenticTableSheetState {#agentictablesheetstate}

??? note "The `AgenticTableSheetState` enum represents sheet processing state"

    **Values:**

    - `PROCESSING` - Sheet is currently being processed
    - `IDLE` - No whole-sheet run is going. A row rerun can still be running: check `processingRows` on [`AgenticTableSheet`](#agentictablesheet)
    - `STOPPED_BY_USER` - Processing stopped by user

    **Returned by:** `AgenticTable.get_sheet_state()`

#### ColumnMetadataUpdateStatus {#columnmetadataupdatestatus}

??? note "The `ColumnMetadataUpdateStatus` object indicates update operation status"

    **Fields:**

    - `status` (bool) - Whether update was successful
    - `message` (str | None) - Status message

    **Returned by:** `AgenticTable.set_column_metadata()`, `AgenticTable.set_cell_metadata()`, `AgenticTable.set_multiple_cells()`, `AgenticTable.set_artifact()`, `AgenticTable.bulk_update_status()`

#### UpdateSheetResponse {#updatesheetresponse}

??? note "The `UpdateSheetResponse` object indicates sheet update status"

    **Fields:**

    - `status` (bool) - Whether update was successful
    - `message` (str) - Status message

    **Returned by:** `AgenticTable.update_sheet_state()`

## Related Resources

- [Content API](content.md) - Manage artifacts and attachments
- [Message API](message.md) - Link table operations to messages

