"""Exercise stack expectations through real Compose resolution and stub Kafka."""

from __future__ import annotations

import os
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SETTINGS = (
    "EVENTS_PARTITIONS",
    "ALERTS_PARTITIONS",
    "EVENTS_RETENTION_MS",
    "ALERTS_RETENTION_MS",
    "DLQ_RETENTION_MS",
)
DEFAULTS = ("6", "3", "86400000", "604800000", "604800000")
DOCKER_STUB = r"""#!/usr/bin/env python3
import json, os, subprocess, sys
args = sys.argv[1:]
with open(os.environ["STUB_LOG"], "a") as log:
    log.write(json.dumps(args) + "\n")
if "config" in args:
    if os.environ.get("STUB_CONFIG_FAIL"):
        sys.exit(23)
    sys.exit(subprocess.run([os.environ["REAL_DOCKER"], *args], check=False).returncode)
if "ps" in args:
    print("healthy")
elif "--describe" in args:
    topic = args[args.index("--topic") + 1]
    prefix = {"security.events.v1": "EVENTS", "security.alerts.v1": "ALERTS",
              "security.events.dlq.v1": "DLQ"}[topic]
    parts = "1" if prefix == "DLQ" else os.environ["STUB_" + prefix + "_PARTITIONS"]
    retention = os.environ['STUB_' + prefix + '_RETENTION_MS']
    print(f"Topic: {topic} PartitionCount: {parts} ReplicationFactor: 1 "
          f"Configs: retention.ms={retention}")
elif "--list" in args:
    # Stop after all topic checks, before host TCP/HTTP checks outside this test.
    print("undeclared.topic.check")
"""

KAFKA_TOOL_STUB = r"""#!/usr/bin/env python3
import json, os, pathlib, sys
tool = pathlib.Path(sys.argv[0]).name
args = sys.argv[1:]
with open(os.environ["TOPIC_TEST_LOG"], "a") as log:
    log.write(json.dumps([tool, *args]) + "\n")
if tool == "kafka-broker-api-versions.sh":
    for broker in range(3):
        print(f"kafka-{broker}:9092 (id: {broker}) -> (")
elif "--describe" in args:
    topic = args[args.index("--topic") + 1]
    parts = {"security.events.v1": 6, "security.alerts.v1": 3, "security.events.dlq.v1": 1}
    rf = os.environ.get("TEST_ACTUAL_RF", "3")
    print(f"Topic: {topic} PartitionCount: {parts[topic]} ReplicationFactor: {rf}")
elif tool == "kafka-configs.sh" and os.environ.get("TEST_FAIL_ALTER"):
    sys.exit(23)
"""


class StackConfigTests(unittest.TestCase):
    def run_topic_init(self, **overrides):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            log = root / "calls"
            for tool in ("kafka-broker-api-versions.sh", "kafka-topics.sh", "kafka-configs.sh"):
                executable = root / tool
                executable.write_text(KAFKA_TOOL_STUB)
                executable.chmod(0o700)
            result = subprocess.run(
                ["/bin/bash", str(ROOT / "deployments/k8s/base/topic-init.sh")],
                env={
                    "PATH": os.environ["PATH"],
                    "KAFKA_BIN_DIR": str(root),
                    "KAFKA_BOOTSTRAP_SERVERS": "kafka:9092",
                    "TOPIC_TEST_LOG": str(log),
                    "TOPIC_REPLICATION_FACTOR": "3",
                    "TOPIC_MIN_ISR": "2",
                    **dict(zip(SETTINGS, DEFAULTS, strict=True)),
                    **overrides,
                },
                capture_output=True, text=True, timeout=15, check=False,
            )
            calls = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
            return result, calls

    def test_shared_topic_init_converges_without_hiding_alter_errors(self):
        for attempt in range(2):
            with self.subTest(attempt=attempt):
                result, calls = self.run_topic_init()
                self.assertEqual(result.returncode, 0, result.stderr)
                created = [call for call in calls if "--create" in call]
                altered = [call for call in calls if "--alter" in call]
                self.assertEqual(len(created), 3)
                self.assertEqual(len(altered), 3)
                for call in created:
                    self.assertIn("--if-not-exists", call)
                    self.assertEqual(call[call.index("--replication-factor") + 1], "3")
                for call in altered:
                    self.assertIn("min.insync.replicas=2", call[call.index("--add-config") + 1])

        result, calls = self.run_topic_init(TEST_FAIL_ALTER="1")
        self.assertEqual(result.returncode, 23)
        self.assertEqual(sum("--alter" in call for call in calls), 1)

    def test_shared_topic_init_rejects_bad_replication_and_mismatched_topics(self):
        for factor, minimum in (("0", "1"), ("4", "1"), ("1", "2"), ("1+1", "1")):
            with self.subTest(factor=factor, minimum=minimum):
                result, calls = self.run_topic_init(TOPIC_REPLICATION_FACTOR=factor, TOPIC_MIN_ISR=minimum)
                self.assertIn("TOPIC_", result.stderr)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(calls, [])
        result, calls = self.run_topic_init(TEST_ACTUAL_RF="1")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("replication", result.stderr)
        self.assertFalse(any("--alter" in call for call in calls))

    def test_compose_and_kubernetes_mount_the_same_topic_script(self):
        compose = (ROOT / "deployments/compose/docker-compose.yml").read_text()
        self.assertIn("source: ../k8s/base/topic-init.sh", compose)
        self.assertIn('TOPIC_REPLICATION_FACTOR: "1"', compose)
        self.assertIn('TOPIC_MIN_ISR: "1"', compose)
        base = ROOT / "deployments/k8s/base"
        self.assertIn("files: [topic-init.sh]", (base / "kustomization.yaml").read_text())
        self.assertIn("mountPath: /scripts", (base / "topic-init.yaml").read_text())
        self.assertIn("TOPIC_REPLICATION_FACTOR=3", (base / "topic-settings.env").read_text())
        self.assertIn("TOPIC_MIN_ISR=2", (base / "topic-settings.env").read_text())

    def test_kubernetes_base_has_three_stable_kraft_brokers(self):
        base = ROOT / "deployments/k8s/base"
        topology = dict(line.split("=", 1) for line in (base / "kafka-topology.env").read_text().splitlines())
        self.assertEqual(
            topology["KAFKA_CONTROLLER_QUORUM_VOTERS"],
            ",".join(f"{index}@kafka-{index}.kafka-headless:9093" for index in range(3)),
        )
        self.assertTrue(all(value == "3" for key, value in topology.items() if key.endswith("REPLICATION_FACTOR")))
        self.assertTrue(all(value == "2" for key, value in topology.items() if key.endswith(("MIN_ISR", "MIN_INSYNC_REPLICAS"))))
        manifest = (base / "kafka.yaml").read_text()
        for expected in (
            "kind: StatefulSet", "replicas: 3", "podManagementPolicy: Parallel",
            "serviceName: kafka-headless", "publishNotReadyAddresses: true",
            "fieldPath: metadata.labels['apps.kubernetes.io/pod-index']",
            "INTERNAL://$(POD_NAME).kafka-headless:9092", "enableServiceLinks: false",
            'KAFKA_OFFSETS_RETENTION_MINUTES, value: "525600"',
            "storage: 5Gi", "maxUnavailable: 1", "startupProbe:", "livenessProbe:", "readinessProbe:",
        ):
            self.assertIn(expected, manifest)
        compose = (ROOT / "deployments/compose/docker-compose.yml").read_text()
        kafka_pin = next(line.strip() for line in compose.splitlines() if "image: apache/kafka:" in line)
        self.assertIn(kafka_pin, manifest)

    def test_five_workers_ready_in_default_stack(self):
        env = dict(os.environ)
        env.update(
            SENTINEL_POSTGRES_PASSWORD="synthetic-secret",
            SENTINEL_CLICKHOUSE_PASSWORD="synthetic-secret",
        )
        result = subprocess.run(
            [
                "docker",
                "compose",
                "-f",
                str(ROOT / "deployments/compose/docker-compose.yml"),
                "config",
                "--format",
                "json",
            ],
            env=env,
            capture_output=True,
            check=True,
        )
        services = json.loads(result.stdout)["services"]
        for service, port in (("detector", 9102), ("alert-writer", 9104)):
            self.assertIn(service, services)
            config = services[service]
            self.assertFalse(config.get("profiles"), "normal dev-up must activate workers")
            self.assertIn(f"http://127.0.0.1:{port}/readyz", config["healthcheck"]["test"])
            self.assertTrue(all(p["host_ip"] == "127.0.0.1" for p in config["ports"]))

    def test_kafka_keeps_group_offsets_for_a_year(self):
        env = dict(os.environ)
        env.update(
            SENTINEL_POSTGRES_PASSWORD="synthetic-secret",
            SENTINEL_CLICKHOUSE_PASSWORD="synthetic-secret",
        )
        result = subprocess.run(
            [
                "docker",
                "compose",
                "-f",
                str(ROOT / "deployments/compose/docker-compose.yml"),
                "config",
                "--format",
                "json",
            ],
            env=env,
            capture_output=True,
            check=True,
        )
        kafka = json.loads(result.stdout)["services"]["kafka"]
        # ADR 0012: an idle detector group must not lose its offsets after 7 days.
        self.assertEqual(kafka["environment"]["KAFKA_OFFSETS_RETENTION_MINUTES"], "525600")

    def test_app_services_stop_gracefully(self):
        # docker stop must exercise the 30 s lifecycle shutdown, never SIGKILL early.
        env = dict(os.environ)
        env.update(
            SENTINEL_POSTGRES_PASSWORD="synthetic-secret",
            SENTINEL_CLICKHOUSE_PASSWORD="synthetic-secret",
        )
        result = subprocess.run(
            [
                "docker",
                "compose",
                "-f",
                str(ROOT / "deployments/compose/docker-compose.yml"),
                "config",
                "--format",
                "json",
            ],
            env=env,
            capture_output=True,
            check=True,
        )
        services = json.loads(result.stdout)["services"]
        for service in ("ingest", "detector", "event-writer", "alert-writer", "query-api"):
            with self.subTest(service=service):
                self.assertEqual(services[service].get("stop_grace_period"), "40s")

    def run_checker(self, dotenv=(), shell=(), actual=None, config_fail=False):
        docker = shutil.which("docker")
        self.assertIsNotNone(docker, "Docker Compose CLI is required (no daemon needed)")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "scripts").mkdir()
            (root / "deployments/compose").mkdir(parents=True)
            (root / "bin").mkdir()
            shutil.copyfile(ROOT / "scripts/check-stack.sh", root / "scripts/check-stack.sh")
            shutil.copyfile(
                ROOT / "deployments/compose/docker-compose.yml",
                root / "deployments/compose/docker-compose.yml",
            )
            (root / ".env").write_text(
                "SENTINEL_POSTGRES_PASSWORD=synthetic-secret\nSENTINEL_CLICKHOUSE_PASSWORD=synthetic-secret\n"
                + "".join(f"{k}={v}\n" for k, v in dotenv)
            )
            stub = root / "bin/docker"
            stub.write_text(DOCKER_STUB)
            stub.chmod(0o700)
            env = {
                k: v
                for k, v in os.environ.items()
                if k not in SETTINGS
                and k not in ("SENTINEL_POSTGRES_PASSWORD", "SENTINEL_CLICKHOUSE_PASSWORD")
            }
            env.update(shell)
            expected = dict(zip(SETTINGS, DEFAULTS, strict=True))
            expected.update(dotenv)
            expected.update(shell)
            env.update({"STUB_" + k: v for k, v in (actual or expected).items()})
            env.update(
                PATH=str(root / "bin") + os.pathsep + env["PATH"],
                REAL_DOCKER=docker,
                STUB_LOG=str(root / "calls.jsonl"),
            )
            if config_fail:
                env["STUB_CONFIG_FAIL"] = "1"
            result = subprocess.run(  # noqa: S603 - execute only the copied repository script
                ["/bin/bash", str(root / "scripts/check-stack.sh")],
                env=env,
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            self.assertNotIn("synthetic-secret", result.stdout + result.stderr)
            return result, (root / "calls.jsonl").read_text()

    def assert_topics_accepted(self, result):
        self.assertEqual(result.returncode, 1)
        self.assertIn("FAIL: undeclared topic was auto-created", result.stderr)
        self.assertEqual(result.stdout.count("PASS: topic "), 3, result.stdout + result.stderr)

    def test_defaults_match_real_compose(self):
        result, _ = self.run_checker()
        self.assert_topics_accepted(result)

    def test_dotenv_retention_and_partition_overrides(self):
        values = tuple(
            zip(SETTINGS, ("8", "4", "172800000", "691200000", "777600000"), strict=True)
        )
        result, _ = self.run_checker(dotenv=values)
        self.assert_topics_accepted(result)

    def test_shell_environment_overrides_dotenv(self):
        values = tuple(
            zip(SETTINGS, ("8", "4", "172800000", "691200000", "777600000"), strict=True)
        )
        result, _ = self.run_checker(
            dotenv=tuple(zip(SETTINGS, DEFAULTS, strict=True)), shell=values
        )
        self.assert_topics_accepted(result)

    def test_reports_actual_retention_mismatch(self):
        actual = dict(zip(SETTINGS, DEFAULTS, strict=True))
        actual["EVENTS_RETENTION_MS"] = "864000000"  # expected value is a prefix
        result, _ = self.run_checker(actual=actual)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("security.events.v1 retention.ms != 86400000", result.stderr)

    def test_compose_failure_preserves_status(self):
        result, calls = self.run_checker(config_fail=True)
        self.assertEqual(result.returncode, 23, result.stdout + result.stderr)
        self.assertIn('"config"', calls)


if __name__ == "__main__":
    unittest.main()
