# Sentinel — Distributed Security Event Platform

[![CI](https://github.com/6sLOGAN78/Sentinel/actions/workflows/ci.yml/badge.svg)](https://github.com/6sLOGAN78/Sentinel/actions/workflows/ci.yml)

Sentinel is a distributed security-event platform for authenticated ingestion,
durable Kafka delivery, ClickHouse storage, investigation, and alerting. The
current stack accepts scoped event batches, evaluates four deterministic
event-time rules, persists detections and workflow rows, and serves tenant-scoped
event lookups. Delivery is at-least-once with immediate visible deduplication.
The React dashboard supports JWT sign-in, alert investigation and triage, and
live alert delivery over SSE. The [benchmark reports](benchmarks/README.md)
record measured throughput and the tested bottlenecks.

![Sentinel Overview showing event volume, open alerts, severity, and rule breakdown for the demo tenant](docs/images/dashboard-overview.png)

[Quickstart](#reviewer-quickstart) · [Dashboard](#analyst-dashboard) · [Repository map](#repository-map) · [Documentation](#documentation)

## Analyst dashboard

Sign in with a short-lived development token to investigate a tenant’s alerts, search its underlying events, and read its active detection rules. Operator administrators also get the System page with service health and pipeline metrics.

<table>
  <tr>
    <td width="50%"><a href="docs/images/dashboard-alerts.png"><img src="docs/images/dashboard-alerts.png" alt="Alerts with severity, workflow status, rule and time filters"></a><br><sub><b>Alerts.</b> Filter detections and follow the live stream.</sub></td>
    <td width="50%"><a href="docs/images/dashboard-alert-detail.png"><img src="docs/images/dashboard-alert-detail.png" alt="Alert detail with workflow status, the acknowledge action, and recorded detection JSON"></a><br><sub><b>Alert detail.</b> Inspect the rule and evidence, then acknowledge or resolve the alert.</sub></td>
  </tr>
  <tr>
    <td><a href="docs/images/dashboard-events.png"><img src="docs/images/dashboard-events.png" alt="Events table with event type, IP address, time and outcome filters"></a><br><sub><b>Events.</b> Search tenant events and open their canonical JSON.</sub></td>
    <td><a href="docs/images/dashboard-rules.png"><img src="docs/images/dashboard-rules.png" alt="Active detection rules showing thresholds, windows, cooldowns and severity"></a><br><sub><b>Rules.</b> Review the active startup configuration.</sub></td>
  </tr>
  <tr>
    <td><a href="docs/images/dashboard-system.png"><img src="docs/images/dashboard-system.png" alt="Operator System page showing the readiness of the five services and pipeline metrics"></a><br><sub><b>System.</b> Check service readiness, throughput, and consumer lag.</sub></td>
    <td align="center"><a href="docs/images/dashboard-mobile.png"><img src="docs/images/dashboard-mobile.png" alt="Overview at a narrow mobile viewport with stacked alert and event metrics" width="220"></a><br><sub><b>Mobile.</b> Review the same tenant summary on a narrow screen.</sub></td>
  </tr>
</table>

**Screenshot note:** the images above were captured before the dark console redesign and still show the earlier warm theme. They show the local Compose stack with synthetic events and detections, and will be regenerated from a running stack. See the [dashboard guide](web/README.md) for sign-in, routes, and local testing.

### Design

The dashboard is a dark observability console for analysts and operators. It uses a near-black canvas, a violet primary, white ink, hairline borders, and 4 to 6 px corners, so severity and status colours carry the meaning. The palette and component rules follow [Datadog's DESIGN.md](https://www.shadcn.io/design/datadog) from shadcn.io, adapted for Sentinel. Headings and body text use Inter, which stands in for Datadog's proprietary face. All tokens are CSS variables in [`web/src/styles.css`](web/src/styles.css).

## Reviewer quickstart

From a clean checkout with Docker running, use a unique lowercase run ID:

```sh
bash scripts/demo.sh --run reviewer-01
```

The [demo guide](docs/demo.md) describes the nine assertions, development
credentials, Grafana sign-in and automatic teardown.
The dashboard is at `http://127.0.0.1:38088` during the run. For an existing
Compose development stack, follow the start-up procedure below.

## Prerequisites

- Linux amd64, Docker Engine with Buildx and Compose v2, GNU Make, Git and curl.
- Go `1.26.11`, Node `22.23.5` (dashboard builder), Python `3.13` and uv `0.9.18`.
- Kind `v0.33.0` and kubectl `v1.37.2` from `make k8s-tools`.
- The kind run requires at least 10 GiB free in both the checkout and Docker
  filesystems and 3 GiB available memory. The isolated demo and
  `make bench` require 15 GiB free and 6 GiB available memory. Run
  `bash scripts/check-resources.sh` (use `MIN_FREE_GIB=15 MIN_MEM_GIB=6`
  for the demo) before allocating a new stack.
- Scan tools use govulncheck `v1.10.0`, pip-audit `2.10.1` and Trivy
  `0.76.2`; the scan runner provisions the pinned versions.

### Runtime and build images

Local Sentinel images are built from the checkout. The upstream inventory
covers the Compose, Kustomize and Dockerfile inputs. Tool checksums and the
pin review are recorded in [pin evidence](.planning/phases/06-kubernetes-hardening-docs/06-PIN-EVIDENCE.md).

| Image and release | SHA-256 digest |
| --- | --- |
| `apache/kafka:4.3.1` | `sha256:77e3df9054047a88b520d0cc46e16696d3b22022e1d580aeccd2632df6532837` |
| `clickhouse/clickhouse-server:26.3.47.6` | `sha256:55a55347b1b959ae51d40373901e81aa671d7fc9e6d05d0603d1e0ad3ac22c6d` |
| `gcr.io/distroless/static:nonroot` | `sha256:8ce6dd87e9823c5b48dcfb2c8604714ccb351ce59607327bcc4957448da279b5` |
| `golang:1.26.11` | `sha256:4165ee6bf3b7811fd7b40373290405c83d0167dcb87ee5f29c427cdcef45ff8f` |
| `grafana/grafana:13.2.5` | `sha256:9f7aa1e1e3246aade5792d35a738049f7f32f89cd51d1956cf426a4e86268a84` |
| `jaegertracing/jaeger:2.22.0` | `sha256:836b967b5abcf1f7758066aa6b348619267a2f1459f72d472840570f9bd88a17` |
| `kindest/node:v1.37.0` | `sha256:a1ed56cfb0e7b93589bdf97c8cd566405a265939e3620fc4f5de89adff580ae5` |
| `nginx:1.30.7-alpine` | `sha256:caf4e1e032a20f9c3c5e28fc7f25ffd768ad8677b4975c54193075997b3a97e3` |
| `node:22.23.5-alpine` | `sha256:1314fb30ec37592d5845e5a160d522c0e680972aa534549940b8d73bde88481a` |
| `postgres:18.6` | `sha256:74935e72241653ca55e0414067e6d8763aceb8a810eb51b452253ec3dcfc4336` |
| `prom/prometheus:v3.15.1` | `sha256:fa3302279710be2f21a8301ec17a8b4f2301fd829bd113839b3b6b02b6f191a2` |
| `redis:8.10.2` | `sha256:2c2dff791878316e3b083188be0d578423b24813cdda5de0e80ea4f7b3e6bfd6` |

## Local quickstart

Create the untracked root environment file before the first start:

```sh
(umask 077 && cp .env.example .env)
```

Replace the `change-me-local` values with local-only passwords. Keep
`SENTINEL_POSTGRES_PASSWORD` equal to `SENTINEL_DATABASE.PASSWORD`, and keep
`SENTINEL_CLICKHOUSE_PASSWORD` equal to `SENTINEL_CLICKHOUSE.PASSWORD`; the
plain names configure Compose while the dotted names support host-run tools.
Never commit `.env`.

Existing deployments must first follow the
[stopped-writer reservation rollout](docs/operations.md#reservation-protocol-rollout).
Do not mix old and new writer protocols or reconnect unresolved old native writes.

```sh
make dev-up
scripts/check-stack.sh
```

`make dev-up` is ordered and idempotent: it waits for Kafka, ClickHouse,
PostgreSQL, and Redis; creates the declared topics; applies PostgreSQL and
ClickHouse migrations; then builds and waits for `ingest`, `detector`,
`event-writer`, `alert-writer`, and `query-api`. Detector rules are mounted
read-only from `config/rules.yaml`. Repeating startup preserves existing volumes and reapplies the current
ClickHouse TTL and Kafka topic retention policies. `EVENTS_RETENTION_MS`,
`ALERTS_RETENTION_MS`, and `DLQ_RETENTION_MS` in `.env` (or overriding shell
environment values) apply to existing topics on every `make dev-up`.
Reducing retention can permanently delete data already eligible under the new
policy, so choose these values deliberately. `scripts/check-stack.sh` checks
the same effective Compose values, including environment precedence.

Existing topic partition counts are never changed by startup. Changing
`EVENTS_PARTITIONS` or `ALERTS_PARTITIONS` leaves the current layout in place
and makes stack acceptance report the mismatch; a fresh layout requires a
separately authorized destructive reset (`make reset CONFIRM=1`).

Migrations can also be rerun independently, including after changing
`SENTINEL_CLICKHOUSE_EVENTS_TTL_DAYS` in `.env`:

```sh
make migrate
```

See [event storage operations](docs/event-storage.md) for retention and
at-least-once recovery details.

## Provision a local producer key

`keyctl ensure` creates or reuses a scoped credential and writes it to a
private, ignored file. It reads the PostgreSQL password through the environment,
not a command-line argument:

```sh
cd backend
PGHOST=127.0.0.1 \
PGPORT=15432 \
PGUSER=sentinel \
PGPASSWORD="$(grep -E '^SENTINEL_POSTGRES_PASSWORD=' ../.env | tail -n 1 | cut -d= -f2-)" \
PGDATABASE=sentinel \
PGSSLMODE=disable \
go run ./tools/keyctl ensure \
  --tenant demo \
  --scopes events:read,events:write \
  --name local-generator \
  --out ../.local/keys/demo.key
cd ..
```

The key file is mode `0600` under a mode `0700` directory. Do not print, pass
on the command line, or commit its contents. Generator usage is documented in
[generator/README.md](generator/README.md).

## Seed and verify the complete path

```sh
make seed
```

This command runs `make dev-up` once, privately ensures `demo` and `demo2`
credentials, and sends 1,000 deterministic benign events in batches of 100.
It exits zero only after all 1,000 IDs from that specific run are visible in a
tenant-filtered ClickHouse `uniqExact` check, three authenticated API lookups
succeed, and the same event queried with the other tenant's key returns 404.
The storage wait is capped at 60 seconds; missing manifests, rejected events,
shortfalls, malformed responses, and command failures return nonzero.

Local credential files and the send manifest live under ignored `.local/`
paths with private permissions. Revocation can take up to the ingest key-cache
TTL of 30 seconds. Redis-backed rate limiting fails closed by default, so a
Redis outage rejects ingest instead of bypassing quota unless local config
explicitly selects the audited fail-open mode.

For exact malicious, benign, boundary and lateness expectations, follow the
[preserved-state demo](docs/demo.md#appendix--preserved-state-acceptance-history). With other producers paused, it runs
`make seed` then two bounded `make seed-scenarios` commands on the same topics,
groups and volumes. Each normal scenario run expects eight current alerts,
preserves prior rows/workflows, and requires zero new late drops. Historical
seed traffic itself is not claimed to produce zero late drops.

## Endpoints and readiness

Every published port binds to `127.0.0.1` only.

| Service | Host endpoint |
| --- | --- |
| Ingest API | `http://127.0.0.1:8080` |
| Query API | `http://127.0.0.1:8081` |
| Ingest readiness | `http://127.0.0.1:9101/readyz` |
| Detector readiness / internal late counter | `http://127.0.0.1:9102/readyz` / `/metrics` |
| Event-writer readiness | `http://127.0.0.1:9103/readyz` |
| Alert-writer readiness | `http://127.0.0.1:9104/readyz` |
| Query readiness | `http://127.0.0.1:9105/readyz` |
| Kafka external listener | `127.0.0.1:29092` |
| PostgreSQL | `127.0.0.1:15432` |
| Redis | `127.0.0.1:16379` |
| ClickHouse HTTP / native | `127.0.0.1:18123` / `127.0.0.1:19000` |

Readiness is dependency-aware and returns HTTP 200 only when a service can do
useful work. Liveness remains process-local:

```sh
curl --fail --max-time 5 http://127.0.0.1:9101/healthz
curl --fail --max-time 5 http://127.0.0.1:9101/readyz
```

| Optional profile | Additional or replacement loopback host ports |
| --- | --- |
| Compose Vite dashboard | 5173 |
| Compose observability | Prometheus 19090, Grafana 13000, Jaeger 16686 |
| Compose isolated bench/demo | Ingest 38080–38081, query 38090–38091, PostgreSQL 35432, ClickHouse HTTP 38123, Prometheus 39090, Grafana 33000, Jaeger 36686, demo web 38088 |
| Kind | Automatically allocated loopback Kubernetes API. Services use private ClusterIP. See the web port-forward in the [Kubernetes guide](docs/kubernetes.md). |

For the Vite dashboard, run `npm ci && npm run dev` from `web/` and open
`http://127.0.0.1:5173`. Mint a short-lived development token using the
[operations runbook](docs/operations.md#mint-a-development-access-token), save it
to owner-only `.local/auth/analyst.jwt` with `umask 077`, and enter it in the
masked sign-in field. Use a private terminal with shell tracing disabled.

## API examples

Provision the producer key above. Use a private `event-batch.json` with the
[EventBatchRequest format](api/openapi.yaml). The headers below travel through
curl's standard input so the key and bearer stay out of process arguments.

```sh
printf 'header = "X-API-Key: %s"\n' "$(cat .local/keys/demo.key)" |
  curl --config - --fail-with-body --max-time 10 \
    -H 'Content-Type: application/json' --data-binary @event-batch.json \
    'http://127.0.0.1:8080/api/v1/events:batch'

query() {
  printf 'header = "Authorization: Bearer %s"\n' "$(cat .local/auth/analyst.jwt)" |
    curl --config - --fail-with-body --max-time 10 "$@"
}

query 'http://127.0.0.1:8081/api/v1/events?source_ip=192.0.2.10&limit=10'
query 'http://127.0.0.1:8081/api/v1/alerts?status=open&limit=10'
# Substitute an alert ID visible to this tenant and its current version.
query "http://127.0.0.1:8081/api/v1/alerts/${alert_id}"
query -X PATCH -H 'Content-Type: application/json' \
  --data '{"status":"acknowledged","version":1}' \
  "http://127.0.0.1:8081/api/v1/alerts/${alert_id}"
query --no-buffer -H 'Accept: text/event-stream' \
  'http://127.0.0.1:8081/api/v1/alerts/stream'
```

An ingest 202 confirms Kafka acknowledgement. Query availability follows the
writers. Triage requires an analyst or admin and a current workflow version.
The finite curl timeout closes a healthy SSE connection after the example window.
Use the [OpenAPI contract](api/openapi.yaml) for other filters and responses.

## Kubernetes quickstart

```sh
make k8s-tools
make k8s-check
make k8s-up RUN=reviewer-01
make k8s-smoke RUN=reviewer-01
make k8s-down RUN=reviewer-01
```

The [Kubernetes guide](docs/kubernetes.md) shows local access, image provenance,
resource settings and the three-broker base and single-broker kind profiles.

## Run a service from Go

The Compose application instance already owns its host ports. To debug one
service locally, stop only that application container, then run the binary with
the root environment file:

```sh
docker compose -f deployments/compose/docker-compose.yml --env-file .env stop ingest
make run SVC=ingest
```

`make run` forces public and operations listeners to `127.0.0.1` while
preserving `SENTINEL_ENV_FILE`. Valid service names are `ingest`, `detector`,
`event-writer`, `alert-writer`, and `query-api`.

## Stop and verify

```sh
make dev-down     # stops containers; named volumes are preserved
make test         # Go, web, and generator unit tests
make test-integ   # integration tests not owned by phase3/phase5 runners; Docker; 32m ceiling
bash scripts/check-phase5-tests.sh chaos  # Phase 5 families skipped by test-integ (also: scale)
make test-phase3  # each exact Phase 3 family (also skipped by test-integ); healthy dev stack required
make lint         # Go, web, and generator linters/type checks
make bench        # bounded synthetic benchmark in an isolated project
```

`make reset CONFIRM=1` is intentionally separate and destructive. Normal
startup and shutdown never delete volumes.

## Local security boundary

Compose and both Kubernetes profiles run in development mode with internal
plaintext. Published Compose ports and the kind API bind to loopback.
Production deployment requires production-mode settings, TLS at the edge,
PostgreSQL and Redis TLS, and deployment-specific secret and network controls.
Writes are at least once. Visible deduplication depends on the documented
storage and retention contract.

If startup fails, check resource floors and the occupied loopback ports first.
A 401 points to the private key or development token, a 403 to its scope or role,
and a 503 to readiness or dependency health. For a failing Kubernetes Job or
CrashLoop, follow the [operations runbook](docs/operations.md#kubernetes-runbook).

The [Phase 3 verification](.planning/phases/03-detection-alert-pipeline/03-VERIFICATION.md)
records the pipeline acceptance. The [Phase 5 hosted baseline](https://github.com/chocopie247/Sentinel/actions/runs/44805172683)
records the earlier green workflow. See the workflow at the release commit for
its Kubernetes, vulnerability scan and existing test results.

## Repository map

| Folder | What lives there |
| --- | --- |
| [`api/`](api/README.md) | OpenAPI contract for ingestion, investigation, triage, and streaming |
| [`backend/`](backend/README.md) | Go services, shared packages, migrations, and integration tests |
| [`web/`](web/README.md) | React dashboard and browser acceptance tests |
| [`generator/`](generator/README.md) | Deterministic synthetic event generator and client |
| [`config/`](config/README.md) | Versioned detector rules and defaults |
| [`deployments/`](deployments/README.md) | Compose, Kubernetes, container builds, and reverse proxy configuration |
| [`observability/`](observability/README.md) | Prometheus, Grafana, and Jaeger configuration |
| [`bench/`](bench/README.md) | Benchmark runner, collector, and reconciliation tooling |
| [`benchmarks/`](benchmarks/README.md) | Measured runs, results, and reproduction commands |
| [`scripts/`](scripts/README.md) | Demo, checks, seeders, and deployment helpers |
| [`security/`](security/README.md) | Scanner inventory and vulnerability exception policy data |
| [`testdata/`](testdata/README.md) | Versioned synthetic detection fixtures |
| [`docs/`](docs/README.md) | Architecture, operations, design decisions, and screenshots |
| [`.github/`](.github/workflows/README.md) | GitHub Actions entry point |
| [`.planning/`](.planning/README.md) | Roadmap, requirements, and phase verification records |

## Documentation

- [Architecture](docs/architecture.md)
- [Architecture decisions](docs/decisions/)
- [Event storage operations](docs/event-storage.md)
- [Detection and alert operations](docs/operations.md)
- [Kubernetes packaging](docs/kubernetes.md)
- [Reviewer demo and preserved-state walkthrough](docs/demo.md)
- [Threat model](docs/threat-model.md)
- [Benchmarks](benchmarks/README.md)
