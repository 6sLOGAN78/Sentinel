# Phase 6 execution status

Eleven plans have implementation summaries. Plan 06-12 awaits two local
runtime checks.

Source revision `565c8d3cb4c7b4d5b23df61cb6a66f439b0b0d40`.
[Hosted CI on the authorized mirror](https://github.com/chocopie247/Sentinel/actions/runs/46569373215).

| Task | State | Evidence |
| --- | --- | --- |
| 06-12-1 | Blocked by local storage | Both static renders and their Go policy pass. The local kind floor requires 10 GiB free. |
| 06-12-2 | Blocked by local storage | Ten demo and Compose fixture tests pass. The clean-clone run requires 15 GiB free and 6 GiB MemAvailable. |
| 06-12-3 | Passed | GitHub reported all 26 required jobs successful on the exact source SHA. The jobs comprise the original 21 instances, both Kubernetes jobs and all three scan groups. |

After regenerable cache cleanup, the repository and Docker shared 7.04 GiB
of free space. MemAvailable was 6.60 GiB or higher during the final check.
Both local resource gates exited 3 before either runtime started. The
protected Compose snapshots were empty and had the same digest before and
after the checks.

## Direct evidence

- `make test` and `make lint` passed. The local suite includes Go with race
  detection, 217 frontend tests and 416 Python tests. The smoke-script
  correction passed 19 kind and ten demo/Compose fixture tests.
- All 58 phase guards, 32 observability guards, 12 stack fixtures, five
  documentation tests, 16 ADR checks, image and workflow pin checks,
  and full-history gitleaks passed.
- The [hosted kind job](https://github.com/chocopie247/Sentinel/actions/runs/46569373215/job/142376510774)
  verified both source image contents, completed all three bootstrap Jobs
  and 13 workload rollouts, and passed strict server dry-runs for both
  profiles. Job recreation converged. The tenant-scoped event and all four
  deterministic alerts with exact evidence passed through the live ingest
  and nginx SSE path. Owned cluster teardown passed.
- Hosted dependency, owned-image and upstream-image scans completed 4, 2
  and 12 reports, respectively, with zero scanner failures or blockers.
- The first aggregate integration run encountered a fixture that expected
  the old inline Compose initializer. The fixture now runs the actual mounted
  script and retains its three rounds of retention assertions. The
  [corrected regression job](https://github.com/chocopie247/Sentinel/actions/runs/46569373215/job/142378218710)
  passed.

## Resume

Recheck storage before allocating anything. Use the hosted source SHA above
for both proofs, in a fresh clone independent of subsequent tracking
commits. Run the owned kind rollout, strict verification with
`--repeat-bootstrap` and teardown. Recheck the demo floor and run all nine
clean-clone demo steps. Preserve image, readiness, report and cleanup
evidence. Complete 06-12-SUMMARY only after both proofs pass.

Private local receipts and the verified job inventory are in
`.local/phase6-proof/`.
