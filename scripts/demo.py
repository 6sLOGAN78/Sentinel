"""Run the nine Sentinel demonstration steps on an isolated bench project."""

from __future__ import annotations

import argparse
import base64
import json
import math
import os
import secrets
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode

from k8s import preserve_protected
from k8s_common import K8sError, ROOT
from k8s_smoke import (
    STREAM_PATH, UTC, Loopback, bearer, benign_events, budget, get_detail, live_alerts, poll,
    scenario_events, send_events, verify_alert,
)

sys.path.insert(0, str(ROOT / "bench"))
import collect
import stack

GROUP = "sentinel-detector"
LAG = 'max by (partition)(sentinel_kafka_consumer_lag{group="sentinel-detector",topic="security.events.v1"})'
PANELS = ("Ingest events/s by result", "Consumer lag by group", "Ingest request p95")
REPORT_DAY = "2026-11-20"


class Steps:
    def __init__(self):
        self.count = 0

    def pass_step(self, step, message):
        if step != self.count + 1 or step > 9:
            raise K8sError("demo steps must pass in order")
        self.count = step
        print(f"PASS {step}/9 {message}", flush=True)

    def finish(self):
        if self.count != 9:
            raise K8sError("all nine demo steps must pass")


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def recovered(lag, expected):
    return bool(expected) and set(lag) == expected and all(number(value) and value == 0 for value in lag.values())


def preflight(root, run, runner, probes):
    project = stack.project_name(run)
    if not probes.port_free(stack.DASHBOARD_PORT):
        raise K8sError("dashboard loopback port 38088 is already in use")
    for path in (root / ".local/demo" / run, (root / stack.env_relpath(run)).parent):
        if path.exists() or path.is_symlink():
            raise K8sError("demo or bench run already exists; use a new run ID")
    for parent in (root / ".local", root / ".local/demo", root / ".local/bench"):
        if parent.is_symlink():
            raise K8sError("demo or bench directory uses a symlink")
    for kind in ("container", "volume", "network"):
        extra = ["--all"] if kind == "container" else []
        result = runner(
            ["docker", kind, "ls", *extra, "--quiet", "--filter", f"label=com.docker.compose.project={project}"],
            cwd=root, env=stack.child_environment("docker"), timeout=15,
        )
        if result.strip():
            raise K8sError("Compose resources for this demo run already exist")
    stack.preflight(run, probes, runner, root=root, min_disk_gib=stack.MIN_DISK_GIB, min_mem_gib=stack.MIN_MEM_GIB)


def results_path(root, run):
    stack.project_name(run)
    descriptor = stack._open_private_dir(root, (".local", "demo", run), create_last=True)
    try:
        os.mkdir("results", 0o700, dir_fd=descriptor)
    finally:
        os.close(descriptor)
    return root / ".local/demo" / run / "results"


def compose(root, run, runner, *args, timeout=40):
    return runner(
        stack.compose_argv(run, *args, dashboard=True), cwd=root,
        env=stack.child_environment("docker"), timeout=timeout,
    )


def ready_services(root, run, runner, replicas):
    want = dict(replicas, **{name: 1 for name in (*stack.INFRA_SERVICES, *stack.OBSERVABILITY_SERVICES)})
    containers = collect.project_containers(run, root=root, runner=runner)
    actual = {}
    for container in containers:
        actual[container.service] = actual.get(container.service, 0) + 1
        if not collect.container_ready(run, container.id, container.service, root=root, runner=runner):
            raise K8sError("a demo service failed its readiness check")
    if any(actual.get(name) != expected for name, expected in want.items()) or actual.get("detector") != 3:
        raise K8sError("the isolated demo does not have the complete service and replica inventory")


def dashboard(gateway, viewer):
    status, raw = gateway.request("GET", "/", parse=False)
    if status != 200 or b'id="root"' not in raw or b"/assets/" not in raw:
        raise K8sError("nginx did not serve the built React dashboard")
    status, data = gateway.request("GET", "/api/v1/metrics/summary", headers=bearer(viewer))
    try:
        has_counts = (
            status == 200 and number(data["open_alerts"]) and data["open_alerts"] >= 0
            and number(data["event_rate_per_sec"]) and data["event_rate_per_sec"] >= 0
            and len(data["trend_24h"]) == 288 and all(number(row["event_count"]) and row["event_count"] >= 0
                                                      for row in data["trend_24h"])
        )
    except (KeyError, TypeError):
        has_counts = False
    if not has_counts:
        raise K8sError("dashboard did not expose authenticated numeric event and alert counts")
    return sum(row["event_count"] for row in data["trend_24h"]), data["open_alerts"]


def event_ids(gateway, viewer, tenant):
    cursor = None
    ids = set()
    for _ in range(8):
        params = {"limit": "200", "event_type": "auth.success"}
        if cursor:
            params["cursor"] = cursor
        status, page = gateway.request("GET", f"/api/v1/events?{urlencode(params)}", headers=bearer(viewer))
        if status != 200 or not isinstance(page.get("items"), list):
            raise K8sError("dashboard event list did not return a valid page")
        for row in page["items"]:
            identity = row.get("event_id")
            if row.get("tenant_id") != tenant or not isinstance(identity, str) or identity in ids:
                raise K8sError("dashboard event list contains the wrong tenant or duplicate IDs")
            ids.add(identity)
        if page.get("has_more") is False:
            return ids
        next_cursor = page.get("next_cursor")
        if not isinstance(next_cursor, str) or not next_cursor or next_cursor == cursor:
            raise K8sError("dashboard event pagination did not advance")
        cursor = next_cursor
    raise K8sError("dashboard event pagination exceeded its budget")


def demonstrate_status(gateway, viewer, analyst, identity, detail, tenant):
    path = f"/api/v1/alerts/{identity}"
    version = detail["workflow"]["version"]
    ack = {"status": "acknowledged", "version": version}
    if gateway.request("PATCH", path, headers=bearer(viewer), body=ack)[0] != 403:
        raise K8sError("viewer could change an alert")
    status, first = gateway.request("PATCH", path, headers=bearer(analyst), body=ack)
    if status != 200 or first.get("version") != version + 1 or first.get("status") != "acknowledged":
        raise K8sError("analyst acknowledgement did not commit")
    if gateway.request("PATCH", path, headers=bearer(analyst), body={"status": "resolved", "version": version})[0] != 409:
        raise K8sError("stale workflow version was not rejected")
    status, final = gateway.request("PATCH", path, headers=bearer(analyst),
                                    body={"status": "resolved", "version": version + 1})
    if status != 200 or final.get("version") != version + 2 or final.get("status") != "resolved":
        raise K8sError("analyst resolution did not commit")
    history = get_detail(gateway, viewer, "alerts", identity, 30)["history"]
    transitions = [(entry["from_status"], entry["to_status"], entry["actor"]) for entry in history]
    expected = [("open", "acknowledged", f"{tenant}-analyst"), ("acknowledged", "resolved", f"{tenant}-analyst")]
    if transitions != expected or any(not entry.get("changed_at") for entry in history):
        raise K8sError("workflow audit does not match the authenticated actor and transitions")


def prometheus_lag(prometheus):
    status, response = prometheus.request("GET", f"/api/v1/query?{urlencode({'query': LAG})}")
    if status != 200 or response.get("status") != "success":
        raise K8sError("Prometheus did not return detector lag")
    result = {}
    for item in response["data"]["result"]:
        partition = int(item["metric"]["partition"])
        value = float(item["value"][1])
        if partition in result or not number(value) or value < 0:
            raise K8sError("Prometheus returned an invalid detector partition sample")
        result[partition] = value
    return result


def group_members(root, run, runner):
    raw = compose(root, run, runner, "exec", "-T", "kafka",
                  "/opt/kafka/bin/kafka-consumer-groups.sh", "--bootstrap-server", "kafka:9092",
                  "--describe", "--group", GROUP, "--members", timeout=20)
    return sum(line.split()[:1] == [GROUP] for line in raw.splitlines())


def restart_detector(root, run, runner, prometheus, ingest, gateway, key, viewer, tenant, seed, base):
    parts = set(collect.kafka_end_offsets(run, runner=runner, root=root))
    if parts != set(range(6)):
        raise K8sError("the detector run did not have six configured events partitions")
    detectors = collect.project_containers(run, runner=runner, root=root, service="detector")
    if len(detectors) != 3:
        raise K8sError("three detectors must run before the restart proof")
    def fully_joined():
        return True if recovered(prometheus_lag(prometheus), parts) and group_members(root, run, runner) == 3 else None

    poll("baseline detector group and full coverage", 75, fully_joined)
    chosen = detectors[0].id
    collect.verify_bench_container(run, chosen, "detector", runner=runner, root=root)
    docker_env = stack.child_environment("docker")
    runner(["docker", "stop", "--time", "30", chosen], cwd=root, env=docker_env, timeout=45)
    try:
        events, expected, _ = scenario_events(tenant, seed, base, ("auth-brute-force",))
        send_events(ingest, key, events)

        def disrupted():
            lag = prometheus_lag(prometheus)
            members = group_members(root, run, runner)
            return True if set(lag) != parts or any(value > 0 for value in lag.values()) or members < 3 else None

        poll("detector assignment change or backlog", 55, disrupted)
    finally:
        collect.verify_bench_container(run, chosen, "detector", runner=runner, root=root)
        runner(["docker", "start", chosen], cwd=root, env=docker_env, timeout=45)

    def rejoined():
        return fully_joined() if collect.container_ready(run, chosen, "detector", runner=runner, root=root) else None

    poll("same detector ID and zero lag across every partition", 180, rejoined)
    for identity, alert in expected.items():
        verify_alert(get_detail(gateway, viewer, "alerts", identity, 60), alert)
    return len(expected)


def has_panel_data(result):
    if not isinstance(result, dict) or result.get("status") != 200 or result.get("error"):
        return False
    for frame in result.get("frames") or []:
        fields = frame.get("schema", {}).get("fields", [])
        values = frame.get("data", {}).get("values", [])
        if len(fields) != len(values) or not any(field.get("type") == "time" for field in fields):
            continue
        if any(field.get("type") == "number" and any(number(value) for value in column)
               for field, column in zip(fields, values, strict=True)):
            return True
    return False


def grafana_proof(grafana, password):
    auth = base64.b64encode(f"admin:{password}".encode()).decode()
    headers = {"Authorization": f"Basic {auth}"}
    health, info = grafana.request("GET", "/api/health", headers=headers)
    status, results = grafana.request("GET", "/api/search?type=dash-db", headers=headers)
    if health != 200 or info.get("database") != "ok" or status != 200 or not any(
        row.get("uid") == "sentinel-pipeline" for row in results
    ):
        raise K8sError("Grafana health or dashboard provisioning did not pass")
    status, detail = grafana.request("GET", "/api/dashboards/uid/sentinel-pipeline", headers=headers)
    if status != 200:
        raise K8sError("Grafana did not return the provisioned pipeline dashboard")
    panels = {item["title"]: item for item in detail["dashboard"]["panels"]}
    if not set(PANELS) <= panels.keys():
        raise K8sError("Grafana dashboard lacks lag, rate or latency panels")
    queries = []
    for ref, title in zip("ABC", PANELS, strict=True):
        target = panels[title]["targets"][0]
        if target["datasource"]["uid"] != "sentinel-prom":
            raise K8sError("Grafana panel does not use the pinned datasource UID")
        queries.append({"refId": ref, "datasource": target["datasource"], "expr": target["expr"],
                        "range": True, "instant": False, "intervalMs": 5000, "maxDataPoints": 180})

    def observe():
        end = int(time.time() * 1000)
        code, response = grafana.request("POST", "/api/ds/query", headers=headers,
                                         body={"from": str(end - 420000), "to": str(end), "queries": queries})
        if code != 200:
            raise K8sError("Grafana datasource query failed")
        frames = response.get("results", {})
        return True if all(has_panel_data(frames.get(ref)) for ref in "ABC") else None

    poll("Grafana rate, lag and latency series", 60, observe)


def overload(root, run, runner, results):
    environment = {**stack.child_environment("go"), **stack.child_environment("docker")}
    runner([sys.executable, "-B", root / "bench/run.py", "run", "--scenario", "overload",
            "--run", run, "--keep-up", "--results-dir", results],
           cwd=root, env=environment, timeout=850)
    files = list(results.glob("*-overload.json"))
    if len(files) != 1 or list(results.glob("*.FAILED.json")) or not files[0].with_suffix(".md").is_file():
        raise K8sError("bounded overload produced no unique reconciled report")
    report = json.loads(files[0].read_text())
    if (report["provenance"] != "measured" or report["run"]["run_id"] != run
            or report["reconciliation"]["loss"] != 0 or report["run"]["drained"] is not True
            or not report["reconciliation"]["id_digest_match"]):
        raise K8sError("fresh overload report did not reconcile the isolated run")


def explain_benchmarks(root):
    outcomes = []
    for scenario in ("sustained-restart", "overload"):
        stem = root / "benchmarks/results" / f"{REPORT_DAY}-{scenario}"
        try:
            report = json.loads(stem.with_suffix(".json").read_text())
            counters = report["reconciliation"]
            if report["provenance"] != "measured" or not stem.with_suffix(".md").is_file():
                raise ValueError
            outcomes.append((stem.with_suffix(".md").relative_to(root), counters))
        except (OSError, ValueError, KeyError) as error:
            raise K8sError("committed benchmark evidence is missing or invalid") from error
    for path, counters in outcomes:
        print(f"{path} | accepted unique {counters['accepted_unique']:,} | loss {counters['loss']:,} "
              f"| physical duplicates {counters['physical_duplicates']:,}", flush=True)
    print("Kafka delivery is at least once. PostgreSQL workflow and visible ClickHouse event reads "
          "deduplicate retries by stable identity. Detector catch-up depends on the retained event-time "
          "horizon and per-partition traffic. Publication-delay percentiles include crash replay.", flush=True)


def cleanup(root, run, runner):
    try:
        stack.down(run, root=root, runner=runner, dashboard=True)
        stack.purge(run, True, root=root, runner=runner, dashboard=True)
    except stack.BenchError as error:
        raise K8sError("owned demo teardown failed") from error


def demo(root, run, *, runner=stack.run_command, probes=None):
    probes = probes or stack.host_probes()
    preflight(root, run, runner, probes)
    git = stack._git_settings(runner, root)
    if git.git_dirty:
        raise K8sError("the demo requires a clean committed checkout")
    results = results_path(root, run)
    steps = Steps()
    env_created = False

    def own():
        nonlocal env_created
        env_created = True

    def snapshot(argv, _label):
        return runner(argv, cwd=root, env=stack.child_environment("docker"), timeout=15).encode()

    with preserve_protected(snapshot):
        try:
            with budget(2330):
                info = stack.up(run, root=root, runner=runner, probes=probes,
                                settings=stack.BenchSettings(git_sha=git.git_sha, rate_limit_capacity=2500,
                                                             rate_limit_refill=400),
                                on_created=own)
                ready_services(root, run, runner, info["replicas"])
                steps.pass_step(1, "isolated services and three detector replicas ready")
                compose(root, run, runner, "up", "-d", "--no-deps", "--build", "--wait", "--wait-timeout", "90",
                        "web", timeout=480)
                tenant = stack.tenant_for(run)
                viewer, _ = stack.mint_jwt(run, "viewer", tenant, root=root, runner=runner)
                analyst, _ = stack.mint_jwt(run, "analyst", tenant, root=root, runner=runner)
                key = stack.mint_api_key(run, tenant, root=root, runner=runner).read_text().strip()
                gateway = Loopback(stack.DASHBOARD_PORT)
                ingest = Loopback(stack.INGEST_PORTS[0])
                counts = dashboard(gateway, viewer)
                steps.pass_step(2, f"React and authenticated counts at http://127.0.0.1:38088 ({counts[0]} events, {counts[1]} open alerts)")

                seed = secrets.randbits(96)
                base = datetime.now(UTC) - timedelta(minutes=13)
                ordinary = benign_events(tenant, seed, base, 1000)
                send_events(ingest, key, ordinary)
                def stored():
                    data = collect.clickhouse_counts(run, tenant, root=root, runner=runner)
                    return data if data["unique"] == 1000 else None

                poll("1,000 unique ClickHouse events", 60, stored)
                if event_ids(gateway, viewer, tenant) != {event["event_id"] for event in ordinary}:
                    raise K8sError("dashboard event list did not match the seeded ClickHouse events")
                steps.pass_step(3, "1,000 benign events acknowledged and visible by exact ID")

                if gateway.request("GET", STREAM_PATH)[0] != 401:
                    raise K8sError("nginx SSE did not require a viewer token")
                events, expected, drain = scenario_events(tenant, seed + 10, base)
                found = live_alerts(ingest, gateway, key, viewer, events, expected)
                steps.pass_step(4, "seeded authentication failures and port scans acknowledged with drain markers")
                for identity, alert in expected.items():
                    verify_alert(found[identity], alert)
                steps.pass_step(5, f"{len(found)} live nginx SSE alerts matched exact rules and evidence")

                identity = next(iter(found))
                demonstrate_status(gateway, viewer, analyst, identity, found[identity], tenant)
                steps.pass_step(6, "viewer denied and analyst acknowledgement/resolution audited, with stale version rejected")

                count = restart_detector(root, run, runner, Loopback(stack.PROMETHEUS_PORT), ingest, gateway,
                                         key, viewer, tenant, seed + 20, drain + timedelta(seconds=1))
                steps.pass_step(7, f"same detector rejoined with zero lag across six partitions and {count} exact new alerts")

                overload(root, run, runner, results)
                password = stack.read_env(run, root=root)["SENTINEL_GRAFANA_ADMIN_PASSWORD"]
                grafana_proof(Loopback(stack.GRAFANA_PORT), password)
                steps.pass_step(8, f"fresh overload reconciled and Grafana returned series from all three panels ({results.relative_to(root)})")

                explain_benchmarks(root)
                steps.pass_step(9, "committed benchmark rows and delivery and capacity limits explained")
                steps.finish()
        finally:
            if env_created:
                with budget(310):
                    cleanup(root, run, runner)
    print("PASS: owned services removed and protected Compose identities preserved", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True)
    args = parser.parse_args()
    try:
        demo(ROOT, args.run)
    except (K8sError, stack.BenchError) as error:
        print(f"demo: {error}", file=sys.stderr)
        return 1
    except (OSError, KeyError, TypeError, ValueError, AttributeError):
        print("demo: invalid or unavailable runtime evidence", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    os.umask(0o077)
    sys.exit(main())
