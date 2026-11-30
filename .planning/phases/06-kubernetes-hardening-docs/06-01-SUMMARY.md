---
phase: 06-kubernetes-hardening-docs
plan: "01"
subsystem: supply-chain
tags: [go, npm, uv, docker, remediation]
requirements-completed: [DEP-03]
key-files:
  created: [scripts/test_remediation.py]
  modified: [backend/go.mod, backend/go.sum, deployments/docker/Dockerfile, web/package-lock.json, generator/uv.lock, generator/requirements.txt, deployments/compose/phase4-acceptance.yml]
duration: 8min
completed: 2026-12-01
---

# Plan 06-01 summary

The service builder and development toolchain use Go 1.26.11. Echo, brotli, compress, undici, zod, certifi and the Phase 4 nginx proxy use the approved versions. Python requirements carry hashes from the existing lock. npm retained the updated transitive versions without permanent overrides.

| Task | Commit | Result |
|---|---|---|
| 01-1 | `ee5a9e3` | Both guard tests ran against the baseline and failed on ten pin assertions. |
| 01-2 | `1f670d2` | The five services, existing auxiliary commands and healthprobe built with Go 1.26.11. |
| 01-3 | `3388f62` | npm and uv resolved the approved versions. The updated guard and pin checks passed. |

## Verification

- Go focused config and middleware tests, command and healthprobe build, `go mod tidy -diff`, `go mod verify`, full race suite, default and integration-tag vet, and both lint passes succeeded. The prohibited dependency check passed for both graphs.
- `npm ci`, web typecheck, lint, 217 tests and production build passed on Node 22.23.4. The install reported nine moderate advisories. Plan 06-07 owns complete advisory and image reports.
- `uv lock --check`, `uv sync --locked`, 414 generator tests, Ruff check and format check, and mypy passed.
- The remediation guard passed at the final source. Pin checks, 56 existing Phase 3–5 guard tests, and `git diff --check` passed.
- Official registries and the Go checksum database supplied the pin evidence. The approved immutable Go manifest still resolves even though the floating tag moved. See [06-PIN-EVIDENCE.md](06-PIN-EVIDENCE.md).

## Deviations from plan

The requirements hash test joins uv continuation lines before comparing the full hash set. The task 1 RED commit records the baseline failure, and task 3 includes this correction to the test alongside the now-hashed export. The source tree for this plan ends at `1f670d2`.

## Self-Check: PASSED

The task commits and declared build inputs are present. Wave 2 can start. Image builds, full scans, kind, clean-clone demo and final hosted CI remain scheduled in later plans.
