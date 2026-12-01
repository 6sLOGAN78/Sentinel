---
phase: 06-kubernetes-hardening-docs
verified: 2026-12-01T12:55:37Z
status: passed
score: 5/5
requirements_score: 5/5
verified_at_head: 9b48f18bbf603123e544e47a6df2dc7ea0e30542
gaps: []
---

# Phase 6 verification

A reviewer can deploy the full Sentinel stack locally, rely on GitHub CI,
and reproduce the nine-step demo from a fresh clone.

| Requirement | Result | Evidence |
| --- | --- | --- |
| DEP-01 | Verified | Local and hosted kind each completed the three Jobs and all 13 workloads, verified source image content and private credential setup, reran bootstrap against retained claims, and delivered a tenant-scoped event and four exact alerts through SSE. Both profiles passed strict server validation. |
| DEP-02 | Verified | The Go manifest policy passed both renders. The Kubernetes guide explains RF=3, minISR=2 and acks=all in the base, as well as the one-broker kind variant and private Services. Documentation guards checked the documented pins and loopback exposure. |
| DEP-03 | Verified | The final GitHub run completed all 26 required jobs successfully at the recorded revision. All three scan groups completed their full inventory with zero blocking findings or tool errors. |
| DEP-04 | Verified | The README and architecture, operations, threat-model and demo guides passed five docs checks and 16 ADR checks. Measured claims link to evidence. |
| DEP-05 | Verified | The fresh-clone demo passed all nine stages and teardown. The live overload report reconciled accepted events with zero loss. Grafana returned data for all three requested panels. |

The local kind and demo exit codes, benchmark report provenance and exact
hosted job inventory were checked against the same source SHA. Cleanup
preserved the protected Compose inventory. The
[acceptance summary](06-12-SUMMARY.md) records the checks and private receipt
locations. [Final hosted CI](https://github.com/chocopie247/Sentinel/actions/runs/46645138224).
