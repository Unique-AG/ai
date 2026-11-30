"""Check a hook service against the contract, for use in the service's own CI.

problems = await check_hook_service("https://guard.example.com/hooks")
assert not problems, problems
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import httpx
from pydantic import ValidationError

from unique_search_proxy_core.context import RequestContext
from unique_search_proxy_core.hooks.contract import current_contract
from unique_search_proxy_core.hooks.events import HookPoint
from unique_search_proxy_core.hooks.models import (
    AgentSearchHookPayload,
    CrawlHookPayload,
    HookContractInfo,
    HookPayload,
    HookResponse,
    SearchHookPayload,
    build_hook_request,
)

_SAMPLE_CONTEXT = RequestContext(company_id="1", user_id="2", chat_id="conformance")

_SAMPLE_PAYLOADS: dict[HookPoint, HookPayload] = {
    HookPoint.SEARCH_BEFORE_REQUEST: SearchHookPayload(
        query="weather in Zurich",
        engine="google",
    ),
    HookPoint.AGENT_SEARCH_BEFORE_REQUEST: AgentSearchHookPayload(
        query="weather in Zurich",
        engine="bing",
    ),
    HookPoint.CRAWL_BEFORE_REQUEST: CrawlHookPayload(
        urls=["https://example.com"],
        crawler="Basic",
    ),
}


def sample_requests(
    hook_points: list[HookPoint] | None = None,
) -> dict[HookPoint, dict[str, Any]]:
    """One valid request body per hook point, in the current contract."""
    return {
        point: build_hook_request(
            point,
            _SAMPLE_PAYLOADS[point],
            context=_SAMPLE_CONTEXT,
            contract_version=current_contract().id,
        ).model_dump(mode="json", by_alias=True)
        for point in hook_points or list(HookPoint)
    }


async def check_hook_service(
    url: str,
    *,
    hook_points: list[HookPoint] | None = None,
    api_key: str | None = None,
    headers: Mapping[str, str] | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> list[str]:
    """Check a hook service against the current contract.

    Sends one sample request per hook point and checks that each answer is a
    valid decision, then checks that the service reports the current contract
    version on its contract route.

    Args:
        url (str): The service's hook URL, e.g. ``https://host/hooks``.
        hook_points (list[HookPoint] | None): Hook points to check; all when None.
        api_key (str | None): Sent as ``Authorization: Bearer <key>`` when given.
        headers (Mapping[str, str] | None): Extra headers, e.g. a custom key header.
        http_client (httpx.AsyncClient | None): Client to use; one is created and
            closed when None.

    Returns:
        (list[str]): One line per problem, including requests that could not be
            sent; empty when the service conforms.
    """
    request_headers = {
        **({"Authorization": f"Bearer {api_key}"} if api_key else {}),
        **(headers or {}),
    }
    client = http_client or httpx.AsyncClient()
    problems: list[str] = []
    try:
        for point, body in sample_requests(hook_points).items():
            try:
                response = await client.post(url, json=body, headers=request_headers)
            except httpx.HTTPError as exc:
                problems.append(f"{point.value}: no answer ({type(exc).__name__})")
                continue
            if not response.is_success:
                problems.append(f"{point.value}: answered HTTP {response.status_code}")
                continue
            try:
                HookResponse.model_validate(response.json())
            except (ValueError, ValidationError) as exc:
                problems.append(f"{point.value}: answer is not a decision ({exc})")

        try:
            response = await client.get(
                f"{url.rstrip('/')}/contract",
                headers=request_headers,
            )
        except httpx.HTTPError as exc:
            problems.append(f"contract: no answer ({type(exc).__name__})")
            return problems
        if not response.is_success:
            problems.append(f"contract: answered HTTP {response.status_code}")
            return problems
        try:
            info = HookContractInfo.model_validate(response.json())
        except (ValueError, ValidationError) as exc:
            problems.append(f"contract: answer is not contract info ({exc})")
            return problems
        version = str(current_contract().version)
        if version not in {item.split(".")[0] for item in info.contracts}:
            problems.append(
                f"contract: version {version} is not among {info.contracts}",
            )
    finally:
        if http_client is None:
            await client.aclose()
    return problems
