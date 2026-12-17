# Activity Records outbox
This library records validated Activity Records events in the producer's own
Postgres database and relays them to activity-records through a transport the
caller supplies. It prepares events synchronously, stores them in a background
task, and retries failed deliveries. Rows are deleted only after the transport
reports them stored, or when the flag client's remote read says the company is off. A cached off defers
the rows until the cache expires and a remote read answers.

```text
enqueue(event) -> ActivityEventOutbox table -> OutboxRelay -> transport
```

This is a port of the Node `@unique/activity-events-client` as on its master
branch: PR #33463 (merged), the follow-up #34009 and the GraphQL transport
(monorepo commit `8dc74296b2`). It is experimental and the interface may change.

## Install
```sh
uv add 'unique-toolkit[activity-records]'
```

The extra installs asyncpg, azure-identity and prometheus_client. azure-identity is
imported only for the workload identity login. `GraphqlTransport` needs nothing
more. Also install `opentelemetry-api` (or the `otel` extra) so events get their
correlationId from the active trace.

## Migration
Run the idempotent migration before the application starts:

```sh
python -m unique_toolkit.experimental.resources.activity_records.migrate
```

It logs in like the outbox (see Database login). The command exits non-zero, with a
message that names the table and no values, when the table exists but a column is
missing or has a wrong type. Extra columns are allowed. Run this command from a Helm
`pre-install,pre-upgrade` hook, not from application startup.

## Running a SQL file
The bundle images have no `psql`, so a hook that runs a SQL file, such as the base
chart's `postgresql.ownerRole` hook, uses:

```sh
python -m unique_toolkit.experimental.resources.activity_records.run_sql <file>
```

It logs in like the outbox and sends the whole file as one simple query, so `BEGIN`,
`COMMIT` and `DO` blocks work; psql meta-commands do not. Server notices are printed
as `NOTICE:  <text>`. Any error exits non-zero and prints only the error class name,
such as `RaiseError`, because a message can carry a connection string or a token.

## Database login
The outbox, the migration and `run_sql` read the variables the base chart's
`postgresql` block sets, like `@unique/prisma-lib`:

- `DATABASE_AUTH_MODE` is `password` or `workload_identity`; unset means `password`. Any
  other value, including an empty one or another case such as `Workload_Identity`, fails
  at startup with `DATABASE_AUTH_MODE must be password or workload_identity`, as in Node.
- In `password` mode `DATABASE_URL` is required. asyncpg
  reads its query parameters. `sslmode=verify` becomes `verify-full` and
  `connect_timeout` becomes the connect timeout. `application_name` is kept. Any other
  parameter asyncpg does not read, such as Prisma's `schema=` or `connection_limit=`, is
  dropped and only its name is logged once. `sslmode=verify` and `verify-full` need the
  root certificate in `~/.postgresql/root.crt`, as asyncpg reads it.
- With `DATABASE_AUTH_MODE=workload_identity` the login uses `POSTGRESQL_HOST`,
  `POSTGRESQL_DATABASE`, `POSTGRESQL_USERNAME` (required) and `POSTGRESQL_PORT` (default
  5432) and ignores `DATABASE_URL`. The password is a Microsoft Entra token for
  `https://ossrdbms-aad.database.windows.net/.default` from
  `azure.identity.aio.WorkloadIdentityCredential`, which reads `AZURE_CLIENT_ID`,
  `AZURE_TENANT_ID` and `AZURE_FEDERATED_TOKEN_FILE` from the workload identity webhook.
  There is no fallback to other credentials. asyncpg asks for the token on every new
  connection; the credential caches it and renews it before it expires, so open
  connections keep working and new ones get a fresh token. The connection always
  verifies the server certificate and host name, like Node's pool, against the system CA
  store (`ssl.create_default_context()`), so the image needs `ca-certificates`.
  `POSTGRESQL_SSL_MODE` and `PGSSLROOTCERT` are not read in this mode. A missing or
  invalid variable fails with an error that names the variables, never their values; if
  the webhook variables are missing, the message points at the service account
  annotation, the pod label and `workloadIdentity.azure.enabled`. `stop()` closes the
  credential.

`store.database_configured()` tells a service whether either login is set without
connecting, for example to skip starting the outbox. It raises the same
`DatabaseConfigError` for an invalid `DATABASE_AUTH_MODE`.

## Configuration

Size settings are `ACTIVITY_RECORDS_MAX_DATA_SIZE_BYTES` and
`ACTIVITY_RECORDS_MAX_BATCH_SIZE_BYTES`, defaulting to 1 MiB and 8 MiB.

The default feature flag client needs `CONFIGURATION_BACKEND_URL`,
`FEATURE_FLAG_SERVICE_ID`, and optionally `FEATURE_FLAG_CACHE_TTL_MS`. The flag
is `FEATURE_FLAG_ENABLE_ACTIVITY_RECORDS_EVENTS_UN_22616`. Keep
`FEATURE_FLAG_CACHE_TTL_MS` at 5000 or less, because the write path skips an insert
on a cached off. When no flag client is injected, the write path uses the shared
`FeatureFlagClient` and the relay builds its own instance from the same settings.
The relay needs its own cache: callers that keep the shared cache warm would hide
every remote read, and only a remote off deletes rows. An injected flag client is
used for both, so it must not share a cache that other callers keep warm.

## Sender
The relay hands each company's batch to a transport the caller supplies
(`TransportLike`): a `request_overhead_bytes` attribute and
`async send(company_id, events) -> Delivery`. `send` never raises. It answers
`Delivered()`, `Partial(rejected_event_ids, last_error)` (activity-records refused
the events with those ids, as sent, and stored the others) or
`Failed(reason, last_error)`. `last_error` is a code, never a message or a response
body. A transport that raises anyway counts as `unavailable`, and a send that takes
longer than 45 seconds counts as `timeout`. The relay keeps every batch
`request_overhead_bytes` under `ACTIVITY_RECORDS_MAX_BATCH_SIZE_BYTES`.

`publishers.graphql_transport.GraphqlTransport(service_id)` is the production
transport. It posts each batch as one `submitEvents` mutation to
`<ACTIVITY_RECORDS_API_URL>/graphql` with the `x-service-id` and `x-company-id`
headers, and sends the actor type as the GraphQL enum (`User`, `Service`). It does
not follow redirects, reads at most 1 MiB of an answer, and never logs or stores the
answer. Like Node's fetch it ignores proxy variables and `.netrc`; it also ignores
`SSL_CERT_FILE` and `SSL_CERT_DIR` and trusts certifi's CA bundle. It reads two more
`ActivityRecordsConfig` settings when it is built, and raises there when one is missing
or invalid:

- `ACTIVITY_RECORDS_API_URL`: http(s) base URL of the activity-records intake.
  Trailing slashes are stripped and an empty value counts as unset.
- `ACTIVITY_RECORDS_REQUEST_TIMEOUT_MS`: limit for the whole request, answer
  included. Default 30000, at most 44999, as in Node.

Only this transport reads and checks them, so a bad value never stops another
transport.

`service_id` must be in `producerServices` of the activity-records chart. Build the
transport before `start()` and `await transport.close()` after `stop()`.

How the relay treats each answer, the same as the Node README "Delivery" table:

| Answer | Reason and `last_error` | What the relay does |
| --- | --- | --- |
| 2xx, no `errors`, `accepted: true`, `eventCount` equal | none | Deletes the rows |
| 2xx, `errors` all `BAD_USER_INPUT` or `GRAPHQL_VALIDATION_FAILED`, no `data` | `rejected`, `graphql_bad_user_input` | Sends the rows one by one; refused rows back off |
| 2xx, `EVENTS_REJECTED` as the only error, with ids that all name sent events | `rejected`, `graphql_events_rejected` | Deletes the rows that are not listed, backs off the listed ones |
| 2xx, `EVENTS_REJECTED` without ids, or with an id that was not sent | `invalid_response`, `invalid_response` or `event_ids_mismatch` | Backs off the whole batch |
| 2xx, `FORBIDDEN`, `SERVICE_UNAVAILABLE` or `INTERNAL_SERVER_ERROR` | `unavailable`, `graphql_forbidden`, `graphql_service_unavailable` or `graphql_internal_server_error` | Backs off the whole batch |
| 2xx, any other `errors` or more than one error, no confirmation, `accepted: false`, another `eventCount`, an answer over 1 MiB, compressed or not JSON | `invalid_response`, `invalid_response`, `not_accepted` or `event_count_mismatch` | Backs off the whole batch |
| An event without `data` or `data.actor` | `rejected`, `invalid_event` | Sends nothing; the row backs off |
| 400, 413 | `rejected`, `http_400` or `http_413` | Sends the rows one by one; refused rows back off |
| Any other status (a redirect or a proxy's 403 too), network error | `unavailable`, `http_<status>` or the httpx error class, such as `ConnectError` | Backs off the whole batch |
| No answer within the request timeout, or an httpx timeout such as `ConnectTimeout` | `timeout`, `timeout` or the httpx class | Backs off the batch and ends the round; untried rows wait 5 seconds without counting an attempt |

When one of the single-row requests fails for a reason other than `rejected`, that
row backs off and the rest of the round waits 5 seconds without counting an attempt.
Retrying is safe, because activity-records skips events it already stores.

`publishers.logging_publisher.LoggingPublisher` only logs events and deletes the rows
without delivering them: local testing, never production.

## FastAPI
Create the transport and runtime in the FastAPI lifespan, and start and stop them there:

```python
from contextlib import asynccontextmanager

from fastapi import FastAPI
from unique_toolkit.experimental.resources.activity_records import ActivityRecordsOutbox
from unique_toolkit.experimental.resources.activity_records.publishers.graphql_transport import (
    GraphqlTransport,
)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # A closed transport cannot send again, so each start gets a new one.
    transport = GraphqlTransport(service_id="my-service")
    runtime = ActivityRecordsOutbox(transport=transport)
    app.state.activity_records = runtime
    await runtime.start()
    try:
        yield
    finally:
        await runtime.stop()
        await transport.close()

app = FastAPI(lifespan=lifespan)
```

Use `app.state.activity_records.is_ready()` for the service readiness probe. It answers false until
the relay's schema check passes, then stays true, also while the database is down
(the relay keeps polling and logs the errors). The check re-runs every 10 seconds,
like Node. An error during the check is logged once per outage as an
unreachable database, and only a real column mismatch is logged as a missing table.

## Enqueue an event
```python
from unique_toolkit.experimental.resources.activity_records import (
    ActivityActor,
    ActivityCloudEvent,
    ActivityEventData,
    enqueue,
)

event = ActivityCloudEvent(
    source="web-search",
    type="web-search.tool.called",
    data=ActivityEventData(
        actor=ActivityActor(id="user-1", type="user"),
        company_id="company-1",
    ),
)
enqueue(event)
```

The constructor rejects metadata over its length limit (identifier 128, ip 64,
text 256 UTF-16 units). `ActivityCloudEvent.build(source=..., type=..., data={...})`
shortens such values instead, so a long name never drops the record. It counts
the event as `truncated`, lists the fields in `event.truncated_fields` and logs a
warning with the event type, the source and the field paths (never the values).
The paths are wire paths like Node's, for example `actor.id`, `agent.id` and `targetName`.
Producers should build events with `build`.

`enqueue` is synchronous for the caller and never raises. Call it from the
event-loop thread. Preparing an event (validation, sizing, truncation) is CPU bound
and runs synchronously on the event loop, like Node's. It is best effort:
the prepared insert runs in a background task, and normal shutdown drains
pending inserts for up to 10 seconds. Delivery is at least once. The insert
does not wait for the relay's table check; a missing or mismatched table fails
the insert and counts a record failure. It waits at most 5 seconds for the
database pool to exist. Waiting for a free connection is bounded by the 40 second
insert timeout. `enqueue` skips the insert when a fresh or cached flag read says
off. After a failed flag read (including the 5 second timeout) a company is not
asked again for 15 seconds and its events are inserted; the relay checks the
flag again before delivery and defers when it is unknown. A stale or fallback answer
starts the same pause. At most 1000 inserts wait at once; further events are dropped
and counted in `record_failures`.

Events are lost, and counted in `record_failures`, when the insert fails. A refused
connection loses the event at once. The 5 seconds cover only the wait for the
database pool. An insert on a frozen database fails after at most 40 seconds (10
seconds to connect and 30 seconds per command; the insert call is limited to 40
seconds). Events are also lost when the process exits before the background
insert runs (not counted). An `enqueue` call while no outbox is running (before
`start()`, or while `stop()` runs) logs "no Activity Records outbox is running" and
counts in `record_failures` once an outbox has run in the process.

When the flag is off at `enqueue`, the insert is skipped without a metric or a log,
like Node's best effort write. The 15 second pause on flag reads starts when the
5 second wait expires, the flag client raises, or it answers stale or fallback. The
default flag client never raises: when a request fails or exceeds its own 2 second
timeout (1 second to connect) it returns a fallback or stale answer, which
the write path treats as unknown and inserts the event.

## criticalData size limit
An event's `data` may not exceed `ACTIVITY_RECORDS_MAX_DATA_SIZE_BYTES` (1 MiB by
default). When it does, `criticalData` is cut to fit: strings are shortened, keys
and array items can be dropped, and `criticalData.truncated` is set to true. The
event is counted as `truncated`. A value nested deeper than 200 levels is cut the same
way: the part below that depth becomes null and `criticalData.truncated` marks it too.

## Kill switch
When the relay reads a company's flag as off from the remote, it deletes that
company's queued rows without publishing them and counts them in
`unique_activity_event_outbox_discarded_total`. This also hits events recorded while
the flag was on. The configuration backend answers false for a flag key it does not
know, so a flag key that does not exist reads as off and deletes every queued event
of every company. Roll out in this order: release the code that reads the flag,
create the flag, and only then enable it. To retire the flag, remove the flag check
from the service first and the key from the registry afterwards.

## Personal data in the outbox
The `payload` column holds the full event, including `criticalData` (for web search
the user prompt and the tool arguments). It is a second store of personal data and
is not covered by the data redaction job. A healthy outbox holds seconds of it. A
stuck row stays until it is delivered. Company deletion does not purge outbox rows.

## Rolling back
A rollback never removes the table. Queued rows stay, and nothing delivers them
while the service runs without this library. Wait for
`unique_activity_event_outbox_pending_rows` to reach 0 before rolling back.

## Settings
`ACTIVITY_RECORDS_MAX_DATA_SIZE_BYTES` and `ACTIVITY_RECORDS_MAX_BATCH_SIZE_BYTES`
are read by the activity-records intake too. If you override either, override it on
both sides. A missing value uses the default and a numeric string is accepted. A
value that is not a number, or a batch size too small for the data size, makes
`start()` raise before anything is created, like Node's assert at construction.

The relay's timings are fixed, like Node's. It claims up to 100 rows under a 90
second lease and starts no send after 35 seconds, so the last one ends and settles
inside the lease. It polls every second when idle
and waits 5 seconds for a flag answer and 45 seconds for the transport. Rows whose flag
cannot be read are deferred by 15 to 30 seconds (30 seconds with 50 to 100 percent
jitter), and that company is not asked again for 15 seconds. Gauges refresh every 15
seconds and keep their last value if a refresh fails. The relay claims again at once
only after settling a full batch; a round that only deferred rows waits the idle
poll. On shutdown the relay stops and hands its rows back, then pending inserts get
10 seconds, then the pool closes (terminated after 5 seconds if the database does
not answer).

## Alerts
The Helm library chart `charts/activity-events-client` ships the alerts for the
outbox metrics. A service that uses this library includes that chart and sets
`activityEventsClient.metricName` to the `metric_name` used in code (default
`unique_activity_events_total`). Keep `tableAlerts` true on exactly one deployable
per outbox table. The backoff cap alert is critical. Do not write alerts on these
metrics by hand in `prometheus.additionalAlerts`, because the chart already renders
them and a copy fires twice. Add the chart directory to the service's CI path
filters and sparse checkout. The alerts group publish failures by `reason`, as for
Node services, and their runbooks are in the Node library's README.

To find why rows do not deliver, group them by their `lastError` code:

```sql
SELECT "lastError", count(*), min("createdAt"), max("attempts") FROM "ActivityEventOutbox" GROUP BY 1;
```

`unavailable` with `lastError` `graphql_forbidden` almost always means the
transport's `service_id` is missing from `producerServices` in the activity-records
chart. Add it there or fix the `service_id`. The rows deliver on their next retry,
at most 15 minutes later, so do not delete them.

## Readiness and migration
Run the migration as a Helm pre-install and pre-upgrade hook so there is no deploy
order problem. Extra columns are allowed, so a rollback onto a newer migration keeps
working. Until the schema check passes the relay does not run and `is_ready()` is
false.

## Metrics
- `unique_activity_events_total{outcome,source,actorType,eventType}`
- `unique_activity_event_outbox_record_failures_total`
- `unique_activity_event_outbox_publish_failures_total{reason}`
- `unique_activity_event_outbox_backoff_max_reached_total`
- `unique_activity_event_outbox_discarded_total`
- `unique_activity_event_outbox_invalid_events_total`
- `unique_activity_event_outbox_flag_check_failures_total`
- `unique_activity_event_outbox_pending_rows`
- `unique_activity_event_outbox_oldest_pending_age_seconds`
- `unique_activity_event_outbox_rows_at_max_backoff`

The metrics use the toolkit's private registry. The host must serve
`unique_toolkit.monitoring.get_metrics()` on the `/metrics` path that Prometheus
scrapes. The three gauges (`pending_rows`, `oldest_pending_age_seconds`, `rows_at_max_backoff`)
are table-wide, so every worker reports the same value; in multiprocess mode they use
`livemax` to keep one series.

`publish_failures_total{reason}` counts the sends that activity-records did not
confirm. It has the four reasons of the Node client, and each starts at 0:

- `timeout`: no answer within the request timeout or the relay's 45 second limit.
- `rejected`: activity-records refused events for what they contain
  (`graphql_bad_user_input`, `graphql_events_rejected`, `http_400`, `http_413`), or
  an event could not be put into a request (`invalid_event`). A partial answer
  counts once here.
- `unavailable`: activity-records could not be reached, failed, or refused this
  caller (network error, 5xx, any status the table does not name, `FORBIDDEN`), or
  the transport raised.
- `invalid_response`: the answer broke the contract: no confirmation, an error code
  it does not define, or ids that were not sent.

A send that fails while the relay is stopping is neither counted nor backed off,
because `stop()` hands the rows back. Only a `rejected` batch is retried row by row,
so a refusing intake gets one request per row.

## Operations
The outbox table belongs to the producer's database. There is no TTL or cleanup
job. A row activity-records keeps refusing retries forever, with a 15 minute cap,
and needs manual deletion. Every retry delay is jittered to 50 to 100 percent, so a
retry at the cap comes after 7.5 to 15 minutes.

## Differences from the Node library
- A stale "on" flag is treated as on.
- The flag client has no cache bypass argument. Node deletes after an uncached read; here
  a cached off only defers, and a delete needs an off from the remote read.
- Node answers an unknown flag with a rejection. The Python flag client returns a fallback
  or stale answer instead, and the relay treats both as unknown. The write path starts its
  15 second pause on such an answer too, as on an error or the 5 second timeout.
- The write path has no 5 second cache of its own; it reads through the flag client's
  cache on every insert, except for 15 seconds after a failed, stale or fallback read,
  when it skips the read and inserts.
- The pool has a 30 second command timeout and a 10 second connect timeout, and an insert
  task is limited to 40 seconds. Node has none of these.
- `stop()` terminates a pool that does not close within 5 seconds, and cancels the running
  round after 5 seconds where Node only stops waiting for it.
- `start()` returns before the first schema check, so `is_ready()` is false right after
  it; Node awaits the first check.
- A failed schema check is logged once per outage as an unreachable database and never as
  a mismatch; Node warns on every failed check.
- The write path awaits a flag read of up to 5 seconds in the background insert task
  before inserting; Node decides synchronously from its own cache, records on unknown and
  refreshes in the background.
- `sslmode=verify` in `DATABASE_URL` is translated to asyncpg's `verify-full`.
- The migration connection has a 60 second command timeout, so a held advisory lock or a
  stuck DDL statement fails the Helm hook instead of waiting forever. Node has none.
- `prepare_rows` rejects a company id that sanitization would change and an event of
  another company; Node sanitizes and does not compare.
- The relay stops waiting for a send after 45 seconds and counts it as `timeout`; Node
  has no such limit. `GraphqlTransport` always ends its request before that.
- `GraphqlTransport` raises at construction when `ACTIVITY_RECORDS_API_URL` is missing or empty.
  Node logs a warning and records nothing, so Python callers check the URL before
  building the outbox.
- `LoggingPublisher` does not map exceptions to a `Failed` delivery; if it raised, the
  relay would count the send as `unavailable`.
- For a network error or an httpx timeout, `last_error` is the httpx error class, such
  as `ConnectError` (`unavailable`) or `ConnectTimeout` (`timeout`); Node writes
  `TypeError:<code>`, such as `TypeError:ECONNREFUSED`. A redirect fails as
  `unavailable` with `http_<status>`; Node's fetch fails it as a `TypeError`.
- The relay builds its own flag client when none is injected (see Configuration); Node's
  relay and write path share the host's `isEnabled`.
- There is no `record_in_transaction`.
- The relay's schema check uses the same strict keys as zod, but parses the event id and
  time more leniently: an id without hyphens or a time with a numeric offset such as
  `+00:00` still passes.
- The JSON nesting depth limit is 200 (Node: 500).
- Numbers are sized as Postgres jsonb prints them, because Python reads payloads back with
  `json.loads`: a float with an exponent, such as `1e300`, comes back as a long integer.
  Node does not need this.
- `ActivityCloudEvent.truncated_fields` and the truncation warning use wire paths like
  Node (`actor.id`, `targetName`).
