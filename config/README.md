# Detection rules

[`rules.yaml`](rules.yaml) is the versioned startup configuration for authentication brute force, port scan, request flood, and deny spike detection. The detector reads its rule versions, thresholds, windows, severity, cooldowns, and enabled flags when it starts. The dashboard’s Rules page shows the active read-only snapshot.

The [rule guide](../docs/rules.md) describes semantics, tuning, and the rollout procedure. Use the [synthetic fixture matrix](../testdata/README.md) when changing rule behavior. Coordinate replicas and restart them according to the [operations runbook](../docs/operations.md).
