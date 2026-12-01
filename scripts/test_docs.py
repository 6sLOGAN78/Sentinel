"""Guard published operator instructions against source and policy drift."""

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = (
    "README.md",
    "docs/demo.md",
    "docs/kubernetes.md",
    "docs/architecture.md",
    "docs/threat-model.md",
    "docs/operations.md",
    "docs/decisions/README.md",
    "docs/decisions/0015-kubernetes-packaging.md",
    "docs/decisions/0016-vulnerability-gates.md",
)
UNSAFE = re.compile(
    r"phase 4 (?:is )?not started|(?:real )?benchmark run is pending|"
    r"production[- ]ready|0\.0\.0\.0|(?:expose|publish) .{0,50}"
    r"(?:datastore|kafka|redis|clickhouse|postgres|prometheus) .{0,30}publicly",
    re.IGNORECASE,
)
MEASUREMENT = re.compile(
    r"\b(?:\d[\d,.]*\s*(?:events/s|events/sec|req/s|events per second)|"
    r"p(?:50|95|99)(?: was| of| =|:)\s*\d[\d.]*\s*(?:ms|s)\b|million-event)",
    re.IGNORECASE,
)
RESULT_LINK = re.compile(r"\]\([^)]*benchmarks/(?:README\.md|results/[^)]+)\)")


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def unsafe_statements(doc):
    return UNSAFE.findall(doc)


def unlinked_measurements(doc):
    return [
        block for block in doc.split("\n\n")
        if MEASUREMENT.search(block) and not RESULT_LINK.search(block)
    ]


def link_errors(path, doc):
    for destination in re.findall(r"(?<!!)\]\(([^)\s]+)\)", doc):
        if "://" in destination:
            continue
        linked, _, anchor = destination.partition("#")
        target = (ROOT / path).parent / linked if linked else ROOT / path
        if not target.exists():
            yield destination
        elif anchor and target.suffix == ".md":
            headings = re.findall(r"^#{1,6}\s+(.+)$", target.read_text(), re.MULTILINE)
            anchors = {re.sub(r"[^\w -]", "", heading.lower()).replace(" ", "-") for heading in headings}
            if anchor.lower() not in anchors:
                yield destination


def image_rows(doc):
    return set(re.findall(r"^\| `([^\s]+)` \| `(sha256:[0-9a-f]{64})` \|$", doc, re.MULTILINE))


class DocsTest(unittest.TestCase):
    def test_pins_match_source(self):
        readme = read("README.md")
        inventory = json.loads(read("security/scanners.json"))
        expected = {tuple(image.split("@")) for image in inventory["upstream_images"]}
        self.assertEqual(image_rows(readme), expected)
        self.assertNotEqual(image_rows(readme.replace("nginx:1.30.7", "nginx:1.30.6")), expected)
        go = re.search(r"^toolchain go(\S+)", read("backend/go.mod"), re.MULTILINE)[1]
        for pin in (go, inventory["go"].split("@")[1], inventory["pip"].split("==")[1],
                    inventory["trivy"]["version"]):
            self.assertIn(f"`{pin}`", readme)
        for match in re.finditer(r"^(?:kind|kubectl)_version=(v\S+)", read("scripts/install-k8s-tools.sh"), re.MULTILINE):
            self.assertIn(match[1], readme)
            self.assertIn(match[1], read("docs/kubernetes.md"))

    def test_compose_ports_match_yaml(self):
        readme = read("README.md")
        for profile in ("", ".observability", ".bench", ".demo"):
            compose = read(f"deployments/compose/docker-compose{profile}.yml")
            ports = re.findall(r'127\.0\.0\.1:(\d+(?:-\d+)?):\d+', compose)
            self.assertTrue(ports)
            for port in set(ports):
                self.assertRegex(readme.replace("–", "-"), rf"\b{port}\b")
        self.assertIn("127.0.0.1:5173", readme)

    def test_documented_interface(self):
        readme = read("README.md")
        for target in ("dev-up", "migrate", "seed", "test", "test-integ", "lint", "bench", "dev-down", "reset",
                       "k8s-tools", "k8s-check", "k8s-up", "k8s-smoke", "k8s-down"):
            self.assertRegex(read("Makefile"), rf"(?m)^{target}:")
            self.assertRegex(readme, rf"make {target}\b")
        for endpoint in ("events:batch", "events", "alerts", "alerts/{alert_id}", "alerts/stream"):
            self.assertIn(f"/api/v1/{endpoint}", read("api/openapi.yaml"))
            self.assertIn(f'/api/v1/{endpoint.replace("{alert_id}", "${alert_id}")}', readme)
        self.assertIn("--repeat-bootstrap", read("docs/kubernetes.md"))
        self.assertIn("--repeat-bootstrap", read("scripts/k8s.py"))

    def test_links_and_statements(self):
        for path in DOCS:
            with self.subTest(path=path):
                doc = read(path)
                self.assertFalse(list(link_errors(path, doc)))
                self.assertFalse(unsafe_statements(doc))
                self.assertFalse(unlinked_measurements(doc))
        for statement in ("Phase 4 is not started.", "The real benchmark run is pending.",
                          "Expose Kafka publicly.", "Bind to 0.0.0.0.", "The base is production-ready."):
            with self.subTest(statement=statement):
                self.assertTrue(unsafe_statements(statement))
        self.assertTrue(unlinked_measurements("Sustained 950 events/s."))
        self.assertFalse(unlinked_measurements("Recorded 950 events/s. [Result](../benchmarks/results/run.md)"))
        self.assertEqual(list(link_errors("README.md", "[missing](docs/kubernetes.md#absent)")),
                         ["docs/kubernetes.md#absent"])

    def test_security_and_topology_contracts(self):
        kubernetes = read("docs/kubernetes.md")
        for detail in ("RF=3", "minISR=2", "RF=1", "minISR=1", "acks=all", "ClusterIP",
                       "10 Deployments, 3 StatefulSets", "3 Jobs and 15 Services",
                       "port-forward --address 127.0.0.1", "plain", "PostgreSQL and Redis"):
            self.assertIn(detail, kubernetes)
        for detail in ("STRIDE", "ASVS Level 1", "hashed", "parameterized SQL", "rate limits",
                       "RBAC", "TLS", "ingress-nginx", "trivy-action", "192.0.2.0/24"):
            self.assertIn(detail, read("docs/threat-model.md"))
        for detail in ("sentinel-p4-demo-*", "partitions", "partial_coverage", "Unavailable",
                       "stale exceptions", "before the Phase 5 startup-race correction",
                       "missing group-checkpoint", "chocopie247/Sentinel"):
            self.assertIn(detail, read("docs/operations.md"))
