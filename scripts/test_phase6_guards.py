"""Keep Phase 6 CI gates required and preserve the previous CI suites."""

import hashlib
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/ci.yml"
LEGACY = {
    'go': 'f8aa78a9ba5a7576975d387871154a144a6b5daf042dd3e75ddb6845c5603700',
    'web': 'e7d8ea86ce644baec80e8a71457502570b7a61af73882fbea721b54e68b0fe66',
    'python': '03019d468beacf5b7d2f7a9676ecf1055a3716342a3a6578a0ca5b001524c2ab',
    'schema': 'c5843cdcb6761c0432fee902cc89eae249b6fea6c85ddfc8a6b7b8a323326138',
    'hygiene': '7267ab924b5276b745772139de166efc2e0cfab94db5c3546aa1610e5680f4c8',
    'secrets': '70282585b8c082f31a9d4dcd4f22fa474dd975de1a5269b135b924af46d78579',
    'integration': 'f74f70a435901f456cc6b6a6aa2475155730afb4a7125fd8c1c85a022b15ab8c',
    'phase5': 'cc1d74c2f40b6c8977d366a036f69724e99681db6a46a973a8f2d2f07555770b',
    'phase4': '1435e5ea2bb1e1cef39d390352bc41f8743aaae2201f20c8ffc5e5182562e3f1',
    'phase4-browser': 'ea78fac7eb793042ac0b6c04a5b3fa421865092084f623cf6e4797dd0ceec2e7',
    'phase3': 'ef1d482f0d6d4db30ce1089e267603aeb882f09a234b18aeb80641073d25d480',
    'compose-smoke': 'dceb5653fc6e21f8df62ff9f668a881bc4265646e21a1aa6f8be9785971e3f2a',
}
GROUPS = {"dependencies", "owned-images", "upstream-images"}
GUARD_START = "      # Phase 6 guard registration\n"
GUARD_END = "      # End Phase 6 guard registration"


def jobs(source):
    body = source.split("\njobs:\n", 1)[1]
    matches = list(re.finditer(r"(?m)^  ([a-z][a-z0-9-]*):\s*$", body))
    result = {}
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(body)
        name = match[1]
        if name in result:
            raise AssertionError(f"duplicate workflow job {name}")
        result[name] = body[match.end():end].strip()
    return result


def digest(text):
    # Trailing YAML comments between jobs may be assigned to either neighbor.
    lines = [line.rstrip() for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")]
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()


def without_registration(block):
    start = block.find(GUARD_START)
    end = block.find(GUARD_END)
    if start < 0 and end < 0:
        return block
    if not 0 <= start < end or block.count(GUARD_START) != 1 or block.count(GUARD_END) != 1:
        raise AssertionError("invalid guard registration placement")
    return block[:start] + block[end + len(GUARD_END):]


def validate(source):
    entries = jobs(source)
    required = {"k8s-manifests", "kind", "scan"}
    if entries.keys() != {*LEGACY, *required}:
        raise AssertionError("required workflow job inventory changed")
    for name, expected in LEGACY.items():
        content = without_registration(entries[name]) if name == "python" else entries[name]
        if digest(content) != expected:
            raise AssertionError(f"previous CI suite or limits changed: {name}")
    for name, minutes in (("k8s-manifests", 10), ("kind", 30), ("scan", 45)):
        block = entries[name]
        if not re.search(rf"(?m)^    timeout-minutes: {minutes}$", block) or "ubuntu-24.04" not in block:
            raise AssertionError(f"wrong CI job limit for {name}")
        if re.search(r"continue-on-error:|\|\|\s*true|set\s+\+e|trivy-action|ingress-nginx", block):
            raise AssertionError(f"failure masking or unapproved tool in {name}")
        for line in re.findall(r"(?m)^\s*-?\s*uses:\s*(\S+)", block):
            if not re.fullmatch(r"[a-z0-9-]+/[a-z0-9-]+@[0-9a-f]{40}", line):
                raise AssertionError("workflow action must have an immutable full SHA")
        conditions = re.findall(r"(?m)^\s*if:\s*(.+)$", block)
        if conditions != (["failure()", "always()"] if name == "kind" else []):
            raise AssertionError(f"unexpected job or step condition in {name}")
    groups = re.search(r"(?m)^        group: \[([^]]+)\]$", entries["scan"])
    if not groups or {value.strip() for value in groups[1].split(",")} != GROUPS:
        raise AssertionError("scan groups must cover all dependencies and images")
    if "      fail-fast: false" not in entries["scan"]:
        raise AssertionError("a failed scan cannot skip other scan groups")
    exact_runs = {
        "k8s-manifests": (
            "bash scripts/install-k8s-tools.sh",
            "cd backend && go test ./tools/k8scheck/... -timeout 55s",
            "python3 -B scripts/k8s.py check",
        ),
        "kind": (
            "bash scripts/install-k8s-tools.sh",
            'python3 -B scripts/k8s.py up --run "$KIND_RUN"',
            'python3 -B scripts/k8s.py verify --run "$KIND_RUN" --repeat-bootstrap',
            'python3 -B scripts/k8s.py diagnostics --run "$KIND_RUN"',
            'python3 -B scripts/k8s.py down --run "$KIND_RUN" --if-present',
        ),
        "scan": ("python3 -B scripts/scan.py --group ${{ matrix.group }}",),
    }
    for name, commands in exact_runs.items():
        found = re.findall(r"(?m)^\s+(?:- )?run:\s+([^\n]+)$", entries[name])
        if not all(command in found for command in commands):
            raise AssertionError(f"required runnable command is missing from {name}")
    for pattern, filename in (
        ("-tags=integration", "scripts/scan.py"), ("--require-hashes", "scripts/scan.py"),
        ("--all-groups", "scripts/scan.py"), ("--include=dev", "scripts/scan.py"),
        ("--image-src", "scripts/scan.py"), ("wait_workloads", "scripts/k8s.py"),
        ("--dry-run=server", "scripts/k8s.py"), ("--validate=strict", "scripts/k8s.py"),
        ("k8s-smoke.sh", "scripts/k8s.py"), ("--server-side", "scripts/k8s-secrets.py"),
        ('scope == "owned" and severity in {"HIGH", "CRITICAL"}', "scripts/vuln_gate.py"),
        ("stale or unused", "scripts/vuln_gate.py"),
    ):
        if pattern not in (ROOT / filename).read_text():
            raise AssertionError(f"required behavior is missing from {filename}")


class Phase6Guards(unittest.TestCase):
    def test_required_workflows_preserve_previous_jobs(self):
        validate(WORKFLOW.read_text())

    def test_required_jobs_reject_removed_steps_and_bypasses(self):
        source = WORKFLOW.read_text()
        substitutions = (
            ("k8s-manifests:", "missing-manifests:"),
            ("timeout-minutes: 30\n    env:", "timeout-minutes: 40\n    env:"),
            ("[dependencies, owned-images, upstream-images]", "[dependencies, owned-images]"),
            ("fail-fast: false\n      matrix:\n        group:", "fail-fast: true\n      matrix:\n        group:"),
            ("python3 -B scripts/k8s.py check", "echo skipped"),
            ('python3 -B scripts/k8s.py up --run "$KIND_RUN"', "echo skipped"),
            ('python3 -B scripts/k8s.py verify --run "$KIND_RUN" --repeat-bootstrap', "echo skipped"),
            ('python3 -B scripts/k8s.py down --run "$KIND_RUN" --if-present', "echo skipped"),
            ("if: always()", "if: success()"),
            ("python3 -B scripts/scan.py --group ${{ matrix.group }}",
             "python3 -B scripts/scan.py --group ${{ matrix.group }} || true"),
            ("kind:\n    runs-on:", "kind:\n    continue-on-error: true\n    runs-on:"),
        )
        for original, replacement in substitutions:
            with self.subTest(original=original):
                self.assertTrue(original in source, f"missing mutation anchor {original}")
                with self.assertRaises(AssertionError):
                    validate(source.replace(original, replacement, 1))
