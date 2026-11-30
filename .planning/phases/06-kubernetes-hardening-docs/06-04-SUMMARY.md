---
phase: 06-kubernetes-hardening-docs
plan: "04"
subsystem: kubernetes-packaging
tags: [kustomize, kafka, postgres, clickhouse, prometheus, grafana, jaeger]
requirements-completed: [DEP-01, DEP-02]
key-files:
  created: [deployments/k8s/base/datastores.yaml, deployments/k8s/base/config.env, deployments/k8s/base/apps.yaml, deployments/k8s/base/migrations.yaml, deployments/k8s/base/web.yaml, deployments/k8s/base/observability.yaml, deployments/k8s/base/grafana.yaml, deployments/k8s/overlays/kind/kustomization.yaml, observability/kustomization.yaml, observability/kubernetes-prometheus.yml]
  modified: [deployments/k8s/base/kustomization.yaml, backend/tools/k8scheck/policy/policy.go, backend/tools/k8scheck/policy/policy_test.go]
completed: 2026-12-01
---

# Plan 06-04 summary

The Kubernetes base and kind overlay package the five services, gateway, Kafka, Postgres, ClickHouse, Redis, Prometheus, Grafana and Jaeger. Both reference external credentials and run in local mode. The kind overlay changes Kafka to one broker with RF 1/minISR 1 and removes the base disruption budget.

| Task | Commit | Evidence |
|---|---|---|
| 04-1 | `9a2722b` | Pinned kubectl rendered datastore services and workloads. Twelve stack tests and pin guards passed. The official images reported Postgres/Redis UID 999 and ClickHouse UID 101. |
| 04-2 | `3074c08` | The five apps, web, and both migration jobs render with exact commands and checked credentials. Both migration tool suites, manifest policy and pin checks passed. |
| 04-3 | `286d1dc` | Both full profiles pass real pinned kubectl Kustomize and the Go policy. Each renders 10 Deployments, 3 StatefulSets, 3 Jobs and 15 Services. The base alone renders the Kafka PDB. All 32 observability guards passed. |

## Deviations from plan

- The private ClickHouse user-config directory uses a bounded memory-backed temporary volume. The pinned nonroot entrypoint writes its generated user XML there. Its log directory also uses a bounded temporary volume.
- The query API keeps a stable ClusterIP for nginx and uses a separate headless ops Service for DNS fan-out. The policy inventory was extended to require that Service.
- The tracked owned images use all-zero 40-character build placeholders. The lifecycle must substitute the exact checked-out source SHA before apply.

## Self-Check: PASSED

Verified both complete static renders and task commits. Runtime workload and datastore mount behavior remains subject to the live kind readiness and smoke gates.
