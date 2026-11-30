---
phase: 06
slug: kubernetes-hardening-docs
status: planned
nyquist_compliant: true
wave_0_complete: false
created: 2026-12-01
---

# Phase 6 — Validation Strategy

## Test Infrastructure

| Property | Value |
|----------|-------|
| Framework | Go testing/testify; Python unittest guards; existing frontend Vitest |
| Config | backend/.golangci.yml, web/vite.config.ts, existing CI and Makefile |
| Quick command | `python3 -B -m unittest discover -s scripts -p test_remediation.py`; after05: `cd backend && go test ./tools/k8scheck/... ./tools/pgmigrate/... -timeout 55s`; scanner: `python3 -B -m unittest discover -s scripts -p test_vuln_gate.py`; demo: `generator/.venv/bin/python -B -m unittest discover -s scripts -p test_demo.py` |
| Full suite | make test; make lint; scripts/check-pins.sh; scripts/check-adrs.sh; render/check both Kustomize profiles; scanner jobs; kind smoke; isolated demo |
| Runtime | Focused tests target <60 seconds; runtime proof has separate explicit bounded budgets, to be measured during execution |

## Sampling Rate

- After every task commit: run its automated verification, including negative cases for new guards.
- After every plan wave: relevant Go/Python/web suites, pin/ADR guards, and both manifest profiles once introduced.
- Before verification: all required CI jobs green for the final commit, local kind proof, and clean-checkout demo proof.
- No three consecutive implementation tasks may omit automated feedback.
- Heavy deployment/demo proofs never substitute for fast focused feedback.

## Per-Task Verification Map

Every task below has an exact command. New test files are created with their owning task before dependent use.06-01-1 and06-10-1 intentionally record RED first and must be GREEN by their plan end. Runtime proof commands run separately from fast feedback;12-2 runs inside the verified fresh clone. System Python guards are stdlib-only; demo/bench-importing tests use the locked Python3.13 venv installed in01.

| Task ID | Plan | Wave | Requirement | Threat Ref | Test Type | Automated Command | Availability | Status |
|---|---|---|---|---|---|---|---|---|
| 06-01-1 | 06-01 | 1 | DEP-03 | T06-01-1/2/3/SC | acceptance RED→GREEN | `python3 -B -m unittest discover -s scripts -p test_remediation.py` | introduced in same/prior task | passed |
| 06-01-2 | 06-01 | 1 | DEP-03 | T06-01-1/2/3/SC | focused + negative | `cd backend && go test ./internal/config/... ./internal/middleware/... -timeout 55s && go build ./cmd/... && go mod tidy -diff` | introduced in same/prior task | passed |
| 06-01-3 | 06-01 | 1 | DEP-03 | T06-01-1/2/3/SC | focused + negative | `python3 -B -m unittest discover -s scripts -p test_remediation.py && bash scripts/check-pins.sh` | introduced in same/prior task | passed |
| 06-02-1 | 06-02 | 2 | DEP-01, DEP-03 | T06-02-1/2/3/SC | focused + negative | `cd backend && go test ./tools/pgmigrate/... ./tools/chmigrate/... -timeout 55s && go build ./tools/pgmigrate ./tools/chmigrate` | introduced in same/prior task | pending |
| 06-02-2 | 06-02 | 2 | DEP-01, DEP-03 | T06-02-1/2/3/SC | focused + negative | `python3 -B -m unittest discover -s scripts -p test_docker_context.py && python3 scripts/check-docker-context.py` | introduced in same/prior task | pending |
| 06-03-1 | 06-03 | 2 | DEP-01, DEP-02 | T06-03-1/2/3/SC | focused + negative | `python3 -B -m unittest discover -s scripts -p test_stack_config.py` | introduced in same/prior task | pending |
| 06-03-2 | 06-03 | 2 | DEP-01, DEP-02 | T06-03-1/2/3/SC | focused + negative | `bash -n deployments/k8s/base/topic-init.sh && python3 -B -m unittest discover -s scripts -p test_stack_config.py && bash scripts/check-pins.sh` | introduced in same/prior task | pending |
| 06-04-1 | 06-04 | 3 | DEP-01, DEP-02 | T06-04-1/2/3/SC | focused + negative | `python3 -B -m unittest discover -s scripts -p test_stack_config.py && bash scripts/check-pins.sh` | introduced in same/prior task | pending |
| 06-04-2 | 06-04 | 3 | DEP-01, DEP-02 | T06-04-1/2/3/SC | focused + negative | `bash scripts/check-pins.sh && cd backend && go test ./tools/pgmigrate/... ./tools/chmigrate/... -timeout 55s` | introduced in same/prior task | pending |
| 06-04-3 | 06-04 | 3 | DEP-01, DEP-02 | T06-04-1/2/3/SC | focused + negative | `bash scripts/check-pins.sh && python3 -B -m unittest discover -s scripts -p test_observability_config.py` | introduced in same/prior task | pending |
| 06-05-1 | 06-05 | 2 | DEP-01, DEP-02 | T06-05-1/2/3/SC | focused + negative | `cd backend && go test ./tools/k8scheck/... -timeout 55s` | introduced in same/prior task | pending |
| 06-05-2 | 06-05 | 2 | DEP-01, DEP-02 | T06-05-1/2/3/SC | focused + negative | `python3 -B -m unittest discover -s scripts -p 'test_k8s_*.py'` | introduced in same/prior task | pending |
| 06-06-1 | 06-06 | 4 | DEP-01, DEP-02 | T06-06-1/2/3/SC | focused + negative | `python3 -B -m unittest discover -s scripts -p test_k8s.py` | introduced in same/prior task | pending |
| 06-06-2 | 06-06 | 4 | DEP-01, DEP-02 | T06-06-1/2/3/SC | focused + negative | `python3 -B -m unittest discover -s scripts -p test_k8s_smoke.py && bash -n scripts/k8s-smoke.sh` | introduced in same/prior task | pending |
| 06-06-3 | 06-06 | 4 | DEP-01, DEP-02 | T06-06-1/2/3/SC | focused + negative | `python3 -B -m unittest discover -s scripts -p 'test_k8s*.py' && python3 scripts/k8s.py check` | introduced in same/prior task | pending |
| 06-07-1 | 06-07 | 4 | DEP-03 | T06-07-1/2/3/SC | focused + negative | `python3 -B -m unittest discover -s scripts -p test_vuln_gate.py` | introduced in same/prior task | pending |
| 06-07-2 | 06-07 | 4 | DEP-03 | T06-07-1/2/3/SC | focused + negative | `python3 -B -m unittest discover -s scripts -p test_scan.py && python3 scripts/scan.py --inventory` | introduced in same/prior task | pending |
| 06-08-1 | 06-08 | 3 | DEP-05 | T06-08-1/2/3/SC | focused + negative | `cd generator && uv run --locked pytest tests/test_bench_run.py -q` | introduced in same/prior task | pending |
| 06-08-2 | 06-08 | 3 | DEP-05 | T06-08-1/2/3/SC | focused + negative | `generator/.venv/bin/python -B -m unittest discover -s scripts -p test_demo_stack.py` | introduced in same/prior task | pending |
| 06-09-1 | 06-09 | 4 | DEP-05, DEP-04 | T06-09-1/2/3/SC | focused + negative | `generator/.venv/bin/python -B -m unittest discover -s scripts -p test_demo.py && bash -n scripts/demo.sh` | introduced in same/prior task | pending |
| 06-09-2 | 06-09 | 4 | DEP-05, DEP-04 | T06-09-1/2/3/SC | focused + negative | `generator/.venv/bin/python -B -m unittest discover -s scripts -p test_demo.py && bash scripts/check-adrs.sh` | introduced in same/prior task | pending |
| 06-10-1 | 06-10 | 5 | DEP-03, DEP-01 | T06-10-1/2/3/SC | acceptance RED→GREEN | `python3 -B -m unittest discover -s scripts -p test_phase6_guards.py` | introduced in same/prior task | pending |
| 06-10-2 | 06-10 | 5 | DEP-03, DEP-01 | T06-10-1/2/3/SC | focused + negative | `python3 -B -m unittest discover -s scripts -p 'test_phase*_guards.py' && bash scripts/check-pins.sh && python3 scripts/k8s.py check` | introduced in same/prior task | pending |
| 06-11-1 | 06-11 | 5 | DEP-02, DEP-04 | T06-11-1/2/3/SC | focused + negative | `python3 -B -m unittest discover -s scripts -p test_docs.py` | introduced in same/prior task | pending |
| 06-11-2 | 06-11 | 5 | DEP-02, DEP-04 | T06-11-1/2/3/SC | focused + negative | `python3 -B -m unittest discover -s scripts -p test_docs.py && bash scripts/check-adrs.sh` | introduced in same/prior task | pending |
| 06-11-3 | 06-11 | 5 | DEP-02, DEP-04 | T06-11-1/2/3/SC | focused + negative | `python3 -B -m unittest discover -s scripts -p test_docs.py && bash scripts/check-adrs.sh` | introduced in same/prior task | pending |
| 06-12-1 | 06-12 | 6 | DEP-01, DEP-02, DEP-03, DEP-04, DEP-05 | T06-12-1/2/3/SC | runtime/hosted | `python3 scripts/k8s.py check && timeout 1800s python3 scripts/k8s.py up --run phase6-proof && timeout 1800s python3 scripts/k8s.py verify --run phase6-proof && timeout 180s python3 scripts/k8s.py down --run phase6-proof` | prior-plan scripts | pending |
| 06-12-2 | 06-12 | 6 | DEP-01, DEP-02, DEP-03, DEP-04, DEP-05 | T06-12-1/2/3/SC | runtime/hosted | `timeout 2700s bash scripts/demo.sh --run phase6-clean-proof` | prior-plan scripts | pending |
| 06-12-3 | 06-12 | 6 | DEP-01, DEP-02, DEP-03, DEP-04, DEP-05 | T06-12-1/2/3/SC | runtime/hosted | `gh run list -R chocopie247/Sentinel --workflow ci.yml --limit 5 --json databaseId,headSha,status,conclusion,url && git rev-parse HEAD` | prior-plan scripts | pending |

## Wave 0 Requirements

- Introduce each test module/fixture with its owning implementation plan before any dependent verification references it.
- backend/tools/k8scheck tests and malformed manifest fixtures.
- backend/tools/pgmigrate tests using the existing migration implementation.
- scripts/test_vuln_gate.py fixtures for owned/upstream/severity/allowlist/expiry/tool errors.
- scripts/test_phase6_guards.py positive and negative CI fixtures.
- scripts/test_docs.py and scripts/test_demo.py focused on actual contract violations.
- Pinned kind/kubectl binaries installed inside the repository's ignored user-tool directory at execution, checksums verified.

## Runtime Evidence

| Behavior | Requirement | Why separate | Proof |
|----------|-------------|--------------|-------|
| Local overlay all workloads ready, migrations, event/alert query, SSE | DEP-01, DEP-02 | Resource gated Docker/kind integration | Read-only resource gate; isolated cluster; bounded waits; record command, commit, result in SUMMARY |
| Hosted final-commit CI including kind/manifests/scanners and existing checks | DEP-03 | Requires hosted service | Use authorized ci mirror chocopie247/Sentinel; origin billing lock is not evidence that mirror is blocked; check actual status; record run URL and SHA |
| Full spec §17 demo from fresh temporary clone | DEP-05 | Heavy bench stack, >=6 GiB available RAM and >=15 GiB disk | scripts/demo.sh with isolated bench stack; record complete output/results in SUMMARY; fail on missing proof |

Only regenerable caches may be freed. Never prune shared Docker state or touch sentinel/sentinel-p4-demo-* stacks. If resources remain insufficient, report the blocker; do not silently waive required proof.

## Validation Sign-Off

- [ ] Final tasks have concrete automated verification or explicit earlier test-infrastructure dependencies.
- [ ] Sampling continuity and fast feedback checked.
- [ ] Both render profiles, negative policy fixtures, scanner semantics and demo safety covered.
- [ ] No watch-mode flags or unbounded runtime waits.
- [ ] Every DEP requirement and locked D decision mapped to a plan.
- [ ] nyquist_compliant set true only after the final plan check.

Planning coverage sign-off: every task has automated feedback, all requirements/decisions and HIGH-threat mitigations have planned negative/runtime checks, with no three consecutive tasks lacking feedback. `nyquist_compliant: true` describes planned coverage only; `wave_0_complete: false` remains until implementation creates and runs infrastructure. All execution evidence remains pending. External checker approval is pending.
