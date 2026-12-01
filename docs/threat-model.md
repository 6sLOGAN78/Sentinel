# Detection and alert pipeline threat model

This document covers Sentinel's pipeline, analyst workflow and deployment
boundaries. Historical Phase 3 acceptance and the scoped
[reservation R2 review](../.planning/phases/03-detection-alert-pipeline/03-REVIEW-PRODUCTION-R2.md)
cover conforming reservation-protocol writers. See the
[architecture](architecture.md) for the current system.

## Assets and boundaries

Assets are acknowledged event history, deterministic detection evidence,
immutable cooldown decisions, source recovery metadata, analyst workflow state,
tenant separation and private producer credentials. The relevant boundaries are:

| Boundary | Required control |
| --- | --- |
| Producer → ingest | Verified scoped key, atomic bounded validation, server-owned tenant/receipt time, bounded quotas and all-ISR acknowledgement |
| Kafka event → detector | Strict decode/key check; ordered event-time state; bounded windows, evidence and source-prefix accounting |
| Kafka ownership → PG decisions | Current member/generation/token/config fence and ordered frontier; completed authoritative restore before work |
| PG decision → Kafka alert | Immutable allow/suppress and canonical bytes committed before publication; checkpoint only after complete effects |
| Kafka alert → PG reservation → CH/PG workflow | Canonical ID/key, committed permanent global immutable winner before CH, revalidated serialized effects, insert-only workflow and tenant parameters |
| Checkpoint/PG history → restored worker | Strict format 2, retained pin, pre-pin maximum/sealed floor, immutable decision-frontier and at-least PG fence |
| Private operator files/processes → acceptance | Private no-follow bounded input/output, purpose-specific child environment and current-run exact verification |
| CI selection → correctness claim | Separate exact nonempty runner per named family; propagate command failure; finite test/job budgets |

## Threats and verification

| Threat | Mitigation and evidence family |
| --- | --- |
| Forged tenant/key or ambiguous identity | API-key-derived tenant, canonical event/alert keys and length-prefixed `DedupeKey`; real ingest authorization, alert conflict and tenant-scope tests |
| Replay changes evidence or reopens resolved workflow | First-threshold frozen bytes, immutable allow/suppress lookup before current cursor, global winner/preflight and insert-only workflow creation; CooldownReplay/Crash, AlertWorkflowReplay and concurrent/partial-store tests |
| Stale owner writes or advances recovery | Kafka generation/member/assignment-token/config fencing, pending offset restoration, per-partition source ordering; actual moved-target ThirdReplica/CooldownOwners and callback tests |
| Lost allowed alert across PG/Kafka/CH failure | PG decision before allowed publication, all-ISR acknowledgement before checkpoint, CH+PG before writer commit; observed decision/publication/checkpoint crash cuts and outage/partial-storage tests |
| Divergent or older restored PG state silently starts fresh | Exact checkpoint decision row/fingerprint and fence at least its marker; legitimate PG-ahead replay allowed, behind/mismatch refuses with unchanged Kafka metadata; RestoreBehindCheckpoint/frontier tests |
| Concurrent/late remote writer replaces the global winner | Commit immutable canonical reservation before any CH insert; revalidate under a second per-ID lock; use saved bytes only; ReservationProtocol/Reservation/Ambiguity/Restart/NativeAckLoss evidence, scoped R2 clean, local gate results recorded |
| Uncertain PG commit or corrupted claim permits unsafe progress | Any reservation commit error prohibits this attempt's CH insert; replay resolves durable outcome; strict saved-payload/identity/fingerprint validation fails operationally, not as poison |
| Unbounded state, retries or hostile poison | Shared admission limits, finite owned-batch/effects deadlines, bounded buffers and DLQ framing, independent final commit allowance; StateBounds/Capacity and both worker Poison/aggregate-budget tests |
| Late or sealed history becomes new evidence after replay | Pre-pin maximum reproduces lateness; durable sealed floor excludes closed windows; equality/+1ms, arbitrary restart-cut and retained-history tests |
| New configuration reinterprets an old alert ID | Saved semantic manifest, changed-rule version checks, exact acknowledged drain, zero old members/sole new member, aligned persisted effective-from gates; ConfigRestart/WindowEnlargement/LedgerHandover tests |
| Production fault switch or information disclosure | Default hooks unconditional no-op/no environment reads; integration-only private finite controls, default go-list/binary guards; no public debug endpoint |
| Credential/raw failure data leaks | Environment/private-file keys; purpose-isolated children, fixed sanitized errors/stages, private manifests and bounded origin headers; script/private-protocol guards |
| Empty or failed tests reported green | Each named Phase 3 family invokes `go-test-nonempty.sh` separately; fake-Go subprocess tests reject every empty family and failing Go command even with a PASS line; Phase 2 groups remain required |
| Historical rows satisfy a new scenario | Original `run_start` receipt bound, captured current Kafka range, exact canonical bytes/store fields and independent full prior snapshots; CheckAlertsCurrentEventRange and preserved-run tests |

The listed families identify obligations and recorded evidence; their presence is
not an assertion that hosted CI passed. The
[local acceptance evidence](../.planning/phases/03-detection-alert-pipeline/03-ALERT-RESERVATION-EVIDENCE.md)
records the repaired full-suite pass, exact-family and affected-fixture results,
retained regressions and historical failures. Plan 14's summary consolidates
those results for parent review.
Reservations are the architectural repair for remote completion after a local
transaction ends, not a claim of server-side rollback. Native ACK-loss evidence
observes physical insertion before suppressing the response; a separate controlled
model exercises invisible deferred completion after PG transaction end and B's
attempt. Process-restart evidence observes a committed claim before any CH effect.
These proof classes are not interchangeable. Exact native pre-visibility delay is
unproved; independent whole-fix R2 closes CR-02-R1 through the durable admission
invariant rather than assumed remote abort. See the
[reservation evidence](../.planning/phases/03-detection-alert-pipeline/03-ALERT-RESERVATION-EVIDENCE.md).

## Residual limits and operator obligations

Source retention must cover active pins and downtime. Idle wall time does not
release pins; retention loss fails closed. State/resource limits are accounting
bounds rather than RSS/throughput guarantees. Operational decisions/cursors have
no automatic GC and can grow on disk. Permanent alert reservations also have no
expiry/lease/ownership transfer: ordinary UPDATE/DELETE is forbidden, and claim
retention is a correctness obligation. Intact PG durability, consistent recovery
and **all** active writers following this protocol are assumptions. Privileged
schema destruction/direct CH writes are outside that boundary. No alert
retention/compliance duration is invented.

The additive schema rollout requires drained/stopped old writers and explicit
reconciliation of old uncertain remote writes before new traffic. Process death
is not proof of remote completion. Mixed-protocol rolling deployment is unsafe;
unresolved outcomes must block rollout. The separately recorded
[rollout check](../.planning/phases/03-detection-alert-pipeline/03-RESERVATION-ROLLOUT-CHECK.md)
reconciles all 91 retained identities and proves migration preservation before
authorized new-protocol startup. Subsequent stack health and the separately
recorded full integration/operator passes provide distinct evidence.
See [operations](operations.md#reservation-protocol-rollout).

Changed-config rolling handover is unsupported. Live demos require quiescent
other producers, caught-up read-only snapshots and legal marker scheduling;
far-future or moving source state can cause bounded refusal. CH physical
duplicates and repeated canonical Kafka publication remain possible under
at-least-once delivery; immediate visible identity dedupe is the contract.

The local Docker stack has loopback-only publications but plaintext inside its
development network. Its local exceptions are not production TLS or secret
distribution. DLQ values can retain original event payloads and require the same
data handling as stored events. No public failure control, arbitrary SQL, user
executable rule DSL or untrusted-network deployment is introduced.

PG `seq` is allocation order, not commit order. Phase 4 must prove backfill across
late lower-sequence commits before claiming lossless SSE. JWT/session login,
complete query/triage APIs, UI, SSE, Kubernetes deployment and broad hardening are
later scope. This document does not certify those features, and contains no
unmeasured performance claim.

## Phase 4 triage and service security events

Only verified analyst/admin identities can advance open → acknowledged → resolved.
Tenant/ID/status/version CAS, version increment and the audit INSERT share one
PostgreSQL transaction. Skip, reopen, no-op and stale requests cannot add audit
rows. History reads are tenant scoped, version ordered and limited to two changes.
An audit-write failure rolls back the workflow change; five-second query and
independent one-second rollback deadlines bound the operation. A positive commit
returns PG metadata independently of ClickHouse detail availability. The browser
requires resolve confirmation and a fresh action after a conflict.

`auth.Audit` emits structured `security_audit` service events through the existing
request logger. Request ID is supplied by the request middleware; action, outcome
and reason use an allowlist. Actor/tenant/role come only from verified dashboard
identity, or verified producer key metadata after successful authentication. A
producer401 contains no asserted actor. Producer invalid/unavailable credentials,
scope/tenant denials, and authorized triage outcomes are covered. Credentials,
Authorization, request bodies, unverified claims and arbitrary error strings are
never passed to this logger. Actual child-process log capture in native Auth and
Triage tests checks submitted secrets/bodies are absent and fixed fields present.

Service logging is best effort: output loss or a configured level above INFO can
suppress these events. It is not a durable PostgreSQL receipt or a guarantee of
delivery to an external sink. Invalid producer requests are not persisted to PG.
Only successful triage transitions have the same-transaction durable PG audit.
Loss of a response after COMMIT does not undo that audit; retrying its old version
returns409 without adding a second row. Existing generic HTTP logs are distinct
from this security-event contract. This increment does not audit every endpoint
or certify production log retention, transport or access policy.

## Phase 5 platform-wide views (operator tenants)

`GET /api/v1/system` and `GET /api/v1/metrics/lag` return pipeline-wide data
with no tenant label: throughput, ingest outcomes, error ratios, DLQ rate,
consumer lag, latency and replica readiness. Gating them by role alone let an
admin (System) or analyst (lag) of any tenant observe other tenants' traffic
and backlog. [ADR 0014](decisions/0014-operator-tenant-allowlist.md) adds a
fail-closed operator allowlist, `SENTINEL_AUTH.OPERATOR_TENANTS`:

| Threat | Control | Verification |
| --- | --- | --- |
| Non-operator admin reads global System data | 403 "System status is limited to operator administrators."; audit `system_status`/`denied`/`operator_forbidden`; no Prometheus or probe traffic | `system_test.go`, OpenAPI runtime auth, phase4 tenant matrix |
| Non-operator analyst/admin reads global lag values | 200 with every row `unavailable`/`operator_only` and no value; Prometheus not queried | `lag_test.go`, OpenAPI runtime auth and drift, phase4 tenant matrix |
| Caller claims operator status | Membership uses only the verified token's tenant; headers, query strings and extra claims are ignored; malformed allowlist entries never match | `jwt_test.go`, matrix spoofing cases |
| Misconfigured allowlist widens access | Startup validation: at most 16 entries, tenant-slug format, no duplicates, no wildcard; empty or unset admits nobody | `config_test.go` |

The check order on System is 401, role 403, 400 for any query string, then
the operator 403. Residual limits: the allowlist is static config (changes
need a query-api restart), and operator status is per tenant, so every admin
of an operator tenant is a platform operator. The local stacks make `demo` the
only operator tenant; `demo2` is deliberately not one.
The isolated bench stack makes its run tenant `bench-<run>` the only operator
tenant; suffixed bench tenants are not.

## Phase 4 acceptance gates (T04-35, T04-36)

**T04-35, false green or dropped selector (high).** A broad regex, an empty
selection, a skipped job or a masked exit could report green without running a
family. Mitigation: `scripts/check-phase4-tests.sh` runs each exact family through
the nonempty helper and fails fast; CI runs eight independent family jobs plus the
browser job; `scripts/test_phase4_guards.py` (a required CI step) fails on
unknown/empty/failing groups, a changed selector union, relaxed budgets, a removed
`phase4` tag, and `if:`/`continue-on-error`/`|| true` bypasses, including fields
placed after separator comments. The guards use a fake `go`: they prove
orchestration, not native success.

**T04-36, unauthorized remote or local-state mutation (medium).** Pushing,
triggering hosted CI or staging user-modified files would exceed the approved
scope. Mitigation: local gates and scoped commits come first; publication and hosted
CI need a separate explicit approval, and user-dirty files are never staged.
Hosted results are not inferred from local checks.

## Deployment and supply-chain boundaries

| Crossing | STRIDE categories | Control and verification |
| --- | --- | --- |
| Local client to ingest, web or query | Spoofing, elevation of privilege, information disclosure | Scoped hashed producer keys and verified JWT identity, server-side roles and tenant isolation. The Phase 4 auth, tenant and triage suites exercise invalid credentials, foreign IDs and role enforcement. |
| Kafka or request data to processing and storage | Tampering, denial of service | Bounded JSON, record and batch sizes, Redis quotas, finite queues, timeouts and parameterized SQL. Poison records use a bounded, redacted DLQ record. Integration and overload suites exercise refusal, replay and load shedding. |
| Workflow mutation to audit and delivery | Repudiation, tampering | The authenticated actor and time are server controlled. Workflow mutation and its audit insert share a PostgreSQL transaction. Delivery and triage tests cover optimistic versions and durable cursors. |
| Kubernetes operator to workloads | Elevation of privilege, information disclosure, tampering | Restrict Kubernetes RBAC and protect the owned kubeconfig, Docker socket and private Secret inputs. Verify the context and workload identity. Static policy checks ensure private Services, workload resource/probe settings and out-of-band Secret references. |
| Registry, Actions and tool releases to builds | Tampering, spoofing | Pin image digests and full Action commit SHAs. Verify pinned tool checksums before install. Build owned images from the committed source. The dependency and owned-image gates fail on blocking findings or invalid scans. Upstream findings are advisory, and a failed upstream scan is an error. |
| Retention, worker outages and storage | Denial of service, tampering | Use bounded shutdown, retain replay pins and backups, and verify recovery before replacing anything. Kind and the single-instance datastores have no HA. See the [Kafka failure boundary](kubernetes.md#kafka-failure-boundary). |

### Spec security checklist and ASVS Level 1

Use [OWASP ASVS Level 1](https://owasp.org/projects/ASVS/) as a review baseline.

| Area | Implemented controls and remaining obligations |
| --- | --- |
| Authentication and sessions | Verified tenant from the scoped API key or JWT. Keys are stored hashed. Short-lived development JWTs travel in headers and remain in dashboard memory. A production issuer and edge TLS require separate provisioning. |
| Authorization | Server-side viewer reads, analyst triage and admin/operator restrictions, including the [operator tenant allowlist](decisions/0014-operator-tenant-allowlist.md). Key management is an operator CLI function. Tests cover cross-tenant IDs, missing scopes, viewer triage refusal and operator-tenant policy. |
| Validation and data access | Strict bounded parsing, parameterized SQL, bounded query deadlines, Redis rate limits and encoded UI text. Prefer the same-origin web proxy and preserve narrowly scoped origins. |
| Configuration and secrets | `.env.example` contains placeholders. Run credentials stay under owner-only `.local` paths, and Kubernetes Secrets are provisioned separately. Keep CI secrets and repository secret scanning governed through the hosting settings. |
| Communications and exposure | Development traffic uses local HTTP and internal plaintext. Datastores and telemetry stay on private Services or loopback. A production operator must enable production mode, TLS at the edge and for PostgreSQL and Redis, and enforce network isolation and RBAC. |
| Error and audit logging | Structured logs omit credentials, request bodies and sensitive query data. Producer authentication errors and role-sensitive workflow transitions are audited. Audit/log access and retention remain operator responsibilities. |
| Synthetic data | Demo and benchmark fixtures use documentation IP ranges `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` and fake identities. Keep real user data and credentials out of these runs and shared reports. |

The Kubernetes package installs no ingress-nginx controller. The scan workflow
uses the pinned Trivy CLI directly and excludes trivy-action. The
[scan decision](decisions/0016-vulnerability-gates.md) defines exception
scope and expiry, and the [operations runbook](operations.md#vulnerability-scans)
covers triage. Review these controls alongside live acceptance evidence before
releasing a specific revision.
