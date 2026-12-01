# HTTP API contract

[OpenAPI 3.1](openapi.yaml) defines the canonical event envelope, endpoints, filters, cursors, error responses, and security schemes for Sentinel.

| Surface | Endpoints and authentication |
| --- | --- |
| Ingestion | `POST /api/v1/events:batch` with an `events:write` producer key |
| Event and alert investigation | Event, alert, rule, and summary reads use a tenant-scoped dashboard JWT. Single-event lookup also accepts an `events:read` producer key when the `Authorization` header is absent. |
| Alert workflow | Alert status changes use an analyst or admin JWT and the current workflow version. |
| Live alerts | `GET /api/v1/alerts/stream` uses a JWT in the `Authorization` header and supports resume with `Last-Event-ID`. |
| Operational metrics | System status requires an operator-tenant admin. Consumer lag follows the operator and role checks in the runbook. |

The [root API examples](../README.md#api-examples) show HTTP requests. After a contract change, run `npm run gen:api` from [`web/`](../web/README.md) to regenerate the dashboard types and `make test` from the root to exercise contract consumers.
