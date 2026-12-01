# Go backend

Five services implement the event and alert pipeline. Each owns its HTTP, worker, or storage boundary.

| Service | Responsibility |
| --- | --- |
| [`ingest`](cmd/ingest/) | Authenticate and rate-limit producers, validate canonical events, and publish accepted batches to Kafka. |
| [`event-writer`](cmd/event-writer/) | Materialize events in ClickHouse and reconcile ambiguous writes. |
| [`detector`](cmd/detector/) | Evaluate startup rules against event time, persist decisions, and publish alerts. |
| [`alert-writer`](cmd/alert-writer/) | Persist alert evidence and initialize workflow and delivery records. |
| [`query-api`](cmd/query-api/) | Serve tenant-scoped investigation, triage, SSE, and operational endpoints. |

[`internal/`](internal/) contains shared packages, [`migrations/`](migrations/) contains PostgreSQL and ClickHouse SQL, and [`tools/`](tools/) holds migration, key management, and offline recovery commands. [`test/`](test/) contains integration suites and [`testphase4/`](testphase4/) contains tagged query and live-delivery acceptance tests.

Run `cd backend && go test -race ./...` for backend unit tests. The [root test commands](../README.md#stop-and-verify) cover the Docker-backed suites. See the [architecture](../docs/architecture.md) and [storage guide](../docs/event-storage.md) for service ownership and recovery behavior.
