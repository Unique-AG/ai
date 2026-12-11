"""A sender that only logs, for testing the outbox end to end."""

from __future__ import annotations

import logging
from collections.abc import Sequence

from unique_toolkit.experimental.resources.activity_records.json_size import json_bytes
from unique_toolkit.experimental.resources.activity_records.prepare import WireEvent
from unique_toolkit.experimental.resources.activity_records.protocols import (
    Delivered,
)

logger = logging.getLogger(__name__)


class LoggingPublisher:
    """Local testing sender: logs each event and reports success without delivering it, so
    the outbox rows are deleted. ``include_payload=True`` logs client data: never use it in
    production."""

    request_overhead_bytes = 0

    def __init__(self, *, include_payload: bool = False) -> None:
        self.include_payload = include_payload

    async def send(self, _company_id: str, events: Sequence[WireEvent]) -> Delivered:
        logger.info("Activity events batch: count=%d", len(events))
        for event in events:
            if self.include_payload:
                logger.info("Activity event: %s", json_bytes(event).decode("utf-8"))
            else:
                logger.info(
                    "Activity event: id=%s type=%s", event.get("id"), event.get("type")
                )
        return Delivered()
