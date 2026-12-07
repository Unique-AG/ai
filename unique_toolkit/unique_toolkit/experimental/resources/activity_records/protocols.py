"""Behavioral interfaces for the Activity Records outbox."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

from unique_toolkit.experimental.resources.activity_records.prepare import WireEvent

if TYPE_CHECKING:
    from unique_toolkit.experimental.resources.activity_records.metrics import (
        PublishFailureReason,
    )
    from unique_toolkit.experimental.resources.feature_flags.schemas import (
        FlagEvaluation,
    )


@dataclass(frozen=True, slots=True)
class Delivered:
    """Every event of the batch is stored."""


@dataclass(frozen=True, slots=True)
class Partial:
    """The intake refused the events with these ids (as sent) and stored all the others."""

    rejected_event_ids: frozenset[str]
    last_error: str


@dataclass(frozen=True, slots=True)
class Failed:
    """Nothing in the batch is known to be stored. ``last_error`` is a code, never a message."""

    reason: PublishFailureReason
    last_error: str


Delivery = Delivered | Partial | Failed


class TransportLike(Protocol):
    """Delivers one company's batch of wire events to activity-records."""

    # Bytes one request adds around the JSON array of events.
    request_overhead_bytes: int

    async def send(self, company_id: str, events: Sequence[WireEvent], /) -> Delivery:
        """One company per batch. Never raises: a failure is a ``Failed`` delivery."""
        ...


class FlagClientLike(Protocol):
    async def evaluate(self, flag: str, *, company_id: str) -> FlagEvaluation: ...
