# Phase 6: Kubernetes, Hardening & Docs - Context

**Gathered:** 2026-11-22
**Status:** Ready for planning

<domain>
## Phase Boundary

A reviewer can deploy Sentinel to a local Kubernetes cluster (`kubectl apply -k` on a kind overlay), trust CI to catch regressions (including dependency, image and secret scanning and a real kind deployment), and reproduce the full spec §17 demo from the documentation alone. Requirements: DEP-01..DEP-05. No new product capability: the five Go services, dashboard, generator and observability stack already exist; this phase packages, hardens, proves and documents them.

</domain>

<decisions>
## Implementation Decisions

### Kafka on Kubernetes
- **D-01:** Plain Kafka KRaft **StatefulSet** in Kustomize (no Strimzi, no operator, no new dependency). Same pinned Kafka image as Compose.
- **D-02:** **Base = 3 brokers**, topics with replication factor 3, `min.insync.replicas=2`; producers keep acks=all (all ISR) per ADR 0013. The K8s docs explain RF/min ISR, what survives one broker loss, and that there is no lossless promise on complete single-broker disk failure (spec §6.3).
- **D-03:** **kind overlay patches Kafka to 1 broker** (RF 1, min ISR 1), clearly labelled **not HA**, to fit local RAM. The overlay must not silently weaken the base: the 3-broker base must render and be validated (kustomize build + schema/policy checks) even though it is not run locally.

### Local cluster and proof
- **D-04:** **kind** is the local cluster. Pinned `kind` and `kubectl` versions (and the `kindest/node` image by digest) are approved by this decision; install them locally as pinned user binaries (no system-wide changes, no package-manager upgrades of other tools).
- **D-05:** Proof is **both local and CI**: run the overlay on this machine once (subject to the read-only resource gate; RAM/disk are currently tight, so free regenerable caches first, never prune shared Docker data or touch the protected `sentinel` / `sentinel-p4-demo-*` stacks), AND add a **GitHub Actions kind job** that creates the cluster, builds/loads the images (`kind load`), runs `kubectl apply -k` on the overlay, waits for every Deployment/StatefulSet to become Ready via its probes, and sends a smoke event end-to-end (ingest → Kafka → writer/detector → query API), failing on any non-ready workload. No `|| true`, bounded timeouts, guarded like the other CI jobs.

### Dependency and image scanning in CI
- **D-06:** Language scanners: **govulncheck** (Go, reachability-aware), **npm audit** (web), **pip-audit** (generator/bench). Plus **Trivy** scanning the built container images. Gitleaks secret scanning stays.
- **D-07:** Policy: **fail on high/critical**; lower severities are reported (visible in the job log/summary) but do not fail. Any accepted exception must be an explicit, dated, justified allowlist entry in the repo (no blanket ignores). Tool versions and GitHub Actions pinned (SHA for actions).

### Demo deliverable
- **D-08:** **`docs/demo.md` + `scripts/demo.sh`.** The script runs the spec §17 steps automatically on an isolated stack (own Compose project, never the protected `sentinel` stack), asserts each step's observable result, and exits non-zero on any failure. Steps 8–9 reuse the existing bench tooling / committed benchmark results rather than duplicating them; the Grafana step verifies panels via the Grafana/Prometheus API.
- **D-09:** DEP-05 proof = one run of `scripts/demo.sh` **from a clean checkout** (fresh clone into a temp dir), output recorded in the plan SUMMARY. No asciinema/GIF recording. Whether demo.sh also runs in CI is Claude's discretion (only if it fits a bounded job budget).

### Amendments after research (user decisions, 2026-11-22)
- **D-07a (amends D-07):** Scan gate = "Own fails, upstream reports". Images we build (app image, nginx web image) and our dependencies fail CI on high/critical; a dependency-bump plan must land first (Go 1.26.11, Echo 4.16.6, brotli v1.2.7, klauspost/compress v1.20.2, nginx 1.30.7-alpine, certifi 2026.10.18, undici/zod non-major fixes — re-verify at plan time). Upstream third-party images (Redis, Postgres, Kafka, ClickHouse, observability) are scanned and reported but do not fail CI. govulncheck (reachable) and pip-audit findings fail unless covered by an explicit dated, justified allowlist entry (these tools report no severity).
- **D-10:** Environment mode: the K8s base and kind overlay use a **non-production** mode (TLS to Postgres/Redis not required). The K8s docs and known limitations state that a real production deployment must enable production mode, which requires Postgres/Redis TLS (not delivered in this phase).
- **D-11:** New image pin **approved**: `node:22.23.5-alpine` (by digest, re-verify at plan time) for a multi-stage nginx web image that builds `web/dist` itself (clean checkout and CI kind job need no host Node build).
- **D-12:** `scripts/demo.sh` uses the **isolated bench stack** (`bench/stack.py`, 3 detectors, Prometheus/Grafana/Jaeger; floors ≥6 GiB MemAvailable, ≥15 GiB disk). Before the clean-checkout run, free only regenerable caches; if still short, stop and ask the user to free memory. Never call `make dev-up`/`seed`/`seed-scenarios` (they target the protected `sentinel` stack).
- **Note:** hosted Actions on origin `6sLOGAN78/Sentinel` are blocked by a billing lock (user's account matter); hosted CI evidence continues to come from the `ci` mirror `chocopie247/Sentinel` (green at dbfc90a). ingress-nginx is retired — do not use it; serve the dashboard via the pinned nginx (reusing phase4.conf SSE settings) and `kubectl port-forward`. Do not use `trivy-action` (tags hijacked March 2026); use the checksum-verified Trivy binary.

### Claude's Discretion
- Manifest layout (`deployments/k8s/base`, `overlays/kind`), labels, namespaces; how config (ConfigMap) vs secrets (Secret) are split — secrets must never be committed (generate from a gitignored env file or create in the CI job), API keys stay hashed.
- Ingress for the dashboard/query API on kind (controller choice, SSE-safe settings: no buffering, long read timeouts), or port-forward only; Kafka, ClickHouse, PostgreSQL, Redis and Prometheus must be ClusterIP-only (DEP-02), with a check that enforces it (e.g. a manifest test that no such Service is NodePort/LoadBalancer/ingress-routed).
- Probes map to the existing `/healthz` / `/readyz` ops endpoints; resource requests/limits derived from the measured bench caps (compose bench limits, 05-20 results) where available, never invented numbers presented as measurements.
- Observability in K8s (Prometheus/Grafana/Jaeger in-cluster or optional overlay), migrations as Jobs/initContainers, and image tagging for kind.
- Docs restructuring needed for DEP-04 (README version matrix, ports, curl examples, dev-only demo credentials, troubleshooting, limitations, benchmark reproduction; architecture diagram; threat model; operations runbook) — every performance claim must link to a committed benchmark result file.
- Folding Phase 5 follow-ups that are documentation-only (legacy-wedged-partition runbook entry; Overview `partial_coverage` wording if it is copy only) into DEP-04 work.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Product intent and acceptance
- `spec.md` §6.3 — Kafka topics, RF per environment, acks=all, no lossless promise on single-broker disk failure
- `spec.md` §10 — security requirements (tenant from verified identity, roles, hashed keys, no committed secrets)
- `spec.md` §14 "Phase 6 — Kubernetes, Hardening, Documentation" — deliverables and exit checks
- `spec.md` §15 — CI required checks (no `|| true`, bounded integration smoke)
- `spec.md` §16 — make targets and README contents
- `spec.md` §17 — the demo script DEP-05 must complete
- `spec.md` §18 — Definition of Done and final project acceptance
- `.planning/REQUIREMENTS.md` — DEP-01..DEP-05
- `.planning/ROADMAP.md` — Phase 6 goal, success criteria, research flag (Kafka on K8s, kindest/node tag, ingress SSE annotations)

### Existing decisions that constrain this phase
- `docs/decisions/0013-non-idempotent-bounded-producers.md` — producers acks=all, DisableIdempotentWrite; dedupe absorbs duplicates
- `docs/decisions/0014-operator-tenant-allowlist.md` — `SENTINEL_AUTH.OPERATOR_TENANTS` must be set per deployment (fails closed)
- `docs/decisions/0010-observability-and-tracing.md` — metrics/tracing config, ports, sampling
- `docs/decisions/0011-benchmark-method.md` — benchmark claims and where numbers come from
- `docs/decisions/0007-event-time-state-pin-recovery.md`, `docs/decisions/0012-detector-history-recovery.md` — detector recovery and retention hazards (pin retention; K8s retention settings must keep them safe)
- `.planning/phases/06-kubernetes-hardening-docs/06-RESEARCH.md` — versions/digests, Kafka StatefulSet design, scanner baseline, demo step mapping, doc gaps
- `docs/decisions/README.md` — ADR index and format (check-adrs.sh)

### Current deployment, CI and docs
- `deployments/docker/Dockerfile` — multi-stage, pinned golang + distroless nonroot images (reuse for K8s)
- `deployments/compose/docker-compose.yml`, `docker-compose.observability.yml`, `docker-compose.bench.yml` — current topology, env keys, ports, limits
- `.github/workflows/ci.yml` — existing jobs (go, web, python, schema, hygiene, secrets, integration, phase3, phase4*, phase5, compose-smoke) and guard conventions
- `scripts/test_phase3_guards.py`, `scripts/test_phase4_guards.py`, `scripts/test_phase5_guards.py` — CI policy guards (closed job text, no skip/mask, budgets)
- `scripts/check-resources.sh` — read-only resource gate (never prunes)
- `README.md`, `docs/architecture.md`, `docs/operations.md`, `docs/threat-model.md`, `docs/demo.md` — DEP-04 targets
- `benchmarks/README.md`, `benchmarks/results/2026-11-20-*` — the benchmark files performance claims must link to
- `.planning/phases/05-observability-resilience-scale/05-20-SUMMARY.md`, `05-VERIFICATION.md` — Phase 5 follow-ups

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- One Dockerfile builds all five binaries on distroless nonroot — basis for K8s images loaded into kind.
- Ops listeners per service (ports 9101–9105) already serve `/healthz`, `/readyz`, `/metrics` — direct probe targets.
- `bench/stack.py` already renders an isolated multi-replica Compose project with a private generated env (pattern for an isolated demo stack in `scripts/demo.sh`).
- Generator scenario flags (`make seed`, `make seed-scenarios`, auth-burst and port-scan scenarios) cover demo steps 3–4; `make bench` covers step 8; committed results cover step 9.
- `observability/` (Prometheus rules, Grafana dashboards as code, promtool tests) can be mounted into in-cluster ConfigMaps.

### Established Patterns
- Every CI job is guarded by a closed-text Python guard test; new jobs (kind deploy, scanning) need equivalent guards (no `if: false`, `continue-on-error`, `|| true`, budgets fixed).
- Pinned versions everywhere (images by digest, actions by SHA, lockfiles); new tools need explicit approval — D-04/D-06 grant it for kind, kubectl, kindest/node, govulncheck, pip-audit, Trivy.
- Protected local stacks (`sentinel`, `sentinel-p4-demo-*`) must never be touched; isolated project names only.

### Integration Points
- `Makefile` (new targets e.g. `k8s-up`/`k8s-down`/`demo`), `.github/workflows/ci.yml` (new jobs), `deployments/` (new `k8s/`), docs listed above.

</code_context>

<specifics>
## Specific Ideas

- Kafka base 3 brokers / RF 3 / min ISR 2; kind overlay 1 broker labelled not HA.
- Scanning fails on high/critical only, with explicit dated allowlist for exceptions.
- No demo recording; the clean-checkout run of `scripts/demo.sh` is the proof.

</specifics>

<deferred>
## Deferred Ideas

- Strimzi / operator-managed Kafka — possible future production hardening.
- Helm chart (spec allows "manifests/Helm"; Kustomize chosen).
- asciinema/GIF demo recording for the portfolio README.
- Phase 5 code follow-ups (report.py per-publication label + unique first-detection delay, DetectionDecision replay flag, log-start-offset metric, sustained steady-window fresh-topic zeros) — not in DEP scope unless needed for a DEP-04 claim.
- Optional Phase 7 (Aegis adapter, ML scorer) — v2.

</deferred>

---

*Phase: 06-kubernetes-hardening-docs*
*Context gathered: 2026-11-22*
