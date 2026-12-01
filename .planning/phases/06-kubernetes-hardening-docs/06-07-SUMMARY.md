---
phase: 06-kubernetes-hardening-docs
plan: "07"
subsystem: vulnerability-gates
tags: [scanners, go, npm, pip, trivy]
requirements-completed: [DEP-03]
completed: 2026-12-01
---

# Plan 06-07 summary

Added pinned dependency, owned-image and upstream-image scans with separate
policy and scanner-error handling. The exception list is empty.

| Task | Commits | Evidence |
|---|---|---|
| 07-1 | `1689a5a`, `0a676a9` | Scanner normalization and exact, dated exception fixtures passed. |
| 07-2 | `ffc9bd8`, `6277b8f`, `20cc826`, `8d1621f` | Inventory and orchestration tests passed. Scanners reported both Go build modes, npm and all 19 hashed Python export rows. After remediation, dependency findings were nine lower-severity npm advisories and zero Go or pip findings. Owned app reported zero and owned web reported 15 lower-severity findings. The upstream retry completed all 12 images with zero scanner failures or blockers. |

The first full scan identified owned app and web blockers. Remediation updated
the affected Alpine package, distroless revision and Go crypto module. The first
upstream pass also hit the disk limit downloading the Java database. After
freeing regenerable caches, the same bound and policy completed on a fresh
upstream run. Private JSON and stderr are retained in
`.local/scans/phase6-remediation` and `.local/scans/phase6-upstream-retry`.

## Deviations from plan

Fresh advisories required three additional targeted patch pins. Dependency and
owned-image results are from the remediation revision. Matching final-source
CI scan evidence is part of 06-12.

## Self-Check: PASSED

Verified the commits, focused tests, scan receipts and full upstream inventory.
