from __future__ import annotations

import asyncio
import logging
import time

from fastapi import APIRouter, Body, Request
from unique_search_proxy_core.crawlers.config_types import CrawlRequest
from unique_search_proxy_core.errors import (
    CrawlingDisabledError,
    ProxyError,
    UpstreamTimeoutError,
    ValidationProxyError,
    attach_request_context,
)
from unique_search_proxy_core.hooks import HookPoint
from unique_search_proxy_core.hooks.models import CrawlHookPayload
from unique_search_proxy_core.schema import (
    CrawlResponse,
    CrawlUrlResult,
    ProxyErrorCode,
)

from unique_search_proxy_client.web.api.v1.openapi_examples import (
    CRAWL_OPENAPI_EXAMPLES,
)
from unique_search_proxy_client.web.context import get_request_context
from unique_search_proxy_client.web.core.client import get_http_client_registry
from unique_search_proxy_client.web.core.crawl_limiter import get_crawl_limiter
from unique_search_proxy_client.web.core.crawlers.factory import get_crawler_service
from unique_search_proxy_client.web.core.crawlers.pinned_egress import (
    PinnedEgressCrawler,
)
from unique_search_proxy_client.web.core.url_safety.gate import (
    apply_url_safety_gate,
    merge_crawl_results,
)
from unique_search_proxy_client.web.hooks import run_hooks
from unique_search_proxy_client.web.monitoring.metrics import (
    record_crawl_error,
    record_crawl_success,
    record_crawl_url_outcomes,
)
from unique_search_proxy_client.web.settings.crawl import crawl_enabled
from unique_search_proxy_client.web.settings.request_limits import (
    request_limits_settings,
)
from unique_search_proxy_client.web.usage import record_request_usage

router = APIRouter(tags=["crawl"])
_LOGGER = logging.getLogger(__name__)

# Callers often use the crawl timeout as their HTTP client timeout. Finishing
# this much earlier lets the response reach them before they give up.
_RESPONSE_HEADROOM_SECONDS = 0.5
# Only catches work that ignores the deadline. A busy worker that cancels pages
# late must delay the response, not drop the pages that finished.
_SAFETY_NET_GRACE_SECONDS = 5.0


def _crawl_request_context(exc: ProxyError, *, crawler_id: str) -> ProxyError:
    return attach_request_context(
        exc,
        request="crawl",
        provider=crawler_id,
    )


def _enforce_url_limits(urls: list[str]) -> None:
    limits = request_limits_settings
    if len(urls) > limits.max_urls_per_crawl:
        raise ValidationProxyError(
            f"Crawl request lists {len(urls)} URLs; "
            f"at most {limits.max_urls_per_crawl} are allowed",
        )
    for index, url in enumerate(urls):
        if len(url) > limits.max_url_length:
            raise ValidationProxyError(
                f"URL at index {index} is {len(url)} characters long; "
                f"at most {limits.max_url_length} are allowed",
            )


def _url_outcomes(results: list[CrawlUrlResult]) -> list[tuple[str, str, str]]:
    """Derive ``(outcome, error_code, http_status)`` triples from merged results."""
    outcomes: list[tuple[str, str, str]] = []
    for result in results:
        if result.error is None:
            outcomes.append(("success", "", ""))
            continue
        http_status = (
            str(result.error.status_code)
            if result.error.status_code is not None
            else ""
        )
        outcomes.append(("error", result.error.code, http_status))
    return outcomes


@router.post(
    "/crawl",
    response_model=CrawlResponse,
    summary="Crawl URLs with a configured crawler",
)
async def crawl(
    request: Request,
    body: CrawlRequest = Body(openapi_examples=CRAWL_OPENAPI_EXAMPLES),  # type: ignore[valid-type]
) -> CrawlResponse:
    crawler_id = body.crawler
    timeout = min(body.timeout, request_limits_settings.max_timeout_seconds)
    started = time.perf_counter()
    succeeded = False
    units = 0
    _LOGGER.info(
        "crawl start crawler=%s urls=%d timeout=%ss",
        crawler_id,
        len(body.urls),
        timeout,
    )

    try:
        if not crawl_enabled():
            record_crawl_error(
                crawler_id,
                ProxyErrorCode.CRAWLING_DISABLED.value,
                time.perf_counter() - started,
            )
            raise _crawl_request_context(
                CrawlingDisabledError("Crawling is disabled"),
                crawler_id=crawler_id,
            )
        _enforce_url_limits(body.urls)
        # Hooks must see what the caller sent, unchanged: they decide on it.
        await run_hooks(
            request.app,
            HookPoint.CRAWL_BEFORE_REQUEST,
            CrawlHookPayload(urls=list(body.urls), crawler=str(crawler_id)),
        )
        async with (
            get_crawl_limiter(request.app).slot(),
            asyncio.timeout(timeout + _SAFETY_NET_GRACE_SECONDS),
        ):
            request_deadline = asyncio.get_running_loop().time() + timeout
            deadline = request_deadline - _RESPONSE_HEADROOM_SECONDS
            registry = get_http_client_registry(request.app)
            client = await registry.client_for(get_request_context())
            gate = await apply_url_safety_gate(
                body.urls,
                redirect_http_client=client,
                deadline=deadline,
            )
            units = len(gate.allowed_targets)
            if not gate.allowed_targets:
                succeeded = True
                duration = time.perf_counter() - started
                record_crawl_success(
                    crawler_id,
                    len(body.urls),
                    duration,
                )
                merged_results = merge_crawl_results(
                    body.urls,
                    uncrawled_by_index=gate.uncrawled_by_index,
                    crawler_results=[],
                )
                record_crawl_url_outcomes(
                    crawler_id,
                    _url_outcomes(merged_results),
                )
                _LOGGER.info(
                    "crawl success crawler=%s urls=%d blocked=%d results=0 duration=%.0fms",
                    crawler_id,
                    len(body.urls),
                    len(gate.blocked_by_index),
                    duration * 1000,
                )
                return CrawlResponse(
                    crawler=crawler_id,
                    results=merged_results,
                )

            crawl_body = body.model_copy(
                update={
                    "urls": [target.display_url for target in gate.allowed_targets],
                    "timeout": timeout,
                },
            )

            crawler = get_crawler_service(crawler_id, http_client=client)
            if isinstance(crawler, PinnedEgressCrawler):
                crawler_results = await crawler.crawl_pinned(
                    crawl_body,
                    gate.allowed_targets,
                    deadline=deadline,
                )
            else:
                async with asyncio.timeout_at(request_deadline):
                    crawler_results = await crawler.crawl(crawl_body)
        succeeded = True
    except TimeoutError as exc:
        record_crawl_error(
            crawler_id,
            ProxyErrorCode.UPSTREAM_TIMEOUT.value,
            time.perf_counter() - started,
        )
        _LOGGER.warning(
            "crawl timeout crawler=%s timeout=%ss duration=%.0fms",
            crawler_id,
            timeout,
            (time.perf_counter() - started) * 1000,
        )
        raise _crawl_request_context(
            UpstreamTimeoutError(
                f"Crawler '{crawler_id}' timed out after {timeout}s",
            ),
            crawler_id=crawler_id,
        ) from exc
    except ProxyError as exc:
        record_crawl_error(
            crawler_id,
            exc.code.value if hasattr(exc.code, "value") else str(exc.code),
            time.perf_counter() - started,
        )
        _LOGGER.warning(
            "crawl failed crawler=%s code=%s duration=%.0fms",
            crawler_id,
            exc.code.value if hasattr(exc.code, "value") else exc.code,
            (time.perf_counter() - started) * 1000,
        )
        raise _crawl_request_context(exc, crawler_id=crawler_id) from exc
    except Exception:
        record_crawl_error(
            crawler_id,
            "INTERNAL_ERROR",
            time.perf_counter() - started,
        )
        _LOGGER.exception(
            "crawl error crawler=%s duration=%.0fms",
            crawler_id,
            (time.perf_counter() - started) * 1000,
        )
        raise
    finally:
        record_request_usage(
            "crawl",
            crawler_id,
            units=units,
            succeeded=succeeded,
            started=started,
        )

    duration = time.perf_counter() - started
    record_crawl_success(crawler_id, len(body.urls), duration)
    merged_results = merge_crawl_results(
        body.urls,
        uncrawled_by_index=gate.uncrawled_by_index,
        crawler_results=crawler_results,
    )
    record_crawl_url_outcomes(crawler_id, _url_outcomes(merged_results))
    _LOGGER.info(
        "crawl success crawler=%s urls=%d blocked=%d results=%d duration=%.0fms",
        crawler_id,
        len(body.urls),
        len(gate.blocked_by_index),
        len(merged_results),
        duration * 1000,
    )
    return CrawlResponse(
        crawler=crawler_id,
        results=merged_results,
    )
