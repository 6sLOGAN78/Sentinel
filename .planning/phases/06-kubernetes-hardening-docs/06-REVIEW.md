---
phase: 06-kubernetes-hardening-docs
reviewed: 2026-12-01
depth: standard
status: clean
reviewed_head: 9b48f18bbf603123e544e47a6df2dc7ea0e30542
diff_base: dbfc90a86569b838ae9d13a0d53a160ccc60b2a6
findings:
  critical: 0
  warning: 0
  info: 0
---

# Phase 6 code review

Reviewed the source-build and deployment paths, manifest policy, scoped
teardown, authenticated smoke/demo, vulnerability gates and their CI entry
points. The review ran inline.

## Resolved findings

- The first hosted kind job completed all workloads and Jobs, then stopped
  when the pod image identifier differed from the Docker daemon's identifier.
  The runner now verifies an immutable image configuration digest and uses
  the exact pod container's runtime status when necessary. The regression
  fixture rejects a substituted config digest. The
  [hosted kind job](https://github.com/chocopie247/Sentinel/actions/runs/46564875052/job/142361383473)
  passed rollout, identical-content verification, repeat bootstrap and SSE
  after the fix in `d77eb41`.
- Owned scans select the Docker daemon's image ID directly. A regression
  fixture covers the containerd store's distinct manifest and config IDs.
- The demo's overload child process dropped Docker environment selection.
  The regression fixture failed on the missing context and passed after
  `f57c847` inherited the same scoped Docker and Go environment.

- A later hosted smoke run read a delivered alert before the event writer
  had stored its sample rows. The smoke and demo now retry only when the
  response accounts for all expected IDs and explicitly reports some as
  missing. Unexpected IDs, duplicates, other tenants and wrong alert payloads
  fail immediately. The regression fixture passed, and the
  [kind job at the smoke correction](https://github.com/chocopie247/Sentinel/actions/runs/46567032231/job/142368683874)
  verified the four alerts and their complete evidence.

- The retained integration test expected an inline topic-init command.
  The updated fixture runs the actual read-only Compose script inside its
  dedicated Kafka broker, keeping initial, overridden and repeated
  retention assertions. The integration package compiles and the stack
  fixtures pass. The corrected hosted integration job passed.

- The clean-clone demo exposed a path argument passed to a text-only command
  runner. The fix passes text arguments, and the test now uses the actual
  runner with process creation stubbed. The final demo completed every step.
- Two Events loading tests now wait for requests before resolving their
  fixtures. The newly blocking cross-spawn advisory was remediated through
  the existing lockfile entry. Web tests and the final dependency gate passed.

## Verification scope

Both render policies, all local runtime checks, the relevant unit and lint
suites, and all 26 hosted jobs passed. See [verification](06-VERIFICATION.md).
