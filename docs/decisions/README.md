# Architecture decisions

Short MADR-style records. Each has Status, Context, Decision and Consequences sections, checked by `scripts/check-adrs.sh`.

| ADR | Title |
| --- | --- |
| [0001](0001-repo-layout-and-binaries.md) | Repo layout and binaries |
| [0002](0002-event-id-policy.md) | Event ID policy |
| [0003](0003-atomic-batch-semantics.md) | Atomic batch semantics |
| [0004](0004-metrics-label-policy.md) | Metrics label policy |
| [0005](0005-redis-failure-policy.md) | Redis failure policy |
| [0006](0006-alert-storage-split.md) | Alert storage split |
| [0007](0007-event-time-state-pin-recovery.md) | Event-time state pins and replay recovery |
| [0008](0008-alert-list-source-and-conflicts.md) | Alert list authority and immutable conflicts |
| [0009](0009-gap-safe-alert-delivery.md) | Gap-safe alert delivery projection |
| [0010](0010-observability-and-tracing.md) | Observability and tracing |
| [0011](0011-benchmark-method.md) | Benchmark method: open-loop load, exact reconciliation and refusing reports |
| [0012](0012-detector-history-recovery.md) | Detector expired-history recovery |
| [0013](0013-non-idempotent-bounded-producers.md) | Non-idempotent bounded Kafka producers |
| [0014](0014-operator-tenant-allowlist.md) | Operator tenant allowlist for platform-wide views |
| [0015](0015-kubernetes-packaging.md) | Package development Kubernetes with Kustomize |
| [0016](0016-vulnerability-gates.md) | Gate dependencies and owned images, report on upstream images |
