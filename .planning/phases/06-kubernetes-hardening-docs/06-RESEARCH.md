# Phase 6: Kubernetes, Hardening & Docs - Research

**Researched:** 2026-11-22
**Domain:** Kubernetes packaging (Kustomize, kind), Kafka KRaft on K8s, CI supply-chain scanning, demo automation, documentation
**Confidence:** MEDIUM-HIGH. Versions, digests, scanner results and repo facts were verified in this session. Some K8s runtime behaviour, such as security contexts on third-party images and startup convergence, is marked [ASSUMED] and must be proven by the one local kind run (D-05).

## Summary

Phase 6 adds no product capability. It packages five Go binaries, the dashboard and the infrastructure into Kustomize (`deployments/k8s/base` with 3 Kafka brokers, plus `overlays/kind` with 1 broker, not HA). It adds a CI kind deploy job and scanner jobs, an automated spec §17 demo, and brings the docs up to date. The repo already has most building blocks:
- one distroless Dockerfile;
- ops listeners with `/healthz` and `/readyz` on 9101-9105;
- an isolated, private-env Compose stack pattern (`bench/stack.py`);
- a proven SSE-safe nginx config (`deployments/proxy/phase4.conf`);
- a generator CLI with scenario flags;
- closed-text CI guard tests.

The main risks are not in the Kubernetes YAML. They are listed below.

1. **Historical origin billing lock; hosted proof route RESOLVED 2026-12-01.** Every job of the last three researched `main` runs on origin failed in 1-2 s with the annotation "The job was not started because your account is locked due to a billing issue." (run 44810602855, 2026-11-20) [VERIFIED: gh api check-runs annotations]. Authoritative CONTEXT permits the existing `ci` mirror `chocopie247/Sentinel`; plans06-10/06-12 require all actual final-SHA hosted jobs there. Origin billing is not a blanket hosted-CI blocker, and no hosted success is assumed.
2. **Every scanner fails on today's lockfiles and images** (run locally in this session, details in §Scanning):
   - govulncheck v1.10.0 reports 6 reachable vulns: Go stdlib go1.26.9 needs go1.26.11; brotli and klauspost/compress have fixes; 2 Echo v4.16.0 advisories have no fix.
   - `npm audit` reports 2 high: dev-only `undici` and `zod`, both with semver-compatible fixes.
   - pip-audit reports `certifi` 2026.7.22 (fix 2026.10.18).
   - Trivy reports `nginx:1.30.6-alpine` with 5 CRITICAL and 12 HIGH, all fixed in newer packages, and `redis:8.10.2` with 51 HIGH, 48 of them unfixed.
   - Trivy on the built Go binaries reports Echo v4.16.0 with 1 CRITICAL and 3 HIGH (fixed in 4.16.1; latest is v4.16.6) and stdlib x509 with 1 HIGH.
   The scanning plan therefore needs a remediation wave (bumps) before the gates are turned on, plus a dated allowlist for findings that have no fix.
3. **ingress-nginx is retired.** The project was archived in March 2026 with no further security fixes [CITED: kubernetes.io/blog/2025/11/11/ingress-nginx-retirement]. Do not pin it. Use the already-pinned `nginx` image as an in-cluster ClusterIP "web" gateway, reusing the phase4.conf SSE settings, and reach it with `kubectl port-forward`. Nothing gets a NodePort or LoadBalancer, which also makes DEP-02 trivially enforceable.
4. **`make dev-up`, `make seed` and `make seed-scenarios` are hard-wired to the protected `sentinel` Compose project** (`name: sentinel`, root `.env`, ports 8080/8081, `seed.py` constants). `scripts/demo.sh` therefore cannot call them as-is. It must build on the isolated `bench/stack.py` project (recommended) or parameterize the seed scripts.

**Primary recommendation:** Use a plain Kustomize base and a kind overlay. Kafka runs as a combined-role KRaft StatefulSet (`podManagementPolicy: Parallel`, headless Service with `publishNotReadyAddresses`, node ID from the `apps.kubernetes.io/pod-index` label via the downward API, static voters, `enableServiceLinks: false`). Migrations and topic creation run as Jobs. Secrets are created imperatively from a generated private file and never rendered by Kustomize. A Go policy checker (using the existing `go.yaml.in/yaml/v3`) validates `kubectl kustomize` output for both base and overlay. CI installs pinned `kind`/`kubectl` with sha256 checks (no new action), and one stdlib Python gate applies a single dated allowlist to govulncheck, npm audit, pip-audit and Trivy JSON.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

#### Kafka on Kubernetes
- **D-01:** Plain Kafka KRaft **StatefulSet** in Kustomize (no Strimzi, no operator, no new dependency). Same pinned Kafka image as Compose.
- **D-02:** **Base = 3 brokers**, topics with replication factor 3, `min.insync.replicas=2`; producers keep acks=all (all ISR) per ADR 0013. The K8s docs explain RF/min ISR, what survives one broker loss, and that there is no lossless promise on complete single-broker disk failure (spec §6.3).
- **D-03:** **kind overlay patches Kafka to 1 broker** (RF 1, min ISR 1), clearly labelled **not HA**, to fit local RAM. The overlay must not silently weaken the base: the 3-broker base must render and be validated (kustomize build + schema/policy checks) even though it is not run locally.

#### Local cluster and proof
- **D-04:** **kind** is the local cluster. Pinned `kind` and `kubectl` versions (and the `kindest/node` image by digest) are approved by this decision; install them locally as pinned user binaries (no system-wide changes, no package-manager upgrades of other tools).
- **D-05:** Proof is **both local and CI**: run the overlay on this machine once (subject to the read-only resource gate; RAM/disk are currently tight, so free regenerable caches first, never prune shared Docker data or touch the protected `sentinel` / `sentinel-p4-demo-*` stacks), AND add a **GitHub Actions kind job** that creates the cluster, builds/loads the images (`kind load`), runs `kubectl apply -k` on the overlay, waits for every Deployment/StatefulSet to become Ready via its probes, and sends a smoke event end-to-end (ingest → Kafka → writer/detector → query API), failing on any non-ready workload. No `|| true`, bounded timeouts, guarded like the other CI jobs.

#### Dependency and image scanning in CI
- **D-06:** Language scanners: **govulncheck** (Go, reachability-aware), **npm audit** (web), **pip-audit** (generator/bench). Plus **Trivy** scanning the built container images. Gitleaks secret scanning stays.
- **D-07:** Policy: **fail on high/critical**; lower severities are reported (visible in the job log/summary) but do not fail. Any accepted exception must be an explicit, dated, justified allowlist entry in the repo (no blanket ignores). Tool versions and GitHub Actions pinned (SHA for actions).

#### Demo deliverable
- **D-08:** **`docs/demo.md` + `scripts/demo.sh`.** The script runs the spec §17 steps automatically on an isolated stack (own Compose project, never the protected `sentinel` stack), asserts each step's observable result, and exits non-zero on any failure. Steps 8–9 reuse the existing bench tooling / committed benchmark results rather than duplicating them; the Grafana step verifies panels via the Grafana/Prometheus API.
- **D-09:** DEP-05 proof = one run of `scripts/demo.sh` **from a clean checkout** (fresh clone into a temp dir), output recorded in the plan SUMMARY. No asciinema/GIF recording. Whether demo.sh also runs in CI is Claude's discretion (only if it fits a bounded job budget).

### Claude's Discretion
- Manifest layout (`deployments/k8s/base`, `overlays/kind`), labels, namespaces; how config (ConfigMap) vs secrets (Secret) are split — secrets must never be committed (generate from a gitignored env file or create in the CI job), API keys stay hashed.
- Ingress for the dashboard/query API on kind (controller choice, SSE-safe settings: no buffering, long read timeouts), or port-forward only; Kafka, ClickHouse, PostgreSQL, Redis and Prometheus must be ClusterIP-only (DEP-02), with a check that enforces it (e.g. a manifest test that no such Service is NodePort/LoadBalancer/ingress-routed).
- Probes map to the existing `/healthz` / `/readyz` ops endpoints; resource requests/limits derived from the measured bench caps (compose bench limits, 05-20 results) where available, never invented numbers presented as measurements.
- Observability in K8s (Prometheus/Grafana/Jaeger in-cluster or optional overlay), migrations as Jobs/initContainers, and image tagging for kind.
- Docs restructuring needed for DEP-04 (README version matrix, ports, curl examples, dev-only demo credentials, troubleshooting, limitations, benchmark reproduction; architecture diagram; threat model; operations runbook) — every performance claim must link to a committed benchmark result file.
- Folding Phase 5 follow-ups that are documentation-only (legacy-wedged-partition runbook entry; Overview `partial_coverage` wording if it is copy only) into DEP-04 work.

### Deferred Ideas (OUT OF SCOPE)
- Strimzi / operator-managed Kafka — possible future production hardening.
- Helm chart (spec allows "manifests/Helm"; Kustomize chosen).
- asciinema/GIF demo recording for the portfolio README.
- Phase 5 code follow-ups (report.py per-publication label + unique first-detection delay, DetectionDecision replay flag, log-start-offset metric, sustained steady-window fresh-topic zeros) — not in DEP scope unless needed for a DEP-04 claim.
- Optional Phase 7 (Aegis adapter, ML scorer) — v2.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| DEP-01 | Kustomize manifests + kind overlay deploy all services with liveness/readiness probes, resource limits, secrets/config separation | §Kafka StatefulSet, §Data stores & migrations, §Secrets, §kind, §Probes/resources, Go policy checker (§Don't Hand-Roll) |
| DEP-02 | K8s docs explain multi-broker replication (RF, min ISR); Prometheus/ClickHouse/Redis/Kafka not publicly exposed | §Kafka (RF 3 / minISR 2, failure table), §Exposure (ClusterIP-only + port-forward, no Ingress controller), policy checker rules |
| DEP-03 | CI: Go/web/Python/schema checks (exist), dependency + secret scanning, bounded integration smoke, no `|| true` | §Scanning (tool pins, gate, historical failures), §CI kind job, §Guards; origin billing lock has authorized ci-mirror proof route per CONTEXT |
| DEP-04 | README + architecture/operations/threat-model/demo docs match implementation (version matrix, ports, curl, dev creds, troubleshooting, limitations, bench reproduction) | §DEP-04 doc gap audit |
| DEP-05 | Spec §17 demo completes end-to-end from a clean checkout | §Demo script mapping (9 steps → commands → assertions), clean-checkout constraints |
</phase_requirements>

## Project Constraints (from CLAUDE.md)

- Go is used for all services, in one module with multiple binaries. Kafka runs in KRaft mode, alongside ClickHouse, PostgreSQL and Redis. Prometheus/Grafana/OTel provide observability. GitHub Actions runs CI. Docker Compose and Kubernetes handle deployment.
- At-least-once delivery: offsets are committed only after downstream effects succeed, and every consumer and store is idempotent. K8s graceful-termination settings must preserve this; `terminationGracePeriodSeconds` must be at least the 40 s Compose `stop_grace_period`.
- Event time is `occurred_at`, with ~30 s lateness. The K8s Kafka retention must not undercut detector pins (ADR 0007/0012). Keep `offsets.retention.minutes=525600` and events retention of 24 h.
- Security:
  - tenant comes from the verified identity;
  - roles are enforced server-side;
  - API keys are hashed (provisioned with `keyctl`; never put in manifests);
  - all SQL is parameterized;
  - **no secrets committed**.
- Bounded resources: every container gets requests and limits, there is no unbounded buffering, and batches and queues are capped.
- Metrics hygiene: no high-cardinality labels. K8s relabeling must not add pod or IP labels beyond `instance`.
- **DoD:** the workflow completes end-to-end, tests cover success, invalid and failure cases, CI is green, and there are no stubs or invented numbers.
- **Pinned versions:** images by tag+digest, actions by SHA, tools by version+checksum.
- Go conventions: golangci-lint v2 strict config (funlen 100, no globals/init, `testpackage`, `mnd`), gofmt/goimports, `nolint` with explanation.
- The CLAUDE.md "Technology Stack" section is stale: it describes an older Echo/Clerk/asynq scaffold. The actual module is `go 1.26.0`, `toolchain go1.26.9`, with Echo v4.16.0 and no Clerk or asynq; `scripts/check-go-dependencies.sh` prohibits newrelic, clerk, asynq and resend [VERIFIED: backend/go.mod, scripts/check-go-dependencies.sh].
- GSD workflow: edits only through GSD commands. Never touch the `sentinel` or `sentinel-p4-demo-*` stacks, and never prune.

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Event intake (POST events:batch) | API (ingest Deployment) | Kafka StatefulSet | Ingest is the only public write path. Reached via `kubectl port-forward` in kind |
| Dashboard static assets + `/api` + SSE proxy | Edge gateway (nginx "web" Deployment, ClusterIP) | query-api Deployment | One origin, no CORS. SSE needs unbuffered proxying (phase4.conf proven) |
| Detection, event/alert writes | Workers (detector, event-writer, alert-writer Deployments) | Kafka, PG, CH | Stateless pods. State lives in Kafka offsets/PG pins (ADR 0007) |
| Durable storage | Database tier (Kafka, ClickHouse, PostgreSQL StatefulSets with PVCs) | — | PVCs on kind `standard` (local-path) |
| Rate-limit state | Redis Deployment (ephemeral, no PVC) | — | Compose runs Redis with `--save "" --appendonly no` (ephemeral by design) |
| Schema/topic setup | Jobs (pg-migrate, ch-migrate, topic-init) | — | One-shot, idempotent, retried by Job backoff |
| Secrets | K8s Secret created out-of-band (script/CI) | ConfigMap for non-secret config | Kustomize output stays secret-free and renders without private files |
| Metrics scrape | Prometheus Deployment (ClusterIP) | ops ports 9101-9105 | Same `dns_sd_configs` approach as Compose |
| Exposure policy | Static policy checker (CI) | kind job server dry-run | Enforced before any deploy |

## Standard Stack

### Core (tools and images)

| Item | Version / pin | Purpose | Provenance |
|------|---------------|---------|------------|
| kind | v0.33.0 (released 2026-08-26). `kind-linux-amd64` sha256 `aee6151561422756b764a4ae28e7f44cda5af5a9eead3cc9985112b1de8d8e0d` | Local/CI cluster | [VERIFIED: gh api releases/latest + release .sha256sum] |
| kindest/node | `kindest/node:v1.37.0@sha256:a1ed56cfb0e7b93589bdf97c8cd566405a265939e3620fc4f5de89adff580ae5` (kind v0.33.0 default; release notes require the digest form) | Node image | [VERIFIED: kind v0.33.0 release notes] |
| kubectl | v1.37.2 (`stable.txt` and `stable-1.37.txt`). linux/amd64 sha256 `c04487523e7aa7d1493f7808174c899db93d7a9cf57531420cd76b9bd415f8f4` | Apply, Kustomize (built-in `kubectl kustomize` / `-k`), port-forward, wait | [VERIFIED: dl.k8s.io]. Skew: a v1.37 client against a v1.37 server is within the supported ±1 minor [CITED: kubernetes.io version-skew policy] |
| apache/kafka | `4.3.1@sha256:77e3df90…6532837` (same as Compose, D-01) | KRaft brokers + topic Job | [VERIFIED: deployments/compose/docker-compose.yml] |
| clickhouse/clickhouse-server | `26.3.47.6@sha256:55a55347…22c6d` | Events/alerts store | same |
| postgres | `18.6@sha256:74935e72…dc4336` | Workflow/audit store | same |
| redis | `8.10.2@sha256:2c2dff79…bfd6` | Rate limit | same |
| prom/prometheus | `v3.15.1@sha256:fa330227…91a2` | In-cluster metrics (needed by query-api System/lag) | same (observability overlay) |
| App image | `deployments/docker/Dockerfile` (golang build stage + `gcr.io/distroless/static:nonroot@sha256:e2e927ec…555e3`) | 5 binaries + healthprobe | Repo |
| nginx (web gateway) | **Bump** `1.30.6-alpine` to `nginx:1.30.7-alpine@sha256:caf4e1e032a20f9c3c5e28fc7f25ffd768ad8677b4975c54193075997b3a97e3`. 1.30.6 has 5 CRITICAL + 12 HIGH (all fixed) under Trivy 0.76.2 | Dashboard + `/api` + SSE proxy | [VERIFIED: docker buildx imagetools inspect; Trivy scan this session]. Re-scan 1.30.7 before adopting |
| node (web build stage, optional) | `node:22.23.5-alpine@sha256:1314fb30ec37592d5845e5a160d522c0e680972aa534549940b8d73bde88481a` (Node 22.23.5, 2026-11-11) | Hermetic `web/dist` build in a web Dockerfile | [VERIFIED: nodejs.org/dist/index.json + imagetools]. New image pin: needs approval (see Assumptions) |
| Go toolchain | **Bump** `toolchain go1.26.9` to `go1.26.11`, and `golang:1.26.9@…` to `golang:1.26.11@sha256:4165ee6bf3b7811fd7b40373290405c83d0167dcb87ee5f29c427cdcef45ff8f` | Fixes GO-2026-6859 (net/http) and GO-2026-6809 (crypto/x509) | [VERIFIED: go.dev/dl JSON lists go1.26.11; imagetools] |

### Scanners (approved by D-06)

| Tool | Pin | Invocation | Provenance |
|------|-----|-----------|------------|
| govulncheck | `golang.org/x/vuln/cmd/govulncheck@v1.10.0` (2026-11-17, origin hash `ef4cb2f7…`) | `go run golang.org/x/vuln/cmd/govulncheck@v1.10.0 -format json ./...` (in `backend/`, also `-tags=integration`?: see Open Q) | [VERIFIED: proxy.golang.org @latest] |
| npm audit | npm 10.x bundled with Node 22 (local 10.8.2) | `npm audit --json` in `web/` (gate decides) | [VERIFIED: local run] |
| pip-audit | `pip-audit==2.10.1` (PyPI, 2026-06-10, github.com/pypa/pip-audit) | `uv export --locked --format requirements-txt --no-emit-project -o req.txt` then `uvx --from pip-audit==2.10.1 pip-audit -r req.txt --require-hashes --disable-pip --format json` | [VERIFIED: PyPI JSON + local run] |
| Trivy | **v0.76.2** (2026-11-05, GitHub immutable release). `trivy_0.76.2_Linux-64bit.tar.gz` sha256 `bc0fc726e017b8927a62b2d3531d7a84ee01769daf5c99ed866dced54089fdbf`; checksums.txt sha256 `802e4ac1418ed967cd3c4b901f4f71ca00b7363ede67778665a22d9f13f58c83` | Install like gitleaks (curl + `sha256sum -c`), then `trivy image --format json …` | [VERIFIED: gh api release assets; local download + checksum OK] |
| gitleaks | 8.30.1 (existing `secrets` job) | unchanged | repo |

**Do NOT use `aquasecurity/trivy-action` or `setup-trivy`.** In March 2026, 75-76 of their tags were force-pushed to malicious commits, and Trivy v0.69.4 was malicious (GHSA-69fq-xp46-6x23 / CVE-2026-33634) [CITED: github.com/aquasecurity/trivy/security/advisories/GHSA-69fq-xp46-6x23]. The checksum-verified binary from an immutable release avoids that whole class of risk and matches the existing gitleaks pattern.

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| In-cluster nginx gateway + port-forward | ingress-nginx | **Retired/archived March 2026**: no security fixes. Rejected |
| same | cloud-provider-kind (native Ingress/Gateway since v0.9.0) | Extra host binary/container needing the Docker socket, and its SSE buffering behaviour is unverified. New dependency outside D-04. Rejected for v1 |
| same | Contour/Envoy Gateway | New controller + CRDs + images to pin and scan. Too much for a local demo |
| Manual pinned kind install | `helm/kind-action` v1.15.2 (commit `ea822c7bf1874f08e5a491df991c228edffc3376`, 2026-11-04) | A new third-party action; manual install mirrors the gitleaks pattern and pins checksums. Use manual |
| Go policy checker | kubeconform / kube-linter | New binaries + schema downloads; needs approval beyond D-04/D-06. Server-side `--dry-run=server --validate=strict` in the kind job provides schema validation for free |
| Kustomize | Helm 3.21.4 (installed) | Kustomize chosen (Deferred: Helm) |

**Installation (local, user-space, D-04).** Put binaries in an ignored `.local/bin` or `$HOME/.local/bin`; this needs no root:
```bash
mkdir -p .local/bin && cd .local/bin
curl -sSfLo kind https://github.com/kubernetes-sigs/kind/releases/download/v0.33.0/kind-linux-amd64
echo "aee6151561422756b764a4ae28e7f44cda5af5a9eead3cc9985112b1de8d8e0d  kind" | sha256sum -c -
curl -sSfLo kubectl https://dl.k8s.io/release/v1.37.2/bin/linux/amd64/kubectl
echo "c04487523e7aa7d1493f7808174c899db93d7a9cf57531420cd76b9bd415f8f4  kubectl" | sha256sum -c -
chmod 0755 kind kubectl
```

## Package Legitimacy Audit

No npm, PyPI or Go library packages are added to any lockfile. All new items are standalone tools run from pinned versions.

| Package | Registry | Age | Source Repo | slopcheck | Disposition |
|---------|----------|-----|-------------|-----------|-------------|
| golang.org/x/vuln (govulncheck) v1.10.0 | Go proxy | official Go team module, ~4 yrs | go.googlesource.com/vuln | not run | Approved by D-06. Fetched via `go run`, not added to go.mod |
| pip-audit 2.10.1 | PyPI | ~5 yrs, PyPA | github.com/pypa/pip-audit | not run | Approved by D-06. Run via `uvx`, not added to uv.lock |
| Trivy 0.76.2 | GitHub release binary | Aqua Security, immutable release | github.com/aquasecurity/trivy | n/a (binary) | Approved by D-06. Checksum-verified |
| kind 0.33.0 / kubectl 1.37.2 | GitHub release / dl.k8s.io | Kubernetes SIGs | kubernetes-sigs/kind, kubernetes/kubernetes | n/a | Approved by D-04 |

slopcheck was not run because nothing is installed into a language lockfile. All names come from official sources (Go proxy, PyPI JSON, GitHub releases) and the D-04/D-06 decisions.

## Architecture Patterns

### System Architecture Diagram (kind overlay)

```
 host (loopback only)                         kind cluster, namespace "sentinel" (all Services ClusterIP)
 ───────────────────                          ─────────────────────────────────────────────────────────
 generator / curl ──port-forward 127.0.0.1──▶ Service ingest:8080 ─▶ ingest Deployment ─┬─▶ Service redis:6379 (rate limit)
                                                                                         ├─▶ Service postgres (key lookup)
                                                                                         └─▶ Service kafka-bootstrap:9092
                                                                                                │
 browser ──port-forward 127.0.0.1──▶ Service web:8080 ─▶ nginx (dist + /api + SSE, no buffering)  ▼
                                          │                                           kafka StatefulSet (1 broker kind / 3 base)
                                          ▼                                           headless kafka-headless (publishNotReadyAddresses)
                                 Service query-api:8081 ─▶ query-api ─┬─▶ clickhouse        │
                                                                      ├─▶ postgres          ├─▶ event-writer ─▶ clickhouse
                                                                      ├─▶ redis             ├─▶ detector ─▶ postgres ─▶ kafka alerts
                                                                      └─▶ prometheus        └─▶ alert-writer ─▶ postgres + clickhouse
 Jobs (once, retried): topic-init ─▶ kafka   pg-migrate ─▶ postgres   ch-migrate ─▶ clickhouse
 prometheus ──dns_sd A records──▶ app ops ports 9101-9105 (/metrics)
 Secret sentinel-secrets (created by script/CI, never rendered)   ConfigMaps (generated, hash-suffixed)
```

### Recommended Project Structure
```
deployments/k8s/
├── base/
│   ├── kustomization.yaml        # namespace: sentinel, labels, configMapGenerator, images
│   ├── namespace.yaml
│   ├── kafka/                    # statefulset, headless + bootstrap services, pdb, topic-init job, topic script
│   ├── clickhouse/  postgres/  redis/  prometheus/
│   ├── apps/                     # 5 Deployments + ClusterIP Services (+ ops ports), shared config
│   ├── jobs/                     # pg-migrate, ch-migrate
│   ├── web/                      # nginx gateway Deployment + Service + conf
│   └── config/                   # rules.yaml + prometheus.yml copies (see Pitfall 6) or none if baked into image
├── overlays/kind/
│   ├── kustomization.yaml        # resources: ../../base; patches below; images newTag
│   ├── kafka-single-broker.yaml  # replicas 1, topology ConfigMap merge, PDB $patch: delete
│   └── local-images.yaml         # imagePullPolicy: Never/IfNotPresent for sentinel images
└── kind-cluster.yaml             # single control-plane node, image by digest, no extraPortMappings
backend/tools/k8scheck/           # policy checker over `kubectl kustomize` output (go.yaml.in/yaml/v3)
backend/tools/pgmigrate/          # (recommended) wraps existing internal/database.Migrate (embedded SQL)
scripts/k8s-secrets.py            # generates private .local/k8s/secrets.env (0600) and applies the Secret
scripts/vuln_gate.py              # unified scanner gate + security/vuln-allowlist.json
scripts/test_phase6_guards.py     # closed-text CI guards for new jobs
scripts/demo.sh, docs/demo.md
```

### Pattern 1: Kafka KRaft StatefulSet (combined roles)

**Combined vs split roles.** For the 3-node base, use **combined** `broker,controller` on each pod. Kafka docs say "Combined mode is not recommended in critical deployment environments" but "can be used in development environments", and a cluster "should use 3 or more controllers" (2N+1 tolerates N failures) [CITED: kafka.apache.org/43/operations/kraft]. Split roles would need 3 controllers plus 3 brokers, which is 6 JVMs. Document combined mode as a sizing tradeoff, and name split roles as the production step. Combined mode matches Compose (`broker,controller`).

**How the apache/kafka 4.3.1 image configures itself** [VERIFIED: apache/kafka@4.3.1 docker/jvm/launch, common-scripts/configure, KafkaDockerWrapper.scala]:
- **Env mapping:** every env var starting with `KAFKA_` (except `KAFKA_HEAP_OPTS`, `KAFKA_OPTS`, `KAFKA_JMX_OPTS`, `KAFKA_VERSION`, …) becomes a server property. The prefix is stripped, the name is lowercased, `_` becomes `.`, `___` becomes `-` and `__` becomes `_`.
- **Cluster ID:** `CLUSTER_ID` is required when `KAFKA_PROCESS_ROLES` is set. The default is `5L6g3nShT-eMCtK--X86sw`. Always set it explicitly.
- **Storage formatting:** `KafkaDockerWrapper setup` runs `kafka-storage format --cluster-id=$CLUSTER_ID -c server.properties` on every start and tolerates "already formatted".
- **Static voters only:** the image uses static `controller.quorum.voters` ("To maximize compatibility, the Docker image continues to use static voters"). Do not use `controller.quorum.bootstrap.servers` or `--standalone` with this image.
- **Image layout:** the user is `appuser`. `/opt/kafka/config` must be writable (the script checks this), so `readOnlyRootFilesystem` is not possible without extra emptyDirs. The data dir is `/var/lib/kafka/data`.

**Manifest essentials:**
```yaml
# Source: synthesized from the verified image behaviour above + k8s StatefulSet docs
apiVersion: v1
kind: Service
metadata: {name: kafka-headless}
spec:
  clusterIP: None
  publishNotReadyAddresses: true      # peers must resolve each other before readiness (quorum bootstrap)
  selector: {app.kubernetes.io/name: kafka}
  ports: [{name: internal, port: 9092}, {name: controller, port: 9093}]
---
apiVersion: v1
kind: Service
metadata: {name: kafka-bootstrap}     # NOT named "kafka" (see Pitfall 1)
spec:
  type: ClusterIP
  selector: {app.kubernetes.io/name: kafka}
  ports: [{name: internal, port: 9092}]
---
apiVersion: apps/v1
kind: StatefulSet
metadata: {name: kafka}
spec:
  serviceName: kafka-headless
  replicas: 3
  podManagementPolicy: Parallel       # OrderedReady deadlocks: pod-0 cannot be Ready without quorum
  selector: {matchLabels: {app.kubernetes.io/name: kafka}}
  template:
    spec:
      enableServiceLinks: false        # stop k8s injecting KAFKA_* service env vars into properties
      terminationGracePeriodSeconds: 60
      containers:
        - name: kafka
          image: apache/kafka:4.3.1@sha256:77e3df9054047a88b520d0cc46e16696d3b22022e1d580aeccd2632df6532837
          envFrom: [{configMapRef: {name: kafka-topology}}]   # RF/minISR keys, overlay merges
          env:
            - {name: POD_NAME, valueFrom: {fieldRef: {fieldPath: metadata.name}}}
            - {name: POD_NAMESPACE, valueFrom: {fieldRef: {fieldPath: metadata.namespace}}}
            - name: KAFKA_NODE_ID
              valueFrom: {fieldRef: {fieldPath: "metadata.labels['apps.kubernetes.io/pod-index']"}}
            - {name: CLUSTER_ID, value: "<22-char base64 uuid, fixed for the life of the PVCs>"}
            - {name: KAFKA_PROCESS_ROLES, value: "broker,controller"}
            - {name: KAFKA_LISTENERS, value: "INTERNAL://:9092,CONTROLLER://:9093"}
            - name: KAFKA_ADVERTISED_LISTENERS
              value: "INTERNAL://$(POD_NAME).kafka-headless.$(POD_NAMESPACE).svc.cluster.local:9092"
            - {name: KAFKA_LISTENER_SECURITY_PROTOCOL_MAP, value: "INTERNAL:PLAINTEXT,CONTROLLER:PLAINTEXT"}
            - {name: KAFKA_INTER_BROKER_LISTENER_NAME, value: INTERNAL}
            - {name: KAFKA_CONTROLLER_LISTENER_NAMES, value: CONTROLLER}
            - {name: KAFKA_AUTO_CREATE_TOPICS_ENABLE, value: "false"}
            - {name: KAFKA_OFFSETS_RETENTION_MINUTES, value: "525600"}   # ADR 0012, keep
            - {name: KAFKA_GROUP_INITIAL_REBALANCE_DELAY_MS, value: "0"}
            - {name: KAFKA_LOG_DIRS, value: /var/lib/kafka/data}
            - {name: KAFKA_HEAP_OPTS, value: "-Xms512m -Xmx512m"}         # bench value
          volumeMounts: [{name: data, mountPath: /var/lib/kafka/data}]
  volumeClaimTemplates:
    - metadata: {name: data}
      spec: {accessModes: [ReadWriteOnce], resources: {requests: {storage: 5Gi}}}
```
Base `kafka-topology` ConfigMap:
- `KAFKA_CONTROLLER_QUORUM_VOTERS=0@kafka-0.kafka-headless.sentinel.svc.cluster.local:9093,1@kafka-1…:9093,2@kafka-2…:9093`
- `KAFKA_DEFAULT_REPLICATION_FACTOR=3`, `KAFKA_MIN_INSYNC_REPLICAS=2`
- `KAFKA_OFFSETS_TOPIC_REPLICATION_FACTOR=3`
- `KAFKA_TRANSACTION_STATE_LOG_REPLICATION_FACTOR=3`, `KAFKA_TRANSACTION_STATE_LOG_MIN_ISR=2`
- `KAFKA_SHARE_COORDINATOR_STATE_TOPIC_REPLICATION_FACTOR=3`, `KAFKA_SHARE_COORDINATOR_STATE_TOPIC_MIN_ISR=2`

The overlay merges the 1-broker values: a single voter, every RF set to 1, every min ISR set to 1.

**Topic-only values must not use the `KAFKA_` prefix.** Every `KAFKA_*` env var becomes a broker property, so `TOPIC_REPLICATION_FACTOR` and `TOPIC_MIN_ISR` for the topic Job go in a separate ConfigMap, or in the same one with non-KAFKA names.

The Kubernetes facts this relies on:
- **Node ID from pod index:** `apps.kubernetes.io/pod-index` is stable since v1.32 [CITED: kubernetes.io StatefulSet docs; KEP-4017]. Downward API `fieldRef` supports `metadata.labels['<key>']`.
- **Advertised listeners:** `$(VAR)` expansion of earlier env entries builds the per-pod advertised listener without a wrapper script.

**Node ID 0..2 vs Compose's 1.** Node IDs only need to be unique and fixed for the life of the PVC, so 0..2 is fine.

**Topic creation reuses the Compose commands.** Move the inline `topic-init` bash from `docker-compose.yml` into one script file. Parameterize it with `TOPIC_REPLICATION_FACTOR` and `TOPIC_MIN_ISR`, add `--config min.insync.replicas=…` on create, and reapply it with `kafka-configs --alter`. The K8s Job and Compose should both use this script. Compose's `--replication-factor 1` is hard-coded today. Because Kustomize cannot read files outside `deployments/k8s` (Pitfall 6), either:
- keep the canonical script under `deployments/k8s/base/kafka/topic-init.sh` and mount it into Compose from there (Compose can mount any path), or
- keep two copies plus a byte-equality guard.

`scripts/test_stack_config.py` asserts today's Compose topic-init text, so update it in the same plan. The Job needs `backoffLimit` (e.g. 10) and `activeDeadlineSeconds`. With RF 3 it fails until 3 brokers are registered; the retries cover that.

**PodDisruptionBudget:** the base uses `maxUnavailable: 1` for Kafka (3 pods, min ISR 2, so one voluntary disruption keeps ISR at least 2). The overlay must **delete** the PDB with `$patch: delete`. A PDB on a 1-replica StatefulSet either blocks node drains forever (minAvailable 1) or says nothing.

**Probes** [ASSUMED for timings; verify in the local run]:
- **startupProbe:** `tcpSocket` on 9092 with failureThreshold ~30 × 5 s, to allow JVM start and formatting.
- **readinessProbe:** exec `/opt/kafka/bin/kafka-broker-api-versions.sh --bootstrap-server localhost:9092`, the same check as the Compose healthcheck. Use timeoutSeconds 15 and period 15; the JVM tool takes several seconds and ~100+ MB transiently. Set `KAFKA_HEAP_OPTS` for the tool via the probe command (e.g. `env KAFKA_HEAP_OPTS=-Xmx64m …`) so probes do not spike memory toward the limit.
- **livenessProbe:** `tcpSocket` on 9093 with a generous failureThreshold. Never use the JVM tool for liveness, because a slow probe would kill a busy broker.

**How the kind overlay patches to 1 broker cleanly:**
```yaml
# overlays/kind/kustomization.yaml
resources: [../../base]
configMapGenerator:
  - name: kafka-topology
    behavior: merge
    literals:
      - KAFKA_CONTROLLER_QUORUM_VOTERS=0@kafka-0.kafka-headless.sentinel.svc.cluster.local:9093
      - KAFKA_DEFAULT_REPLICATION_FACTOR=1
      - KAFKA_MIN_INSYNC_REPLICAS=1
      - KAFKA_OFFSETS_TOPIC_REPLICATION_FACTOR=1
      - KAFKA_TRANSACTION_STATE_LOG_REPLICATION_FACTOR=1
      - KAFKA_TRANSACTION_STATE_LOG_MIN_ISR=1
      - KAFKA_SHARE_COORDINATOR_STATE_TOPIC_REPLICATION_FACTOR=1
      - KAFKA_SHARE_COORDINATOR_STATE_TOPIC_MIN_ISR=1
  - name: topic-settings
    behavior: merge
    literals: [TOPIC_REPLICATION_FACTOR=1, TOPIC_MIN_ISR=1]
patches:
  - target: {kind: StatefulSet, name: kafka}
    patch: |-
      - op: replace
        path: /spec/replicas
        value: 1
  - target: {kind: PodDisruptionBudget, name: kafka}
    patch: |-
      $patch: delete
      apiVersion: policy/v1
      kind: PodDisruptionBudget
      metadata: {name: kafka}
commonAnnotations:
  sentinel.dev/topology: "single-broker-NOT-HA"
```
The policy checker should assert that the base renders 3 replicas with RF 3 and min ISR 2, and that the overlay carries the NOT-HA annotation. That way any weakening is deliberate and visible (D-03).

**Failure table for DEP-02 docs** (base: RF 3, min ISR 2, acks=all, non-idempotent producers per ADR 0013):

| Event | Effect |
|-------|--------|
| 1 broker down or rolling restart | Each partition keeps ≥2 ISR. Produce with acks=all succeeds, and leadership moves. No acknowledged loss. Controller quorum keeps 2/3 |
| 2 brokers down | ISR < min.insync, so produce fails with NotEnoughReplicas and ingest returns 503 (load shed, nothing acknowledged). Quorum is lost (1/3), so no metadata changes |
| Complete disk loss on one broker | Data re-replicates from the surviving ISR. **No lossless promise** if that broker was the sole ISR member at the moment of loss (spec §6.3) |
| kind overlay (1 broker, RF 1) | Any broker or disk loss loses data and availability. **Not HA** |
| Producer retry after timeout | May duplicate records (non-idempotent, ADR 0013). Visible dedupe absorbs this |

### Pattern 2: Data stores, migrations, ordering

- **PostgreSQL:** StatefulSet with 1 replica and a PVC mounted at `/var/lib/postgresql`. PG 18 images use the parent dir, as in Compose. Use `POSTGRES_USER=sentinel` and `POSTGRES_DB=sentinel`, with `POSTGRES_PASSWORD` from the Secret. Probes: exec `pg_isready -U sentinel -d sentinel`.
- **ClickHouse:** StatefulSet with 1 replica and a PVC at `/var/lib/clickhouse`. Env `CLICKHOUSE_DB`, `CLICKHOUSE_USER` and `CLICKHOUSE_DEFAULT_ACCESS_MANAGEMENT=1`, with `CLICKHOUSE_PASSWORD` from the Secret. Probes: httpGet `/ping` on 8123. ClickHouse sizes its memory to the cgroup limit [ASSUMED: ClickHouse respects cgroup memory; verify]. Bench limit is 2 Gi; measured bench peak RSS was 897.4 MiB.
- **Redis:** Deployment, no PVC, `redis-server --save "" --appendonly no` (ephemeral, as in Compose). Probe: exec `redis-cli ping`. Note that `SENTINEL_PRIMARY.ENV=local` is required for plaintext, no-auth Redis (Pitfall 4).
- **Migrations as Jobs:**
  - **ch-migrate:** `chmigrate` is a small static Go tool that applies embedded SQL over HTTP. Add `go build -o /out/chmigrate ./tools/chmigrate` to the Dockerfile and run it as a Job: `/app/chmigrate --addr http://clickhouse:8123 --user sentinel --database sentinel`, with `SENTINEL_CLICKHOUSE_PASSWORD` from the Secret.
  - **pg-migrate:** Compose uses the `tern` CLI from the 800 MB golang build stage, which is too heavy to `kind load`. The repo already has `internal/database.Migrate`, which runs tern's library with the **embedded** `migrations.Postgres()` FS and the same `schema_version` table. A ~40-line `backend/tools/pgmigrate` wrapping it is the smallest change. Add it to the Dockerfile; it needs no migration files in the image. Alternatively build the `tern` binary with `-modfile=tools.mod`, but that also needs `migrations/postgres` copied into the image. tern takes a PG advisory lock during migrate [ASSUMED: tern migrator lock behaviour; verify in source or test].
  - Keep `keyctl` and `dev-jwt` **out** of the runtime image and run them on the host via port-forward. dev-jwt refuses non-local modes, and keyctl writes private files.
- **Ordering.** A single `kubectl apply -k` creates everything at once. The Jobs carry their own bounded wait-and-retry (Job `backoffLimit` plus `activeDeadlineSeconds`). App pods that start before their schema or topics exist either fail readiness or crash and are restarted by the kubelet, so the system converges [ASSUMED: the startup behaviour of each binary on missing schema or topics was not traced in this session]. CrashLoopBackOff grows to 5 min, so measure convergence in the local run. If convergence exceeds ~5 min, add an `initContainers` wait. The cheapest wait reuses the already-pulled `apache/kafka` image for topic existence (`kafka-topics.sh --describe`) and the `postgres` image for `SELECT max(version) FROM schema_version` ≥ N, where N is guarded against the migration file count. `make k8s-up` should still `kubectl wait --for=condition=complete job/…` before waiting on Deployments, so the user sees clear errors.

### Pattern 3: Secrets vs ConfigMap (nothing secret is ever rendered)

- **Recommended: create the Secret imperatively; Kustomize references it by name only.** `scripts/k8s-secrets.py` (stdlib) generates a private `.local/k8s/secrets.env` (dir 0700, file 0600, 32-byte `secrets.token_urlsafe` values; same pattern as `bench/stack.py` SECRET_KEYS and `dev_auth_env.py`). It is idempotent: it reuses the existing file, never prints values, and applies them with:
  ```bash
  kubectl -n sentinel create secret generic sentinel-secrets --from-env-file=.local/k8s/secrets.env \
    --dry-run=client -o yaml | kubectl apply -f -
  ```
  Keys: `SENTINEL_POSTGRES_PASSWORD`, `SENTINEL_CLICKHOUSE_PASSWORD`, `SENTINEL_AUTH_JWT_SECRET` (32..4096 bytes, no newlines; query-api reads `SENTINEL_AUTH.JWT_SECRET`), and `SENTINEL_GRAFANA_ADMIN_PASSWORD` if Grafana is included. Pods map them with `env[].valueFrom.secretKeyRef` to the dotted koanf names (`SENTINEL_DATABASE.PASSWORD`, `SENTINEL_CLICKHOUSE.PASSWORD`, `SENTINEL_AUTH.JWT_SECRET`, `POSTGRES_PASSWORD`, `CLICKHOUSE_PASSWORD`, `PGPASSWORD`). Env var names containing `.` are valid in Kubernetes, and Compose already relies on dotted names.
- **Why not `secretGenerator` from a gitignored file?** `kubectl kustomize` and `apply -k` **fail when the env file is missing**. Static checks, a reviewer's `kubectl kustomize`, and the base validation would then all need a dummy secrets file, and rendered output would contain secret data. Under the imperative approach, the Kustomize output contains **no `kind: Secret` at all**, and the policy checker can assert exactly that.
- **ConfigMap (generated, hash-suffixed, so changes roll pods):**
  - non-secret `SENTINEL_*` keys from `.env.example`: `PRIMARY.ENV=local` in the kind overlay, hosts set to service DNS names, ports, Kafka topics and groups, writer and detector settings;
  - `SENTINEL_AUTH.OPERATOR_TENANTS=demo` (ADR 0014: must be set per deployment and fails closed), `SENTINEL_AUTH.ISSUER=sentinel-dev`, `SENTINEL_AUTH.AUDIENCE=sentinel-dashboard`;
  - `SENTINEL_OBSERVABILITY.PROMETHEUS_URL=http://prometheus:9090` and the `SYSTEM.*.ADDRESS` ops targets (`ingest:9101` etc.).
- **API keys:** never in manifests. Provision with the existing `keyctl ensure` on the host through `kubectl port-forward svc/postgres 127.0.0.1:<p>:5432`. keyctl reads `PG*` env, stores the hash in PG and writes the plaintext key to a private `.local/k8s/keys/<tenant>.key`.

### Pattern 4: Exposure (DEP-02) with no Ingress controller

- All Services are `type: ClusterIP`. There are no `NodePort`, `LoadBalancer`, `externalIPs`, `hostPort` or `hostNetwork` settings, no Ingress/Gateway/HTTPRoute objects, and no kind `extraPortMappings`. kind's API server already binds 127.0.0.1.
- **web gateway:** a Deployment running the pinned nginx image. It serves `web/dist` and proxies `/api/` and `/api/v1/alerts/stream` to `query-api:8081`, using the **phase4.conf directives** that the real Chromium acceptance proved (first SSE frame within 5 s): `proxy_buffering off; proxy_cache off; gzip off; proxy_http_version 1.1; proxy_set_header Connection ""; proxy_read_timeout 45s` (above the 15 s heartbeat); identity headers blanked; no CORS. Write a single-upstream `deployments/k8s/base/web/default.conf`. The ClusterIP is stable, so `proxy_pass http://query-api.sentinel.svc.cluster.local:8081;` resolved at startup is fine; there is no Docker `127.0.0.11` resolver in K8s.
- **Getting `web/dist` into an image:** use a multi-stage `deployments/docker/web.Dockerfile`, with `node:22.23.5-alpine@…` running `npm ci && npm run build` (the `prebuild` script runs `gen:api` from `../api/openapi.yaml`, so the context must include `api/`), then `nginx:1.30.7-alpine@…`. This needs a new node image pin (approval). Option B builds `web/dist` on the host or in CI (the web job already does) and has a single-stage Dockerfile `COPY web/dist`. That needs no new image, but it depends on a prior host build.
- **Non-root nginx:** run nginx as uid 101 on port 8080, with `/var/cache/nginx`, `/var/run` (or a pid path in `/tmp`) and `/tmp` as emptyDirs [ASSUMED: needs a custom `nginx.conf` pid path; verify locally].
- **Access:** `kubectl -n sentinel port-forward svc/web 127.0.0.1:18080:8080` for the dashboard, and `svc/ingest 127.0.0.1:18081:8080` for the generator and curl. `kubectl port-forward` binds localhost by default. SSE through port-forward works because it is a plain long-lived TCP stream; the kubelet streaming idle timeout default is 4 h [ASSUMED]. TLS at the edge is out of scope for the local overlay. Document this as dev-only HTTP (spec §10 allows it).
- **Optional extra:** NetworkPolicies so that only app pods can reach PG, CH, Redis and Kafka. kindnet enforces NetworkPolicy in recent kind releases [ASSUMED: verify for v0.33.0 before relying on it]. This is nice to have; DEP-02 only requires no public exposure.

### Pattern 5: Policy checker (`backend/tools/k8scheck`)

`kubectl kustomize deployments/k8s/base | go run ./tools/k8scheck --profile base`, and the same for `--profile kind`. It uses only `go.yaml.in/yaml/v3`, which is already a direct dependency, so no new module is needed. Rules:
1. **Exposure:** every `Service.spec.type` is absent or `ClusterIP`. Kinds `Ingress`, `IngressClass`, `Gateway`, `HTTPRoute`, `TCPRoute` and `GRPCRoute` are absent. There is no `hostNetwork`, `hostPort` or `externalIPs`. Kafka, ClickHouse, PostgreSQL, Redis and Prometheus Services are explicitly checked.
2. **No `kind: Secret`** in the rendered output, and no literal env `value` on keys that look like secrets (`PASSWORD|SECRET|TOKEN|_KEY$`).
3. **Workloads:** every Deployment and StatefulSet container (not Jobs' init containers) has `livenessProbe`, `readinessProbe`, `resources.requests` and `resources.limits` (cpu and memory). Jobs have limits, `backoffLimit` and `activeDeadlineSeconds`.
4. **Images:** third-party images carry `@sha256:`, and Sentinel images (`sentinel-app`, `sentinel-web`) use an explicit non-`latest` tag.
5. **Topology:** base Kafka has `replicas: 3`, RF 3 and min ISR 2, and the PDB is present. The kind profile has replicas 1, the NOT-HA annotation and no PDB. `KAFKA_OFFSETS_RETENTION_MINUTES=525600` holds in both, and `enableServiceLinks: false` is set.
6. **Bounds:** app `terminationGracePeriodSeconds` ≥ 40.

It needs unit tests in the repo's `testpackage` style with fixture YAML covering success, each violation and malformed YAML (DoD). Separately, in the kind job, `kubectl apply -k deployments/k8s/base --dry-run=server --validate=strict` against the live API server validates the **base** schema with no extra tool. Run it after the overlay is applied so the namespace exists.

### Anti-Patterns to Avoid
- **Naming a Service `kafka`:** with service links enabled, it injects `KAFKA_SERVICE_HOST` and `KAFKA_PORT=tcp://…` into every pod in the namespace, and the Kafka image turns them into bogus properties.
- **`podManagementPolicy: OrderedReady` for Kafka:** this deadlocks quorum formation.
- **`secretGenerator` reading a gitignored file:** renders break without the file, and secret data appears in rendered output.
- **`kind load` for digest-pinned third-party images:** kind's `load docker-image` does not reliably satisfy `image@sha256:` references, so the node pulls from the registry anyway [ASSUMED: known kind issue; behaviour not re-verified on v0.33.0]. Load only the locally built Sentinel images (tagged, `imagePullPolicy: Never`), and let the node pull pinned third-party images.
- **Reusing the same mutable local tag without a restart:** after rebuilding `sentinel-app:kind`, pods keep the old image. Use a tag with the git short SHA, set through `kustomize edit set image` in a temporary copy, or `kubectl rollout restart` in `make k8s-up`.
- **Using `|| true`, `continue-on-error` or `if: false` in new jobs:** `check-pins.sh` and the guards reject them.
- **`--ignore-unfixed` in Trivy as the policy:** it is a blanket ignore and contradicts D-07. Unfixed HIGH/CRITICAL findings need dated allowlist entries.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Kafka cluster ops | Custom entrypoint wrapper scripts | Image env mapping + downward API pod-index + `$(VAR)` expansion | The image already formats storage and maps env vars |
| Kubernetes schema validation | Hand-written schema tables | `kubectl apply --dry-run=server --validate=strict` in the kind job | The real API server is the authority |
| YAML parsing in policy check | Regex/line parsing in Python (no PyYAML on runner or generator venv) | Go + existing `go.yaml.in/yaml/v3` | Kustomize output is multi-doc YAML |
| PG migrations in K8s | Copying SQL into ConfigMaps / new runner | Existing `internal/database.Migrate` (embedded FS, tern lib) via tiny `tools/pgmigrate` | Same version table, already tested |
| Secret generation | New crypto / shell `openssl rand` | Python `secrets.token_urlsafe` (pattern in bench/stack.py) | Private-file discipline already proven |
| Load generation for demo step 8 | New load tool | `bench/run.py run --scenario overload` (75 s scenario) | Reconciled, refusing reports (ADR 0011) |
| Isolated demo stack | New compose project renderer | `bench/stack.py up` (private env, protected-project refusal, observability, 3 detectors) | Already guards protected stacks and floors |
| SSE proxy settings | Trial-and-error ingress annotations | phase4.conf directives (Chromium-proven) | Negative control proved buffering breaks the 5 s frame |
| Vuln allowlist logic | Per-tool ad-hoc ignores | One `scripts/vuln_gate.py` + `security/vuln-allowlist.json` | Uniform expiry/justification; tool exit codes interpreted in one place |

**Key insight:** every hard part of this phase already exists in the repo, proven by earlier acceptance runs. The work is wiring and parameterizing existing pieces, not inventing new ones.

## Runtime State Inventory

Not a rename or refactor phase; mostly greenfield packaging. There is one relevant state item.
- **Stored data:** none changes. K8s PVCs are new and separate from Compose volumes.
- **Live service config:** Historical origin `6sLOGAN78/Sentinel` runs were blocked by billing (all jobs "not started"). RESOLVED proof route 2026-12-01: CONTEXT authorizes the existing `ci` mirror `chocopie247/Sentinel`; plans06-10/06-12 still require actual all-job success at the final SHA. Origin billing remains external to git but need not be resolved for mirror proof.
- **OS-registered state:** none.
- **Secrets/env vars:** new private `.local/k8s/secrets.env` (ignored by `/.local/`); existing `.env` untouched.
- **Build artifacts:** a toolchain bump to go1.26.11 changes the `golang:` build image digest and `go.mod` `toolchain` line. Bench images labelled with the old SHA are unaffected.

## Common Pitfalls

### Pitfall 1: Kubernetes service links pollute Kafka config
**What goes wrong:** A Service named `kafka` (or anything that yields a `KAFKA_` prefix) makes the kubelet inject `KAFKA_PORT=tcp://10.x:9092`, `KAFKA_SERVICE_HOST`, and similar variables. The image converts every `KAFKA_*` to a property (`port=tcp://…`).
**How to avoid:** Set `enableServiceLinks: false` on the Kafka pod spec, and on all pods for hygiene. Name Services `kafka-bootstrap` and `kafka-headless`. The policy checker asserts both.

### Pitfall 2: Quorum deadlock / unresolvable peers
**What goes wrong:** With `OrderedReady`, kafka-0 waits for readiness that needs kafka-1 and kafka-2. Without `publishNotReadyAddresses`, the headless DNS has no records until pods are Ready.
**How to avoid:** Set `podManagementPolicy: Parallel` and `publishNotReadyAddresses: true` on the headless Service.

### Pitfall 3: CLUSTER_ID / node ID drift on existing PVCs
**What goes wrong:** Changing `CLUSTER_ID` or the voter set after the first format makes brokers refuse to start ("cluster ID mismatch").
**How to avoid:** Fix CLUSTER_ID in the base ConfigMap with a comment like Compose's. Scaling the base from 3 to 1 on the same PVCs is not supported. Document `kubectl delete pvc` for a reset; it is destructive and needs explicit confirmation in the Makefile, like `reset CONFIRM=1`.

### Pitfall 4: `SENTINEL_PRIMARY.ENV` controls TLS requirements
**What goes wrong:** Outside `local`/`test`, config validation demands Postgres `sslmode` verify-ca/verify-full and Redis TLS plus a password (`validateSSLMode`, `validateRedisSecurity` in `internal/config/config.go`). dev-jwt also refuses non-local modes. Setting `production` in K8s makes every service refuse to start against plaintext PG/Redis.
**How to avoid:** Set `SENTINEL_PRIMARY.ENV=local` in the kind overlay. State plainly in the docs that the overlay is a local environment and that production needs TLS for PG, Redis and Kafka plus an external IdP, none of which this repo provisions. See Open Question 2 for what the base should carry.

### Pitfall 5: Historical origin billing lock can be mistaken for a blanket CI blocker
**What went wrong (research 2026-11-22):** Origin account billing prevented researched runs from starting. This observation does not establish that the authorized ci mirror is blocked.
**RESOLVED 2026-12-01:** Use `chocopie247/Sentinel` per CONTEXT and plans06-10/06-12. Local step checks supplement, rather than satisfy, the required hosted final-SHA proof; inspect actual mirror status and keep hosted-green pending until every expected job succeeds.

### Pitfall 6: Kustomize cannot load files outside its root
**What goes wrong:** `configMapGenerator` `files: [../../../config/rules.yaml]` fails under the default `LoadRestrictionsRootOnly`. `kubectl kustomize` has `--load-restrictor`, but `kubectl apply -k` has no such flag [CITED: kubernetes.io kubectl_kustomize reference; apply -k flag absence MEDIUM].
**How to avoid:** Choose one of two approaches for `config/rules.yaml`, which detector and query-api must read identically.
- (a) **Recommended:** bake the file into the app image (`COPY config/rules.yaml /etc/sentinel/rules.yaml`) and set `SENTINEL_DETECTOR.RULES_PATH=/etc/sentinel/rules.yaml`. Rules then change only with an image, which matches the detector's immutable-config and handover semantics (`docs/operations.md`, "Change rules through a stopped-owner handover").
- (b) Keep a copy under `deployments/k8s/base/config/` with a byte-equality guard test.

Apply the same choice to `prometheus.yml`/`alerts.yml` and `topic-init.sh`.

### Pitfall 7: Scanners fail today, so gates turned on first make CI red
**What goes wrong:** See §Scanning: all four scanners have findings right now.
**How to avoid:** Run a remediation plan **before** the gate plan:
- bump Go to 1.26.11 and Echo to v4.16.6;
- update brotli to v1.2.7 and klauspost/compress to v1.20.2 (via `go get` and tidy);
- run `npm update undici zod` within semver (or a lockfile refresh);
- run `uv lock --upgrade-package certifi`;
- move nginx to 1.30.7-alpine.

Then add dated allowlist entries for the residue: the 2 Echo advisories without a fix, and the Redis Debian unfixed HIGHs (if third-party images are gated; see Open Question 3).

### Pitfall 8: Severity is not available from every tool
**What goes wrong:** D-07 says to fail on high/critical, but the Go vulndb (govulncheck) and PyPI advisories (pip-audit) carry no reliable severity field. Neither tool can filter by severity.
**How to avoid:** Write the policy down in an ADR (0015/0016):
- **govulncheck:** every reachable finding at symbol level fails, unless allowlisted. Module-level and package-only findings are reported but do not fail.
- **pip-audit:** every finding fails unless allowlisted.
- **npm audit and Trivy:** fail on HIGH/CRITICAL; lower severities are reported.

This is stricter than D-07 for Go and Python, so flag it for the user (Open Question 4).

### Pitfall 9: Host disk/RAM for the local kind run
**What goes wrong:** At research time the host had **14-16 GiB free disk** and **MemAvailable ~4 GiB**. `scripts/check-resources.sh` floors are 10 GiB free and 3 GiB memory; the bench floors are 15 GiB disk and 6 GiB memory.
**How to avoid:**
- Expected new disk use is roughly 4-6 GiB [ASSUMED estimate]: the kind node image (~1 GiB unpacked), infra images duplicated inside the node's containerd (~1.5-2 GiB), the golang build image and cache, and app/web images. This could push free space under the 10 GiB floor.
- Expected RAM is a working set of ~2 GiB for workloads (measured, see §Resources) plus an unmeasured control plane estimated at ~0.7-1 GiB.
- Free regenerable caches first. Candidates: `~/go/pkg/mod/cache/download`, `~/.cache/go-build`, `~/.cache/uv`, the Trivy cache from this research (deleted at the end), and the unrelated `ranker-*` images, but only with user consent. Never prune.
- Run `scripts/check-resources.sh` before `kind create`, and delete the cluster (`kind delete cluster --name sentinel`) right after the proof.

### Pitfall 10: demo.sh accidentally touching the protected stack
**What goes wrong:** `make seed`, `make seed-scenarios` and `make dev-up` all target project `sentinel`. `scripts/seed.py` hard-codes `INGEST_URL=http://127.0.0.1:8080` and `COMPOSE_FILE`, and `seed_scenarios.py` uses the same.
**How to avoid:** demo.sh must never call those targets. Use `bench/stack.py`, which refuses `sentinel` and `sentinel-p4-demo-*` through `PROTECTED_PROJECTS`/`PROTECTED_PREFIXES`. Drive the generator with `--url`, and run keyctl against the bench PG port 35432.

### Pitfall 11: Fresh deployment fires `SentinelPinRetentionLow`
On a fresh K8s deploy, the pin-retention alert fires for about R seconds until partitions hold R s of data. This is a documented Phase 5 follow-up with no log-start-offset metric yet. Document it in the K8s runbook so reviewers do not read it as a failure.

## Scanning (D-06/D-07): current state, verified locally 2026-11-22

| Tool | Result on today's tree | Fix path |
|------|------------------------|----------|
| govulncheck v1.10.0 (`./...`, symbol mode) | **Fails (exit 3): 6 reachable.** GO-2026-6888 brotli@v1.2.6 (fix v1.2.7). GO-2026-6875 echo/v4@v4.16.0 "Reverse Proxy forwards X-Real-IP" (**no fix**). GO-2026-6872 echo/v4@v4.16.0 "Rate limiter bypass via spoofed XFF in default config" (**no fix**). GO-2026-6865 klauspost/compress@v1.20.1 (fix v1.20.2). GO-2026-6859 net/http@go1.26.9 (fix go1.26.11). GO-2026-6809 crypto/x509@go1.26.9 (fix go1.26.10). Plus 4 package-level and 1 module-level non-reachable | Bump toolchain/deps (Echo → v4.16.6 also clears Trivy's echo CVEs; re-check whether vulndb marks 6875/6872 fixed). For any Echo residue, verify non-use and allowlist: the code uses `echo.ExtractIPDirect` (`internal/middleware/chain.go:39`) and the repo's own Redis limiter, not Echo's proxy or RateLimiter middleware. The planner must confirm by reading the advisories' affected symbols |
| npm audit (web, all deps) | **2 high, 9 moderate.** High: `undici` 8.11.2 via `jsdom` (8 GHSAs, fixed ≥8.12.2) and `zod` 4.6.5 via `eslint-plugin-react-hooks` (GHSA-mrhx-c7xc-m3w5, fixed 4.6.6). All are dev-only; `npm audit --omit=dev` shows 0 | Lockfile update within semver (`fixAvailable: true`). Moderates (`minimatch` via eslint and typescript-eslint) are reported only |
| pip-audit 2.10.1 (generator lock export) | **Fails: certifi 2026.7.22 PYSEC-2026-4320** (fix 2026.10.18) | `uv lock --upgrade-package certifi`. Also regenerate `generator/requirements.txt` if it mirrors the lock (check-pins requires it to exist) |
| Trivy 0.76.2, HIGH/CRITICAL (images, remote) | distroless/static:nonroot: **0**. nginx:1.30.6-alpine: **5 CRITICAL + 12 HIGH, all fixed**. redis:8.10.2: **3 HIGH fixed + 48 HIGH unfixed**. postgres:18.6 (needed `--timeout 15m`; the default 5 min timed out): **OS 1 CRITICAL unfixed + 123 HIGH unfixed + 3 HIGH fixed, and `usr/local/bin/gosu` (Go binary) 1 CRITICAL + 25 HIGH, fixable only by an upstream rebuild**. apache/kafka and clickhouse: **not scanned** (stopped to protect disk; UNVERIFIED) | Bump nginx. For third-party infra images, see Open Question 3. Set `--timeout 15m` |
| Trivy 0.76.2 on the **built Go binaries** (`trivy rootfs` over `ingest` and `query-api` compiled from today's tree) | **Fails: 1 CRITICAL + 4 HIGH.** echo/v4 v4.16.0: CVE-2026-118264 (CRITICAL, rejected WebSocket upgrades bypass route-level access control), CVE-2026-118260/118261/118262 (HIGH DoS: BodyDump, unbounded decompression, WebSocket proxy), all fixed in 4.16.1. stdlib 1.26.9: CVE-2026-111943 (HIGH, crypto/x509; fixed 1.26.10) | **Bump Echo to v4.16.6** (Go proxy @latest, 2026-11-20) plus go1.26.11. Then re-run govulncheck: GO-2026-6875/6872 showed "Fixed in: N/A" against the vulndb at research time, so they may still need allowlisting after the bump |

**Recommended gate design.** One stdlib script, `scripts/vuln_gate.py <tool>`. It **runs the tool itself as a subprocess**, so exit codes are interpreted in one place and no shell masking (`|| true`) is ever needed. It then:
1. parses JSON (govulncheck `-format json` exits 0 even with findings; npm audit exits 1 when vulns exist; pip-audit exits 1 on findings; Trivy uses `--exit-code 0 --format json` and the gate decides). Any other exit code is a tool error and fails the run;
2. classifies each finding as blocking (HIGH/CRITICAL, or reachable/any for Go/PyPI) or report-only;
3. applies `security/vuln-allowlist.json` entries of the form `{"tool","id","scope" (package/image/purl),"reason","added":"YYYY-MM-DD","expires":"YYYY-MM-DD","owner"}`. An expired entry, an entry with no matching finding (stale), or a missing reason all fail;
4. prints a severity summary table to the log and to `$GITHUB_STEP_SUMMARY`.

The script needs unit tests with recorded JSON fixtures per tool (success, blocking, allowlisted, expired, stale, malformed, tool-error exit). Trivy's native `.trivyignore.yaml` (`id`, `paths`, `purls`, `statement`, `expired_at`) [CITED: trivy.dev filtering docs] is a fallback, but a single allowlist keeps the policy uniform.

**CI shape:** a new `scan` job with steps for govulncheck, npm audit and pip-audit, plus a `trivy` step after building the app and web images. Building images in the kind job too would duplicate work; either let `scan` build its own images (~3-5 min) or merge Trivy into the kind job after `docker build`. Recommendation: keep a separate `scan` job, so a scanner failure does not mask deploy results and vice versa.

## CI kind job (D-05)

```yaml
  kind:
    runs-on: ubuntu-24.04            # public repo: 4 vCPU / 16 GiB [ASSUMED: current GitHub standard runner spec]
    timeout-minutes: 30
    needs: [go]
    env: {KIND_VERSION: 0.33.0, KUBECTL_VERSION: 1.37.2}
    steps:
      - checkout (SHA-pinned as existing)
      - name: install pinned kind and kubectl with checksum verification   # curl + sha256sum -c, like gitleaks
      - name: build Sentinel images                    # docker build -f deployments/docker/Dockerfile -t sentinel-app:ci .
      - name: create kind cluster                      # kind create cluster --name sentinel --config deployments/k8s/kind-cluster.yaml --wait 120s
      - name: load Sentinel images                     # kind load docker-image sentinel-app:ci sentinel-web:ci --name sentinel
      - name: create namespace and secret              # python3 -B scripts/k8s-secrets.py (generates private file in $RUNNER_TEMP)
      - name: apply kind overlay                       # kubectl apply -k deployments/k8s/overlays/kind
      - name: wait for jobs and workloads              # kubectl wait --for=condition=complete job --all --timeout=300s; kubectl rollout status sts/… deploy/… --timeout=300s
      - name: base renders and validates server-side   # kubectl apply -k deployments/k8s/base --dry-run=server --validate=strict
      - name: smoke event end to end                   # scripts/k8s-smoke.sh (below)
      - name: diagnostics on failure
        if: failure()                                  # allowed: guard must permit exactly this `if:`
        run: kubectl get pods -A -o wide; kubectl describe pods -n sentinel; kubectl logs …--tail=200
      - name: tear down
        if: always()
        run: kind delete cluster --name sentinel
```
- **Tags:** CI and local overlays should share one fixed local tag (e.g. `sentinel-app:kind`), or the job should run `kustomize edit set image` in a temp copy. Keep it simple: a fixed `kind` tag with `imagePullPolicy: Never`.
- **Smoke (`scripts/k8s-smoke.sh`, bounded):**
  1. port-forward postgres, ingest and query-api (or web) to loopback ports, and wait until they are listening;
  2. run `go run ./tools/keyctl ensure --tenant smoke --scopes events:read,events:write --out $RUNNER_TEMP/smoke.key` with PG env;
  3. POST one canonical event, with a fresh `event_id` and an `occurred_at` of now, to `/api/v1/events:batch`, and assert `202` and `accepted_count==1`;
  4. mint a viewer JWT with `dev-jwt` (local mode, same JWT secret), then poll `GET /api/v1/events/{id}` for up to 60 s and assert 200. This proves ingest → Kafka → event-writer → ClickHouse → query-api;
  5. for the detector path, send the generator `auth-brute-force` scenario (`sentinel-generator send --scenario auth-brute-force --url … --tenant smoke --key-file …`) and poll `GET /api/v1/alerts?rule_id=…` for an alert, bounded at 120 s. The scenario's events must advance the event-time watermark; reuse the phase4-browser fixture approach, which handles drain markers;
  6. kill every port-forward on exit (trap).
- **Time budget** [ASSUMED estimates]: install ~10 s; image build ~3-5 min cold; cluster create ~1-2 min; image load ~30 s; node pulls of kafka, clickhouse, postgres, redis and prometheus ~2-4 min; rollout ~2-4 min; smoke ~2 min. That is about 12-18 min, so `timeout-minutes: 30` is enough. Docker Hub pulls by the kind node are anonymous, so rate limits are a residual risk.
- **Guard (`scripts/test_phase6_guards.py`):** follow `test_phase5_guards.py` and assert the closed job text, exactly as `PHASE5_JOB` does:
  - `timeout-minutes` ≤ 30;
  - the only `if:` lines are `if: failure()` on the diagnostics step and `if: always()` on teardown;
  - no `continue-on-error` and no `|| true`;
  - the pinned versions and checksums appear exactly once.

  Add the guard step to the `python` job, as the earlier phases did.
- **Static job `k8s-manifests` (fast, ~1 min):** install pinned kubectl (checksum), then `kubectl kustomize deployments/k8s/base | (cd backend && go run ./tools/k8scheck --profile base)`, the same for overlays/kind, and the k8scheck unit tests.

## Demo script (spec §17 → `scripts/demo.sh`)

**Recommended stack: `bench/stack.py up --run demo-<UTCstamp>`.** This gives:
- isolated project `sentinel-bench-demo-…`, refusing the protected stacks;
- private generated env and secrets under `.local/bench/<run>/`;
- Prometheus (39090) and Grafana (33000);
- 3 detector replicas for step 7;
- 2 ingest replicas (38080/38081) and 2 query replicas (38090/38091);
- an operator tenant `bench-<run>` (ADR 0014 note);
- step 8 can then run `bench/run.py run --scenario overload --run <same id> --keep-up` against the same running stack (`_running_info` reuse).

The cost is the bench floors: **15 GiB disk and 6 GiB MemAvailable**, with 8.1 GiB of limits in total. The host often has less, so this is a real risk (Open Question 5). The alternative is a lighter `sentinel-demo-<id>` project, built from base + observability Compose files + a new port-remap overlay using `!override`, with its own private env. That is more new code, and step 8 would then not be the real bench scenario.

| # | Spec step | Command(s) (existing unless noted) | Assertion |
|---|-----------|-------------------------------------|-----------|
| 1 | Start + readiness | `cd generator && uv run --locked python ../bench/run.py up --run demo-<id>` (= `make bench-up RUN=…`) | Exit 0. `/readyz` 200 on every app ops endpoint via `docker compose -p … exec` or the System API. All containers healthy (stack.up already waits) |
| 2 | Dashboard + counts | **New:** dashboard served via an added nginx service (a `deployments/compose/docker-compose.demo.yml` reusing the K8s `default.conf`, or phase4-acceptance's proxy pattern). `GET /` returns index.html. `GET /api/v1/metrics/summary` with a viewer JWT | 200 with numeric counts (initially 0). HTML contains the app root |
| 3 | Benign traffic into ClickHouse | `keyctl ensure` (PG 35432) then `sentinel-generator send --count 1000 --url http://127.0.0.1:38080 --tenant <t> --key-file …`. `make seed` must not be used (protected stack) | 1000 accepted, then ClickHouse `uniqExact(event_id)` for the run = 1000 within 60 s (`seed.py` logic, parameterized), and a tenant-scoped `GET /api/v1/events?...` returns items |
| 4 | Auth burst + port scan | `sentinel-generator send --scenario auth-brute-force …` and `--scenario port-scan …` (or `all`), with drain markers so watermarks advance | 202s. Expected alert IDs computed from `--dry-run` expectations |
| 5 | Live SSE + evidence | `curl -N --max-time 60 -H "Authorization: Bearer $ANALYST" …/api/v1/alerts/stream` in the background before step 4, then `GET /api/v1/alerts/{id}` | The stream contains `data:` frames with the expected alert IDs. Detail has `rule_id` and evidence event IDs |
| 6 | Ack → resolve, audit, roles | `PATCH /api/v1/alerts/{id}` with analyst `{status:"acknowledged",version:n}`, then `resolved`. Viewer PATCH | 200, 200. History/audit shows both transitions with the subject. Viewer gets 403. Stale version gets 409 |
| 7 | Detector restart + backlog | `docker stop sentinel-bench-<run>-detector-2`, send a scenario burst, observe lag via `GET /api/v1/metrics/lag` (operator admin/analyst) or Prometheus `sentinel_kafka_consumer_lag`, `docker start …-detector-2` | Lag > 0 or partitions reassigned while stopped. After restart, max detector lag returns to 0 within a bound (e.g. 120 s), and the burst's expected alerts all exist exactly once in PG |
| 8 | Bounded perf + Grafana | `bench/run.py run --scenario overload --run <id> --keep-up` (~75 s load). **Add a `--results-dir` option** so demo output goes to `.local/demo/<id>/results` instead of `benchmarks/results` (today `RESULTS` is fixed and same-date reports refuse without `--supersede`). Grafana: `GET /api/search?query=Sentinel` (basic auth from private env), `GET /api/dashboards/uid/<uid>`, then `POST /api/ds/query` with the panel PromQL for rate, lag and latency | report.py exits 0 (reconciled). The dashboard exists with the expected panel titles. Each panel query returns ≥1 non-empty series |
| 9 | Real benchmark report | Print the links and key rows of `benchmarks/results/2026-11-20-*.md` plus the fresh demo report. Point to ADR 0011/0013 for at-least-once and idempotency | Files exist, and their git SHA line matches the committed report. The demo prints the "scaling bottleneck" sentence quoted from `benchmarks/README.md`, not invented text |
| — | Teardown | `bench/run.py down --run …` then `purge --confirm` (trap, always) | Project gone. No `sentinel` / `sentinel-p4-demo-*` resources touched (assert `docker compose ls` before and after) |

**Time bound** [ASSUMED estimates]: cold build plus up ~6-10 min; steps 2-7 ~5-8 min, with alert finalization waits bounded by watermark drains; overload ~2-3 min including report; teardown ~1 min. Wrap the whole script in `timeout --foreground 45m`, like the phase4 script's 600 s self-wrapper.

**Clean-checkout constraints (D-09):** `git clone` into `$(mktemp -d)` and run `bash scripts/demo.sh` there. Prerequisites are Docker, Go, uv, Node and make.
- `.env` is not needed, because bench generates a private env. The script must also not require the root `.env`.
- JWT keys are generated inside the private env.
- `web/dist` is built by `npm ci && npm run build` inside the clone, or by the web image.
- Output goes into the clone's `.local/`.
- The protected stacks are untouched, and the run refuses if ports 38080-39090 or 33000 are already in use.

**Should demo.sh run in CI?** Not recommended as a required job. ~30-45 min plus the bench memory floor is above a bounded budget. The kind smoke plus the existing compose and phase4 jobs already cover the path.

## DEP-04 doc gap audit (spec §16 and §18 vs current docs)

| Required item | Current state | Gap |
|---------------|--------------|-----|
| README accurate status | Says "Dashboard login, alert query/triage APIs and SSE remain Phase 4 work, not started" and "Phase 4 is not started" | **Stale.** Rewrite intro and status |
| Prerequisites | Docker+Compose, Go 1.26 (selects 1.26.9), Node 22.12+, Python 3.13 + uv, make | Add kind/kubectl (pinned) for K8s, and the disk/RAM floors |
| Exact version matrix | Absent | **Missing:** a table of Go toolchain, Node, Python, uv, every image tag+digest (Kafka 4.3.1, CH 26.3.47.6, PG 18.6, Redis 8.10.2, Prometheus 3.15.1, Grafana 13.2.5, Jaeger 2.22.0, nginx, distroless), kind/kubectl/kindest node, scanners. Consider a guard that compares it to compose pins |
| Ports | Table of compose ports present; missing Grafana 13000, Prometheus 19090, Jaeger 16686, bench ports and K8s port-forward ports | Partial |
| `.env.example` setup | Present | OK (mention generated JWT key) |
| Start/stop | Present | OK |
| curl API usage | Only `/healthz` and `/readyz` examples | **Missing:** POST events:batch with key, GET events/alerts, PATCH alert, SSE `curl -N`, with tokens from dev-jwt (kept private) |
| Demo login/keys (dev only) | keyctl and dev-jwt documented (README, operations.md) | Consolidate into README "Development credentials" with the dev-only warning. The dashboard login flow (paste token) is not in the README |
| Dashboard URL | **Absent** (only vite `npm run dev` proxy to 8081, not documented in README; the phase4 proxy is in demo.md) | **Missing** |
| Troubleshooting | Scattered in operations.md (detector refuses to start, etc.) | **Missing** consolidated section: ports busy, resource gate, Kafka retention/partition mismatch, expired checkpoint history, Redis fail-closed 503s, 429s, k8s CrashLoop during migration, billing-locked CI |
| Known limitations | Partly in benchmarks/README and threat model | **Missing** consolidated: single-broker compose not HA; no TLS; dev-only tokens/no IdP; non-idempotent producers duplicates; fresh-deploy PinRetention alert; legacy wedged partitions (05-20 follow-up 5) |
| Architecture diagram | Mermaid in docs/architecture.md; README has none | Add or link a diagram from README, plus a K8s deployment diagram in architecture.md. architecture.md intro still says "the real benchmark run is pending" and that "Complete alert APIs … belong to Phase 4": **stale** |
| Benchmark reproduction | benchmarks/README.md has it | README must link it. Every perf number must link to `benchmarks/results/2026-11-20-*.md` |
| docs/operations.md | Extensive (912 lines), header still Phase 4/5 status | Add K8s runbook (deploy, secrets, scale, broker loss, PVC reset), scanning/allowlist process, legacy wedged-partition entry |
| docs/threat-model.md | Pipeline/Phase 4/5 sections | Add K8s boundary (ClusterIP-only, port-forward, Secrets out-of-band, no TLS), CI supply chain (pinned SHAs, checksums, Trivy-action incident rationale, allowlist), §10 security checklist review table ("full security checklist reviewed" is a spec §14 exit check) |
| docs/demo.md | Phase 3 preserved-state demo + phase4 browser section | **Rewrite** around `scripts/demo.sh` and spec §17, keeping the preserved-state content as an appendix |
| ADRs | 0001-0014 | Add ADRs for K8s packaging (Kafka topology, exposure, secrets) and the vulnerability-scanning policy. `check-adrs.sh` needs Status/Context/Decision/Consequences headings and a README index entry |

## Resources (requests/limits sourcing)

Use measured values as the basis and label them as such. Never present a limit as a measurement.

| Workload | Measured peak RSS (bench 20261120a, docker stats, no page cache) | Existing cap (compose/bench) | Suggested K8s request / limit |
|----------|------|------|------|
| kafka | 644.2 MiB (177% CPU peak) | 1g / 2 CPU, heap 512m | 768Mi / 1Gi; cpu 250m / 2 |
| clickhouse | 897.4 MiB | 2g / 2 CPU | 1Gi / 2Gi; cpu 250m / 2 |
| postgres | 99.8 MiB | 512m / 1 CPU | 128Mi / 512Mi |
| redis | 40.3 MiB | 128m / 0.5 | 48Mi / 128Mi |
| ingest | 11.9-14.4 MiB | 384m / 1 | 32Mi / 384Mi |
| detector | 20.9-23.2 MiB | 256m / 1 | 32Mi / 256Mi |
| event-writer | 16.1-17.0 MiB | 384m / 1 | 32Mi / 384Mi |
| alert-writer | 13.5 MiB | 256m / 1 | 32Mi / 256Mi |
| query-api | 13.2-14.0 MiB | 256m / 1 | 32Mi / 256Mi |
| prometheus | 134.5 MiB | 512m | 192Mi / 512Mi |
| web nginx | not measured | — | 16Mi / 64Mi (**unmeasured, label as such**) |

The kind overlay working set is ~2.0 GiB measured for workloads, plus the kind control plane (unmeasured, ~0.7-1 GiB [ASSUMED]). The sum of limits is ~5.7 GiB. Limits are not reservations, and the single kind node's allocatable equals the host's.

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| ingress-nginx as default ingress | Gateway API / other controllers; ingress-nginx archived | Retirement announced 2025-11-11, final releases March 2026 | Do not adopt for new work |
| `aquasecurity/trivy-action@<tag>` | SHA-pinned or checksum-verified binary from immutable releases | March 2026 tag-hijack incident | Install binary like gitleaks |
| ZooKeeper Kafka / Strimzi for any K8s Kafka | KRaft-only (Kafka 4.x), plain StatefulSet viable | Kafka 4.0 removed ZooKeeper | D-01 feasible without operator |
| Pod ordinal parsed from hostname in a wrapper script | `apps.kubernetes.io/pod-index` label + downward API | Stable in K8s 1.32 | No custom entrypoint |
| kind ingress via extraPortMappings + ingress-nginx | cloud-provider-kind native Ingress/Gateway (v0.9.0+) | 2026 kind docs | Not adopted here (port-forward suffices) |

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | App binaries crash or stay unready (and recover) when schema/topics are missing, so restart-based convergence works | Pattern 2 | Long CrashLoopBackOff, so add initContainers |
| A2 | tern migrator takes an advisory lock (safe concurrent Job retries) | Pattern 2 | Use Job `parallelism: 1` (default) anyway |
| A3 | Official postgres/clickhouse/redis/nginx images run under the chosen securityContext on kind local-path PVCs | Pattern 2/4 | Pods fail; relax per image and document |
| A4 | `kind load docker-image` does not satisfy digest-pinned refs | Anti-patterns | Harmless (we let the node pull) |
| A5 | kindnet in kind v0.33.0 enforces NetworkPolicy | Pattern 4 | Optional policies silently no-op |
| A6 | CI time estimates (12-18 min) and local disk (+4-6 GiB) / control-plane RAM (~0.7-1 GiB) | CI, Pitfall 9 | Raise budget or free space |
| A7 | SSE through `kubectl port-forward` is not buffered or cut early | Pattern 4 | Use a node-local nginx port-forward alternative; verify with curl -N in the local run |
| A8 | New node:22.23.5-alpine pin (web multi-stage build) is acceptable | Standard Stack | Use Option B (host-built dist) |
| A9 | GitHub standard runner for public repos = 4 vCPU / 16 GiB | CI | kind + workloads might be tight on smaller runners |
| A10 | Echo GO-2026-6875/6872 are not exploitable given `ExtractIPDirect` and no Echo proxy/RateLimiter use | Scanning | If affected, upgrade path (Echo v5) or code change needed |

## Open Questions — RESOLVED

**Resolution recorded 2026-12-01:** All six questions below are resolved by authoritative CONTEXT amendments and the named plans. Original question/recommendation text is retained as historical research from2026-11-22; it is not a new approval request and cannot override the resolution.

1. **RESOLVED 2026-12-01 — CI proof uses the authorized mirror.** CONTEXT authorizes `ci` / `chocopie247/Sentinel`;06-10/06-12 require actual final-SHA all-job hosted success there. Origin billing does not block that route.
   - Historical question: **The CI billing lock** blocks DEP-03 entirely.
   - What we know: all jobs since at least 2026-11-20 are "not started".
   - Recommendation: the user fixes billing before the CI plans finish. Plans prove jobs locally in the meantime.
2. **RESOLVED 2026-12-01 — Non-production mode in both profiles (D-10).**06-04 sets `SENTINEL_PRIMARY.ENV=local` in base and kind;06-11 states production mode requires Postgres/Redis TLS, which this phase does not provide.
   - Historical question: **What `SENTINEL_PRIMARY.ENV` the base should carry.**
   - What we know: `production` requires TLS for PG and Redis, which the base does not provision; `local` is honest only for kind.
   - Recommendation: set `local` in both, with the base documented as an "HA topology reference, not a production deployment". Alternatively, put `local` only in the overlay and leave the base without the key, if config tolerates a missing key (verify).
3. **RESOLVED 2026-12-01 — Own fails, upstream reports (D-07a).**06-07/06-10 block high/critical findings in owned app/nginx images and dependencies, report upstream infra/observability findings and fail scanner/tool errors. No blanket ignores or automatic exception creation.
   - Historical question: **Whether to gate third-party infra images (Redis, PG, Kafka, ClickHouse) with Trivy.**
   - What we know: Redis has 48 unfixed HIGH findings (Debian base). Postgres has 1 CRITICAL + 123 HIGH unfixed OS findings plus 26 in the upstream `gosu` binary. Kafka and ClickHouse were not scanned. Gating would need well over 100 allowlist entries that are renewed indefinitely and that we cannot fix.
   - Recommendation: **fail** on HIGH/CRITICAL for Sentinel-built images (app, web/nginx). **Report-only** for pinned upstream infra images, with the reason recorded in the scanning ADR. This needs user sign-off, since D-07 says "fail on high/critical".
4. **RESOLVED 2026-12-01 — Severityless scanners fail on findings (D-07a).**06-07 blocks every reachable govulncheck finding and every pip-audit finding unless a specific dated justified scoped exception applies; package-only Go diagnostics remain visible. No further user confirmation is needed.
   - Historical question: **govulncheck and pip-audit have no severity.**
   - Recommendation: any reachable or known finding fails unless allowlisted. This is stricter than D-07, so confirm with the user.
5. **RESOLVED 2026-12-01 — Isolated bench and fixed resource floors (D-12).**06-08/06-09/06-12 use bench with three detectors and Prometheus/Grafana/Jaeger, requiring at least6GiB MemAvailable/15GiB disk. Free only regenerable caches; if still short stop and ask the user to free memory. Protected stacks remain untouched; no lighter replacement or lowered floor.
   - Historical question: **The demo stack's resource floor.**
   - What we know: the bench stack needs 6 GiB MemAvailable and 15 GiB disk, and the host frequently has less.
   - Recommendation: build on bench (the most reuse, and it is the real step-8 scenario). The user should confirm, or accept a lighter custom demo project.
6. **RESOLVED 2026-12-01 — Scan both default and integration-source reachability.**06-07 Task2 explicitly runs default and `-tags=integration` source scans under the same blocking D-07a policy, with06-10 CI guards enforcing both. The scan scope does not add `-test`; existing unit/race/integration suites remain required. Integration findings are not report-only.
   - Historical question: **Whether govulncheck should also scan `-tags=integration` and test code (`-test`).**
   - Recommendation: default build only (shipped binaries), plus `-tags=integration` as report-only.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Docker | kind, builds, demo | ✓ | 29.9.2, cgroup v2 | — |
| kind | DEP-01/05 local proof | ✗ | — | Install pinned v0.33.0 to `.local/bin` (D-04) |
| kubectl | all K8s | ✗ | — | Install pinned v1.37.2 (D-04) |
| helm | not used | ✓ | 3.21.4 | — |
| Go | builds, tools | ✓ | host 1.25.5, GOTOOLCHAIN=auto selects 1.26.9 (cached) | — |
| Node / npm | web | ✓ | 22.23.4 / 10.8.2 | — |
| uv | generator, pip-audit | ✓ | 0.9.18 | — |
| python3 (system) | guards | ✓ | 3.10.12 (`test_seed_scenarios` needs the 3.13 venv) | generator/.venv |
| Trivy | image scan | ✗ (system); research copy in session scratchpad | 0.76.2 | Install via checksum in CI |
| govulncheck / pip-audit | scans | via `go run` / `uvx` | v1.10.0 / 2.10.1 | — |
| gh | CI inspection | ✓ | 2.98.0 | — |
| Host resources | kind run | ⚠ | 16 CPU, 15.3 GiB RAM, MemAvailable ~4.0 GiB, ~14-16 GiB free disk | Free caches; run gate first |
| GitHub Actions | DEP-03 | Origin billing lock observed historically; ci-mirror proof route authorized | Actual final-SHA status must be checked | Existing `ci` mirror `chocopie247/Sentinel` per CONTEXT;06-10/06-12 require all hosted jobs green |

**Missing with no fallback:** None established for hosted execution by the origin billing observation; use and verify the authorized ci mirror. Any actual auth/service/resource failure during execution remains an explicit blocker, never a waived proof gate.
**Missing with fallback:** kind and kubectl (pinned install).

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Framework | Go `testing` + testify (backend); Python `unittest` (scripts/ guards, stdlib); Vitest (web, unchanged) |
| Config file | `backend/.golangci.yml`; guards discovered with `python3 -B -m unittest discover -s scripts -p <file>` |
| Quick run command | `cd backend && go test ./tools/k8scheck/... ./tools/pgmigrate/...` and `python3 -B -m unittest discover -s scripts -p 'test_phase6_guards.py'` and `python3 -B -m unittest discover -s scripts -p 'test_vuln_gate.py'` |
| Full suite command | `make test && make lint`, then `kubectl kustomize deployments/k8s/base \| (cd backend && go run ./tools/k8scheck --profile base)` (and the kind overlay), then the scanners via `scripts/vuln_gate.py`, then the local kind proof and `scripts/demo.sh` |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| DEP-01 | Base and overlay render; every workload has probes, limits and secrets by reference; no Secret rendered | static/unit | `kubectl kustomize deployments/k8s/{base,overlays/kind} \| go run ./tools/k8scheck --profile …`; `go test ./tools/k8scheck/...` | ❌ Wave 0 |
| DEP-01 | Overlay deploys and all workloads become Ready via probes | integration (kind) | CI `kind` job; locally `make k8s-up` (`kubectl wait` + `rollout status`, timeouts 300 s) | ❌ |
| DEP-01 | End-to-end smoke through K8s | integration | `scripts/k8s-smoke.sh` (event visible via query API ≤60 s; alert ≤120 s) | ❌ |
| DEP-01 | Base schema valid (not run) | integration | `kubectl apply -k deployments/k8s/base --dry-run=server --validate=strict` in the kind job | ❌ |
| DEP-02 | No NodePort, LoadBalancer, Ingress, hostPort or hostNetwork; base RF3/minISR2/3 replicas/PDB; overlay NOT-HA annotation | unit/static | k8scheck rules 1 and 5 with negative fixtures | ❌ |
| DEP-02 | Docs explain RF and min ISR | doc check | guard asserting the K8s doc contains the failure table and phrases ("min.insync.replicas=2", "not HA", "no lossless promise") | ❌ |
| DEP-03 | New jobs closed-text, pinned, no masks, budgets | unit (guard) | `python3 -B -m unittest discover -s scripts -p test_phase6_guards.py` | ❌ |
| DEP-03 | Scanner gate semantics (block/report/allowlist/expiry/stale/tool-error) | unit | `python3 -B -m unittest discover -s scripts -p test_vuln_gate.py` | ❌ |
| DEP-03 | Scanners pass on the tree after remediation | CI | `scan` job (govulncheck, npm audit, pip-audit, Trivy) | ❌ |
| DEP-03 | No `\|\| true` anywhere | existing | `scripts/check-pins.sh ci` | ✅ |
| DEP-04 | README has version matrix, ports, curl, dev creds, troubleshooting, limitations, bench link; perf numbers link to results | doc guard | new `scripts/test_docs.py`: required headings, every number near "events/s"/"p95" has a `benchmarks/results/` link, version matrix pins equal the compose and K8s pins | ❌ |
| DEP-04 | ADRs well-formed and indexed | existing | `scripts/check-adrs.sh` | ✅ |
| DEP-05 | Demo completes from a clean checkout | manual-ish E2E (heavy) | `d=$(mktemp -d); git clone . "$d/s" && cd "$d/s" && bash scripts/demo.sh`, output captured in SUMMARY | ❌ |
| DEP-05 | demo.sh refuses protected projects and busy ports, and has a bounded timeout | unit | `scripts/test_demo.py` (dry-run seams like bench `DryRunRunner`) | ❌ |

### Sampling Rate
- **Per task commit:** the quick run command, plus gofmt and golangci-lint on touched Go.
- **Per wave merge:** `make test`, `make lint`, the k8scheck renders for both profiles, `scripts/check-pins.sh`, `scripts/check-adrs.sh`, and all `scripts/test_*.py`.
- **Phase gate:** local kind proof (once), the clean-checkout `demo.sh` run, and all final-SHA hosted CI jobs green including `kind`, `k8s-manifests` and every `scan` group on the authorized ci mirror. Historical origin billing does not waive or preclude mirror proof.

### Wave 0 Gaps
- [ ] `backend/tools/k8scheck/` + fixtures + tests
- [ ] `backend/tools/pgmigrate/` + test (wraps `database.Migrate`; integration test may reuse testcontainers PG)
- [ ] `scripts/vuln_gate.py` + `scripts/test_vuln_gate.py` + `security/vuln-allowlist.json`
- [ ] `scripts/test_phase6_guards.py`
- [ ] `scripts/test_docs.py` (DEP-04 doc guard)
- [ ] `scripts/test_demo.py` (demo safety seams)
- [ ] Pinned kind/kubectl local install (D-04)

## Security Domain

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | yes | Existing: hashed API keys (keyctl), HS256 dev JWT. K8s adds the Secret delivery only |
| V3 Session Management | limited | Short-lived (≤15 m) tokens; no change |
| V4 Access Control | yes | Server-side roles/tenant (existing). K8s: ClusterIP-only, port-forward loopback, optional NetworkPolicy |
| V5 Input Validation | yes | Existing contracts/validation. No change |
| V6 Cryptography | yes | `secrets.token_urlsafe` for generated secrets; never hand-roll |
| V10 Malicious code / supply chain | yes | SHA-pinned actions, checksum-verified binaries, digest-pinned images, scanners + dated allowlist |
| V14 Configuration | yes | Secrets out of git and out of rendered manifests; non-root, seccomp RuntimeDefault, drop ALL caps, readOnlyRootFilesystem for app pods |

### Known Threat Patterns for this stack

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Datastore exposed via NodePort/LoadBalancer | Information disclosure | ClusterIP-only + k8scheck rule + no Ingress controller |
| Secret leaked through rendered manifests or logs | Information disclosure | Imperative Secret from private 0600 file; no `kind: Secret` in output; never echo |
| Compromised CI action tag (Trivy incident) | Tampering | SHA pins (existing), checksum-verified binaries, no trivy-action |
| Spoofed X-Forwarded-For / identity headers via gateway | Spoofing | nginx overwrites XFF with peer and blanks X-Tenant/X-Role (phase4.conf); `echo.ExtractIPDirect` |
| Vulnerable dependency shipped | Tampering/DoS | govulncheck/npm/pip-audit/Trivy gates; allowlist expiry |
| Container breakout privilege | Elevation | runAsNonRoot (uid 65532 distroless), allowPrivilegeEscalation false, capabilities drop ALL, seccomp RuntimeDefault |
| Unbounded resource use | DoS | requests/limits on every container (k8scheck), existing app bounds |

## Sources

### Primary (HIGH confidence)
- kind v0.33.0 release (assets, sha256, node images): github.com/kubernetes-sigs/kind/releases/tag/v0.33.0 via `gh api`
- dl.k8s.io stable.txt, stable-1.37.txt, kubectl v1.37.2 sha256
- apache/kafka 4.3.1 source: docker/jvm/launch, docker/resources/common-scripts/{run,configure,configureDefaults}, core/.../KafkaDockerWrapper.scala (via `gh api`)
- Kafka 4.3 KRaft operations docs: https://kafka.apache.org/43/operations/kraft/
- Trivy releases (v0.76.2 immutable, checksums) via `gh api`; Trivy filtering docs https://trivy.dev/latest/docs/configuration/filtering/
- proxy.golang.org golang.org/x/vuln @latest (v1.10.0); PyPI pip-audit JSON (2.10.1); go.dev/dl JSON (go1.26.11); nodejs.org dist index
- Local tool runs this session: govulncheck v1.10.0, npm audit, pip-audit 2.10.1, Trivy 0.76.2 (remote image scans)
- Repo files: compose files, Dockerfile, Makefile, ci.yml, guards, config.go, migrator.go, chmigrate, keyctl, dev-jwt, bench/*, docs/*, ADRs 0010-0014, benchmarks results

### Secondary (MEDIUM confidence)
- Kubernetes blog: Ingress NGINX retirement https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/ and statement https://kubernetes.io/blog/2026/01/29/ingress-nginx-statement/
- kind ingress guide (cloud-provider-kind native ingress): https://kind.sigs.k8s.io/docs/user/ingress/
- StatefulSet pod-index label stable v1.32: https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/ , KEP-4017 https://www.kubernetes.dev/resources/keps/4017/
- Trivy supply-chain advisory GHSA-69fq-xp46-6x23: https://github.com/aquasecurity/trivy/security/advisories/GHSA-69fq-xp46-6x23
- kubectl kustomize `--load-restrictor`: https://kubernetes.io/docs/reference/kubectl/generated/kubectl_kustomize/

### Tertiary (LOW confidence)
- Exact ingress-nginx final-release date (sources disagree: March 13 vs 19, 2026)
- `kind load` vs digest-pinned images behaviour on v0.33.0 (from memory of upstream issues)

## Metadata

**Confidence breakdown:**
- Standard stack and pins: HIGH. All verified against registries and releases this session.
- Kafka StatefulSet design: MEDIUM-HIGH. Image behaviour verified from 4.3.1 source; probe timings and convergence need the local run.
- Scanning state: HIGH. Tools were actually run on today's tree and images.
- Demo mapping: MEDIUM. Commands exist; stack choice depends on the host resource floor.
- Docs gaps: HIGH. Read directly.

**Research date:** 2026-11-22
**Valid until:** ~2026-12-06 for scanner results (advisories move weekly); ~2026-12-22 for tool pins.
