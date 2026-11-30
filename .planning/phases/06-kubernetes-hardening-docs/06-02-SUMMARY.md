---
phase: 06-kubernetes-hardening-docs
plan: "02"
subsystem: deployment-images
tags: [docker, migrations, nginx, sse]
requirements-completed: [DEP-01, DEP-03]
key-files:
  created: [backend/tools/pgmigrate/main.go, backend/tools/pgmigrate/main_test.go, deployments/docker/web.Dockerfile, deployments/proxy/nginx.conf, deployments/proxy/kubernetes.conf]
  modified: [backend/internal/config/config.go, deployments/docker/Dockerfile, .dockerignore, scripts/test_docker_context.py]
completed: 2026-12-01
---

# Plan 06-02 summary

The nonroot app image includes both embedded migration tools, healthprobe, all five services and the tracked detector rules. The nonroot dashboard image builds the React assets and generated API types from a clean source archive. Its shared nginx config serves SPA routes and forwards the alert stream without buffering.

| Task | Commits | Evidence |
|---|---|---|
| 02-1 | `23c9f8b`, `33ef6da` | Test baseline failed because the CLI did not exist. Both tool tests and builds passed after implementation. The existing real PostgreSQL migration idempotence test passed, including the second no-op. |
| 02-2 | `d6bc0cb`, `d9a07f6` | Six context and gateway tests, a real synthetic Docker context export, two clean-source builds and an nginx read-only smoke test passed. |

The final clean build used Git archive `d9a07f697d7a5e231fbedcf952b6c7d0eacaaf11` with neither a host `web/dist` nor a root `.env`. Local app image ID `sha256:2b70d124c05c495f097113aa625cbaf21d415679e2831e70efd8065b1140361f` runs as `65532:65532`. Web image ID `sha256:766fef14b606b33c3621960de63d208a83ff5a1f6fc0d4555384812ab1b259e4` runs as `101:101`. Both carry that source revision as a label. The smoke verified nginx syntax, read-only root with writable `/tmp`, `/healthz`, and a deep-link SPA fallback. Live alert streaming is scheduled for kind proof.

## Deviations from plan

- Extended the existing Go configuration service table to reuse PostgreSQL TLS validation without requiring Kafka, Redis or JWT configuration. The CLI scrubs driver errors and applies a two-minute deadline.
- Added `web/dist` to the shared Docker ignore file. The first rootless smoke exposed unreadable nginx config when the source archive was extracted with umask 077. Docker now sets the two config file modes explicitly, and the same smoke passed after the fix.

## Self-Check: PASSED

Verified task commits, source inputs, both image IDs, and the real migration and gateway smoke results.
