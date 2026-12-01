# Synthetic detection fixtures

[`detection/scenarios.json`](detection/scenarios.json) describes reproducible event scenarios with expected rule outcomes. It covers the four detectors along with benign, boundary, and lateness cases. The [generator](../generator/README.md) builds canonical events from this input, and the [demo guide](../docs/demo.md) documents the end-to-end fixture checks.

Keep fixture inputs deterministic and synthetic. When changing thresholds or expected matches, update the fixture expectations together with the [detector configuration](../config/README.md) and its tests.
