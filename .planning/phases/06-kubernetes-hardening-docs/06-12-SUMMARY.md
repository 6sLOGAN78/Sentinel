---
phase: 06-kubernetes-hardening-docs
plan: "12"
subsystem: final-runtime-proof
requirements-completed: [DEP-01, DEP-02, DEP-03, DEP-04, DEP-05]
completed: 2026-12-01
verified_source: 9b48f18bbf603123e544e47a6df2dc7ea0e30542
---

# Plan 06-12 summary

All three acceptance runs used source
`9b48f18bbf603123e544e47a6df2dc7ea0e30542`.

## Local kind

The local gate measured 12.69 GiB free and 7.61 GiB available memory.
The owned run `phase6-proof` passed `k8s.py check`, `up`,
`verify --repeat-bootstrap` and `down --if-present`. The runtime exits
were 0, 0 and 0. Kind v0.33.0 and kubectl v1.37.2 passed checksum checks.

The runner completed all three Jobs and waited for ten Deployments and three
StatefulSets. The strict server-side dry-runs passed for both profiles. Deleting
and recreating only the three bootstrap Jobs converged with the same claims.
The runner verified the two source-built images before and after Job recreation,
read an acknowledged event under the correct tenant, verified four deterministic
alerts with exact evidence through nginx SSE, and removed the owned cluster.

| Local image | Configuration digest |
| --- | --- |
| sentinel-app | `sha256:60e860c81998a8329f72188d424495615a202f91a30899512ca7cbc341a3e3e0` |
| sentinel-web | `sha256:313508cd84c969a1731aeb2d8c1c56b93d68fbf772d27817cd74e4debf01d63a` |

## Clean-clone demo

The `--no-hardlinks --no-local` clone at
`/tmp/sentinel-phase6-demo.srClV9O3/Sentinel` started with clean Git porcelain,
with no inherited `.env`, `.local`, dashboard dist or Python environment.
The standard checkout permissions let the non-root containers read their
bind mounts. The gate measured 15.40 GiB free and 7.05 GiB available memory.
`uv sync --project generator --locked` completed, and
`timeout 2700s bash scripts/demo.sh --run phase6-clean-proof` exited 0.

| Step | Observed result |
| --- | --- |
| 1 | Isolated services and three detector replicas ready |
| 2 | React and authenticated counts at `127.0.0.1:38088` |
| 3 | 1,000 benign events acknowledged and visible by exact ID |
| 4 | Seeded authentication failures and port scans acknowledged with drain markers |
| 5 | Four live nginx SSE alerts matched exact rules and evidence |
| 6 | Viewer denied, analyst acknowledgement and resolution audited, and stale version rejected |
| 7 | Same detector rejoined with zero lag across six partitions and two exact new alerts |
| 8 | Fresh overload reconciled and Grafana returned series from all three panels |
| 9 | Committed benchmark rows and delivery and capacity limits explained |

The measured overload report is retained privately under
`.local/phase6-proof/demo-results-9b48f18/2026-12-01-overload.{md,json}`.
The 261 successful and 459 rate-limited requests accounted for 26,100 accepted
events with zero loss and a matching ID digest. JSON SHA-256 is
`650f2501cbb8fe65c90a96a884ab70433d2afdf0579ff24613a1db234e12c24a`.

Teardown removed the owned Compose project. Before and after protected
inventories both had SHA-256
`4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945`.
The clone was removed after private receipts were retained.

## Remediation during final verification

- Verified pod image content across Docker and containerd. Alert evidence
  polling now allows independently committed event rows to catch up.
- Updated the retained Kafka integration fixture to execute the actual
  Compose-mounted initializer.
- Corrected the demo launcher to pass text argv to the actual bench runner.
  Its regression fixture invokes that runner and stubs only process creation.
- Updated the existing cross-spawn lock to 7.1.2, and made Events loading
  tests wait for their actual requests before releasing fixture responses.
  Local npm audit found zero high or critical advisories, and all 217 frontend
  unit tests, lint, type checking and build passed. [Upstream advisory](https://github.com/advisories/GHSA-ghv9-86vm-4v8m)

The first demo attempt used restrictive checkout permissions. A later attempt
exposed the overload launcher error after seven successful steps. Both attempts
cleaned up their owned resources. The final clean-clone and kind proofs above
used the same hosted candidate.

## Hosted verification

The authorized mirror ran all 26 required jobs on the exact source SHA.
The 21 original job instances, both Kubernetes jobs and all three scan
groups concluded success. Dependency, owned-image and upstream-image scans
completed 4, 2 and 12 reports respectively, all with zero blocking findings
or scanner failures. Hosted kind passed both strict dry-runs, bootstrap
recreation, tenant smoke and teardown.
[CI run](https://github.com/chocopie247/Sentinel/actions/runs/46645138224).

## Self-Check

PASSED. Matched the local proof source, cloned source, report source and
hosted head SHA. Verified successful cleanup and the exact 26-job inventory.
Private receipts are under `.local/phase6-proof/`.
