# Phase 06: Kubernetes, Hardening & Docs - Pattern Map

**Mapped:** 2026-12-01
**Files analyzed:** 37 target entries (directory families and paired artifacts are grouped)
**Analogs found:** 32 / 37 target entries have reusable patterns; 5 entries have no close analog
**Strong analog families:** 5

## Scope and precedence

Later decisions in CONTEXT override stale research questions: D-07a means own images/dependencies fail and upstream image findings report; reachable govulncheck and pip-audit findings fail unless explicitly allowlisted. Remediation lands before enabling gates. D-10 chooses non-production mode. D-11 approves a pinned Node multi-stage web image. D-12 requires the isolated bench stack, three detectors, observability and floors of 6 GiB MemAvailable / 15 GiB disk. Hosted CI evidence can come from the existing `ci` mirror despite origin billing lock.

No product UI changes are required. Frontend CI/dependency/image work does not imply component or UX scope. Phase 5 follow-ups are documentation-only. Use nginx plus port-forward, never ingress-nginx or trivy-action.

No repository AGENTS.md or local .codex/skills/.agents/skills was found. CLAUDE.md was read; generated scaffold stack notes are stale, so actual current deployment/tool files govern. This artifact is part of the invoked GSD planning workflow.

## File Classification

Exact = same role/flow or direct modification; role-match = structural reuse; partial = behavior reused across formats; none = new domain behavior. Paths/names below are proposed planning targets, not existing Kubernetes conventions.

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|---|---|---|---|---|
| `backend/go.mod`, `backend/go.sum` | config | batch | existing module and Dockerfile build inputs | exact |
| `web/package.json`, `web/package-lock.json` | config | batch | existing npm scripts/lockfile | exact |
| `generator/uv.lock`, `generator/requirements.txt` | config | transform | existing locked/exported dependency files | exact |
| `deployments/docker/Dockerfile` | config | batch | same file, lines 1-27 | exact |
| `deployments/docker/web.Dockerfile` | config | batch | app Dockerfile multi-stage build | role-match |
| `.dockerignore`, `.gitignore` | config | file-I/O | existing private-file exclusions | exact |
| `deployments/compose/docker-compose.yml`, `scripts/test_stack_config.py` | config/test | event-driven/transform | existing topic-init and stack guards | exact |
| `deployments/k8s/base/kustomization.yaml`, `namespace.yaml` | config | transform | no Kustomize tree | none |
| `deployments/k8s/base/kafka/**` manifests | config | event-driven | Compose lines 17-73, config only | partial |
| `deployments/k8s/base/kafka/topic-init.sh` | utility | batch | Compose inline script lines 65-73 | exact |
| `deployments/k8s/base/{clickhouse,postgres,redis}/**` | config | CRUD/request-response | Compose lines 75-113 | partial |
| `deployments/k8s/base/apps/**` | config | event-driven | Compose five app definitions | partial |
| `deployments/k8s/base/jobs/**` | config | batch | Compose migration service, Go tools | partial |
| `deployments/k8s/base/prometheus/**` and optional config copies | config | batch/file-I/O | observability/prometheus/prometheus.yml | partial |
| `deployments/k8s/base/web/**` and `default.conf` | config | streaming | deployments/proxy/phase4.conf | partial |
| `deployments/k8s/overlays/kind/kustomization.yaml` | config | transform | no Kustomize overlays | none |
| `deployments/k8s/overlays/kind/kafka-single-broker.yaml` | config | transform | Compose single-broker settings only | partial |
| `deployments/k8s/overlays/kind/local-images.yaml`, `kind-cluster.yaml` | config | batch | no kind/image patch convention | none |
| `backend/tools/k8scheck/main.go` | utility | transform | chmigrate CLI boundary only | role-match |
| `backend/tools/k8scheck/*_test.go`, `testdata/**` | test | transform | CLI tests structurally; policy fixtures are new | role-match |
| `backend/tools/pgmigrate/main.go` and tests | utility/test | batch | tools/chmigrate/main.go and tests | exact |
| `scripts/k8s-secrets.py` | utility | file-I/O | bench/stack.py private env creation | exact |
| `scripts/k8s-smoke.sh` and optional install/lifecycle helpers | utility | request-response/batch | bench bounded runner/readiness/auth | partial |
| `scripts/vuln_gate.py` scanner semantics | utility | transform | no scanner normalizer/gate | none |
| `scripts/test_vuln_gate.py` and JSON fixtures | test | transform | phase5 negative/mutation testing style | role-match |
| `security/vuln-allowlist.json` | config | transform | no dated exception schema | none |
| `scripts/test_phase6_guards.py` | test | transform | scripts/test_phase5_guards.py | exact |
| `scripts/test_docs.py` | test | transform | phase5 stdlib source guards and check-adrs.sh | role-match |
| `scripts/demo.sh`, `scripts/test_demo.py` | utility/test | event-driven | bench stack/CLI and injected runner tests | partial |
| `deployments/compose/docker-compose.demo.yml` | config | request-response | phase4-acceptance proxy service | role-match |
| `bench/run.py` and `generator/tests/test_bench_stack.py` | utility/test | batch | existing results args and fake runner | exact |
| `Makefile` | config | batch | existing help, timeout, confirmation conventions | exact |
| `.github/workflows/ci.yml` | config | batch | existing go/web/python/secrets/phase5 jobs | exact |
| `scripts/check-pins.sh` | utility | transform | same file's image/CI pin guards | exact |
| `README.md`, `docs/{architecture,operations,threat-model,demo}.md` | config (docs) | transform | existing docs and benchmark evidence tables | exact |
| `docs/kubernetes.md` (proposed) | config (docs) | transform | operations runbook | role-match |
| `docs/decisions/0015-*.md`, `0016-*.md` and ADR index | config (docs) | transform | ADR 0014 headings and index | role-match |

The table covers 37 target entries: 32 with structural or behavioral analogs and 5 without close analogs. Two further semantic gaps inside matched entries—Kubernetes policy implementation and kubectl secret/smoke delivery—are listed below. Matches never imply those semantics already exist.

## Pattern Assignments

### 1. Deployment and topic lifecycle

**Primary analog:** `deployments/compose/docker-compose.yml`.
**Apply to:** base workloads/Services, Kafka topology patches, canonical topic script and Compose extraction, configuration guards, smoke port mapping.

**Core Kafka settings** (lines 21-24):

```yaml
CLUSTER_ID: "MkU3OEVBNTcwNTJENDM2Qk" # fixed for the life of the volume
KAFKA_NODE_ID: "1"
KAFKA_PROCESS_ROLES: broker,controller
KAFKA_CONTROLLER_QUORUM_VOTERS: 1@kafka:9093
```

Copy fixed cluster ID/durable path and preserve `KAFKA_OFFSETS_RETENTION_MINUTES: "525600"` (37-40). Replace single-node IDs/voters with the research's three-broker StatefulSet design. Base RF3/minISR2; kind RF1/minISR1 and explicitly not HA. Headless DNS, PDB, downward-API ordinal and `enableServiceLinks: false` are new Kubernetes behavior.

**Topic script** (lines 65-73): strict shell, `kafka-topics.sh --create --if-not-exists` then `kafka-configs.sh --alter --add-config` per topic. Topics are `security.events.v1`, `security.alerts.v1`, `security.events.dlq.v1`. Extract into one canonical script inside the Kustomize load root; mount it from Compose. Convert doubled Compose dollar escaping to ordinary shell dollars. Parameterize RF/minISR and reapply minISR as well as retention.

**App configuration** (lines 132-144, excerpt):

```yaml
SENTINEL_PRIMARY.ENV: local
SENTINEL_SERVER.BIND_ADDRESS: 0.0.0.0
SENTINEL_SERVER.PORT: "8080"
SENTINEL_OPS.BIND_ADDRESS: 0.0.0.0
SENTINEL_OPS.PORT: "9101"
SENTINEL_DATABASE.HOST: postgres
SENTINEL_DATABASE.PORT: "5432"
SENTINEL_DATABASE.USER: sentinel
```

Dotted keys must remain exact. Translate passwords/JWT to `secretKeyRef`; no private values in rendered Kustomize. Readiness uses `/readyz`, liveness `/healthz`. Compose healthprobe already targets ops readiness (145-150).

| Workload | Ops port | Source lines |
|---|---|---|
| ingest | 9101 | 115-150 |
| detector | 9102 | 167-215 |
| event-writer | 9103 | 263-292 |
| alert-writer | 9104 | 217-261 |
| query-api | 9105 | 294-343 |

PG18 mounts `/var/lib/postgresql` (97-98). Redis is explicitly ephemeral (108). Detector/query-api share `/etc/sentinel/rules.yaml` (187, 204, 310-320). Query API requires explicit operator tenants (315-319). Translate health ordering to bounded Jobs/readiness; do not copy `depends_on` as if Kubernetes implements it. Give every workload probes/requests/limits, separating measured RSS from configured caps.

**Supporting observability excerpt:** `observability/prometheus/prometheus.yml:23-33`:

```yaml
- job_name: ingest
  dns_sd_configs:
    - names: [ingest]
      type: A
      port: 9101

- job_name: detector
  dns_sd_configs:
    - names: [detector]
      type: A
      port: 9102
```

Preserve all five targets and low-cardinality labels. Kubernetes ClusterIP DNS resolves the Service address; scraping every replica needs headless discovery or equivalent, not blind copying of Compose DNS behavior.

### 2. Isolated orchestration and private secrets

**Primary analog:** `bench/stack.py`.
**Apply to:** demo, secret helper, lifecycle/smoke boundaries, scanner subprocess safety, bench results destination and tests.

**Imports** (24-30): stdlib `subprocess`/`tempfile`, `collections.abc` callable/mapping/sequence types, dataclasses, pathlib, `typing.Protocol`. Bench uses `datetime.UTC`; use the generator uv environment rather than importing it through system Python 3.10.

**Protected project guard** (183-191):

```python
def validate_project(name: str) -> str:
    """Return name if it is a bench project; refuse protected or malformed names."""
    if name in PROTECTED_PROJECTS or name.startswith(PROTECTED_PREFIXES):
        raise BenchError(f"refusing protected compose project {name!r}")
    if not PROJECT_PATTERN.fullmatch(name):
        raise BenchError(
            "refusing compose project: name must match ^sentinel-bench-[a-z0-9][a-z0-9-]{0,39}$"
        )
    return name
```

**Explicit Compose context** (208-213):

```python
def compose_argv(run_id: str, *args: str) -> list[str]:
    """The only way this module builds a compose command for a project."""
    argv = ["docker", "compose", "-p", project_name(run_id)]
    for path in COMPOSE_FILES:
        argv += ["-f", path]
    return [*argv, "--env-file", env_relpath(run_id), *args]
```

Reuse project/env helpers rather than a parallel safety system. Demo nginx must join that same isolated project. `BenchSettings` already defaults to three detectors (142).

**Read-only preflight** (408-416):

```python
project = project_name(run_id)
if min_disk_gib < MIN_DISK_GIB or min_mem_gib < MIN_MEM_GIB:
    raise BenchError(
        f"refusing lowered floors: disk >= {MIN_DISK_GIB} GiB, "
        f"MemAvailable >= {MIN_MEM_GIB} GiB"
    )
busy = [port for port in BENCH_PORTS if not probes.port_free(port)]
if busy:
    raise BenchError(f"refusing: host port(s) {', '.join(map(str, busy))} already in use")
```

Disk/MemAvailable checks follow at 423-440; `up` calls preflight before secrets/build/start (588-599). Preserve 15/6 floors. If still short after freeing regenerable caches, follow D-12 and report the resource block.

**Private files** (494-499, 509-518):

```python
values = {key: secrets.token_urlsafe(SECRET_BYTES) for key in SECRET_KEYS}
values.update(settings.env_values())
```

```python
fd = os.open(
    "env", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=descriptor
)
```

The complete try/finally closes the directory descriptor (508-515); the subsequent stream sets mode 0600 and writes body (516-518). `_open_private_dir` (462-487) traverses descriptor-relative directories with `O_NOFOLLOW` and modes 0700. Adapt to `.local/k8s` with deliberate idempotent reuse/validation: bench `create_env` itself refuses overwrite.

**Process/error pattern** (261-272):

```python
with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
    try:
        result = subprocess.run(
            list(argv), cwd=cwd, env=dict(env), timeout=timeout, stdout=out, stderr=err
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise BenchError(f"{label} failed within its bounded operation") from error
    if result.returncode != 0:
        size = err.seek(0, os.SEEK_END)
        err.seek(max(0, size - ERROR_TAIL_BYTES))
        tail = _redact(err.read().decode("utf-8", "replace"), env).strip()
        raise BenchError(f"{label} exited {result.returncode}: {tail}")
```

Also preserve the output cap (273-276) and child env allowlist (224-236). Scanner finding exit codes require explicit decoding before rejection; tool failures still fail. Never shell-mask scanner status.

**Results output:** `bench/run.py:124-127` currently passes `["--raw", str(raw_path), "--out", str(RESULTS)]` to the report. Add results-dir parser/plumbing (47-70, 162), retaining the ordinary default. Demo writes `.local/demo/<run>/results`; reuse `_running_info` (73-121) and `--keep-up`.

**Testing:** `generator/tests/test_bench_stack.py:79-88` records argv/env and enforces timeout:

```python
assert timeout > 0
args = list(argv)
self.calls.append(Call(args, cwd, dict(env)))
if self.fail_on is not None and self.fail_on in args:
    raise RuntimeError(f"fake failure at {self.fail_on}")
```

Inject runner/probes for refusals and error propagation. `bench/stack.py:279-292` supplies DryRunRunner. These models do not replace live kind/demo proof.

### 3. CI closed-text guards and negative tests

**Primary analog:** `scripts/test_phase5_guards.py`.
**Apply to:** Phase 6 guards, new CI jobs, scanner/docs/demo unit failure cases.

**Imports/root:** lines 19-26 use subprocess, tempfile, unittest, pathlib and `ROOT = Path(__file__).resolve().parents[1]`.

**Job extraction** (98-110): `job_block` finds the exact two-space job key, ends at the next real job key and trims trailing blank/comment lines. Copy the complete helper; separator comments must not hide injected job fields.

**Closed policy** (128-138):

```python
job = job_block(workflow, "phase5")
case.assertEqual(job, PHASE5_JOB)
for token in ("if:", "continue-on-error", "|| true", "exclude", "fail-fast: true", "make dev-up"):
    case.assertNotIn(token, job)
groups = matrix_groups(job)
case.assertEqual(tuple(group for group, _ in groups), GROUPS)
for group, minutes in groups:
    case.assertLessEqual(minutes, BUDGETS[group])
    case.assertLessEqual(minutes, 45)
```

Give kind/manifests/scan their own fixed expected text and finite ceilings. Do not copy Phase 5's matrix groups blindly. Register guards once in the Python job with repository working directory (`ci.yml:108-110`).

**Mutation assertions** (346-350):

```python
for label, (before, after) in mutations.items():
    with self.subTest(mutation=label):
        self.assertEqual(workflow.count(before), 1, "mutation must target one actual field")
        with self.assertRaises(AssertionError, msg="CI bypass accepted: " + label):
            assert_phase5_workflow(self, workflow.replace(before, after, 1))
```

Cases at 320-344 remove guards/groups, inject skips/masks and enlarge budgets. Lines 352-362 reject fields inserted after comments. Reuse those failure shapes.

**CI source:** `.github/workflows/ci.yml:24-29` has SHA-pinned checkout/setup-go, `go-version-file: backend/go.mod` and module-sum cache key. Web uses npm ci/tests/build (61-79); Python uses uv lock/check/sync (81-95). Keep existing required jobs active. Install checksum-verified Trivy binary following the existing secrets install approach; never use trivy-action.

Scanner normalization/allowlist logic is new: test tool-specific success/findings/error statuses, malformed JSON, own/upstream policy, missing severity, expiry/stale/scope, low-severity reporting and exceptions.

### 4. Go tool wrappers and embedded migrations

**Primary analog:** `backend/tools/chmigrate/main.go`.
**Apply to:** pgmigrate and tests; k8scheck command/error structure only.

**Imports:** lines 5-18 separate stdlib context/errors/flag/fmt/io/os/time from module imports. Preserve gofmt and explicit run inputs; do not add irrelevant ClickHouse HTTP imports to other tools.

**Process boundary** (31-40):

```go
func main() {
    if err := run(os.Args[1:], os.Getenv, os.Stdout); err != nil {
        fmt.Fprintln(os.Stderr, "chmigrate:", err)
        os.Exit(1)
    }
}

func run(args []string, getenv func(string) string, stdout io.Writer) error {
    return runWithClient(args, getenv, stdout, nil)
}
```

**Validation/error handling** (48-56, 63-75): use `flag.NewFlagSet("chmigrate", flag.ContinueOnError)`, suppress default flag output, validate secrets before network access, and bound context:

```go
ctx, cancel := context.WithTimeout(context.Background(), operationTimeout)
defer cancel()

runner := chmigrate.New(*addr, *user, password, *database, client)
applied, err := runner.Run(ctx, migrations.ClickHouse())
if err != nil {
    return fmt.Errorf("running migrations: %w", err)
}
```

For pgmigrate call existing `database.Migrate`, not duplicate SQL loading. Supporting `backend/internal/database/migrator.go:17-31`:

```go
func Migrate(ctx context.Context, c config.DatabaseConfig, log zerolog.Logger) error {
    conn, err := pgx.Connect(ctx, ConnString(c))
    if err != nil {
        return fmt.Errorf("connecting for migrations: %w", err)
    }
    defer func() { _ = conn.Close(ctx) }()

    m, err := tern.NewMigrator(ctx, conn, versionTable)
    if err != nil {
        return fmt.Errorf("constructing database migrator: %w", err)
    }

    if err = m.LoadMigrations(migrations.Postgres()); err != nil {
        return fmt.Errorf("loading database migrations: %w", err)
    }
```

Preserve embedded FS and schema_version table. Prefer database-only config loading to avoid unrelated service-secret prerequisites.

**Tests:** `tools/chmigrate/main_test.go:70-84` injects getenv/client and captures output. Lines 198-215 assert no password or response body leaks. These existing CLI tests use package main; research requests external testpackage style for k8scheck, so expose a checker package as needed.

k8scheck has no policy-engine analog. Use existing go.yaml.in/yaml/v3 for multi-doc YAML, profile invariants and malformed/negative fixtures from research.

### 5. Pinned multi-stage images and streaming gateway

**Primary analog:** `deployments/docker/Dockerfile`.
**Apply to:** app/tool/rules packaging, web image, context/pin checks.

**Inputs/cache** (4-12):

```dockerfile
ENV CGO_ENABLED=0 \
    GOTOOLCHAIN=local \
    GOFLAGS=-trimpath
WORKDIR /src/backend

COPY backend/go.mod backend/go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod go mod download

COPY backend/ ./
```

**Runtime boundary** (22-27):

```dockerfile
FROM gcr.io/distroless/static:nonroot@sha256:e2e927ec666bae08560abb3c55d0659eceabb657f56b6782ab500a9fc7f555e3

WORKDIR /app
COPY --from=build --chown=65532:65532 /out/ /app/
USER 65532:65532
ENTRYPOINT ["/app/ingest"]
```

Add pgmigrate/chmigrate alongside healthprobe (19); preserve the no-.env image assertion (20). Bake canonical rules if choosing immutable image packaging. Current Go build image (2) is a remediation target.

Web copies lockfiles first, runs npm ci/build in approved Node stage and ships dist in pinned nginx. Include api/openapi.yaml: `web/package.json:12-14` generates API types before build. Clean checkout must not need host-built dist.

**Supporting gateway:** `deployments/proxy/phase4.conf:51-67` supplies SSE settings and header security. Its template placeholders mean buffering off and HTTP/1.1 keep-alive (comments 6-14). Concrete reusable directives (55-67):

```nginx
proxy_cache off;
gzip off;
```

```nginx
proxy_set_header Host $host;
proxy_set_header X-Forwarded-For $remote_addr;
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Tenant-ID "";
proxy_set_header X-Tenant "";
proxy_set_header X-Role "";
proxy_connect_timeout 2s;
proxy_send_timeout 30s;
proxy_read_timeout 45s;
```

Replace template placeholders with `proxy_buffering off;`, `proxy_http_version 1.1;` and `proxy_set_header Connection "";`. Replace Compose replica selection with query-api Service; remove Docker resolver 127.0.0.11 (23). Preserve bearer forwarding, identity-header clearing and SPA fallback `try_files $uri /index.html;` (128-132). No negative-control settings in deployed config.

## Shared Patterns

### Authentication, errors and cleanup

Secrets use private files and imperative Secret creation; none in Kustomize output. API keys stay hashed. Operator allowlist comes from verified tenant identity (ADR 0014:25-30); bench uses its run tenant.

All assertions and tool failures propagate nonzero. Demo teardown must be visible and required cleanup failure must fail; bench/run.py:164-177 supplies finally structure but currently only logs a teardown error, so strengthen the demo contract.

Cleanup may target only resources created by this run, after project/cluster ownership validation. Never prune shared Docker data or touch sentinel / sentinel-p4-demo-* stacks. Do not delete a pre-existing kind cluster. Purge only the validated isolated run with the explicitly confirmed bench mechanism. Free only regenerable caches; do not lower resource floors.

Make targets use `target: ## description` (Makefile:21-22), finite script timeouts and explicit reset confirmation (34-39). Never use the root default COMPOSE variable (4) for demo.

### Documentation and evidence

Reuse operations sections: observability (229), pin retention (440), expired-history recovery (507), stopped-owner rule handover (646), bench tooling (744). Document legacy wedged partitions without altering detector code.

Existing operations.md:371 describes partial_coverage as "Unavailable", never zero. Copy-only clarification is in scope; product UI changes are not.

Benchmark evidence style comes from benchmarks/README.md:102-104:

```markdown
| max per-partition append rate, main load (events/s) | 73.943 | [sustained-restart](results/2026-11-20-sustained-restart.md) |
| steady-state min pin retention margin (offsets) | 134,793 | [overload](results/2026-11-20-overload.md) |
```

Adjust relative links for destination docs. Every performance claim links committed results; measurements, configured limits and policy choices remain distinct.

ADRs copy `docs/decisions/0014-operator-tenant-allowlist.md` heading structure: title (1), Status (3), Context (12), Decision (21), Consequences (38). Reserve actual next available numbers at execution time, update decisions/README.md and run check-adrs.sh.

### Validation

Render/check both base and overlay; live overlay proof must wait for every Deployment/StatefulSet and setup Job, then smoke the actual ingest-to-query path. Validate base schema without deploying its footprint. Record hosted evidence from the ci mirror. Clean-checkout demo is separate required proof.

Existing check-pins.sh:18-32 checks Compose image lines; extend coverage or add policy checks so Docker/Kubernetes images cannot bypass pins. Re-verify research versions at planning/execution time.

## No Analog Found

| File / semantic gap | Role | Data Flow | Reason |
|---|---|---|---|
| Base Kustomization/namespace | config | transform | No Kubernetes tree |
| Kind Kustomization | config | transform | No overlay convention |
| Local image patches/kind cluster | config | batch | No kind setup |
| Unified vuln gate | utility | transform | No scanner report normalization |
| Dated vulnerability allowlist | config | transform | No exception schema |
| k8scheck policy internals | utility/test | transform | CLI analog only |
| kubectl Secret delivery and live smoke | utility | file-I/O/request-response | Private env/auth primitives only |

Use research for these new semantics and apply context amendments. Compose Kafka analog does not supply a three-broker KRaft implementation.

## Metadata

**Analog search scope:** deployments, bench, backend/tools, database migrator, scripts, CI, generator tests, observability, docs, benchmarks and root build/instruction files.
**Pattern extraction date:** 2026-12-01.
**Search bounded:** five strong analog families plus concrete supporting configuration/docs.
**Only output changed:** this PATTERNS.md. No source edits, commits, deployments or Docker mutations.
