# Implementing a hook

A hook is a service the search proxy asks before it serves a request. Your code receives what the proxy is about to do (a search query, a list of URLs to crawl) and answers `allow` or `block`.

This guide is for developers writing a hook. How the proxy runs hooks and how operators configure them is in the [system README](../../../README.md#6-hooks).

- [1. Where your code runs](#1-where-your-code-runs)
- [2. Quick start](#2-quick-start)
- [3. What you receive and what you answer](#3-what-you-receive-and-what-you-answer)
- [4. Examples](#4-examples)
- [5. Test your hook](#5-test-your-hook)
- [6. Deploy your hook](#6-deploy-your-hook)
- [7. Without Python: the wire format](#7-without-python-the-wire-format)
- [8. Contract versions and upgrades](#8-contract-versions-and-upgrades)
- [9. Module map](#9-module-map)

---

## 1. Where your code runs

```mermaid
flowchart LR
    subgraph proxy["search-proxy pod"]
        Route["Endpoint"] --> Runner["Hook runner"]
    end

    subgraph service["Your hook service"]
        direction TB
        Auth["Authentication"] --> Contract["Contract version check"]
        Contract --> Validate["Parse and validate request"]
        Validate --> Handler["Your handler\nasync def screen(request)"]
    end

    Runner -->|"POST /hooks"| Auth
    Handler -->|"HookResponse.allow() / .block()"| Runner
    Runner -.->|"GET /hooks/contract"| service
```

You write the handler. `HookService` provides everything around it: the routes, authentication, the contract check, request validation and the response format.

A hook can also run inside the proxy process as a Python class, with no service to deploy; see [example 4.4](#44-in-process-hook-no-service).

---

## 2. Quick start

```bash
pip install "unique-search-proxy-core[hooks]" uvicorn
```

```python
# my_hook.py
import os

from unique_search_proxy_core.hooks import HookPoint, HookResponse, SearchBeforeRequest
from unique_search_proxy_core.hooks.service import HookService

service = HookService(api_key=os.environ.get("HOOK_API_KEY"))


@service.on(HookPoint.SEARCH_BEFORE_REQUEST)
async def screen_search(request: SearchBeforeRequest) -> HookResponse:
    if "secret" in request.payload.query.lower():
        return HookResponse.block("mentions a secret", categories=["confidential"])
    return HookResponse.allow()


app = service.app()
```

```bash
uvicorn my_hook:app --port 8080
```

`service.app()` is a complete FastAPI application:

| Route | Purpose |
|-------|---------|
| `POST /hooks` | Receives every hook request and calls the handler of its hook point. |
| `GET /hooks/contract` | Tells the proxy which contracts the service implements. |
| `GET /health` | For liveness and readiness probes. Never requires the API key. |

To add the hook routes to an application you already have, use `app.include_router(service.router())`.

---

## 3. What you receive and what you answer

One handler per **hook point**. Each receives its own typed request:

| Hook point | Request model | `request.payload` |
|------------|---------------|-------------------|
| `HookPoint.SEARCH_BEFORE_REQUEST` | `SearchBeforeRequest` | `query`, `engine` |
| `HookPoint.AGENT_SEARCH_BEFORE_REQUEST` | `AgentSearchBeforeRequest` | `query`, `engine` |
| `HookPoint.CRAWL_BEFORE_REQUEST` | `CrawlBeforeRequest` | `urls`, `crawler` |

Every request also carries `request.context` (`company_id`, `user_id`, `chat_id`) and `request.contract_version`.

Your handler returns a `HookResponse`:

| Call | Meaning |
|------|---------|
| `HookResponse.allow()` | The request may continue. |
| `HookResponse.block(reason, categories=[...])` | The request is refused. `reason` and `categories` are returned to the caller; only `categories` are logged by the proxy. |

What the proxy does with your answer:

```mermaid
flowchart TD
    H["Your handler"] --> A{"Outcome"}
    A -->|"allow"| OK["Request continues"]
    A -->|"block"| B["Caller gets 403 HOOK_BLOCKED\nwith your reason and categories"]
    A -->|"exception, 5xx, timeout,\nmalformed answer"| R["Caller gets 502 / 503 / 504"]
```

A request is served only when every hook asked allowed it. The proxy has no setting to let a request through when a hook fails.

Three rules follow from this:

- **Never answer `allow` when you could not decide.** If your model call fails, let the exception propagate (FastAPI answers 500). The proxy then rejects the request, which is the safe outcome.
- **Keep client data out of `categories`.** The proxy logs categories and nothing else from your answer, so they must name the kind of rule that matched (`pii`, `deny_list`), never what matched. Put the explanation in `reason`: it is returned to the caller and never logged by the proxy.
- **Be fast and available.** Every hooked request waits for you, and fails when you are down. The proxy gives up after its timeout for the hook (5 seconds by default).

---

## 4. Examples

### 4.1 Deny-list for search queries

The simplest hook: block queries containing configured terms.

```python
import os

from unique_search_proxy_core.hooks import HookPoint, HookResponse, SearchBeforeRequest
from unique_search_proxy_core.hooks.service import HookService

DENIED_TERMS = [
    term.strip().lower()
    for term in os.environ.get("DENIED_TERMS", "").split(",")
    if term.strip()
]

service = HookService(api_key=os.environ.get("HOOK_API_KEY"))


@service.on(HookPoint.SEARCH_BEFORE_REQUEST)
async def deny_listed_terms(request: SearchBeforeRequest) -> HookResponse:
    query = request.payload.query.lower()
    matched = [term for term in DENIED_TERMS if term in query]
    if matched:
        return HookResponse.block(
            "query contains a term that must not be searched",
            categories=["deny_list"],
        )
    return HookResponse.allow()


app = service.app()
```

### 4.2 LLM guard for search and agent search

One classifier, registered for both hook points that carry a query. `classify` stands for your own model call.

```mermaid
sequenceDiagram
    participant P as Search proxy
    participant G as LLM guard hook
    participant M as Your model

    P->>G: POST /hooks (query)
    G->>M: classify(query)
    alt model answers
        M-->>G: verdict
        G-->>P: allow / block
    else model fails
        M--xG: error
        G--xP: 500
        Note over P: request rejected
    end
```

```python
import os
from dataclasses import dataclass

from unique_search_proxy_core.hooks import (
    AgentSearchBeforeRequest,
    HookPoint,
    HookResponse,
    SearchBeforeRequest,
)
from unique_search_proxy_core.hooks.service import HookService


@dataclass
class Verdict:
    safe: bool
    reason: str = ""
    labels: tuple[str, ...] = ()


async def classify(query: str) -> Verdict:
    """Call your model here. Raise when it cannot answer; do not guess."""
    raise NotImplementedError


async def screen_query(query: str) -> HookResponse:
    verdict = await classify(query)
    if verdict.safe:
        return HookResponse.allow()
    return HookResponse.block(verdict.reason, categories=list(verdict.labels))


service = HookService(api_key=os.environ.get("HOOK_API_KEY"))


@service.on(HookPoint.SEARCH_BEFORE_REQUEST)
async def screen_search(request: SearchBeforeRequest) -> HookResponse:
    return await screen_query(request.payload.query)


@service.on(HookPoint.AGENT_SEARCH_BEFORE_REQUEST)
async def screen_agent_search(request: AgentSearchBeforeRequest) -> HookResponse:
    return await screen_query(request.payload.query)


app = service.app()
```

### 4.3 Domain allow-list for crawls

A crawl request carries several URLs. A hook decides on the request as a whole, so this blocks it when any URL is outside the allowed domains and names the offenders.

```python
import os
from urllib.parse import urlsplit

from unique_search_proxy_core.hooks import CrawlBeforeRequest, HookPoint, HookResponse
from unique_search_proxy_core.hooks.service import HookService

ALLOWED_DOMAINS = {
    domain.strip().lower()
    for domain in os.environ.get("ALLOWED_DOMAINS", "").split(",")
    if domain.strip()
}

service = HookService(api_key=os.environ.get("HOOK_API_KEY"))


def is_allowed(url: str) -> bool:
    host = (urlsplit(url).hostname or "").lower()
    return any(host == domain or host.endswith(f".{domain}") for domain in ALLOWED_DOMAINS)


@service.on(HookPoint.CRAWL_BEFORE_REQUEST)
async def allow_listed_domains(request: CrawlBeforeRequest) -> HookResponse:
    refused = [url for url in request.payload.urls if not is_allowed(url)]
    if refused:
        hosts = sorted({urlsplit(url).hostname or url for url in refused})
        return HookResponse.block(
            f"not on the domain allow-list: {', '.join(hosts)}",
            categories=["domain_allow_list"],
        )
    return HookResponse.allow()


app = service.app()
```

### 4.4 In-process hook (no service)

A hook that needs no network call can run inside the proxy. It is a class with a `name` and an async `handle`, registered in the proxy's `web/hooks/registrations.py`. It receives every hook point it is registered for, so check the request type.

```python
from unique_search_proxy_core.hooks import HookRequest, HookResponse, SearchBeforeRequest
from unique_search_proxy_core.hooks.errors import HookUnavailableError


class MaxQueryLengthHook:
    name = "max-query-length"

    def __init__(self, max_chars: int = 500) -> None:
        self._max_chars = max_chars

    async def handle(self, request: HookRequest) -> HookResponse:
        if not isinstance(request, SearchBeforeRequest):
            raise HookUnavailableError(f"{self.name} only handles search requests")
        if len(request.payload.query) > self._max_chars:
            return HookResponse.block(
                f"query is longer than {self._max_chars} characters",
                categories=["query_length"],
            )
        return HookResponse.allow()
```

```python
# unique_search_proxy_client/web/hooks/registrations.py
IN_PROCESS_HOOKS = (
    in_process_hook(MaxQueryLengthHook(), at=[HookPoint.SEARCH_BEFORE_REQUEST], stage=1),
)
```

Raise `HookUnavailableError` (or a subclass from `hooks.errors`) when the hook cannot decide; the proxy rejects the request. Any other exception also fails the request, as a bug.

| | Remote hook (4.1 to 4.3) | In-process hook (4.4) |
|---|---|---|
| Deployed by | You, as your own service | Shipped inside the proxy image |
| Added or changed without a proxy release | Yes, it is configuration | No |
| Network hop | One per request | None |
| Good for | Models, policies you own, anything that changes often | Cheap, fixed checks |

---

## 5. Test your hook

**Unit test the handler.** It is a plain async function:

```python
from unique_search_proxy_core.context import RequestContext
from unique_search_proxy_core.hooks import HookPoint
from unique_search_proxy_core.hooks.contract import current_contract
from unique_search_proxy_core.hooks.models import SearchHookPayload, build_hook_request


async def test_blocks_secrets() -> None:
    request = build_hook_request(
        HookPoint.SEARCH_BEFORE_REQUEST,
        SearchHookPayload(query="the secret plan", engine="google"),
        context=RequestContext(company_id="1", user_id="2", chat_id="c"),
        contract_version=current_contract().id,
    )

    response = await screen_search(request)

    assert response.allowed is False
```

**Check the whole service against the contract**, in CI and before pinning a new contract:

```python
from unique_search_proxy_core.hooks.conformance import check_hook_service

problems = await check_hook_service(
    "http://localhost:8080/hooks",
    hook_points=service.hook_points,
    api_key="…",
)
assert not problems, problems
```

It sends one sample request per hook point, checks each answer is a valid decision, and checks the contract route.

---

## 6. Deploy your hook

A hook service is an ordinary stateless HTTP service. A minimal image:

```dockerfile
FROM python:3.12-slim
RUN pip install --no-cache-dir "unique-search-proxy-core[hooks]" uvicorn
COPY my_hook.py .
EXPOSE 8080
CMD ["uvicorn", "my_hook:app", "--host", "0.0.0.0", "--port", "8080"]
```

| Topic | Recommendation |
|-------|----------------|
| Availability | Run at least two replicas. A request is refused when your hook gives no decision, so a hook outage is an outage of the endpoints it guards. |
| Probes | Point liveness and readiness at `GET /health`. |
| Network | The proxy calls the hook directly, not through its corporate egress proxy. It must be reachable from the search-proxy pod. Serve it over https: the proxy only sends credentials to an `http://` URL when the operator sets `allowInsecureHttp`. |
| Logging | The proxy logs your decision and categories, never the request or your reason. Apply the same care in your service: queries and URLs can contain client-identifying data. |

**Authentication.** Choose how the proxy proves who it is; the operator sets the matching `auth.type` for your service.

| Proxy `auth.type` | In your service |
|-------------------|-----------------|
| `none` | `HookService()`. Restrict access with a network policy or service mesh. |
| `apiKey` | `HookService(api_key=…)` for `Authorization: Bearer <key>`, plus `api_key_header="X-Api-Key"` when the operator sets `header`. An empty key is refused at startup, so an unset variable cannot leave the service open. |
| `azureWorkloadIdentity`, `gcpWorkloadIdentity` | The proxy sends a signed, short-lived token as a bearer token. Verify it in front of your service (API gateway, ingress, mesh), or pass `HookService(authenticate=…)`. |

`authenticate` is a function, sync or async, that receives the request headers and returns whether to serve the caller. Verify the token's signature, issuer and audience in it with your platform's library:

```python
from collections.abc import Mapping

from unique_search_proxy_core.hooks.service import HookService


async def verify_proxy_token(headers: Mapping[str, str]) -> bool:
    token = headers.get("authorization", "").removeprefix("Bearer ")
    return bool(token) and await is_valid_token(token)  # your verification


service = HookService(authenticate=verify_proxy_token)
```

`GET /health` is never authenticated.

Give the operator of the search proxy four things: the URL (`https://<host>/hooks`), the hook points you handle, how to authenticate, and the contract your service implements (`GET /hooks/contract`, e.g. `1.1`). They add your service under `hooks.services` as described in the [system README](../../../README.md#62-configuring-and-enforcing-hooks); no proxy release is needed.

---

## 7. Without Python: the wire format

Implement the same routes in any language. The JSON Schemas are in [`contract/v1.json`](contract/v1.json).

`POST <your url>` receives:

```json
{
  "contractVersion": "1.1",
  "event": "search.before_request",
  "context": { "companyId": "…", "userId": "…", "chatId": "…" },
  "payload": { "query": "…", "engine": "google" }
}
```

and answers `200` with:

```json
{ "action": "block", "reason": "mentions a secret", "categories": ["confidential"] }
```

| Rule | Detail |
|------|--------|
| `action` | `allow` or `block`. `reason`, `categories` and `metadata` are optional. |
| Unknown fields | Ignore them. New optional fields are added without a new contract version. |
| Unsupported contract | Answer `409` when the version (the part of `contractVersion` before the dot) is one you do not implement. |
| Cannot decide | Answer `5xx`; the proxy rejects the request. Never answer `allow` as a fallback. |
| `GET <your url>/contract` | Answer `{ "contracts": ["1.1"], "hookPoints": ["search.before_request"] }`. |
| Authentication | Whatever you agreed with the operator: nothing, a key in `Authorization: Bearer <key>` or in a header of your choice, or a workload identity token as a bearer token. |

---

## 8. Contract versions and upgrades

The wire format is a versioned contract, written `<version>.<revision>` (currently in [`contract/v1.json`](contract/v1.json)).

| Change in the proxy | Contract | What you do |
|---------------------|----------|-------------|
| New optional request field, new hook point, new response action | Revision bump, e.g. `1.1` → `1.2` | What you receive today keeps its shape. Upgrade your service to the core release that has `1.2`, run the conformance check with it, then tell the operator to pin `1.2`. The check sends the requests of the core version it runs with and compares the contract version only, so run from an older core it does not confirm `1.2`. Only use what the revision added once the proxy sends it: a proxy on `1.1` rejects an action added in `1.2`. |
| Removed or retyped field, new required answer field, answers with unknown fields no longer accepted | New version, e.g. `2.1` | Upgrade your service to the new version, then the operator pins it. |

The operator pins, per service, the contract it was built against. A proxy release that sends a different contract refuses to deploy until the pin is updated, so a change never reaches your service unannounced.

**Changing the contract** (maintainers of this package): edit `models.py`, then record the change. A test fails until you do.

```bash
uv run poe update-hook-contract --changes "Add market to the search payload"
```

A compatible change becomes a new revision. A breaking change is refused and needs a new contract version.

---

## 9. Module map

| Module | Contents |
|--------|----------|
| `hooks` | `HookPoint`, the request models, `HookResponse`, the `Hook` protocol, `HookError`, `HookBlockedError`, `HookUnavailableError` |
| `hooks.service` | `HookService` and `create_hook_router` (FastAPI, needs the `hooks` extra) |
| `hooks.models` | Payload models, `build_hook_request`, `HookContractInfo` |
| `hooks.errors` | All error types |
| `hooks.contract` | Contract versions, the snapshot check, `pinned_contract_problem` |
| `hooks.conformance` | `check_hook_service` and sample requests |
