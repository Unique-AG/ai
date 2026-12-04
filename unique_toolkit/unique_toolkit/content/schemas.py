from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from enum import StrEnum
from typing import Any, Optional

import unique_sdk
from humps import camelize
from pydantic import BaseModel, ConfigDict, Field

from unique_toolkit._common.config_checker import register_config
from unique_toolkit._common.utils.files import FileMimeType

# set config to convert camelCase to snake_case
model_config = ConfigDict(
    alias_generator=camelize,
    populate_by_name=True,
    arbitrary_types_allowed=True,
)


# The MCP wrapper's ``mcp:<server>:<tool>:<call id>:<index>``. A server name may
# contain colons.
_MCP_SOURCE_ID = re.compile(r"^mcp:(.+):[^:]+:[^:]*:\d+$")


def _mcp_reference_source(chunk: ContentChunk) -> str | None:
    """``mcp:<connector>`` for an MCP record, from its card or else its id."""
    if not chunk.id.startswith("mcp:"):
        return None
    connector = _card_connector_name(chunk.description)
    if not connector:
        match = _MCP_SOURCE_ID.match(chunk.id)
        connector = (
            match.group(1) if match else chunk.id.removeprefix("mcp:").split(":")[0]
        )
    return f"mcp:{connector}" if connector else None


def _card_connector_name(description: str | None) -> str | None:
    if not description:
        return None
    try:
        card = json.loads(description)
    except ValueError:
        return None
    mcp = card.get("mcp") if isinstance(card, dict) else None
    name = mcp.get("connectorName") if isinstance(mcp, dict) else None
    return name if isinstance(name, str) and name else None


class ContentMetadata(BaseModel):
    model_config = ConfigDict(
        alias_generator=camelize,
        populate_by_name=True,
        arbitrary_types_allowed=True,
        extra="allow",
    )
    key: str
    mime_type: str


@register_config()
class ContentChunk(BaseModel):
    model_config = model_config
    id: str = Field(
        default="",
        description="The id of the content this chunk belongs to. The id starts with 'cont_' followed by an alphanumeric string of length 24.",
        examples=["cont_abcdefgehijklmnopqrstuvwx"],
    )
    text: str = Field(default="", description="The text content of the chunk.")
    order: int = Field(
        default=0,
        description="The order of the chunk in the original content. Concatenating the chunks in order will give the original content.",
    )
    key: str | None = Field(
        default=None,
        description="The key of the chunk. For document chunks this is the filename",
    )
    chunk_id: str | None = Field(
        default=None,
        description="The id of the chunk. The id starts with 'chunk_' followed by an alphanumeric string of length 24.",
        examples=["chunk_abcdefgehijklmnopqrstuv"],
    )
    url: str | None = Field(
        default=None,
        description="For chunk retrieved from the web this is the url of the chunk.",
    )
    title: str | None = Field(
        default=None,
        description="The title of the chunk. For document chunks this is the title of the document.",
    )
    description: str | None = Field(
        default=None,
        description=(
            "Saved as the description of the chat reference made from this chunk. "
            'MCP records carry the ``{"mcp": {connectorName, title, details?, '
            "mcpServerId?}}`` JSON the chat renders as a connector card."
        ),
    )
    start_page: int | None = Field(
        default=None,
        description="The start page of the chunk. For document chunks this is the start page of the document.",
    )
    end_page: int | None = Field(
        default=None,
        description="The end page of the chunk. For document chunks this is the end page of the document.",
    )

    score: float | None = Field(
        default=None,
        description="The relevance score of the chunk. Only set when the search requested scores. Scores are comparable within a single search type only.",
    )

    object: str | None = None
    metadata: ContentMetadata | None = None
    internally_stored_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    def to_sdk_reference(
        self,
        sequence_number: int,
    ) -> unique_sdk.Message.Reference:
        """Convert ``ContentChunk`` objects to ``unique_sdk.Message.Reference`` TypedDicts.

        Same fields node-chat saves from a search result: an MCP record without
        a link gets the source ``mcp:<connector>`` so chat draws its connector card."""
        mcp_source = None if self.url else _mcp_reference_source(self)

        return unique_sdk.Message.Reference(
            name=self.title or self.key or self.id or "",
            url=self.url
            or (f"unique://content/{self.id}" if self.id.startswith("cont_") else None),
            sequenceNumber=sequence_number + 1,
            sourceId=(f"{self.id}_{self.chunk_id}" if self.chunk_id else self.id or ""),
            source=mcp_source or "node-ingestion-chunks",
            description=self.description,
            originalIndex=[sequence_number + 1],
        )

    def to_reference(
        self,
        sequence_number: int,
        original_index: list[int] | None = None,
        *,
        message_id: str = "",
    ) -> ContentReference:
        """Convert this chunk into a ``ContentReference`` with page-number info.

        When using ``modify_assistant_message`` (the message-update path) instead of
        streaming via ``complete_with_references``, the backend does **not**
        automatically create references from ``searchContext``. This method replicates
        the reference format the backend streaming path produces so page numbers
        appear in the frontend reference chips.

        Args:
            sequence_number: The 1-based sequence number shown in the ``<sup>``
                tag in the message text.
            original_index: Optional list of bracket indices (``[N]``) in the
                message text that this reference corresponds to.
            message_id: The chat message id this reference belongs to, if any.

        Returns:
            A ``ContentReference`` ready to pass to ``modify_assistant_message``.
        """
        from unique_toolkit.content.utils import _generate_pages_postfix

        name = self.title or self.key or f"Content {self.id}"
        pages_postfix = _generate_pages_postfix([self])
        if pages_postfix and not re.search(r" : [\d,]+$", name):
            name = f"{name}{pages_postfix}"

        source_id = f"{self.id}_{self.chunk_id}" if self.chunk_id else self.id
        url = (
            self.url
            if self.url and not self.internally_stored_at
            else f"unique://content/{self.id}"
        )

        return ContentReference(
            id=self.id,
            message_id=message_id,
            name=name,
            sequence_number=sequence_number,
            source_id=source_id,
            source="node-ingestion-chunks",
            url=url,
            original_index=original_index or [],
        )


class Content(BaseModel):
    model_config = model_config
    id: str = Field(
        default="",
        description="The id of the content. The id starts with 'cont_' followed by an alphanumeric string of length 24.",
        examples=["cont_abcdefgehijklmnopqrstuvwx"],
    )
    key: str = Field(
        default="",
        description="The key of the content. For documents this is the filename",
    )
    title: str | None = Field(
        default=None,
        description="The title of the content. For documents this is the title of the document.",
    )
    url: str | None = None
    mime_type: str | None = None
    chunks: list[ContentChunk] = []
    write_url: str | None = None
    read_url: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    expired_at: datetime | None = None
    metadata: dict[str, Any] | None = None
    ingestion_config: dict[str, Any] | None = None
    applied_ingestion_config: dict[str, Any] | None = None
    ingestion_state: str | None = None

    def is_ingested(self, *, default_if_unknown: bool = True) -> bool:
        # FINISHED is written both after a real ingestion and when ingestion
        # is skipped. Chunks are what separate the two.
        if self.ingestion_state == "FINISHED":
            return len(self.chunks) > 0

        if (
            self.applied_ingestion_config is None
            or "uniqueIngestionMode" not in self.applied_ingestion_config
        ):
            return default_if_unknown

        if self.applied_ingestion_config["uniqueIngestionMode"] == "SKIP_INGESTION":
            return False

        elif (
            self.applied_ingestion_config["uniqueIngestionMode"]
            == "SKIP_EXCEL_INGESTION"
        ):
            if (
                self.mime_type is None
                or (mime_type := FileMimeType.from_mime_string(self.mime_type)) is None
            ):
                return default_if_unknown

            return not (mime_type.is_xlsx or mime_type.is_csv)

        return True

    def is_expired(self) -> bool:
        return self.expired_at is not None and self.expired_at <= datetime.now(
            timezone.utc
        )

    def has_ingestion_failed(self) -> bool:
        """Whether the platform reported a failed ingestion for this content.

        All failure states of the platform's ``IngestionState`` enum share the
        ``FAILED`` prefix (e.g. ``FAILED_PARSING``, ``FAILED_MALWARE_FOUND``).
        """
        return self.ingestion_state is not None and self.ingestion_state.startswith(
            "FAILED"
        )

    def is_ingestion_in_progress(self) -> bool:
        """Whether the content is still being ingested and is not yet searchable."""
        return self.ingestion_state in _INGESTION_IN_PROGRESS_STATES


_INGESTION_IN_PROGRESS_STATES: frozenset[str] = frozenset(
    {
        "QUEUED",
        "MALWARE_SCANNING",
        "METADATA_VALIDATION",
        "EXTRACTING_METADATA",
        "INGESTION_READING",
        "INGESTION_CHUNKING",
        "INGESTION_EMBEDDING",
        "RE_INGESTING",
        "RETRYING",
    }
)


class ContentReference(BaseModel):
    model_config = model_config
    id: str = Field(
        default="",
        description="The id of the content reference. Can be empty on the ChatMessage Object",
    )
    message_id: str = Field(
        default="",
        description="The id of the message that this reference belongs to. Can be empty on the ChatMessage Object",
    )
    name: str
    sequence_number: int
    source: str
    source_id: str
    description: str | None = Field(
        default=None,
        description=(
            "Optional free-text/structured description carried alongside the "
            "reference. Used by MCP tool references (UN-22310) to carry an "
            'enriched ``{"mcp": {connectorName, title, details?, mcpServerId?}}`` '
            "JSON payload the chat frontend renders as a card. Nullable "
            "end-to-end (node-chat persists it as a nullable column; empty "
            "values are dropped before sending)."
        ),
    )
    url: str | None = Field(
        default=None,
        description=(
            "Link target for the reference. Optional: some sources (e.g. an "
            "opaque MCP tool result with no resource link) have no URL and "
            "render as a display-only, non-clickable citation. Nullable "
            "end-to-end (node-chat persists it as a nullable column)."
        ),
    )
    original_index: list[int] = Field(
        default=[],
        description="List of indices in the ChatMessage original_text this reference refers to. This is usually the id in the functionCallResponse. List type due to implementation in node-chat",
    )

    @classmethod
    def from_sdk_reference(
        cls,
        reference: unique_sdk.Message.Reference | unique_sdk.Space.Reference,
    ) -> "ContentReference":
        kwargs: dict[str, Any] = {
            "name": reference["name"],
            "url": reference["url"],
            "sequence_number": reference["sequenceNumber"],
            "source": reference["source"],
            "source_id": reference["sourceId"],
        }
        if "description" in reference:
            kwargs["description"] = reference["description"]
        if "originalIndex" in reference:
            kwargs["original_index"] = reference["originalIndex"]

        return cls.model_validate(kwargs)


class ContentSearchType(StrEnum):
    COMBINED = "COMBINED"
    VECTOR = "VECTOR"


class ContentSearchMergeStrategy(StrEnum):
    """How a ``COMBINED`` search merges vector and full-text results.

    Ignored by single-source search types. When omitted, the backend applies its
    configured default.
    """

    ZIP = "ZIP"
    RRF = "RRF"
    DBSF = "DBSF"


class ContentSearchResult(BaseModel):
    """Schema corresponding to unique_sdk.SearchResult"""

    id: str
    text: str
    order: int
    chunkId: str | None = None
    key: str | None = None
    title: str | None = None
    url: str | None = None
    startPage: int | None = None
    endPage: int | None = None
    object: str | None = None


class ContentUploadInput(BaseModel):
    key: str
    title: str
    mime_type: str

    owner_type: Optional[str] = None
    owner_id: Optional[str] = None
    byte_size: Optional[int] = None


class ContentRerankerConfig(BaseModel):
    model_config = model_config
    deployment_name: str = Field(serialization_alias="deploymentName")
    options: dict[str, Any] | None = None


class ContentInfo(BaseModel):
    model_config = model_config
    id: str
    object: str
    key: str
    url: str | None = None
    title: str | None = None
    metadata: dict[str, Any] | None = None
    byte_size: int
    mime_type: str
    owner_id: str
    created_at: datetime
    updated_at: datetime
    expires_at: datetime | None = None
    deleted_at: datetime | None = None
    expired_at: datetime | None = None


class PaginatedContentInfos(BaseModel):
    model_config = model_config
    object: str
    content_infos: list[ContentInfo]
    total_count: int


class BaseFolderInfo(BaseModel):
    model_config = model_config
    id: str
    name: str
    parent_id: str | None


class FolderInfo(BaseFolderInfo):
    model_config = model_config
    ingestion_config: dict[str, Any]
    created_at: str | None
    updated_at: str | None
    external_id: str | None


class DeleteContentResponse(BaseModel):
    model_config = model_config
    content_id: str
    object: str
