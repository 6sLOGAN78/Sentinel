# Benchmark harness

Run benchmarks from the repository root using the [measured results and reproduction guide](../benchmarks/README.md). The harness uses an isolated Compose project, synthetic traffic, and separate loopback ports and volumes.

| File | Responsibility |
| --- | --- |
| [`run.py`](run.py) | Run sustained-restart and overload scenarios and collect the evidence for a report. |
| [`stack.py`](stack.py) | Manage the isolated Compose project and per-run configuration. |
| [`scenarios.py`](scenarios.py) | Define the traffic profiles and scenario schedules. |
| [`collect.py`](collect.py) | Collect and normalize measurements from the running stack. |
| [`report.py`](report.py) | Reconcile counts, derive statistics, and emit Markdown and JSON from one raw run. |

The [raw-run format](RAW_FORMAT.md) documents the input schema and offline report command. `python3 bench/report.py --selftest` exercises the report logic using local fixtures.
