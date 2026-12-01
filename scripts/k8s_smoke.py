"""Verify Sentinel delivery through an owned kind cluster's loopback forwards."""

from __future__ import annotations

import argparse
import http.client
import json
import os
import random
import re
import secrets
import selectors
import signal
import subprocess
import sys
import time
from contextlib import ExitStack, contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from k8s_common import K8sError, NAMESPACE, ROOT, cluster_name, open_run_directory, owned_kube, read_private, run_directory

UTC = timezone.utc
MAX_BODY = 4 * 1024 * 1024
MAX_LINE = 64 * 1024
SEQ = re.compile(r"(?:0|[1-9][0-9]{0,18})")
TENANT = re.compile(r"[a-z0-9][a-z0-9_-]{0,62}")
TOKEN = re.compile(r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+){2}")
FORWARD = re.compile(rb"Forwarding from 127\.0\.0\.1:([0-9]+) -> [0-9]+")
STREAM_PATH = "/api/v1/alerts/stream"


@contextmanager
def budget(seconds):
    def expired(_signum, _frame):
        raise K8sError("smoke run exceeded its time budget or was interrupted")

    started = time.monotonic()
    previous, interval = signal.getitimer(signal.ITIMER_REAL)
    old = {sig: signal.signal(sig, expired) for sig in (signal.SIGALRM, signal.SIGTERM)}
    signal.setitimer(signal.ITIMER_REAL, min(seconds, previous) if previous else seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        for sig, handler in old.items():
            signal.signal(sig, handler)
        if previous:
            signal.setitimer(signal.ITIMER_REAL, max(0.001, previous - (time.monotonic() - started)), interval)


def poll(label, seconds, observe, *, clock=time.monotonic, sleep=time.sleep):
    end = clock() + seconds
    while clock() < end:
        result = observe()
        if result is not None:
            return result
        sleep(min(1, max(0, end - clock())))
    raise K8sError(f"{label} did not converge within {seconds} seconds")


class Loopback:
    def __init__(self, port, *, connect=http.client.HTTPConnection):
        self.port = port
        self.connect = connect

    @contextmanager
    def response(self, method, path, *, headers=None, data=None, seconds=10):
        connection = self.connect("127.0.0.1", self.port, timeout=seconds)
        try:
            connection.request(method, path, body=data, headers=headers or {})
            response = connection.getresponse()
            try:
                yield response
            finally:
                response.close()
        except (OSError, http.client.HTTPException) as error:
            raise K8sError("loopback HTTP request failed or timed out") from error
        finally:
            connection.close()

    def request(self, method, path, *, headers=None, body=None, parse=True):
        headers = dict(headers or {})
        if body is not None:
            headers["Content-Type"] = "application/json"
        with self.response(method, path, headers=headers, data=None if body is None else json.dumps(body).encode()) as response:
            raw = response.read(MAX_BODY + 1)
            if len(raw) > MAX_BODY:
                raise K8sError("loopback HTTP response exceeded its bounds")
            if not parse:
                return response.status, raw
            # Typed contracts are required from successful endpoints only.
            return response.status, json.loads(raw) if 200 <= response.status < 300 else None


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def check_acceptance(status, payload, expected):
    if (
        status != 202 or not isinstance(payload, dict)
        or type(payload.get("accepted_count")) is not int or payload["accepted_count"] != len(expected)
        or type(payload.get("rejected_count")) is not int or payload["rejected_count"] != 0
        or payload.get("event_ids") != expected or not payload.get("request_id")
    ):
        raise K8sError("ingest did not acknowledge the exact submitted event IDs")


def send_events(api, key, events):
    for start in range(0, len(events), 250):
        batch = events[start:start + 250]
        status, payload = api.request(
            "POST", "/api/v1/events:batch", headers={"X-API-Key": key}, body={"events": batch},
        )
        check_acceptance(status, payload, [item["event_id"] for item in batch])


def benign_events(tenant, seed, moment, count):
    from sentinel_generator.events import build_event

    rng = random.Random(seed)
    events = [build_event(rng, tenant, 0, moment) for _ in range(count)]
    return [dict(e, event_type="auth.success", outcome="success", action="allow") for e in events]


def scenario_events(tenant, seed, moment, modes=("auth-brute-force", "port-scan")):
    from seed_scenarios import mapped_scenario, source_mapping
    from sentinel_generator.scenarios import build_scenario

    pieces = [build_scenario(name=name, seed=seed + i, tenant=tenant, timebase=moment)
              for i, name in enumerate(modes)]
    mapping = source_mapping({str(e["source_ip"]) for piece in pieces for e in piece.events}, seed)
    pieces = [mapped_scenario(piece, mapping) for piece in pieces]
    marker_ids = {value for piece in pieces for value in piece.marker_ids}
    all_events = [event for piece in pieces for event in piece.events]
    threats = [event for event in all_events if event["event_id"] not in marker_ids]
    markers = [event for event in all_events if event["event_id"] in marker_ids]
    drain = max(str(marker["occurred_at"]) for marker in markers)
    events = threats + [dict(marker, occurred_at=drain) for marker in markers]
    expected = {alert["alert_id"]: alert for piece in pieces for raw in piece.expected_alerts
                for alert in (json.loads(raw),)}
    if not expected:
        raise K8sError("scenario did not specify any deterministic alerts")
    return events, expected, datetime.fromisoformat(drain)


def connected(response):
    if response.status != 200 or response.getheader("Content-Type", "").split(";")[0] != "text/event-stream":
        raise K8sError("nginx did not admit an authenticated SSE stream")
    if response.readline(MAX_LINE).rstrip(b"\r\n") != b": connected" or response.readline(MAX_LINE).strip():
        raise K8sError("nginx did not flush the stream connection comment")


def delivery_frames(response):
    fields = {}
    while True:
        line = response.readline(MAX_LINE)
        if not line:
            if fields:
                raise K8sError("SSE stream closed with a partial frame")
            return
        if len(line) == MAX_LINE or not line.endswith(b"\n"):
            raise K8sError("SSE frame line was truncated or exceeded its bound")
        line = line.rstrip(b"\r\n")
        if line.startswith(b":"):
            continue
        if not line:
            if fields:
                try:
                    payload = json.loads(fields["data"])
                    seq = fields["id"]
                    if fields["event"] != b"alert" or not SEQ.fullmatch(seq.decode()):
                        raise ValueError
                    if payload["seq"] != seq.decode() or not isinstance(payload["alert"], dict):
                        raise ValueError
                except (KeyError, TypeError, ValueError) as error:
                    raise K8sError("invalid SSE alert delivery") from error
                yield payload
                fields = {}
            continue
        field, sep, value = line.partition(b":")
        key = field.decode("ascii", errors="replace")
        if not sep or key not in {"event", "id", "data"} or key in fields:
            raise K8sError("invalid or duplicate SSE frame field")
        fields[key] = value.lstrip(b" ")


def stream_cursor(api, token):
    cursor = "0"
    for _ in range(30):
        status, page = api.request("GET", f"/api/v1/alerts/backfill?after_seq={cursor}&limit=200", headers=bearer(token))
        if status != 200 or not isinstance(page, dict):
            raise K8sError("could not establish an SSE replay cursor")
        current = page.get("next_seq")
        if not isinstance(current, str) or not SEQ.fullmatch(current) or int(current) < int(cursor):
            raise K8sError("invalid SSE replay cursor")
        if page.get("has_more") is False:
            return current
        if page.get("has_more") is not True or current == cursor:
            raise K8sError("SSE replay cursor did not advance")
        cursor = current
    raise K8sError("SSE replay cursor exceeded its pagination budget")


def verify_alert(detail, expected):
    tenant = expected["tenant_id"]
    ids = set(expected["sample_event_ids"])
    for copy in (detail.get("workflow", {}), detail.get("detection", {})):
        if any(copy.get(field) != expected[field] for field in ("alert_id", "tenant_id", "rule_id", "event_count")):
            raise K8sError("alert identity, tenant, rule or event count mismatched")
    if set(detail["detection"].get("sample_event_ids", [])) != ids:
        raise K8sError("alert did not record the exact sample IDs")
    evidence = detail.get("evidence")
    missing = detail.get("missing_evidence_ids")
    if (not isinstance(evidence, list) or not isinstance(missing, list)
            or any(event.get("tenant_id") != tenant for event in evidence)):
        raise K8sError("alert detail contained malformed or foreign evidence")
    reported = [event.get("event_id") for event in evidence] + missing
    if len(reported) != len(ids) or set(reported) != ids:
        raise K8sError("alert detail did not account for the exact sample IDs")
    # The alert and event writers commit independently. A known sample may
    # still be in flight when the delivery projection becomes visible.
    return not missing


def get_detail(api, token, collection, identity, seconds, *, ready=None):
    def observe():
        status, body = api.request("GET", f"/api/v1/{collection}/{identity}", headers=bearer(token))
        if status in (404, 503):
            return None
        if status != 200 or not isinstance(body, dict):
            raise K8sError(f"{collection} detail returned an unexpected response")
        return body if ready is None or ready(body) else None

    return poll(f"{collection} detail", seconds, observe)


def get_verified_alert(api, token, expected, seconds):
    return get_detail(api, token, "alerts", expected["alert_id"], seconds,
                      ready=lambda detail: verify_alert(detail, expected))


def live_alerts(ingest, gateway, key, token, events, expected, *, clock=time.monotonic):
    cursor = stream_cursor(gateway, token)
    headers = {**bearer(token), "Last-Event-ID": cursor}
    with ExitStack() as scope:
        with budget(5):
            response = scope.enter_context(gateway.response("GET", STREAM_PATH, headers=headers, seconds=30))
            connected(response)
        send_events(ingest, key, events)
        with budget(30):
            wait_frames(response, cursor, expected, clock=clock)
    return {
        identity: get_verified_alert(gateway, token, alert, 120)
        for identity, alert in expected.items()
    }


def wait_frames(response, cursor, expected, *, clock=time.monotonic):
    end = clock() + 30
    last_seq = int(cursor)
    seen = set()
    for frame in delivery_frames(response):
        if clock() > end:
            raise K8sError("nginx SSE did not deliver all new alerts within 30 seconds")
        alert = frame["alert"]
        identity = alert.get("alert_id")
        seq = int(frame["seq"])
        wanted = expected.get(identity)
        if (wanted is None or identity in seen or seq <= last_seq
                or any(alert.get(field) != wanted[field] for field in ("tenant_id", "rule_id", "event_count"))):
            raise K8sError("nginx SSE delivered an unexpected, duplicated or out-of-order alert")
        last_seq = seq
        seen.add(identity)
        if seen == expected.keys():
            return
    raise K8sError("nginx SSE ended before all expected alerts arrived")


@contextmanager
def forward(kube, service, port, *, popen=subprocess.Popen, clock=time.monotonic):
    argv = [*kube, "-n", NAMESPACE, "port-forward", "--address", "127.0.0.1", f"service/{service}", f":{port}"]
    process = popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    end = clock() + 25
    try:
        ready = None
        received = b""
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ)
            while clock() < end and process.poll() is None:
                if not selector.select(max(0, end - clock())):
                    break
                chunk = os.read(process.stdout.fileno(), 4096)
                if not chunk:
                    break
                received = (received + chunk)[-8192:]
                ready = FORWARD.search(received)
                if ready:
                    break
        if not ready:
            raise K8sError(f"{service} loopback port-forward did not become ready")
        yield int(ready[1])
    finally:
        try:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise K8sError(f"{service} owned port-forward did not stop") from error
        finally:
            process.stdout.close()


def private_go(root, args, values):
    allowed = ("PATH", "HOME", "USER", "LANG", "LC_ALL", "TMPDIR", "GOCACHE", "GOMODCACHE", "GOPATH", "GOTOOLCHAIN", "GOPROXY")
    env = {key: os.environ[key] for key in allowed if key in os.environ}
    try:
        return subprocess.run(["go", "run", *args], cwd=root / "backend", env={**env, **values},
                              capture_output=True, check=True, timeout=95).stdout.decode().strip()
    except (OSError, subprocess.SubprocessError) as error:
        raise K8sError("private credential tooling failed or timed out") from error


def smoke(root, run, context):
    if context != f"kind-{cluster_name(run)}":
        raise K8sError("smoke context does not match the owned run")
    fd = open_run_directory(root, run)
    try:
        kube = owned_kube(root, run, fd)
        secrets_env = dict(line.split("=", 1) for line in read_private(fd, "env").decode().splitlines())
        cfg = (root / "deployments/k8s/base/config.env").read_text()
        tenant = next(line.partition("=")[2].split(",")[0] for line in cfg.splitlines()
                      if line.startswith("SENTINEL_AUTH.OPERATOR_TENANTS="))
        if not TENANT.fullmatch(tenant) or not TENANT.fullmatch(tenant + "-foreign"):
            raise K8sError("invalid operator tenant definition")
        with ExitStack() as scope:
            pg = scope.enter_context(forward(kube, "postgres", 5432))
            ingest = Loopback(scope.enter_context(forward(kube, "ingest", 8080)))
            gateway = Loopback(scope.enter_context(forward(kube, "web", 8080)))
            key_file = run_directory(root, run) / "smoke.key"
            private_go(root, [
                "./tools/keyctl", "ensure", "--tenant", tenant, "--scopes", "events:read,events:write",
                "--name", "kind-smoke", "--out", str(key_file),
            ], {"PGHOST": "127.0.0.1", "PGPORT": str(pg), "PGUSER": "sentinel", "PGDATABASE": "sentinel",
                "PGSSLMODE": "disable", "PGPASSWORD": secrets_env["SENTINEL_POSTGRES_PASSWORD"]})
            key = read_private(fd, "smoke.key").decode().strip()
            tokens = {}
            for role, claim in (("viewer", tenant), ("analyst", tenant), ("viewer", tenant + "-foreign")):
                token = private_go(root, [
                    "./cmd/dev-jwt", "--tenant", claim, "--subject", f"{claim}-{role}", "--role", role, "--lifetime", "10m",
                ], {"SENTINEL_PRIMARY.ENV": "test", "SENTINEL_AUTH.JWT_SECRET": secrets_env["SENTINEL_AUTH_JWT_SECRET"]})
                if not TOKEN.fullmatch(token):
                    raise K8sError("private token tooling returned an invalid token")
                tokens[(role, claim)] = token
            verify_flow(ingest, gateway, key, tenant, tokens[("viewer", tenant)], tokens[("analyst", tenant)],
                        tokens[("viewer", tenant + "-foreign")])
    finally:
        os.close(fd)


def verify_flow(ingest, gateway, key, tenant, viewer, analyst, foreign):
    if gateway.request("GET", "/healthz", parse=False) != (200, b"ok\n"):
        raise K8sError("dashboard gateway readiness was not confirmed")
    if gateway.request("GET", STREAM_PATH)[0] != 401:
        raise K8sError("unauthenticated SSE stream was not denied")
    seed = secrets.randbits(96)
    latest = gateway.request("GET", "/api/v1/events?limit=1", headers=bearer(viewer))
    if latest[0] != 200 or not isinstance(latest[1], dict):
        raise K8sError("could not read the tenant's event watermark")
    base = datetime.now(UTC) - timedelta(minutes=8)
    if latest[1].get("items"):
        recent = datetime.fromisoformat(latest[1]["items"][0]["occurred_at"].replace("Z", "+00:00"))
        base = max(base, recent + timedelta(milliseconds=1))
    event, = benign_events(tenant, seed, base, 1)
    send_events(ingest, key, [event])
    found = get_detail(gateway, viewer, "events", event["event_id"], 60)
    if found.get("tenant_id") != tenant or found.get("event_id") != event["event_id"]:
        raise K8sError("tenant event read did not match the acknowledged event")
    if gateway.request("GET", f"/api/v1/events/{event['event_id']}", headers=bearer(foreign))[0] != 404:
        raise K8sError("foreign tenant could read a private event")
    print("PASS: acknowledged event visible only to its tenant", flush=True)
    events, expected, drain = scenario_events(tenant, seed + 5, base)
    permitted = datetime.now(UTC) + timedelta(seconds=295)
    if drain > permitted:
        wait = (drain - permitted).total_seconds()
        if wait > 180:
            raise K8sError("event watermark cannot be advanced within the smoke budget")
        time.sleep(wait)
    details = live_alerts(ingest, gateway, key, analyst, events, expected)
    for identity in details:
        if gateway.request("GET", f"/api/v1/alerts/{identity}", headers=bearer(foreign))[0] != 404:
            raise K8sError("foreign tenant could read a private alert")
    print(f"PASS: {len(expected)} deterministic alerts and tenant evidence delivered through live nginx SSE", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--context", required=True)
    parser.add_argument("--run", required=True)
    args = parser.parse_args()
    try:
        with budget(560):
            smoke(ROOT, args.run, args.context)
    except K8sError as error:
        print(f"k8s smoke: {error}", file=sys.stderr)
        return 1
    except (OSError, KeyError, TypeError, ValueError, StopIteration):
        print("k8s smoke: invalid private input or response", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
