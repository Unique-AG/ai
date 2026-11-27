# Unique Search Proxy

Platform services need web search, grounded agent research, and URL crawling — but should not embed provider SDKs, manage API keys, or configure corporate egress in every pod. **Unique Search Proxy** centralises that: one deployable service, one HTTP contract, three Python packages with a strict separation of concerns.

## Recommended for all tenants

**Search Proxy is the recommended way** for every tenant to run Web Search. Callers (notably `assistants-core` via `unique_web_search`) should talk only to the `search-proxy` pod; that pod owns provider credentials and internet egress. Network policies can then keep assistant pods cluster-internal for web access.

**Legacy direct-provider calls** (Search Proxy disabled — `SEARCH_PROXY_BASE_URL` unset) remain available for engines that already supported them. Behaviour is preserved, but **new providers and future development target Search Proxy only**. Today, **Brave**, **Perplexity** and **Firecrawl** standard search are **proxy-only**.

| Without the proxy | With the proxy |
|-------------------|----------------|
| Each service integrates Google, Brave, Tavily, … separately | Callers use one HTTP API |
| Secrets scattered across pods | Credentials live in the proxy pod only |
| Egress/proxy config duplicated | Shared `HttpClientPool` handles outbound networking |
| Tool schemas drift from runtime behaviour | **Core** defines contracts once; server and SDK share them |
| Assistants need open-web egress | Assistants reach only `search-proxy`; providers from one pod |

The proxy exposes three **capabilities**:

1. **Standard search** — query a search engine, get normalised results (`google`, `brave`, `perplexity`, `firecrawl`)
2. **Agent search (grounding)** — grounded research via LLM agents (`bing`, `vertexai`); returns opaque text, plus any citations the provider attached to it, for the caller to parse
3. **URL crawl** — fetch and extract page content (`Basic`, `Tavily`, `Jina`, `Firecrawl`)

---

## 1. Three packages, three responsibilities

```mermaid
flowchart LR
    subgraph callers["Caller pods"]
        AC["assistants-core, …"]
    end

    subgraph packages["connectors/unique_search_proxy/"]
        Core["core\ncontracts & schemas"]
        SDK["sdk\nHTTP client"]
        Client["client\nFastAPI server"]
    end

    subgraph external["External providers"]
        APIs["Search / agent / crawl APIs"]
    end

    AC -->|"import for tool manifests"| Core
    AC -->|"runtime calls"| SDK
    SDK --> Client
    Client --> Core
    Client --> APIs
    SDK --> Core
```

| Package | PyPI name | One-line role |
|---------|-----------|---------------|
| [`unique_search_proxy_core/`](unique_search_proxy_core/README.md) | `unique-search-proxy-core` | **Contracts** — Pydantic models, deployment config with config-owned request/LLM-schema derivation. No HTTP. |
| [`unique_search_proxy_client/`](unique_search_proxy_client/README.md) | `unique-search-proxy` | **Execution** — FastAPI server, secrets, egress, provider adapters, Prometheus. |
| [`unique_search_proxy_sdk/`](unique_search_proxy_sdk/README.md) | `unique-search-proxy-sdk` | **Transport** — async HTTP client generated from the server's OpenAPI spec. |

**Dependency rule:** core and SDK never import the client. Callers may import core alone (for tool manifests) without installing the server.

→ Hooks (services asked before a request is served, e.g. an LLM guard): [section 6](#6-hooks)

→ Deeper treatment: [Core README](unique_search_proxy_core/README.md) · [Client README](unique_search_proxy_client/README.md) · [SDK README](unique_search_proxy_sdk/README.md)

---

## 2. How the system fits together

Two paths connect the packages. Most confusion comes from treating them as one — they serve different lifecycle stages.

```mermaid
flowchart TB
    subgraph path_a["Path A — Schema & config (no HTTP)"]
        Admin["Admin / deployment UI"]
        CoreA["unique_search_proxy_core"]
        Admin -->|"deployment config"| CoreA
        CoreA -->|"JSON Schema for UI"| Admin
        CoreA -->|"LLM call schema for tools"| CallerA["Caller service"]
    end

    subgraph path_b["Path B — Runtime execution (HTTP)"]
        CallerB["Caller service"]
        SDK["unique_search_proxy_sdk"]
        Client["unique_search_proxy_client"]
        Upstream["Provider APIs"]
        CallerB --> SDK
        SDK -->|"POST /v1/*"| Client
        Client --> Upstream
    end

    CallerA -.->|"same process"| CallerB
```

| Path | When | What moves |
|------|------|------------|
| **A — Schema & config** | Deploy time, tool registration | Deployment config → JSON Schema; `config.exposed_params_model()` supplies the LLM knobs; `config.merge()` builds the flat request body |
| **B — Runtime HTTP** | Each search / crawl / agent call | SDK → proxy route → provider service → upstream API |

Path A never hits the network. Path B never re-derives schemas — it consumes the flat JSON body that Path A (or manual construction) already produced.

---

## 3. Capabilities at a glance

| Capability | Endpoint | Providers | Kind |
|------------|----------|-----------|------|
| Standard search | `POST /v1/search` | `google`, `brave`, `perplexity`, `firecrawl` | Classic SERP-style APIs; `firecrawl` can also return the result pages |
| Agent search (grounding) | `POST /v1/agent-search` | `bing`, `vertexai` | Grounded agents / models |
| Agent search (stream) | `POST /v1/agent-search/stream` | `bing`, `vertexai` | Same, streaming |
| URL crawl | `POST /v1/crawl` | `Basic`, `Tavily`, `Jina`, `Firecrawl` | Page readers |
| Provider discovery | `GET /v1/configuration/providers` | — | — |
| Health / metrics | `GET /health`, `/ready`, `/metrics` | — | — |

Endpoint details, payloads, and env vars → [Client README](unique_search_proxy_client/README.md).

---

## 4. End-to-end flow (search)

```mermaid
sequenceDiagram
    participant AC as Caller (e.g. assistants-core)
    participant Core as core
    participant SDK as sdk
    participant Proxy as client (proxy pod)
    participant Google as Google API

    Note over AC,Core: Path A — before any HTTP call
    AC->>Core: config.exposed_params_model()
    AC->>Core: config.merge(llm_args, query=...)

    Note over AC,Google: Path B — runtime
    AC->>SDK: search.search(...)
    SDK->>Proxy: POST /v1/search
    Proxy->>Google: via HttpClientPool
    Google-->>Proxy: raw JSON
    Proxy-->>SDK: SearchResponse (curated + raw)
    SDK-->>AC: SearchResponse
```

---

## 5. Design principles

1. **Core owns contracts** — one source of truth for request/response shapes and config models.
2. **Client owns execution** — secrets, egress, and provider SDKs stay in the proxy pod.
3. **SDK owns transport** — thin OpenAPI wrapper; no duplicated business logic.
4. **Flat HTTP bodies** — no nested `config` + `invocation` on the wire; merge happens in core before the call.
5. **Thin agent egress** — agent search returns opaque `answer` and the `citations` the provider attached to it; parsing is a caller concern.
6. **Fail closed** — missing credentials → `503 ENGINE_NOT_CONFIGURED` with env var names.

---

## 6. Hooks

A hook is a service the proxy asks before it serves a request. It answers `allow` or `block`. Hooks are how a deployment adds its own policy to the proxy: an LLM guard on search queries, a domain allow-list for crawls, an audit trail.

### 6.1 How hooks operate

```mermaid
flowchart LR
    Caller["Caller\n(assistants-core, SDK)"]

    subgraph proxy["search-proxy pod"]
        Route["Endpoint\n/v1/search, /v1/agent-search, /v1/crawl"]
        Runner["Hook runner\nstages, timeouts"]
        Registry["Hook settings\nhooks.services"]
        Local["In-process hook"]
        Remote["HTTP hook"]
        Provider["Provider adapter"]
    end

    subgraph yours["Your deployment"]
        Service["Hook service"]
    end

    Engine["Search engine / crawler"]

    Caller -->|"request"| Route
    Route -->|"hook point + payload"| Runner
    Registry -.->|"which hooks, in what order"| Runner
    Runner --> Local
    Runner --> Remote
    Remote -->|"POST /hooks"| Service
    Service -->|"allow / block"| Remote
    Runner -->|"all allowed"| Provider
    Provider --> Engine
    Runner -.->|"blocked: 403"| Caller
```

Each endpoint has a **hook point**, the moment its hooks are called. Hooks run before the provider is contacted, so a blocked request never leaves the proxy.

| Hook point | Endpoint | What the hook receives |
|------------|----------|------------------------|
| `search.before_request` | `POST /v1/search` | `query`, `engine` |
| `agent_search.before_request` | `POST /v1/agent-search`, `/v1/agent-search/stream` | `query`, `engine` |
| `crawl.before_request` | `POST /v1/crawl` | `urls`, `crawler` |

Every hook request also carries the caller's company, user and chat ids.

When several hooks are registered for one hook point they run in **stages**. Hooks with the same `stage` number run at the same time; stages run in ascending order, and a later stage runs only if every hook before it allowed the request.

```mermaid
flowchart LR
    A["deny-list\nstage 1"] --> B
    subgraph B["stage 2"]
        direction TB
        B1["llm-guard"]
        B2["pii-scan"]
    end
    B --> C["audit\nstage 3"] --> D["provider"]
```

### 6.2 Configuring and enforcing hooks

Hook services are configuration, not code: an operator declares any number of them by name under `hooks.services`, and lists under `hooks.require` the endpoints that must never be served without a hook.

**One service:**

```yaml
hooks:
  require:                     # refuse to deploy unless each is covered
    - search.before_request
    - agent_search.before_request
  services:
    guard:                     # a name you choose
      apiUrl: https://guard.corp.example/hooks
      contract: "1.1"          # the contract the service was built against
      auth:
        type: apiKey
        apiKey:
          fromSecret: { name: search-proxy-secrets, key: GUARD_API_KEY }
      hookPoints:              # endpoints this service is asked on
        - search.before_request
        - agent_search.before_request
```

**Several services**, each with its own URL, authentication and stage:

```yaml
hooks:
  require: [search.before_request, crawl.before_request]
  services:
    deny-list:
      apiUrl: http://denylist.corp.example:8080/hooks
      contract: "1.1"
      auth: { type: none }
      hookPoints: [search.before_request, agent_search.before_request]
      stage: 1                 # answers first
      timeoutSeconds: 1
    guard:
      apiUrl: https://guard.corp.example/hooks
      contract: "1.1"
      auth: { type: azureWorkloadIdentity, scope: api://guard-hook/.default }
      hookPoints: [search.before_request, agent_search.before_request]
      stage: 2                 # asked only if stage 1 allowed
    crawl-policy:
      apiUrl: https://policy.corp.example/hooks
      contract: "1.1"
      auth:
        type: apiKey
        header: X-Api-Key
        apiKey:
          fromSecret: { name: search-proxy-secrets, key: POLICY_API_KEY }
      hookPoints: [crawl.before_request]
```

| Setting | Meaning |
|---------|---------|
| `apiUrl` | Where the service is. One URL per service. |
| `contract` | The hook contract the service was built against. See [6.4](#64-why-hooks-make-the-proxy-extensible). |
| `auth` | How the proxy authenticates to the service. Always explicit. |
| `hookPoints` | The endpoints the service is asked on. |
| `stage` | When it runs: services of the same stage run at the same time, stages run in ascending order. Default 1. |
| `timeoutSeconds` | How long the proxy waits for the service. Default 5. |
| `enabled` | Default true. Set false to switch a service off in one environment without removing it. |
| `allowInsecureHttp` | Default false. Credentials are only sent to an `https://` URL; set true to allow `http://` on a trusted network, such as inside the cluster. |

**Authentication types:**

| `auth.type` | The proxy sends | Extra settings |
|-------------|-----------------|----------------|
| `none` | No credentials. Use when the network already restricts who reaches the hook. | none |
| `apiKey` | A static key, as `Authorization: Bearer <key>` or as is in `header`. | `apiKey` (a secret reference), optional `header` |
| `azureWorkloadIdentity` | A token of the proxy pod's Azure identity, as a bearer token. | `scope` |
| `gcpWorkloadIdentity` | An ID token of the proxy pod's Google identity, as a bearer token. | `audience` |

**Enforcement is checked before any traffic.** Helm refuses to render, and the proxy refuses to start, when:

- a hook point in `require` is not covered by an enabled service;
- a service is incomplete: no `apiUrl`, no `hookPoints`, an unknown hook point, a missing or unknown `auth.type`, or a missing setting of its auth type;
- a service's `apiUrl` is not an http(s) URL with a host, holds credentials (`user:password@`), or is `http://` while the service is sent credentials and `allowInsecureHttp` is not set;
- a service's `auth` has a field that belongs to another auth type;
- a service's `contract` is not the contract the release sends.

So removing the `guard` service, switching it off, or dropping `search.before_request` from its `hookPoints` while search is required fails the deployment instead of silently serving unguarded searches. With `require` empty and no services, the proxy runs without hooks.

Without Helm, the same configuration is three kinds of env vars: `HOOKS_REQUIRE` (JSON list), `HOOKS_SERVICES` (JSON object of the services) and one `HOOKS_API_KEY_<NAME>` per service that uses an API key. The reference is in the [Client README](unique_search_proxy_client/README.md#56-hooks).

### 6.3 How a request is blocked

```mermaid
sequenceDiagram
    participant C as Caller
    participant P as Search proxy
    participant H as Hook service
    participant E as Search engine

    C->>P: POST /v1/search
    P->>H: POST /hooks (event, context, payload)
    alt allow
        H-->>P: { "action": "allow" }
        P->>E: search
        E-->>P: results
        P-->>C: 200 results
    else block
        H-->>P: { "action": "block", "reason": "…" }
        P-->>C: 403 HOOK_BLOCKED
    else no decision (timeout, error)
        H--xP: timeout / 5xx
        P-->>C: 504 / 502 / 503
    end
```

A request is served only when every hook asked allowed it. The first hook that blocks, or that gives no decision, ends the run: later stages are skipped, hooks still running in the same stage are cancelled, and the provider is never called. There is no setting to let a request through when a hook fails. The caller gets the standard error envelope:

```json
{
  "error": {
    "code": "HOOK_BLOCKED",
    "message": "Request was blocked by the 'guard' hook",
    "request": "search",
    "provider": "google",
    "retryable": false,
    "details": [
      { "hook": "guard" },
      { "reason": "mentions a secret" },
      { "category": "confidential" }
    ]
  }
}
```

| Situation | Response |
|-----------|----------|
| A hook blocks | `403 HOOK_BLOCKED`, with the hook's name, reason and categories |
| A hook times out | `504 HOOK_TIMEOUT` |
| A hook is unreachable, or the proxy cannot get its credentials | `503 HOOK_UNAVAILABLE` |
| A hook answers with an error status or a malformed body | `502 HOOK_UNAVAILABLE` |
| The hook service rejects the contract | `502 HOOK_CONTRACT_MISMATCH` |

**What is logged.** The proxy logs which hook decided, at which hook point, the outcome, the hook's categories (the kind of rule that matched) and the duration. It never logs the query, the URLs, or anything else from the request, and it never logs the hook's `reason` or response body, because that free text can quote the request. The reason is returned to the caller in `details` only.

```text
hook blocked request hook=guard hook_point=search.before_request categories=confidential duration=84ms
```

On the caller side the SDK raises these as typed errors (`HookBlockedError`, `HookUnavailableError` and its subclasses), so a caller can tell a refused request from a hook outage.

### 6.4 Why hooks make the proxy extensible

The proxy knows nothing about what a hook checks. It knows when to ask, how to ask, and what an answer means. That separation is what lets a deployment change behaviour without changing the proxy:

| You want to | What it takes | Proxy release needed |
|-------------|---------------|----------------------|
| Change what a hook decides (new model, new rules) | Redeploy your hook service | No |
| Add another hook service | A new entry under `hooks.services` | No |
| Enforce a hook on another endpoint | Add the hook point to its `hookPoints` | No |
| Make an endpoint mandatory to guard | Add its hook point to `hooks.require` | No |
| Change the order hooks run in | Change their `stage` | No |
| Use different hooks per environment | Override `hooks.services` per environment in Helm values | No |
| Add a check that needs no service | One `in_process_hook(...)` line with a Python class | Yes |
| Hook a new moment of a request | A new hook point: an enum value, a payload model and one `run_hooks` call in the route | Yes |
| Authenticate to hooks another way | A new auth type: one settings model and one authenticator class | Yes |

Hooks compose. Several services can guard the same endpoint, cheap checks in an early stage and expensive ones together in a later stage. Keep the number small, though: every service guarding an endpoint is a hard dependency of it, so availability multiplies.

Hooks that need no service run inside the proxy and are registered in `unique_search_proxy_client/web/hooks/registrations.py`:

```python
IN_PROCESS_HOOKS = (
    in_process_hook(MaxQueryLengthHook(), at=[HookPoint.SEARCH_BEFORE_REQUEST], stage=1),
)
```

**Extension stays safe because the wire format is a versioned contract.** A hook service is upgraded on its owner's schedule, so a proxy release never changes what a hook receives without the operator acknowledging it:

```mermaid
flowchart TD
    A["New proxy release"] --> B{"Any hook service enabled?"}
    B -->|no| OK["Deploys"]
    B -->|yes| C{"Each service's pinned contract =\ncontract the release sends?"}
    C -->|yes| OK
    C -->|"other revision"| F1["Helm refuses to render\nProxy refuses to start"]
    C -->|"unsupported version"| F2["Helm refuses to render\nProxy refuses to start"]
    F1 --> G["Check the hook service against the new contract,\nthen pin it"]
    F2 --> H["Upgrade the hook service,\nthen pin the new contract"]
    G --> OK
    H --> OK
```

At runtime the proxy also asks each hook service which contracts it implements, at startup and then about every 5 minutes, and flags a mismatch on the Grafana dashboard without stopping requests.

Current limits: hooks can allow or block but not rewrite a request, and only `before_request` hook points exist.

→ Writing a hook, with examples: [Hooks developer guide](unique_search_proxy_core/unique_search_proxy_core/hooks/README.md)

---

## 7. Repository layout

```
connectors/unique_search_proxy/
├── README.md                     ← you are here (system overview)
├── unique_search_proxy_core/     ← contracts & schema helpers
├── unique_search_proxy_client/   ← FastAPI server, Docker, Helm
└── unique_search_proxy_sdk/      ← HTTP client for callers
```

---

## 8. Quick start

Run the proxy locally:

```bash
cd unique_search_proxy_client
uv sync && cp .env.example .env   # set provider keys
uv run uvicorn unique_search_proxy_client.web.app:app --reload --port 2349
```

Call it from Python:

```python
from unique_search_proxy_sdk import UniqueSearchProxyClient

async with UniqueSearchProxyClient("http://localhost:2349") as client:
    result = await client.search.search("EU AI Act", engine="google", fetchSize=10)
```

Package-specific install, configuration, and development → see the [Client](unique_search_proxy_client/README.md), [Core](unique_search_proxy_core/README.md), and [SDK](unique_search_proxy_sdk/README.md) READMEs.

---

## License

Proprietary — Unique AG
