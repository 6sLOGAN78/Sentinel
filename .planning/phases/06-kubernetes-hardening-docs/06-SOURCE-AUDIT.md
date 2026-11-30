# Phase 6 multi-source coverage audit

Planning coverage only; no implementation/runtime result is marked passed. Canonical decisions are06-CONTEXT.md, including post-research amendments. Phase5 is complete per the newer STATE entry and05-VERIFICATION re-verification, not historical Phase4 notes.

| SOURCE | ID | Feature/requirement | Plan | Status | Notes |
|---|---|---|---|---|---|
| GOAL | G01 | Reviewer can deploy all services locally with probes/bounds/secret separation | 02–06, 12 | COVERED | ROADMAP Phase6 goal/SCs |
| GOAL | G02 | Replication explained and datastore/Prometheus exposure private | 03–06, 11, 12 | COVERED | ROADMAP Phase6 goal/SCs |
| GOAL | G03 | Complete regression-catching CI, scans and bounded real-dependency smoke | 01, 07, 10, 12 | COVERED | ROADMAP Phase6 goal/SCs |
| GOAL | G04 | All docs match source and every performance claim links committed evidence | 09, 11 | COVERED | ROADMAP Phase6 goal/SCs |
| GOAL | G05 | Full documented demo reproducible from clean checkout | 02, 08, 09, 12 | COVERED | ROADMAP Phase6 goal/SCs |
| REQ | DEP-01 | All-service Kustomize and kind deployment | 02, 03, 04, 05, 06, 10, 12 | COVERED | REQUIREMENTS.md |
| REQ | DEP-02 | Replication documentation/private exposure | 03, 04, 05, 06, 11, 12 | COVERED | REQUIREMENTS.md |
| REQ | DEP-03 | All existing suites plus dependency/image/secret scans and real smoke | 01, 02, 07, 10, 12 | COVERED | REQUIREMENTS.md |
| REQ | DEP-04 | README/architecture/operations/threat/demo docs and benchmark traceability | 09, 11, 12 | COVERED | REQUIREMENTS.md |
| REQ | DEP-05 | All9 demo steps from fresh clone | 08, 09, 12 | COVERED | REQUIREMENTS.md |
| RESEARCH | R01 | Architecture: five apps+dashboard+stores+full observability | 02, 03, 04, 06 | COVERED | Amendments override stale research assumptions |
| RESEARCH | R02 | KRaft Parallel/headless peer DNS/pod ordinal/voters/service-links | 03, 05, 12 | COVERED | Amendments override stale research assumptions |
| RESEARCH | R03 | Topic bootstrap shared with Compose, finite retries/idempotence/RF mismatch refusal | 03, 06, 12 | COVERED | Amendments override stale research assumptions |
| RESEARCH | R04 | PG18/ClickHouse PVC layout, Redis ephemeral semantics | 04, 06, 12 | COVERED | Amendments override stale research assumptions |
| RESEARCH | R05 | Embedded PG/CH migrations, schema readiness and empty/repeated bootstrap convergence | 02, 04, 06, 12 | COVERED | Amendments override stale research assumptions |
| RESEARCH | R06 | Secrets0700/0600/no symlink/idempotent reuse/out-of-band; hashed keys | 05, 06, 09 | COVERED | Amendments override stale research assumptions |
| RESEARCH | R07 | Exact dotted koanf keys/nonproduction mode/operator allowlist/rules package | 02, 04, 05, 06 | COVERED | Amendments override stale research assumptions |
| RESEARCH | R08 | No public Services/host ports/network/ingress/controller; loopback only | 04, 05, 06, 11 | COVERED | Amendments override stale research assumptions |
| RESEARCH | R09 | SSE nginx directives, bearer/identity forwarding, SPA fallback/nonroot writable dirs | 02, 04, 06, 09 | COVERED | Amendments override stale research assumptions |
| RESEARCH | R10 | Base/overlay policy: complete inventory/probes/limits/topology/pins/secrets/shutdown | 04, 05, 06, 10 | COVERED | Amendments override stale research assumptions |
| RESEARCH | R11 | Schema via strict server dry-run BOTH profiles on real API | 06, 10, 12 | COVERED | Amendments override stale research assumptions |
| RESEARCH | R12 | Pinned local kind/kubectl/install checksums/node digest, source-SHA own image loading | 02, 05, 06, 10 | COVERED | Amendments override stale research assumptions |
| RESEARCH | R13 | Resource gates, no pruning, owner-scoped cleanup, protected stack invariants | 06, 08, 09, 12 | COVERED | Amendments override stale research assumptions |
| RESEARCH | R14 | Scanners: source reachability incl integration/dev npm/hashed all-group pip/runtime images | 01, 07, 10 | COVERED | Amendments override stale research assumptions |
| RESEARCH | R15 | Actual findings remediation and fail-closed tool-specific exit/report handling | 01, 07 | COVERED | Amendments override stale research assumptions |
| RESEARCH | R16 | Dated scoped exceptions, expiry/stale rejection, visible advisory findings | 07, 10, 11 | COVERED | Amendments override stale research assumptions |
| RESEARCH | R17 | All upstream infra/observability/build-stage image inventories; owned content IDs | 02, 07, 10 | COVERED | Amendments override stale research assumptions |
| RESEARCH | R18 | Existing CI suite preservation, finite job budgets and closed-text negative controls | 10, 12 | COVERED | Amendments override stale research assumptions |
| RESEARCH | R19 | Full spec17 readiness/counts/benign/scenarios/SSE/evidence/audit/RBAC | 09, 12 | COVERED | Amendments override stale research assumptions |
| RESEARCH | R20 | Stop/restart exactly owned detector, backlog/coverage-gated recovery/unique alerts | 09, 12 | COVERED | Amendments override stale research assumptions |
| RESEARCH | R21 | Existing bounded overload/report refusal/results-dir and Grafana real-series queries | 08, 09, 12 | COVERED | Amendments override stale research assumptions |
| RESEARCH | R22 | Published benchmark links, honest at-least-once/idempotency/scaling caveats | 09, 11, 12 | COVERED | Amendments override stale research assumptions |
| RESEARCH | R23 | README full spec16 content/exact versions/ports/curl/dev credentials/dashboard | 11 | COVERED | Amendments override stale research assumptions |
| RESEARCH | R24 | K8s diagram, operations/threat model/spec10 checklist/ASVS L1/ADRs | 11 | COVERED | Amendments override stale research assumptions |
| RESEARCH | R25 | Pin retention/fresh-alert/legacy-wedged-partition/partial_coverage documentation | 11 | COVERED | Amendments override stale research assumptions |
| RESEARCH | R26 | Measured RSS vs configured/unmeasured bounds; limits on every container | 03, 04, 05, 11 | COVERED | Amendments override stale research assumptions |
| RESEARCH | R27 | Current primary-source pin recheck and package legitimacy gate | 01, 02, 05, 07 | COVERED | Amendments override stale research assumptions |
| RESEARCH | R28 | Both required runtime proofs and exact-final-SHA hosted CI | 06, 09, 10, 12 | COVERED | Amendments override stale research assumptions |
| CONTEXT | D-01 | Plain KRaft StatefulSet; same Compose Kafka digest | 03, 04, 11 | COVERED | IDs cited in must_haves and actions |
| CONTEXT | D-02 | Base3/RF3/minISR2/acks-all, failure table/retention | 03, 04, 05, 11 | COVERED | IDs cited in must_haves and actions |
| CONTEXT | D-03 | Kind1/RF1/minISR1/NOT-HA, validate unweakened base | 03, 04, 05, 06, 10, 11 | COVERED | IDs cited in must_haves and actions |
| CONTEXT | D-04 | Pinned user-local kind/kubectl/node; no global tool changes | 05, 06, 10, 11 | COVERED | IDs cited in must_haves and actions |
| CONTEXT | D-05 | Real local AND hosted kind build/load/apply/all readiness/event+alert+SSE | 06, 10, 12 | COVERED | IDs cited in must_haves and actions |
| CONTEXT | D-06 | Go/npm/pip/Trivy plus retained gitleaks | 07, 10 | COVERED | IDs cited in must_haves and actions |
| CONTEXT | D-07 | High/critical gate, visible low findings, dated justified exceptions/pins | 01, 07, 10 | COVERED | IDs cited in must_haves and actions |
| CONTEXT | D-07a | Dependency-bump FIRST; own fails/upstream reports; reachable Go/all pip fail | 01, 02, 07, 10, 11 | COVERED | IDs cited in must_haves and actions |
| CONTEXT | D-08 | All9 asserted spec17 steps, bench reuse and Grafana API | 08, 09, 11, 12 | COVERED | IDs cited in must_haves and actions |
| CONTEXT | D-09 | Fresh temp clone demo proof; no recording | 09, 12 | COVERED | IDs cited in must_haves and actions |
| CONTEXT | D-10 | Both profiles local/nonproduction; production PG/Redis TLS obligation documented | 02, 04, 05, 06, 11 | COVERED | IDs cited in must_haves and actions |
| CONTEXT | D-11 | Digest-pinned Node22.23.5 multi-stage self-building nginx web image | 02, 04, 08, 11 | COVERED | IDs cited in must_haves and actions |
| CONTEXT | D-12 | Isolated bench3detectors/full observability,6GiB/15GiB,protected targets untouched | 08, 09, 11, 12 | COVERED | IDs cited in must_haves and actions |

No source item is MISSING. Exclusions: deferred Strimzi/Helm/recordings/optional Phase7 and deferred Phase5 product/metrics/report changes. Optional NetworkPolicy is not required; no unenforced kind CNI guarantee. Heavy demo CI job omitted by discretion; fresh-clone local demo mandatory. Full observability is included in both profiles.

## Precedence and limits

D-07a overrides research blanket-upstream-fail/preemptive Echo exceptions; D-10 resolves mode/TLS; D-11 approves Node; D-12 locks bench/floors; ci mirror resolves origin-only billing blocker. Pin recheck evidence/limitations live in06-PIN-EVIDENCE.md. ROADMAP prose is preserved verbatim; equivalent operational user-story framing authorized by orchestrator. All runtime/resource assumptions require actual proof. Read-only git blocks commits/publication if still applicable; no bypass or invented evidence.

## Dependency graph and exclusive ownership

| Plan | Needs | Creates/capability | Wave | Checkpoint |
|---|---|---|---|---|
| 06-01 | Phase5 complete | Upgrade owned dependencies before security gates | 1 | none |
| 06-02 | 06-01 | Build deployable migration and dashboard images from source | 2 | none |
| 06-03 | 06-01 | Render replay-safe KRaft topology and convergent topic bootstrap | 2 | none |
| 06-04 | 06-02, 06-03 | Deploy every service through base and kind Kustomize profiles | 3 | none |
| 06-05 | 06-01 | Reject unsafe manifests and install private pinned operator tooling | 2 | none |
| 06-06 | 06-02, 06-04, 06-05 | Operate an isolated kind deployment and prove event/alert/SSE delivery | 4 | none |
| 06-07 | 06-01, 06-04 | Run fail-closed dependency and owned-image scan policy | 4 | none |
| 06-08 | 06-02 | Reuse isolated bench lifecycle for the automated demo | 3 | none |
| 06-09 | 06-02, 06-08 | Automate all nine spec demo steps with observable assertions | 4 | none |
| 06-10 | 06-06, 06-07, 06-09 | Enforce guarded scan, manifests and real kind jobs in CI | 5 | none |
| 06-11 | 06-04, 06-06, 06-07, 06-09 | Publish accurate deployment, security and recovery documentation | 5 | none |
| 06-12 | 06-10, 06-11 | Record local kind, clean-checkout demo and final-SHA hosted proof | 6 | none |

Within-plan tasks are sequential; first task needs the plan prerequisites. Full task graph:

| Task | Needs | Creates/changes | Checkpoint |
|---|---|---|---|
| 06-01-1 | Phase5 | `scripts/test_remediation.py` | false |
| 06-01-2 | 06-01-1 | `backend/go.mod`, `backend/go.sum`, `deployments/docker/Dockerfile` | false |
| 06-01-3 | 06-01-2 | `web/package.json`, `web/package-lock.json`, `generator/uv.lock`, `generator/requirements.txt`, `deployments/compose/phase4-acceptance.yml` | false |
| 06-02-1 | 06-01 | `backend/tools/pgmigrate/main.go`, `backend/tools/pgmigrate/main_test.go`, `deployments/docker/Dockerfile` | false |
| 06-02-2 | 06-02-1 | `deployments/docker/web.Dockerfile`, `deployments/proxy/kubernetes.conf`, `deployments/proxy/nginx.conf`, `scripts/test_docker_context.py` | false |
| 06-03-1 | 06-01 | `deployments/k8s/base/kustomization.yaml`, `deployments/k8s/base/namespace.yaml`, `deployments/k8s/base/kafka.yaml`, `deployments/k8s/base/kafka-topology.env`, `scripts/test_stack_config.py` | false |
| 06-03-2 | 06-03-1 | `deployments/k8s/base/topic-init.sh`, `deployments/k8s/base/topic-init.yaml`, `deployments/k8s/base/topic-settings.env`, `deployments/k8s/base/kustomization.yaml`, `deployments/compose/docker-compose.yml`, `scripts/test_stack_config.py` | false |
| 06-04-1 | 06-02, 06-03 | `deployments/k8s/base/datastores.yaml`, `deployments/k8s/base/config.env`, `deployments/k8s/base/kustomization.yaml` | false |
| 06-04-2 | 06-04-1 | `deployments/k8s/base/apps.yaml`, `deployments/k8s/base/migrations.yaml`, `deployments/k8s/base/web.yaml`, `deployments/k8s/base/kustomization.yaml` | false |
| 06-04-3 | 06-04-2 | `deployments/k8s/base/observability.yaml`, `deployments/k8s/base/grafana.yaml`, `observability/kustomization.yaml`, `observability/kubernetes-prometheus.yml`, `deployments/k8s/overlays/kind/kustomization.yaml` | false |
| 06-05-1 | 06-01 | `backend/tools/k8scheck/main.go`, `backend/tools/k8scheck/policy/policy.go`, `backend/tools/k8scheck/policy/policy_test.go` | false |
| 06-05-2 | 06-05-1 | `scripts/k8s-secrets.py`, `scripts/test_k8s_secrets.py`, `scripts/install-k8s-tools.sh`, `scripts/test_k8s_tools.py` | false |
| 06-06-1 | 06-02, 06-04, 06-05 | `scripts/k8s.py`, `scripts/test_k8s.py`, `deployments/k8s/kind-cluster.yaml` | false |
| 06-06-2 | 06-06-1 | `scripts/k8s-smoke.sh`, `scripts/k8s_smoke.py`, `scripts/test_k8s_smoke.py` | false |
| 06-06-3 | 06-06-2 | `Makefile` | false |
| 06-07-1 | 06-01, 06-04 | `scripts/vuln_gate.py`, `scripts/test_vuln_gate.py`, `security/vuln-allowlist.json` | false |
| 06-07-2 | 06-07-1 | `scripts/scan.py`, `scripts/test_scan.py`, `security/scanners.json` | false |
| 06-08-1 | 06-02 | `bench/run.py`, `generator/tests/test_bench_run.py` | false |
| 06-08-2 | 06-08-1 | `deployments/compose/docker-compose.demo.yml`, `scripts/test_demo_stack.py` | false |
| 06-09-1 | 06-02, 06-08 | `scripts/demo.sh`, `scripts/demo.py`, `scripts/test_demo.py` | false |
| 06-09-2 | 06-09-1 | `docs/demo.md` | false |
| 06-10-1 | 06-06, 06-07, 06-09 | `scripts/test_phase6_guards.py` | false |
| 06-10-2 | 06-10-1 | `.github/workflows/ci.yml`, `scripts/check-pins.sh`, `scripts/test_phase6_guards.py` | false |
| 06-11-1 | 06-04, 06-06, 06-07, 06-09 | `README.md`, `docs/kubernetes.md`, `scripts/test_docs.py` | false |
| 06-11-2 | 06-11-1 | `docs/architecture.md`, `docs/threat-model.md`, `scripts/test_docs.py` | false |
| 06-11-3 | 06-11-2 | `docs/operations.md`, `docs/decisions/0015-kubernetes-packaging.md`, `docs/decisions/0016-vulnerability-gates.md`, `docs/decisions/README.md`, `scripts/test_docs.py` | false |
| 06-12-1 | 06-10, 06-11 | `.planning/phases/06-kubernetes-hardening-docs/06-12-SUMMARY.md` | false |
| 06-12-2 | 06-12-1 | `.planning/phases/06-kubernetes-hardening-docs/06-12-SUMMARY.md` | false |
| 06-12-3 | 06-12-2 | `.planning/phases/06-kubernetes-hardening-docs/06-12-SUMMARY.md` | false |

Same-wave file ownership is exclusive. Dockerfile01→02; Compose/test_stack_config03 only; base kustomization03→04; Makefile06 only; CI/check-pins10 only; docs/demo09 precedes docs references11; docs tests11 only; locks01 only. Plan07 now waits for04, transitively02, so both owned images and complete manifest inventory exist before real scan clearance. Wave2 contains02/03/05; wave4 contains06/07/09, whose k8s/scanner/demo files are disjoint. Waves5/6 remain unchanged. Plan10 registers test_docs for the complete phase source; plan11 creates it in the same wave, so whole-wave completion precedes hosted proof12. Plan10 focused verification does not invoke missing docs tests.

## Operational scope

12 plans/6 waves/2–3 tasks each.01-1 first captures RED acceptance; following upgrades build/test the existing stack. Packaging, deploy/check/smoke, scan/gate, demo/assertions and evidence are operational vertical capabilities. No product UI changes. Plan04 retains11 configuration files in three bounded manifest tasks using existing patterns; its40–45% estimated context remains below50%, with complete-profile checks after all providers in06. Every task has automated feedback; heavy live/schema/CI results cannot be inferred from fixtures or file presence.
