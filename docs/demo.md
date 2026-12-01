# Sentinel demo

From a clean checkout on a Linux Docker host, run:

```sh
uv sync --project generator --locked
bash scripts/demo.sh --run reviewer-01
```

Use a fresh run ID each time. The demo requires Docker Engine with Buildx,
Compose v2 with `!override` support, Go with the toolchain selected by
`backend/go.mod`, Bash, GNU `timeout`, uv and Python 3.13 for the locked
generator environment. The dashboard image builds Node and React inside
Docker. The checkout needs at least 15 GiB free on both its filesystem and
the Docker filesystem, plus 6 GiB of `MemAvailable`. Free regenerable local
caches if you are short on space.

The script owns the new `sentinel-bench-<run>` project. It provisions private
credentials, runs the migrations, checks every step and tears down the containers,
volumes and local images created by that run. The private bench environment and
key files are under `.local/bench/<run>/` during the run. JWTs are short-lived
and held in memory by the runner. During the run, sign in to Grafana at
`http://127.0.0.1:33000` as `admin` using the generated
`SENTINEL_GRAFANA_ADMIN_PASSWORD` from `.local/bench/<run>/env`.
For manual dashboard sign-in on the preserved development stack, use the
[development login procedure](operations.md#mint-a-development-access-token).
Keep private credentials and raw logs out of tickets,
commits and terminal captures.

| Loopback port | Service |
| --- | --- |
| 38088 | React dashboard and authenticated query API through nginx |
| 38080–38081 | Ingest replicas |
| 38090–38091 | Query API replicas |
| 35432 | PostgreSQL |
| 38123 | ClickHouse HTTP |
| 39090, 33000, 36686 | Prometheus, Grafana, Jaeger |

The isolated commands cover the scenarios in spec §17:

1. Start the bench stack, apply migrations and verify the complete service inventory, including all three detector replicas.
2. Serve the built React index at `http://127.0.0.1:38088` and verify the authenticated event and alert counts.
3. Submit 1,000 deterministic benign events and match their acknowledged IDs to ClickHouse and the paginated event API.
4. Submit the seeded authentication-failure and port-scan fixtures with event-time drain markers.
5. Receive matching alerts on a stream opened before the send, then check the rule, tenant and exact sample evidence in the detail response.
6. Confirm the viewer receives 403, acknowledge and resolve as an analyst, and verify stale-version rejection and the audit actor.
7. Stop one owned detector, observe a lag or assignment change, restart the same container and require zero lag across all six reported partitions.
8. Run the existing bounded overload scenario, reconcile its private report and query the dashboard's lag, ingest-rate and request-latency panels through the Grafana datasource API.
9. Read the measured [sustained-restart](../benchmarks/results/2026-11-20-sustained-restart.md) and [overload](../benchmarks/results/2026-11-20-overload.md) reports, with the delivery and threshold caveats in [ADR 0011](decisions/0011-benchmark-method.md) and [ADR 0013](decisions/0013-non-idempotent-bounded-producers.md).

Each successful step emits `PASS N/9`. The run has a 45-minute outer bound,
and failure or failed teardown returns a nonzero exit. The fresh overload report
stays under `.local/demo/<run>/results/`. Its workload has its own rate caps.
The committed [million-event report](../benchmarks/results/2026-11-20-sustained-restart.md)
covers a separate experiment whose detection publication percentiles include crash
replay. The fresh-clone acceptance criteria are in
[the Phase 6 validation plan](../.planning/phases/06-kubernetes-hardening-docs/06-VALIDATION.md).

## Appendix — preserved-state acceptance history

The original phase-specific commands below are retained to interpret earlier
preserved-stack evidence. The runnable demo above creates its own project.

Phase 3 local and hosted acceptance and final goal verification passed.
Scoped reservation R2 review is clean; existing installations must complete the
[stopped-writer rollout](operations.md#reservation-protocol-rollout) before these
commands. Earlier
actual preserved-stack, exact static/live and repeat results are recorded in
[Plan 13](../.planning/phases/03-detection-alert-pipeline/03-13-SUMMARY.md).
The later repaired full integration, exact-family matrix with affected-fixture
delta verification, seed and preserved-repeat results are recorded in the
[local acceptance evidence](../.planning/phases/03-detection-alert-pipeline/03-ALERT-RESERVATION-EVIDENCE.md).

Run from repository root using the prerequisites and private local `.env` setup
in [README](../README.md). Examples use synthetic documentation-range addresses
and pseudonymous principals. Pause other producers until every scenario's final
marker is acknowledged. Keep the same Kafka topics/groups and existing volumes.

## Legacy seed, then two exact live runs

```sh
make dev-up
scripts/check-stack.sh
make seed
timeout 16m make seed-scenarios \
  SCENARIO_OUTPUT="$PWD/.local/demo-first.json" \
  SCENARIO_PRESERVE="$PWD/.local/last-send.json"
timeout 16m make seed-scenarios \
  SCENARIO_OUTPUT="$PWD/.local/demo-second.json" \
  SCENARIO_PRESERVE="$PWD/.local/demo-first.json"
```

`make seed` keeps its 1,000-current-event contract, API spot checks and other-tenant
404 check. Each scenario command chooses fresh synthetic entities/event IDs,
expects eight exact alerts, and verifies Kafka key/value bytes, immediate-dedupe
CH content and PG immutable/list/workflow fields. It retains full prior event,
CH and workflow snapshots, including workflow seq and status. Historical rows
cannot satisfy current acknowledged event IDs: their `received_at` must be at or
after that run's original UTC-millisecond `run_start`.

Success requires `verified=true`, `prior_rows_preserved=true`, `drained=true`,
and `new_late_drops=0` in each private output. A nonzero exit or false flag is
failure. Acknowledged output is first written with false flags so a failed final
reconciliation does not become a success claim. Do not print full manifests or
keys. Files use private 0600 permissions, new private directories use 0700, and
symlink/oversized/ambiguous inputs refuse. Keys enter children through the
environment/private files, never argv.

The two normal late-counter baselines are captured after startup/legacy seed.
Legacy random historical seed can itself be late; zero delta applies to each
normal scenario run. A detector restart or counter reset during a run refuses
acceptance rather than hiding a changed baseline.

## What the scenarios mean

| Generator scenario | Predicate / expected behavior |
| --- | --- |
| `auth-brute-force` | Ten unique failures by tenant/source/principal cross AUTH's threshold |
| `port-scan` | Twenty exact distinct destination ports on one destination cross SCAN's threshold |
| `request-flood` | Three hundred unique requests by tenant/source cross FLOOD's threshold |
| `deny-spike` | Thirty deny decisions by tenant/source cross DENY's threshold |
| `benign` | Explicit negative fixture; no alert |
| `boundary` | Events straddling the tumbling edge stay separate; the qualifying window fires once |
| `lateness` | Watermark equality contributes; one millisecond older is dropped |
| `all` | Two eligible windows per rule, eight exact alerts, with benign traffic included |

The ordinary operator command uses `all`. The edge acceptance additionally uses
boundary/lateness expectations: ten exact alerts and exactly one intentional new
late drop. AUTH crossings at 299s and 301s are a different adjacent-window
cooldown case: only the first is visible under the 60s cooldown. Equality at the
next eligible time allows a fresh window. Suppressed windows remain frozen;
waiting for cooldown cannot make that same window retry.

## Why a live run may wait or refuse

The private read-only `detection-state` helper snapshots all six source-partition
ends and waits for compatible format-2 `processed_next` to catch up. An active
replay pin may remain behind. It distinguishes empty partitions explicitly and
derives processed maximum from `sealed_through + lateness`, not the pre-pin
maximum. A capped retained scan can reconstruct a clock but cannot fabricate
completed detector effects; missing/corrupt/trimmed metadata still refuses.

The live base is at least `max(now, every caught-up maximum + 1ms)`. Actual keyed
partition mapping is obtained before scheduling. Same-millisecond contributors
precede nonmatching `auth.success` markers on every required partition at the
shared latest relevant window end plus 30s. Each batch waits until ingest's
five-minute future-skew allowance permits it, with a two-second margin.
Wall-clock idleness itself never advances the detector watermark.

Snapshot/scan, schedule construction, legal waits and delivery share one original
15m deadline. Each actual batch retains the unchanged five-attempt/120s sender
wait allowance; the final 60s is reserved inside the original deadline for
reconciliation. Preflight rejects an impossible budget before injection. One
Make invocation has a 16m outer cap; the two-run acceptance has 32m. These are
ceilings, not promised demo latency. Moving producers, excessive prior future
time, source retention loss, process restarts and inconsistent PG/Kafka recovery
cause bounded refusal. Do not reset watermarks/groups or substitute an arbitrary
past anchor to force a pass.

## Exact acceptance and recovery commands

After the healthy stack prerequisite, the finite selectors are:

```sh
scripts/go-test-nonempty.sh './test/...' '^TestDetectionScenarios$' -tags=integration -timeout 16m -p 1
timeout 32m scripts/go-test-nonempty.sh './test/...' '^TestDetectionScenariosPreservedRepeat$' -tags=integration -timeout 32m -p 1
scripts/go-test-nonempty.sh './test/...' '^TestDetectorMidWindowRecovery$' -tags=integration -timeout 6m -p 1
scripts/go-test-nonempty.sh './test/...' '^TestDetectorThirdReplicaRebalance$' -tags=integration -timeout 6m -p 1
scripts/go-test-nonempty.sh './test/...' '^TestDetectorCrashBoundaries$' -tags=integration -timeout 6m -p 1
scripts/go-test-nonempty.sh './test/...' '^TestDetectorCooldownCrash$' -tags=integration -timeout 8m -p 1
```

The scenario parent runs isolated complete fixed canonical fixtures through
default binaries, then preserved live edges. Repeat runs the ordinary legacy
seed and both actual Make commands, preserving prior rows. Historical fixed
fixtures are isolated test data; they are never injected as a live preserved
group timebase. The private verifier caps event batches at 5,000 IDs/rows and
32 MiB and keeps the existing earliest received-row policy; it does not perform
an N+1 lookup per event or weaken full-row checks.

Recovery tests use private integration-only causal barriers and real Kafka/CH/PG.
They observe nine incorporated failures before killing the detector, restore
before the tenth, prove a seeded target's actual move to the third owner, and
cover publication/acknowledgement/checkpoint and PG-decision cuts. Resolved
workflow fields and complete canonical bytes must survive replay. An earlier
03-12 third-target timeout remains historically unexplained; later passing
repeats do not establish its cause.

Run the complete [operations regression gates](operations.md#regression-commands)
for final proof. Hosted CI remains pending; no benchmark, exactly-once claim,
security certification, dashboard or SSE result is implied by this demo.

## Dashboard through a real proxy (Phase 4 browser acceptance)

`scripts/check-phase4-browser.sh` proves the analyst dashboard end to end with a
real reverse proxy in front of two query replicas. It is an incremental slice
check, not whole-phase acceptance, a benchmark or an exactly-once claim.

What it does, in order (hard 10 minute budget, at least 4 GiB free disk):

1. Verifies Vitest collects only `web/src` (`vitest list --filesOnly src`) so the
   Playwright spec is never collected, and that unfiltered discovery still sees it.
2. Builds the dashboard and starts, additively, `query-api-b` (a second replica of
   the same image and config, no host port) and a pinned `nginx:1.30.7-alpine`
   proxy from `deployments/compose/phase4-acceptance.yml` and
   `deployments/proxy/phase4.conf`. Existing services, ports and volumes are not
   changed. A second proxy (`proxy-buffered`, profile `phase4-negative`) uses the
   same template with buffering switched on as a negative control.
3. Creates two fresh tenants and sends the `all` scenario (benign plus all four
   built-in threat families) and one HTML-injection event for each through the
   actual ingest -> Kafka -> detector -> writers path. It records expected and
   observed alert IDs; the eight expected detections per tenant must match
   PostgreSQL exactly. Delivery is at-least-once; nothing here claims otherwise.
4. Runs `npm run test:e2e` (Chromium via Playwright) against the proxy: first SSE
   frame within 5 seconds (and the buffering control missing that deadline),
   header/tenant/CORS handling, both tenants on all four pages, safe JSON, viewer
   403, stale 409, dialog focus, Back/Forward, 375/1440 px and 200% zoom reflow,
   reduced motion, loading/empty/error states, logout/expiry, and a reconnect
   test that stops both replicas, commits real detections while no stream exists
   and recovers the exact expected IDs through each replica in turn.
5. Scans the 0700/0600 artifact directory for the signing key and bearer tokens.

Run it against the default local stack with `bash scripts/check-phase4-browser.sh`.
Tokens are minted in memory from the private local key and never printed; traces,
video and automatic screenshots are off. To target another Compose project, set
`PHASE4_COMPOSE_CMD` (a full `docker compose -p ... -f ... -f
deployments/compose/phase4-acceptance.yml --env-file ...` prefix), plus
`PHASE4_INGEST_URL`, `PHASE4_PROXY_PORT` and `PHASE4_ARTIFACT_DIR` as needed.
Set `PHASE4_KEEP=1` to leave the added replica and proxies running. Known limits:
the proxy template relies on Docker's embedded DNS (`127.0.0.11`), the
replica-identity header `X-Phase4-Replica` exists only on this acceptance proxy,
and Consumer lag / System remain Phase 5.
