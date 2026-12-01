import { Fragment, type MouseEvent } from "react";
import { useQuery, type UseQueryResult } from "@tanstack/react-query";
import { useSession } from "../auth/session";
import { APIError, LAG_GROUPS, type ConsumerLag } from "../api/client";

const LAG_UNAVAILABLE =
  "Consumer lag unavailable. The metrics source is not responding.";
const OPERATOR_ONLY_TIP =
  "Consumer lag is platform-wide and visible only to operator tenants.";
const records = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
const eventRate = new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 });

function openSystem(event: MouseEvent<HTMLAnchorElement>) {
  if (
    event.button !== 0 ||
    event.metaKey ||
    event.ctrlKey ||
    event.shiftKey ||
    event.altKey
  )
    return;
  event.preventDefault();
  if (window.location.pathname !== "/system") {
    window.history.pushState(null, "", "/system");
    window.dispatchEvent(new Event("sentinel:navigate"));
  }
  document.getElementById("main-content")?.focus();
}

function LagValues({
  data,
  onRetry,
  retrying,
}: {
  data: ConsumerLag;
  onRetry: () => void;
  retrying: boolean;
}) {
  const rows = LAG_GROUPS.map((group) =>
    data.consumer_lag.find((row) => row.group === group)!,
  );
  const operatorOnly = rows.some(
    (row) =>
      row.lag.state === "unavailable" && row.lag.reason === "operator_only",
  );
  const unavailable = rows.some(
    (row) =>
      row.lag.state === "unavailable" && row.lag.reason !== "operator_only",
  );
  return (
    <>
      <dl className="metric-pairs">
        {rows.map(({ group, lag }) => (
          <Fragment key={group}>
            <dt className="identifier">{group}</dt>
            <dd>
              {lag.state === "available" ? (
                `${records.format(lag.value)} records`
              ) : lag.reason === "operator_only" ? (
                <span
                  className="badge"
                  title={OPERATOR_ONLY_TIP}
                  aria-describedby="overview-lag-operator-note"
                >
                  Operator only
                </span>
              ) : (
                <span className="badge">
                  {lag.reason === "no_data" ? "No data yet" : "Unavailable"}
                </span>
              )}
            </dd>
          </Fragment>
        ))}
      </dl>
      {operatorOnly && (
        <p id="overview-lag-operator-note" className="access-note">
          {OPERATOR_ONLY_TIP}
        </p>
      )}
      {unavailable && (
        <>
          <p>{LAG_UNAVAILABLE}</p>
          <button className="secondary" disabled={retrying} onClick={onRetry}>
            Retry loading consumer lag
          </button>
        </>
      )}
    </>
  );
}

// The lag panel has its own query and states, independent of the summary.
function ConsumerLagPanel({
  lag,
  canRead,
  isAdmin,
}: {
  lag: UseQueryResult<ConsumerLag>;
  canRead: boolean;
  isAdmin: boolean;
}) {
  const refused = lag.error instanceof APIError && lag.error.status === 403;
  const retry = () => void lag.refetch();
  let content;
  if (!canRead || refused)
    content = (
      <p className="access-note">Consumer lag requires the analyst role.</p>
    );
  else if (lag.data)
    content = (
      <LagValues data={lag.data} onRetry={retry} retrying={lag.isFetching} />
    );
  else if (lag.isError)
    content = (
      <div role="alert">
        <p>{LAG_UNAVAILABLE}</p>
        <button className="secondary" onClick={retry}>
          Retry loading consumer lag
        </button>
      </div>
    );
  else content = <p role="status">Loading consumer lag…</p>;
  return (
    <section className="overview-lag" aria-labelledby="overview-lag-title">
      <h3 id="overview-lag-title">Consumer lag</h3>
      {content}
      {isAdmin && (
        <p>
          <a href="/system" onClick={openSystem}>
            View system health
          </a>
        </p>
      )}
    </section>
  );
}

export default function Overview() {
  const { session, client } = useSession();
  const summary = useQuery({
    queryKey: ["overview", session?.generation],
    queryFn: ({ signal }) => client!.summary(signal),
    enabled: !!session && !!client,
    retry: false,
  });
  const canReadLag =
    !!session && (session.role === "analyst" || session.role === "admin");
  const lag = useQuery({
    queryKey: ["consumer-lag", session?.generation],
    queryFn: ({ signal }) => client!.consumerLag(signal),
    enabled: canReadLag && !!client,
    retry: false,
  });
  const data = summary.data;
  const maximum = data
    ? Math.max(
        1,
        ...data.trend_24h.flatMap((p) => [p.event_count, p.alert_count]),
      )
    : 1;
  const empty =
    data &&
    data.open_alerts === 0 &&
    data.event_rate_per_sec === 0 &&
    data.top_rules.length === 0 &&
    data.trend_24h.every((p) => p.event_count === 0 && p.alert_count === 0);
  return (
    <section aria-labelledby="overview-title">
      <header className="page-heading">
        <div>
          <h2 id="overview-title">Overview</h2>
          <p className="page-description">
            Event activity and alert status for your tenant.
          </p>
        </div>
        {data && (
          <button
            className="secondary"
            disabled={summary.isFetching}
            onClick={() => {
              void summary.refetch();
              if (canReadLag) void lag.refetch();
            }}
          >
            Refresh overview
          </button>
        )}
      </header>
      {summary.isPending && <p role="status">Loading overview…</p>}
      {summary.isError && (
        <div role="alert">
          <p>Could not load overview. Try again.</p>
          <button onClick={() => void summary.refetch()}>
            Retry loading overview
          </button>
        </div>
      )}
      {data && (
        <>
          {empty && (
            <div className="empty-state">
              <h3>No activity in this period</h3>
              <p>
                Send synthetic events with the documented seed command, then
                refresh.
              </p>
            </div>
          )}
          <div className="overview-grid">
            <section
              className="activity-panel"
              aria-labelledby="activity-heading"
            >
              <h3 id="activity-heading">24 hour activity</h3>
              <p>
                Completed five-minute UTC buckets. Events and all alerts,
                including acknowledged and resolved alerts.
              </p>
              <div className="activity-plot">
                <div className="activity-scale" aria-hidden="true">
                  <span>{records.format(maximum)}</span>
                  <span>0</span>
                </div>
                <svg
                  role="img"
                  aria-labelledby="activity-title"
                  aria-describedby="activity-description"
                  viewBox="0 0 600 180"
                  className="activity-chart"
                >
                  <title id="activity-title">24 hour tenant activity</title>
                  <desc id="activity-description">
                    A solid line shows events and a dashed line shows alerts.
                    Exact bucket values follow in the activity table.
                  </desc>
                  {[10, 50, 90, 130, 170].map((y) => (
                    <line
                      key={y}
                      x1="0"
                      x2="600"
                      y1={y}
                      y2={y}
                      className="chart-gridline"
                    />
                  ))}
                  <polyline
                    data-series="events"
                    fill="none"
                    stroke="var(--chart-events)"
                    strokeWidth="2"
                    vectorEffect="non-scaling-stroke"
                    points={data.trend_24h
                      .map(
                        (p, i) =>
                          `${(i * 600) / 287},${170 - (p.event_count / maximum) * 160}`,
                      )
                      .join(" ")}
                  />
                  <polyline
                    data-series="alerts"
                    fill="none"
                    stroke="var(--chart-alerts)"
                    strokeWidth="2"
                    strokeDasharray="4 4"
                    vectorEffect="non-scaling-stroke"
                    points={data.trend_24h
                      .map(
                        (p, i) =>
                          `${(i * 600) / 287},${170 - (p.alert_count / maximum) * 160}`,
                      )
                      .join(" ")}
                  />
                </svg>
                <div className="activity-period" aria-hidden="true">
                  <span>24h ago</span>
                  <span>Latest bucket</span>
                </div>
              </div>
              <p className="activity-legend">
                <span>Events</span>
                <span>Alerts</span>
              </p>
              <details>
                <summary>View all 288 activity buckets</summary>
                <div
                  role="region"
                  aria-label="Activity values"
                  tabIndex={0}
                  className="activity-values"
                >
                  <table aria-label="24 hour activity">
                    <thead>
                      <tr>
                        <th scope="col">Bucket start (UTC)</th>
                        <th scope="col">Events</th>
                        <th scope="col">Alerts</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.trend_24h.map((p) => (
                        <tr key={p.bucket_start}>
                          <th scope="row">
                            <time dateTime={p.bucket_start}>
                              {p.bucket_start}
                            </time>
                          </th>
                          <td>{p.event_count}</td>
                          <td>{p.alert_count}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </details>
            </section>
            <div className="overview-metrics">
              <section>
                <h3>Open alerts</h3>
                <p className="metric-value" aria-label="Open alerts">
                  {data.open_alerts}
                </p>
                <dl className="severity-totals">
                  {data.alerts_by_severity.map(({ severity, count }) => (
                    <div key={severity}>
                      <dt>{severity}</dt>
                      <dd>{count}</dd>
                    </div>
                  ))}
                </dl>
              </section>
              <section aria-labelledby="event-rate-title">
                <h3 id="event-rate-title">Event rate</h3>
                <p className="event-rate">
                  <span className="metric-value" aria-label="Events per second">
                    {eventRate.format(data.event_rate_per_sec)}
                  </span>{" "}
                  <span className="metric-unit">events / second</span>
                </p>
                <p className="metric-unit">
                  Unique events averaged over the last minute.
                </p>
              </section>
            </div>
          </div>
        </>
      )}
      <div className="overview-support">
        {data && (
          <section aria-labelledby="top-rules-title">
            <h3 id="top-rules-title">Top rules</h3>
            <p>
              All alerts in the last 24 hours, ordered by count then rule ID.
            </p>
            {data.top_rules.length === 0 ? (
              <p>No alerts in the last 24 hours.</p>
            ) : (
              <table aria-label="Top rules">
                <thead>
                  <tr>
                    <th scope="col">Rule</th>
                    <th scope="col">Alerts</th>
                  </tr>
                </thead>
                <tbody>
                  {data.top_rules.map((p) => (
                    <tr key={p.rule_id}>
                      <th scope="row">
                        <code>{p.rule_id}</code>
                      </th>
                      <td>{p.count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </section>
        )}
        <ConsumerLagPanel
          lag={lag}
          canRead={canReadLag}
          isAdmin={!!session && session.role === "admin"}
        />
      </div>
    </section>
  );
}
