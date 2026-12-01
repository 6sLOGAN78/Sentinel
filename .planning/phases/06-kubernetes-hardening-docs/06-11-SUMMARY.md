---
phase: 06-kubernetes-hardening-docs
plan: "11"
subsystem: operator-documentation
tags: [deployment, security, recovery, adr]
requirements-completed: [DEP-02, DEP-04]
completed: 2026-12-01
---

# Plan 06-11 summary

Published the reviewer startup, Kubernetes deployment, threat model and recovery
runbooks. ADRs 0015 and 0016 cover the nonproduction profiles and scan policy.

| Task | Evidence |
|---|---|
| 11-1 | Compared published pins and ports with the source inventory. Tested commands, relative links, stale status, unlinked performance claims and unsafe exposure wording. |
| 11-2 | Updated the architecture and STRIDE/ASVS Level 1 checklist to match the deployed boundaries and prior verified benchmark evidence. |
| 11-3 | Added owned recovery, missing group checkpoint, coverage, supply-chain triage and mirror instructions. Both ADRs passed the index and structure check. |

Five documentation test methods, their negative fixtures, and all 16 ADR
checks passed at `76e9b63` and follow-up `70eccbf`.

## Self-Check: PASSED

Verified the paths, links, source versions and operator commands. Checked-in
benchmark results were preserved.
