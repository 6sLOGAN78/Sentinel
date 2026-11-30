---
phase: 06-kubernetes-hardening-docs
plan: "03"
subsystem: kafka-deployment
tags: [kafka, kraft, compose, kustomize]
requirements-completed: [DEP-01, DEP-02]
key-files:
  created: [deployments/k8s/base/kustomization.yaml, deployments/k8s/base/namespace.yaml, deployments/k8s/base/kafka.yaml, deployments/k8s/base/kafka-topology.env, deployments/k8s/base/topic-settings.env, deployments/k8s/base/topic-init.sh, deployments/k8s/base/topic-init.yaml]
  modified: [deployments/compose/docker-compose.yml, scripts/test_stack_config.py]
completed: 2026-12-01
---

# Plan 06-03 summary

The base renders a private three-broker Kafka KRaft StatefulSet with stable ordinal voters, one PVC per broker, a disruption budget, explicit resource bounds and RF 3/minISR 2. Compose still declares one local broker and uses the same topic bootstrap script as the Kubernetes Job. The script waits for the configured broker count, creates missing topics, checks existing replication and partition counts, and reapplies retention and minISR.

| Task | Commits | Evidence |
|---|---|---|
| 03-1 | `eb754a4` | Nine stack checks passed and pinned kubectl rendered the Kafka StatefulSet, two Services, namespace and disruption budget. |
| 03-2 | `73f5a90`, `89a8858` | The baseline lacked the shared script. All 12 stack tests passed after implementation, covering repeated bootstrap, bad replication settings, topology drift and failed topic alters. Bash syntax and all pin checks passed. |

## Deviations from plan

The shared script also rejects existing partition-count drift before changing retention or ISR. A partition-count change can remap detector keys. Both environments retain the existing topic defaults.

## Self-Check: PASSED

Verified task commits, exact Compose Kafka digest, local Kustomize render, and complete static and CLI fixture results. The live empty-volume and repeat-bootstrap proofs remain in 06-12.
