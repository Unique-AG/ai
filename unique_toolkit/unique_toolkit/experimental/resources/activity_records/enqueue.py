"""Best-effort Activity Records enqueueing and process lifecycle."""

from __future__ import annotations

import asyncio
import contextlib
import functools
import logging
import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, cast

from unique_toolkit.experimental.resources.activity_records import (
    prepare as prepare_module,
)
from unique_toolkit.experimental.resources.activity_records.config import (
    DEFAULT_ACTIVITY_EVENTS_METRIC_NAME,
    FEATURE_FLAG_ENABLE_ACTIVITY_RECORDS_EVENTS_UN_22616,
    ActivityRecordsConfig,
)
from unique_toolkit.experimental.resources.activity_records.prepare import (
    OutboxRow,
    WireEvent,
    prepare_rows,
    to_last_error,
)
from unique_toolkit.experimental.resources.activity_records.protocols import (
    FlagClientLike,
    TransportLike,
)
from unique_toolkit.experimental.resources.activity_records.relay import (
    OutboxRelay,
    count_events,
)
from unique_toolkit.experimental.resources.activity_records.schemas import (
    ActivityCloudEvent,
)

if TYPE_CHECKING:
    import asyncpg  # pyright: ignore[reportMissingImports]

    from unique_toolkit.experimental.resources.activity_records.metrics import (
        ActivityEventOutboxMetrics,
    )
    from unique_toolkit.experimental.resources.activity_records.store import (
        OutboxStore,
        WorkloadIdentityLogin,
    )

logger = logging.getLogger(__name__)

_DEFAULT_DRAIN_TIMEOUT_SECONDS = 10.0
_FIRST_FLAG_READ_TIMEOUT_SECONDS = 5.0
POOL_WAIT_TIMEOUT_SECONDS = 5
POOL_CLOSE_TIMEOUT_SECONDS = 5
# The pool's 10 s connect and 30 s command timeouts, so a waiting insert is bounded too.
INSERT_TIMEOUT_SECONDS = 40
WRITE_FLAG_FAILURE_COOLDOWN_SECONDS = 15
MAX_PENDING_INSERTS = 1000
_pending_inserts: set[asyncio.Task[None]] = set()
_active_context: _EnqueueContext | None = None
# Kept after stop() so late enqueue calls still count in record_failures.
_last_metrics: ActivityEventOutboxMetrics | None = None


@dataclass(eq=False)
class _EnqueueContext:
    """What `enqueue` needs; `store_future` resolves once the pool exists."""

    metrics: ActivityEventOutboxMetrics
    flag_client: FlagClientLike
    max_data_size_bytes: int
    store_future: asyncio.Future[OutboxStore]
    flag_failed_until: dict[str, float] = field(default_factory=dict)


class _PendingInsertLimit(Exception):
    """Too many inserts are waiting, so the event is dropped."""


def _record_failure(
    metrics: ActivityEventOutboxMetrics | None,
    company_id: str,
    event_count: int,
    error: BaseException,
) -> None:
    if metrics is not None:
        metrics.record_failures.inc(event_count)
    logger.error(
        "Could not record activity events in the outbox; they are lost "
        "(companyId=%s eventCount=%s errorName=%s)",
        company_id,
        event_count,
        to_last_error(error),
    )


async def _close_pool(pool: asyncpg.Pool) -> None:
    """Close the pool, terminating it when a frozen database keeps ``close`` waiting."""
    try:
        await asyncio.wait_for(pool.close(), POOL_CLOSE_TIMEOUT_SECONDS)
    except TimeoutError:
        pool.terminate()


async def _close_database_login(login: str | WorkloadIdentityLogin | None) -> None:
    if login is None:
        return
    from unique_toolkit.experimental.resources.activity_records.store import (
        close_database_login,
    )

    await close_database_login(login)


async def _flag_is_off(write: _EnqueueContext, company_id: str) -> bool:
    """True only for a fresh or cached off; failed, stale or fallback reads start a cooldown."""
    failed_until = write.flag_failed_until.get(company_id)
    if failed_until is not None:
        if time.monotonic() < failed_until:
            return False
        del write.flag_failed_until[company_id]
    try:
        evaluation = await asyncio.wait_for(
            write.flag_client.evaluate(
                FEATURE_FLAG_ENABLE_ACTIVITY_RECORDS_EVENTS_UN_22616,
                company_id=company_id,
            ),
            _FIRST_FLAG_READ_TIMEOUT_SECONDS,
        )
    except Exception as error:
        write.flag_failed_until[company_id] = (
            time.monotonic() + WRITE_FLAG_FAILURE_COOLDOWN_SECONDS
        )
        logger.warning(
            "Could not refresh the activity records flag (companyId=%s errorName=%s)",
            company_id,
            to_last_error(error),
        )
        return False
    if evaluation.reason in ("stale", "fallback"):
        write.flag_failed_until[company_id] = (
            time.monotonic() + WRITE_FLAG_FAILURE_COOLDOWN_SECONDS
        )
    return evaluation.value is False and evaluation.reason in ("remote", "cached")


async def _insert(
    write: _EnqueueContext,
    rows: list[OutboxRow],
    truncated_events: list[WireEvent],
    company_id: str,
) -> None:
    try:
        store = await asyncio.wait_for(
            asyncio.shield(write.store_future), POOL_WAIT_TIMEOUT_SECONDS
        )
        if await _flag_is_off(write, company_id):
            return
        await asyncio.wait_for(store.insert(rows), INSERT_TIMEOUT_SECONDS)
        if truncated_events:
            count_events(write.metrics, "truncated", truncated_events)
    except Exception as error:
        _record_failure(write.metrics, company_id, len(rows), error)


def is_running() -> bool:
    """Whether an Activity Records outbox is accepting events."""
    return _active_context is not None


def enqueue(event: ActivityCloudEvent) -> None:
    """Prepare and enqueue one event from the event-loop thread without awaiting it."""
    company_id = event.data.company_id
    write = _active_context
    if write is None:
        if _last_metrics is not None:
            _last_metrics.record_failures.inc()
        logger.error(
            "Could not record an activity event: no Activity Records outbox is running "
            "(it is not started, or it is stopping); the event is lost (companyId=%s)",
            company_id,
        )
        return
    try:
        asyncio.get_running_loop()
        if len(_pending_inserts) >= MAX_PENDING_INSERTS:
            raise _PendingInsertLimit
        if event.truncated_fields:
            logger.warning(
                "Activity event metadata field(s) truncated to fit their length limit: "
                "eventType=%s source=%s metadataFields=%s",
                event.type,
                event.source,
                event.truncated_fields,
            )
        prepared = prepare_rows(company_id, [event], write.max_data_size_bytes)
        truncated_events = prepared.truncated_events
        if event.truncated_fields and not truncated_events:
            truncated_events = [prepared.rows[0].payload]
        task = asyncio.create_task(
            _insert(write, prepared.rows, truncated_events, company_id)
        )
        _pending_inserts.add(task)
        task.add_done_callback(_pending_inserts.discard)
    except Exception as error:
        _record_failure(write.metrics, company_id, 1, error)


async def drain(timeout: float = _DEFAULT_DRAIN_TIMEOUT_SECONDS) -> None:
    """Wait for currently scheduled inserts, leaving timed-out tasks running."""
    if not _pending_inserts:
        return
    pending = asyncio.gather(*_pending_inserts, return_exceptions=True)
    with contextlib.suppress(TimeoutError):
        await asyncio.wait_for(asyncio.shield(pending), timeout)


@functools.cache
def _relay_flag_client() -> FlagClientLike:
    """Own cache, or producers keep it warm and the relay never sees a remote read."""
    from unique_toolkit.experimental.resources.feature_flags.client import (
        FeatureFlagClient,
    )
    from unique_toolkit.experimental.resources.feature_flags.settings import (
        FeatureFlagSettings,
    )

    settings = FeatureFlagSettings()
    # start() already validated these settings through from_settings().
    return FeatureFlagClient(
        url=cast("str", settings.configuration_backend_url),
        service_id=cast("str", settings.feature_flag_service_id),
        ttl_ms=settings.feature_flag_cache_ttl_ms,
    )


class ActivityRecordsOutbox:
    """Own the database pool, relay, and enqueue lifecycle; the caller supplies the sender."""

    def __init__(
        self,
        *,
        transport: TransportLike,
        flag_client: FlagClientLike | None = None,
        metrics: ActivityEventOutboxMetrics | None = None,
        metric_name: str = DEFAULT_ACTIVITY_EVENTS_METRIC_NAME,
    ) -> None:
        self.transport = transport
        self.flag_client = flag_client
        self.metrics = metrics
        self.metric_name = metric_name
        self.pool: asyncpg.Pool | None = None
        self.relay: OutboxRelay | None = None
        self._database_login: str | WorkloadIdentityLogin | None = None
        self._write: _EnqueueContext | None = None
        self._stop_lock = asyncio.Lock()

    async def start(self) -> None:
        """Create dependencies from environment and start the relay."""
        global _active_context, _last_metrics
        if self._write is not None:
            if _active_context is self._write:
                return
            raise RuntimeError(
                "The Activity Records outbox is stopping; "
                "await stop() before calling start() again"
            )
        if _active_context is not None:
            raise RuntimeError("Only one Activity Records outbox can be active")
        if prepare_module.otel_trace is None:
            logger.warning(
                "opentelemetry-api is not installed, so events get no correlationId from "
                "the active trace. Install it with: uv add opentelemetry-api"
            )
        settings = ActivityRecordsConfig()
        from unique_toolkit.experimental.resources.activity_records.metrics import (
            get_or_create_activity_event_outbox_metrics,
        )
        from unique_toolkit.experimental.resources.activity_records.store import (
            OutboxStore,
            close_database_login,
            create_pool,
            resolve_database_login,
        )
        from unique_toolkit.experimental.resources.feature_flags.client import (
            FeatureFlagClient,
        )

        database_login = resolve_database_login()
        if database_login is None:
            raise ValueError("DATABASE_URL is required for the Activity Records outbox")
        write = None
        pool = None
        try:
            flag_client = self.flag_client or FeatureFlagClient.from_settings()
            relay_flag_client = self.flag_client or _relay_flag_client()
            metrics = self.metrics or get_or_create_activity_event_outbox_metrics(
                metric_name=self.metric_name
            )
            write = _EnqueueContext(
                metrics,
                flag_client,
                settings.max_data_size_bytes,
                asyncio.get_running_loop().create_future(),
            )
            _active_context = self._write = write
            _last_metrics = metrics
            pool = await create_pool(database_login, min_size=0, max_size=4)
            outbox_store = OutboxStore(pool)
            write.store_future.set_result(outbox_store)
            relay = OutboxRelay(
                outbox_store,
                self.transport,
                relay_flag_client,
                metrics,
                max_batch_size_bytes=settings.max_batch_size_bytes,
                max_data_size_bytes=settings.max_data_size_bytes,
            )
            await relay.start()
        except BaseException:
            if write is not None and _active_context is write:
                _active_context = None
            if write is not None and self._write is write:
                self._write = None
            try:
                if pool is not None:
                    await _close_pool(pool)
            finally:
                await close_database_login(database_login)
            raise
        if _active_context is not write:  # stop() ran while we were starting
            try:
                await relay.stop()
                await _close_pool(pool)
            finally:
                await close_database_login(database_login)
            return
        self.pool, self.relay = pool, relay
        self._database_login = database_login

    def is_ready(self) -> bool:
        return self.relay is not None and self.relay.is_ready()

    async def stop(self) -> None:
        """Stop delivery, drain inserts, then close the database pool and its credential."""
        global _active_context
        write = self._write
        async with self._stop_lock:
            if self._write is not write:  # already stopped, or replaced by a restart
                return
            if _active_context is self._write:
                _active_context = None
            try:
                if self.relay is not None:
                    await self.relay.stop()
                await drain()
            finally:
                database_login = self._database_login
                try:
                    if self.pool is not None:
                        await _close_pool(self.pool)
                finally:
                    self.pool = None
                    self.relay = None
                    self._database_login = None
                    self._write = None
                    await _close_database_login(database_login)
