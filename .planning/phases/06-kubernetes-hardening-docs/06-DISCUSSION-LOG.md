# Phase 6 Discussion Log

**Date:** 2026-11-22. Human reference only; downstream agents read 06-CONTEXT.md.

Areas selected by the user: Kafka on Kubernetes, Local cluster and its proof, Dependency scanning in CI, Demo deliverable (all four).

| Area | Options presented | User selection |
|---|---|---|
| Kafka | StatefulSet 3 + 1-broker kind overlay (rec.) / StatefulSet 3 everywhere / Strimzi operator | StatefulSet, 3 + 1 overlay (Recommended) |
| Cluster | kind local + CI job (rec.) / kind CI only / minikube local only | kind, local + CI job (Recommended) |
| Scanning | govulncheck + npm audit + pip-audit + Trivy, fail high/critical (rec.) / osv-scanner + Trivy / language scanners only | Language scanners + Trivy (Recommended) |
| Demo | docs/demo.md + scripts/demo.sh (rec.) / script + asciinema recording / demo.md only | demo.md + scripts/demo.sh (Recommended) |

Context noted to the user: kind, kubectl and minikube are not installed; helm 3.21.4 is; at the time MemAvailable was ~2 GiB and disk ~10 GiB free.

Claude's discretion: manifest layout, config/secret split, ingress vs port-forward (SSE-safe), probes, resource limits from measured caps, in-cluster observability, migrations, docs restructuring, folding doc-only Phase 5 follow-ups.

Deferred: Strimzi, Helm chart, demo recording, Phase 5 code follow-ups, Phase 7.
