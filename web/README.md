# Analyst dashboard

Sentinel’s React and TypeScript dashboard uses a tenant-scoped JWT for API reads, workflow changes, and the live alert stream. [See the dashboard screenshots](../README.md#analyst-dashboard) for the seeded local stack.

| Route     | What it shows                                                                                             |
| --------- | --------------------------------------------------------------------------------------------------------- |
| `/`       | Event volume, open alerts, rule and severity summaries, and consumer lag when available to the operator.  |
| `/alerts` | Filterable alerts and live delivery. Alert detail adds evidence, workflow history, and role-gated triage. |
| `/events` | Filterable events and their canonical JSON detail.                                                        |
| `/rules`  | Active detector rule definitions and settings.                                                            |
| `/system` | Service readiness and pipeline metrics for admins in an operator tenant.                                  |

Start the backend with `make dev-up` from the repository root. In this folder, run `npm ci` and `npm run dev`, then open `http://127.0.0.1:5173`. Vite forwards `/api` calls to the local query API on port 8081. Follow the [development token instructions](../docs/operations.md#mint-a-development-access-token) to sign in. The System page is available to an admin in the `demo` operator tenant, with Prometheus-backed metrics supplied by the observability overlay.

The dashboard styling is a single stylesheet, `src/styles.css`. Its `:root` block holds every colour, radius and font token, and component rules read those variables. The theme is a dark console inspired by Datadog's DESIGN.md. Change tokens there rather than in individual components.

Run `npm test` for unit tests, `npm run lint` for lint, and `npm run build` for the production bundle. The [browser acceptance guide](../docs/demo.md#dashboard-through-a-real-proxy-phase-4-browser-acceptance) covers Chromium, the reverse proxy, live reconnect, and tenant isolation.
