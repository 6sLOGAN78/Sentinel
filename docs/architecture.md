# Architecture

Sentinel runs five Go services, a React dashboard, and the stores and
telemetry below. The [benchmark reports](../benchmarks/README.md) record the
measured Compose runs and their limits. The
[reservation R2 review](../.planning/phases/03-detection-alert-pipeline/03-REVIEW-PRODUCTION-R2.md)
covers conforming reservation-protocol writers. The
[deployment guide](kubernetes.md) describes the Kubernetes validation flow.

## Running flow

```mermaid
flowchart LR
  subgraph Clients["Local clients"]
    G[Synthetic generator]
    B[Analyst browser]
  end
  subgraph Apps["Application network"]
    I[Ingest]
    UI[React via nginx]
    Q[Query API]
    D[Detector]
    W[Event writer]
    AW[Alert writer]
  end
  subgraph Data["Private stores"]
    E[(Kafka events)]
    A[(Kafka alerts)]
    R[(Redis quotas)]
    CH[(ClickHouse events and detections)]
    PG[(PostgreSQL keys, decisions, reservations, workflow and delivery)]
  end
  G -->|scoped key| I
  B -->|loopback HTTP| UI
  UI -->|JWT request and SSE| Q
  I --> R
  I -->|verify key| PG
  I --> E
  E --> W --> CH
  E --> D
  D -->|persist decision| PG
  D -->|publish allowed alert| A
  A --> AW
  AW -->|reserve and record workflow| PG
  AW -->|store immutable detection| CH
  Q -->|tenant-filtered reads| CH
  Q -->|workflow and durable delivery| PG
```

Ingest acknowledges after Kafka acknowledges the batch. Event-writer commits
its partition-contiguous source prefix after ClickHouse acknowledgement.
Detector commits recovery pins after durable decisions and allowed publication.
Alert-writer commits after both alert stores succeed. Each effect has its own
acknowledgement. Physical publications and inserts can repeat, and reads
deduplicate visible identities.

The five binaries live under `backend/cmd/`. Query API authenticates event
search, alert investigation and triage, and SSE. Compose lives in
`deployments/compose/`. The shared rules file lives in `config/rules.yaml`.

## Deployment boundaries

```mermaid
flowchart LR
  S[Clean checkout] --> B[Go and React multi-stage builds]
  B -->|SHA-tagged images| K[Owned kind node]
  C[Kustomize base or kind overlay] --> N
  P[Private run credential file] -->|separately provisioned Secret| N
  U[Local reviewer] -->|loopback port-forward| W
  subgraph N["Sentinel namespace, private Services"]
    W[Web and query API]
    J[Topic init and database migration Jobs]
    A[Five services and telemetry]
    D[(Kafka, PostgreSQL, ClickHouse, Redis)]
    J --> D
    A --> D
  end
  K --> N
```

Kustomize renders non-secret settings and mounted configuration. Bootstrap
Jobs provision topics and schemas before the runner accepts application
readiness. Both profiles use internal plaintext in local mode. Production
requires TLS at the edge and for PostgreSQL and Redis, plus deployment-specific
network and secret policy. The [Kubernetes guide](kubernetes.md#kafka-failure-boundary)
defines which failures the base Kafka topology can tolerate.

## Event-time rules and identity

All rules include tenant in grouping. The checked-in defaults are:

| Rule | Predicate and entity after tenant | Threshold / window / cooldown |
| --- | --- | --- |
| AUTH_BRUTE_FORCE | `auth.failure`; source IP + nonempty principal | 10 unique events / 300s / 60s |
| PORT_SCAN | `net.connection`; source + destination IP; destination port present | 20 distinct ports / 60s / 30s |
| REQUEST_FLOOD | `net.request`; source IP | 300 unique events / 60s / 30s |
| DENY_SPIKE | `policy.decision`, `action=deny`; source IP | 30 unique events / 120s / 60s |

Windows are epoch-aligned tumbling UTC-millisecond intervals `[start,end)`.
Traffic straddling a boundary is split even if all events occur within one
sliding-window duration. A partition watermark is its maximum valid event time
minus 30s. Equality is accepted; one millisecond older is late and increments
the unlabeled `sentinel_detection_late_events_total` counter. Windows seal when
their end is at or below the watermark. Valid nonmatching records can advance
time; poison records, idle polls and wall clock do not.

The first threshold crossing freezes canonical bytes: rule/version, severity,
summary, accepted unique `event_count`, window bounds, `created_at=window_end`,
and the first at most 20 unique event IDs in source partition order. SCAN's
predicate counts exact ports while evidence counts matching unique events.
Later hits do not change frozen evidence. Canonical alerts omit `detected_at`.

`contracts.DedupeKey` hashes length-prefixed tenant/rule/entity components and
window start. Rule version is excluded; display delimiters do not define the
hash. AUTH parsing preserves the entire principal suffix, including `|` and
Unicode. Input key is `tenant|source_ip`; alert key is `tenant|alert_id`.

## Durable cross-window cooldown

The selected behavior suppresses visible repeat alerts across nearby windows,
not just duplicate candidates inside one window. The immutable candidate includes
the crossing record's event time and real source position internally. Its decision
clock is `max(previous_candidate_time, trigger_occurred_at)`. Suppress below next
eligibility; allow equality. An allow advances eligibility by cooldown; suppression
does not. Neither clock rewinds. A suppressed window cannot retry at expiry.
Later eligible windows retain distinct normal alert IDs.

PostgreSQL operational tables contain decisions, entity/config-scoped cursors and
partition ownership/config fences. A bounded transaction locks the current fence,
validates Kafka generation/member/assignment token/config, and reads any immutable
old decision before consulting the current cursor. Matching old allow/suppress
replay returns its original bytes and outcome; divergent reconstruction or a missing
older decision fails closed. New decisions update cursor/frontier atomically.
No decision transaction spans Kafka publication.

Allow order is PG decision commit → publish stored bytes → all-ISR acknowledgement
→ Kafka checkpoint. Suppress order is PG commit → no alert publication → checkpoint.
Suppressed candidates have no Kafka alert, CH detection or workflow row. The ledger
is operational recovery metadata, separate from CH detection authority and PG
analyst workflow/list authority. It has no automatic GC; durable history can grow
beyond the active cooldown horizon.

## Checkpoints, fencing and bounds

The replay pin is the earliest first offset of every unexpired state, including
fired windows; without live state it equals processed-next. Format 2 couples that
pin to a bounded metadata object with the pre-pin maximum, durable sealed floor,
independent `processed_next`, semantic fingerprint/four versions, four
`rule_effective_from` gates, drained status, and explicit-none or immutable
`decision_frontier` (offset/rule ordinal/alert ID/fingerprint).

Replay seeds lateness from the maximum immediately before the pin and skips
windows already covered by the durable sealed floor. The floor advances only
after complete effects. Restore verifies the frontier's immutable PG decision
and a fence at least that far; PG may legitimately be ahead after a decision
commit crash. Missing/older/mismatched PG history, invalid or trimmed Kafka pins,
truncation and group-generation rollback refuse recovery. New assignment lifetimes
remain pending until complete authoritative offset/history/config validation;
retained cooperative state must preserve its existing token and window state.

Admission limits include 10,000 windows, 4,096 unique IDs/window, 100,000 prefix
entries, 64 MiB accounted state and 1,024 checkpoint bytes. Config accounts for
fetch/concurrency/producer/state against 256 MiB. These are accounting/admission
limits, not a process-RSS or throughput guarantee. Exhaustion stops before unsafe
mutation; it does not evict unexpired evidence. See [operations](operations.md)
and [rules/handover](rules.md) for retention and stopped-owner transitions.

## Alert storage and delivery

Before any CH insert, the writer commits a permanent global-ID reservation in
PG's separate `alert_reservations` operational table. It stores tenant, immutable
fingerprint, canonical payload bytes (1..1,048,576 bytes) and reservation time.
Ordinary UPDATE/DELETE are rejected. There is no expiry, lease, ownership transfer,
sequence, workflow foreign key or automatic GC. Reservation time is not commit
order. This is durable authority for allowed bytes, not a workflow/list row.

Under a per-ID advisory lock, the first transaction validates existing workflow
and reservation authority. With no reservation, one retained-CH preflight chooses
matching orphan bytes or the incoming payload; existing immutable content wins.
The writer inserts and re-reads the reservation, then requires an acknowledged
commit. Any uncertain commit forbids that attempt's CH effect. After releasing
the connection, a second transaction reacquires the lock under the same original
deadline and revalidates the saved claim. There is only one CH preflight per
attempt; the second phase reuses a first-phase result where applicable.

Only the reserved payload may reach CH. CH acknowledgement or matching retained
evidence precedes insert-only workflow creation and source-prefix acknowledgement.
CH failure/uncertainty leaves the permanent claim but no premature workflow/source
completion. Replay resolves commit uncertainty; a reservation alone is not an
acknowledged alert. Equal replay preserves status, assignee, version, seq and
timestamps. Differing tenant/immutable content is quarantined before conflicting
persistence; corrupt saved claims fail operationally rather than poisoning valid
input. Both stores require parameterized tenant/ID boundaries. CH detail/count
reads deduplicate immediately, without merges.

The reservation constrains a late remote effect to previously committed bytes;
it does not promise remote cancellation or exactly-once insertion. The invariant
requires intact PG durability and every active writer using this protocol. The
native ACK-loss proof observes an insert before dropping its result; delayed
pre-visibility completion is a separate controlled model, not an observed native
server pause. The scoped whole-fix R2 review is clean; local regressions and
preserved-stack reconciliation have recorded passing results. See the
[reservation evidence](../.planning/phases/03-detection-alert-pipeline/03-ALERT-RESERVATION-EVIDENCE.md)
and [stopped-writer rollout](operations.md#reservation-protocol-rollout).

PG stores denormalized list fields and immutable fingerprint alongside unique
`alert_id`, unique identity-allocated `seq`, status, assignee, optimistic version
and updated time. CH stores evidence. Allocation order can differ from commit
order. The PostgreSQL delivery projection serializes its own cursor in commit
order, supports finite tenant-scoped backfill, and supplies the authenticated SSE
stream. See [ADR 0008](decisions/0008-alert-list-source-and-conflicts.md) for
list authority and [ADR 0009](decisions/0009-gap-safe-alert-delivery.md) for
cursor and recovery semantics.

## Telemetry flow

```mermaid
flowchart LR
  subgraph Apps["Five services, ops ports 9101-9105"]
    I[ingest]
    D[detector]
    W[event-writer]
    AW[alert-writer]
    Q[query-api]
  end
  Apps -->|/metrics| P[(Prometheus)]
  P --> GF[Grafana dashboard]
  P -->|fixed PromQL| Q
  Q -->|/readyz probes| Apps
  Q -->|System and lag APIs| UI[Dashboard]
  I -->|traceparent in Kafka headers| D
  I -->|traceparent in Kafka headers| W
  D -->|traceparent in alert headers| AW
  Apps -->|OTLP/HTTP, sampled spans| J[(Jaeger)]
```

Each binary owns an injected Prometheus registry and serves it on its private
ops listener. Prometheus discovers Compose replicas through DNS and scrapes the private
Kubernetes operations Services in the kind profile. Grafana and query-api read Prometheus; query-api uses fixed queries for
`GET /api/v1/system` and `GET /api/v1/metrics/lag`, and probes `/readyz` itself
so readiness does not depend on Prometheus. Both are limited to operator tenants
([ADR 0014](decisions/0014-operator-tenant-allowlist.md)). Lag is
position-based: end offset minus the next durably processed offset, using the
detector's `processed_next`, not its replay pin.

Ingest makes the sampling decision at the edge
(`ParentBased(TraceIDRatioBased)`), starts a `publish` span and writes one
`traceparent` per batch into the Kafka headers. The detector continues sampled
traces with `detect` spans and forwards the context on alerts. Event-writer
(`store`) and alert-writer (`store_alert`) close the trace. No OTel global is
set. See [ADR 0010](decisions/0010-observability-and-tracing.md) and
[operations](operations.md#observability).

## Phase 4 acceptance layout

Phase 4 native acceptance is isolated from the legacy integration suite: the eight
`TestPhase4*` families sit in `backend/testphase4` behind the `phase4` build tag and
run through `scripts/check-phase4-tests.sh` (`make test-phase4`), each as its own
nonempty, time-bounded selector. The real-browser acceptance
(`scripts/check-phase4-browser.sh`) drives Chromium through a pinned nginx proxy
and two query replicas over the actual ingest, Kafka, detector, writer and
query path. CI mirrors both as independent jobs and runs the script guards.
Native, component, static and orchestration-model evidence are distinct; the guard
tests use a fake `go` and prove selection and exit propagation only.
