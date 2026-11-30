---
phase: 06-kubernetes-hardening-docs
plan: "05"
subsystem: deployment-policy
tags: [kubernetes, kind, policy, secrets]
requirements-completed: [DEP-01, DEP-02]
key-files:
  created: [backend/tools/k8scheck/main.go, backend/tools/k8scheck/policy/policy.go, backend/tools/k8scheck/policy/policy_test.go, scripts/install-k8s-tools.sh, scripts/k8s_common.py, scripts/k8s-secrets.py, scripts/test_k8s_tools.py, scripts/test_k8s_secrets.py]
completed: 2026-12-01
---

# Plan 06-05 summary

The manifest policy validates the required deployment inventory, private service exposure, resource and probe bounds, Kafka profile and approved Secret references. kind and kubectl install under the ignored user-local tool directory after checksum verification. The Secret helper reuses a private credential file and sends its payload to the verified owned context over stdin.

| Task | Commits | Evidence |
|---|---|---|
| 05-1 | `c0034b7`, `c97c686` | Baseline tests failed because the policy package did not exist. Both profile fixtures and rejection cases passed after implementation. Focused Go lint reported zero issues. |
| 05-2 | `e664e02`, `0dc2553` | The baseline lacked the installer and private helpers. Seven tests passed after implementation, covering checksum and download errors, wrong architecture, credential reuse, symlinks, unsafe mode and context, and suppressed kubectl diagnostics. Real tool install and offline version/checksum verification passed. |

## Deviations from plan

The Secret helper shares private file and loopback kubeconfig identity checks in `scripts/k8s_common.py` for the upcoming lifecycle commands. It checks the cluster's recorded kube-system UID before sending credentials.

## Self-Check: PASSED

Verified task commits, the Linux amd64 binaries, Go and Python results, and the Kafka-only Kustomize render. The full rendered profiles and live Secret apply will be exercised as their dependent workloads and lifecycle are added.
