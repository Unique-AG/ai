from __future__ import annotations

from collections.abc import Iterable

from unique_search_proxy_core.context import RequestContext
from unique_toolkit.monitoring import MetricNamespace

m = MetricNamespace("unique_search_proxy")


def _linear_buckets(ceiling: float, steps: int) -> tuple[float, ...]:
    """Constant-step latency buckets (seconds) up to ``ceiling`` in ``steps``.

    The range ``(0, ceiling]`` is split into ``steps`` equal buckets, yielding
    ``ceiling/steps, 2*ceiling/steps, ..., ceiling`` inclusive. Observations above
    the ceiling land in the implicit +Inf bucket prometheus_client appends;
    histogram_quantile cannot resolve past the largest finite bucket, so each
    ceiling exceeds the workload's typical timeout. Using the same ``steps`` count
    keeps resolution comparable across workloads while the ceiling adapts to range.
    """
    step = ceiling / steps
    return tuple(round(step * i, 3) for i in range(1, steps + 1))


def _exponential_buckets(start: float, ceiling: float, count: int) -> tuple[float, ...]:
    """Geometric-progression latency buckets (seconds) from ``start`` to ``ceiling``.

    Yields ``count`` upper bounds ``start, start*factor, ..., ceiling`` where the
    factor is derived so the last bucket lands exactly on ``ceiling``. Relative
    resolution is constant across the range, which suits latencies spanning several
    orders of magnitude: fine sub-second buckets at the low end without spending
    dozens of buckets to reach the ceiling. Like ``_linear_buckets``, observations
    above ``ceiling`` land in the implicit +Inf bucket and histogram_quantile
    cannot resolve past the largest finite bucket.
    """
    factor = (ceiling / start) ** (1 / (count - 1))
    return tuple(round(start * factor**i, 3) for i in range(count))


_SEARCH_LATENCY_BUCKETS = _linear_buckets(ceiling=5.0, steps=20)
_CRAWL_LATENCY_BUCKETS = _linear_buckets(ceiling=60.0, steps=20)
_AGENT_SEARCH_LATENCY_BUCKETS = _linear_buckets(ceiling=120.0, steps=20)
# Half-second steps up to 10s, so checks that hit the per-hop redirect timeout
# (5s by default) show up as their own bucket.
_URL_SAFETY_CHECK_LATENCY_BUCKETS = _linear_buckets(ceiling=10.0, steps=20)
# Reads take under a second, but a queued PDF can wait until the request deadline.
_PDF_EXTRACTION_LATENCY_BUCKETS = _exponential_buckets(
    start=0.05, ceiling=120.0, count=20
)
_PDF_PAGE_COUNT_BUCKETS = (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000)

# One histogram covers every endpoint, from sub-second /v1/search to /v1/agent-search
# runs approaching 120s — exponential buckets keep resolution useful at both ends.
HTTP_LATENCY_BUCKETS = _exponential_buckets(start=0.05, ceiling=120.0, count=20)

search_duration_seconds = m.histogram(
    "search_duration_seconds",
    "Search request latency",
    ["engine"],
    buckets=_SEARCH_LATENCY_BUCKETS,
)
search_total = m.counter(
    "search_total",
    "Search requests by engine",
    ["engine"],
)
search_errors_total = m.counter(
    "search_errors_total",
    "Search request failures",
    ["engine", "error_code"],
)

crawl_duration_seconds = m.histogram(
    "crawl_duration_seconds",
    "Crawl request latency",
    ["crawler"],
    buckets=_CRAWL_LATENCY_BUCKETS,
)
crawl_total = m.counter(
    "crawl_total",
    "Crawl requests by crawler",
    ["crawler"],
)
crawl_errors_total = m.counter(
    "crawl_errors_total",
    "Crawl request failures",
    ["crawler", "error_code"],
)
crawl_urls_total = m.counter(
    "crawl_urls_total",
    "URLs submitted to crawl",
    ["crawler"],
)
crawl_url_outcomes_total = m.counter(
    "crawl_url_outcomes_total",
    "Per-URL crawl outcomes",
    ["crawler", "outcome", "error_code", "http_status"],
)

crawl_blocked_total = m.counter(
    "crawl_blocked_total",
    "Crawl targets blocked by URL safety policy",
    ["reason_category"],
)
url_safety_check_duration_seconds = m.histogram(
    "url_safety_check_duration_seconds",
    "Time to check one crawl URL (redirect probes and DNS), by outcome",
    ["outcome"],
    buckets=_URL_SAFETY_CHECK_LATENCY_BUCKETS,
)
hook_runs_total = m.counter(
    "hook_runs_total",
    "Hook calls by hook, hook point and outcome",
    ["hook", "hook_point", "outcome"],
)
hook_duration_seconds = m.histogram(
    "hook_duration_seconds",
    "Time to get one hook's decision on one request, by outcome",
    ["hook", "hook_point", "outcome"],
    buckets=_URL_SAFETY_CHECK_LATENCY_BUCKETS,
)
hook_contract_compatible = m.gauge(
    "hook_contract_compatible",
    "Whether the hook service implements the contract its hook is pinned to (1) "
    "or may need an upgrade or could not be asked (0)",
    ["hook"],
)
url_safety_application_checks_enabled = m.gauge(
    "url_safety_application_checks_enabled",
    "Whether application-level URL safety checks are enabled (1) or delegated "
    "to a configured corporate proxy (0)",
    [],
)

crawl_pdf_extractions_total = m.counter(
    "crawl_pdf_extractions_total",
    "PDF text extractions by outcome",
    ["outcome"],
)
crawl_pdf_extraction_duration_seconds = m.histogram(
    "crawl_pdf_extraction_duration_seconds",
    "Time to read one PDF, including any wait for an extraction slot, by outcome",
    ["outcome"],
    buckets=_PDF_EXTRACTION_LATENCY_BUCKETS,
)
crawl_pdf_extraction_wait_seconds = m.histogram(
    "crawl_pdf_extraction_wait_seconds",
    "Time a PDF waited for a free extraction slot",
    [],
    buckets=_PDF_EXTRACTION_LATENCY_BUCKETS,
)
crawl_pdf_page_count = m.histogram(
    "crawl_pdf_page_count",
    "Total pages of PDFs whose text was read",
    [],
    buckets=_PDF_PAGE_COUNT_BUCKETS,
)

agent_search_duration_seconds = m.histogram(
    "agent_search_duration_seconds",
    "Agent search request latency",
    ["engine"],
    buckets=_AGENT_SEARCH_LATENCY_BUCKETS,
)
agent_search_total = m.counter(
    "agent_search_total",
    "Agent search requests by engine",
    ["engine"],
)
agent_search_errors_total = m.counter(
    "agent_search_errors_total",
    "Agent search request failures",
    ["engine", "error_code"],
)

requests_total = m.counter(
    "requests_total",
    "Requests that reached a handler (company_id is 'unattributed' without numeric ids)",
    ["company_id", "entry_point", "endpoint", "provider", "status"],
)
unattributed_requests_total = m.counter(
    "unattributed_requests_total",
    "Requests without a numeric company and user id",
    ["entry_point"],
)

proxy_errors_total = m.counter(
    "proxy_errors_total",
    "Top-level API errors returned to clients",
    ["error_code"],
)


def record_search_success(engine: str, duration_seconds: float) -> None:
    search_total.labels(engine=engine).inc()
    search_duration_seconds.labels(engine=engine).observe(duration_seconds)


def record_search_error(engine: str, error_code: str, duration_seconds: float) -> None:
    search_errors_total.labels(engine=engine, error_code=error_code).inc()
    search_duration_seconds.labels(engine=engine).observe(duration_seconds)


def record_crawl_success(crawler: str, url_count: int, duration_seconds: float) -> None:
    crawl_total.labels(crawler=crawler).inc()
    crawl_urls_total.labels(crawler=crawler).inc(url_count)
    crawl_duration_seconds.labels(crawler=crawler).observe(duration_seconds)


def record_crawl_error(crawler: str, error_code: str, duration_seconds: float) -> None:
    crawl_errors_total.labels(crawler=crawler, error_code=error_code).inc()
    crawl_duration_seconds.labels(crawler=crawler).observe(duration_seconds)


def record_crawl_url_outcomes(
    crawler: str,
    outcomes: Iterable[tuple[str, str, str]],
) -> None:
    """Record per-URL crawl outcomes.

    Each item is an ``(outcome, error_code, http_status)`` triple where
    ``outcome`` is ``"success"`` or ``"error"``, ``error_code`` is ``""`` on
    success or the per-URL :class:`PerUrlError` code otherwise, and
    ``http_status`` is the upstream HTTP status (e.g. ``"403"``) when the failure
    was an HTTP error or ``""`` when no HTTP response was received.
    """
    for outcome, error_code, http_status in outcomes:
        crawl_url_outcomes_total.labels(
            crawler=crawler,
            outcome=outcome,
            error_code=error_code,
            http_status=http_status,
        ).inc()


def record_crawl_blocked(reason_category: str, count: int = 1) -> None:
    crawl_blocked_total.labels(reason_category=reason_category).inc(count)


def record_url_safety_check(outcome: str, duration_seconds: float) -> None:
    """Record one URL check; ``outcome`` is allowed, blocked or unfinished."""
    url_safety_check_duration_seconds.labels(outcome=outcome).observe(duration_seconds)


def record_hook_run(
    hook: str,
    hook_point: str,
    outcome: str,
    duration_seconds: float,
) -> None:
    """Record one hook call; ``outcome`` is allowed, blocked or failed."""
    labels = {"hook": hook, "hook_point": hook_point, "outcome": outcome}
    hook_runs_total.labels(**labels).inc()
    hook_duration_seconds.labels(**labels).observe(duration_seconds)


def set_hook_contract_compatible(hook: str, compatible: bool) -> None:
    hook_contract_compatible.labels(hook=hook).set(int(compatible))


def set_url_safety_application_checks_enabled(enabled: bool) -> None:
    url_safety_application_checks_enabled.set(int(enabled))


def record_crawl_pdf_extraction(
    outcome: str,
    duration_seconds: float,
    page_count: int | None = None,
) -> None:
    """Record one PDF read; ``outcome`` is extracted, truncated or a failure kind."""
    crawl_pdf_extractions_total.labels(outcome=outcome).inc()
    crawl_pdf_extraction_duration_seconds.labels(outcome=outcome).observe(
        duration_seconds,
    )
    if page_count is not None:
        crawl_pdf_page_count.observe(page_count)


def record_crawl_pdf_extraction_wait(duration_seconds: float) -> None:
    crawl_pdf_extraction_wait_seconds.observe(duration_seconds)


def record_agent_search_success(engine: str, duration_seconds: float) -> None:
    agent_search_total.labels(engine=engine).inc()
    agent_search_duration_seconds.labels(engine=engine).observe(duration_seconds)


def record_agent_search_error(
    engine: str,
    error_code: str,
    duration_seconds: float,
) -> None:
    agent_search_errors_total.labels(engine=engine, error_code=error_code).inc()
    agent_search_duration_seconds.labels(engine=engine).observe(duration_seconds)


def record_proxy_error(error_code: str) -> None:
    proxy_errors_total.labels(error_code=error_code).inc()


def record_request(
    context: RequestContext,
    endpoint: str,
    provider: str,
    status: str,
) -> None:
    requests_total.labels(
        company_id=context.company_id if context.is_attributed else "unattributed",
        entry_point=context.entry_point.value,
        endpoint=endpoint,
        provider=provider,
        status=status,
    ).inc()


def record_unattributed_request(entry_point: str) -> None:
    unattributed_requests_total.labels(entry_point=entry_point).inc()
