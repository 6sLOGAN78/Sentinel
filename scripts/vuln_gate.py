#!/usr/bin/env python3
"""Check complete scanner reports against the owned/upstream policy."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OWNED = {
    "go": {"go-default", "go-integration"}, "npm": {"npm"}, "pip": {"python"},
    "trivy": {"sentinel-app", "sentinel-web"},
}
SEVERITIES = {"UNKNOWN", "INFO", "LOW", "MEDIUM", "HIGH", "CRITICAL"}
ALLOWED_ID = re.compile(r"[a-zA-Z0-9@][a-zA-Z0-9._+:/@~-]{0,249}")


class ScanError(RuntimeError):
    pass


@dataclass(frozen=True, order=True)
class Finding:
    scanner: str
    scope: str
    target: str
    advisory: str
    package: str
    version: str
    severity: str
    blocking: bool

    def identity(self):
        return (self.scanner, self.scope, self.target, self.advisory, self.package, self.version)


def require(condition):
    if not condition:
        raise ScanError("report schema, completeness or scanner exit status is invalid")


def identity(raw):
    require(isinstance(raw, str) and ALLOWED_ID.fullmatch(raw) is not None)
    return raw


def json_document(data):
    def unique(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs))
        return obj

    return json.loads(data, object_pairs_hook=unique, parse_constant=lambda _: require(False))


def json_stream(data):
    def unique(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs))
        return obj

    decoder = json.JSONDecoder(object_pairs_hook=unique, parse_constant=lambda _: require(False))
    offset = 0
    while offset < len(data):
        match = re.compile(r"\s*").match(data, offset)
        offset = match.end()
        if offset == len(data):
            return
        value, offset = decoder.raw_decode(data, offset)
        yield value


def go_findings(data, status):
    require(status in (0, 3))
    configs, advisories, notes = [], set(), []
    for record in json_stream(data):
        require(isinstance(record, dict) and len(record) == 1)
        kind, value = next(iter(record.items()))
        require(isinstance(value, dict))
        if kind == "config":
            configs.append(value)
        elif kind == "osv":
            advisories.add(identity(value["id"]))
        elif kind == "finding":
            notes.append(value)
        else:
            require(kind in {"progress", "SBOM", "sbom"})
    require(len(configs) == 1 and configs[0]["protocol_version"] == "v1.0.0")
    require(configs[0].get("scan_level", "symbol") == "symbol")
    require(status == 0 or notes)
    for note in notes:
        advisory = note["osv"]
        require(advisory in advisories and isinstance(note["trace"], list) and note["trace"])
        frame = note["trace"][0]
        reachable = bool(frame.get("function"))
        yield advisory, frame["module"], frame["version"], "REACHABLE" if reachable else "PACKAGE", reachable


def pip_findings(report, status):
    require(status in (0, 1) and isinstance(report["dependencies"], list) and report["dependencies"])
    require(isinstance(report["fixes"], list) and not report["fixes"])
    count = 0
    seen = set()
    for dependency in report["dependencies"]:
        name, version = identity(dependency["name"]), identity(dependency["version"])
        require(name not in seen and "skip_reason" not in dependency and isinstance(dependency["vulns"], list))
        seen.add(name)
        for advisory in dependency["vulns"]:
            count += 1
            yield advisory["id"], name, version, "ADVISORY", True
    require(status == int(count != 0))


def npm_findings(report, status, lock):
    names = ("info", "low", "moderate", "high", "critical")
    items, counts = report["vulnerabilities"], report["metadata"]["vulnerabilities"]
    require(status in (0, 1) and report["auditReportVersion"] == 2 and isinstance(items, dict))
    observed = Counter(item["severity"] for item in items.values())
    require(set(observed) <= set(names))
    require(all(type(counts[key]) is int and counts[key] == observed[key] for key in names))
    require(type(counts["total"]) is int and counts["total"] == len(items) and status == int(bool(items)))
    require(isinstance(lock.get("packages"), dict))

    def advisories(name, seen):
        require(name in items and name not in seen)
        via = items[name]["via"]
        require(isinstance(via, list) and via)
        found = set()
        for entry in via:
            if isinstance(entry, str):
                found.update(advisories(entry, {*seen, name}))
            else:
                require(type(entry["source"]) is int and entry["source"] > 0 and entry["severity"] in names)
                url = entry.get("url", "")
                alias = url.rpartition("/")[2] if "/advisories/GHSA-" in url else ""
                found.add(alias or f"npm:{entry['source']}")
        return found

    for package, item in items.items():
        require(isinstance(item["nodes"], list) and item["nodes"])
        versions = {identity(lock["packages"][node]["version"]) for node in item["nodes"]}
        severity = {"moderate": "MEDIUM"}.get(item["severity"], item["severity"].upper())
        for advisory in advisories(package, set()):
            for version in versions:
                yield advisory, package, version, severity, severity in {"HIGH", "CRITICAL"}


def trivy_findings(report, status, scope):
    require(status == 0 and report["SchemaVersion"] == 2 and report["ArtifactType"] == "container_image")
    require(isinstance(report["Metadata"], dict) and isinstance(report["ArtifactName"], str) and report["ArtifactName"])
    require(isinstance(report["Results"], list) and report["Results"])
    for result in report["Results"]:
        require(isinstance(result["Target"], str) and result["Target"])
        require(result["Class"] in {"os-pkgs", "lang-pkgs"} and isinstance(result["Type"], str) and result["Type"])
        vulnerabilities = result.get("Vulnerabilities") or []
        require(isinstance(vulnerabilities, list))
        for entry in vulnerabilities:
            severity = entry["Severity"]
            require(severity in SEVERITIES and (severity != "UNKNOWN" or scope == "upstream"))
            yield (entry["VulnerabilityID"], entry["PkgName"], entry["InstalledVersion"],
                   severity, scope == "owned" and severity in {"HIGH", "CRITICAL"})


def normalize(scanner, target, status, data, *, scope="owned", lock=None):
    if scanner not in OWNED or scope not in {"owned", "upstream"}:
        raise ScanError("invalid scanner or scope")
    identity(target)
    if (scope == "owned" and target not in OWNED[scanner]) or (
        scope == "upstream" and (scanner != "trivy" or target in OWNED["trivy"])
    ):
        raise ScanError("scanner target does not match its policy scope")
    try:
        if scanner == "go":
            parsed = go_findings(data, status)
        else:
            report = json_document(data)
            if scanner == "pip":
                parsed = pip_findings(report, status)
            elif scanner == "npm":
                parsed = npm_findings(report, status, lock or {})
            else:
                parsed = trivy_findings(report, status, scope)
        return sorted({
            Finding(scanner, scope, target, identity(advisory), identity(package), identity(version), severity, block)
            for advisory, package, version, severity, block in parsed
        })
    except (ValueError, KeyError, AttributeError, TypeError, RecursionError) as error:
        raise ScanError("report schema, completeness or scanner exit status is invalid") from error


def exception_map(entries, today):
    keys = ("scanner", "scope", "target", "advisory", "package", "version")
    if not isinstance(entries, list):
        raise ScanError("scanner exceptions must be an array")
    result = {}
    for item in entries:
        try:
            require(isinstance(item, dict) and set(item) == {*keys, "accepted", "expires", "reason"})
            key = tuple(identity(item[field]) for field in keys)
            accepted, expires = (date.fromisoformat(item[f]) for f in ("accepted", "expires"))
            require(accepted <= today <= expires and accepted < expires)
            require(item["scope"] == "owned" and item["target"] in OWNED.get(item["scanner"], set()))
            require(isinstance(item["reason"], str) and len(item["reason"].strip()) >= 30 and key not in result)
            result[key] = expires
        except (TypeError, ValueError, ScanError) as error:
            raise ScanError("scanner exception is malformed, duplicate, unscoped or expired") from error
    return result


def review(findings, entries, targets, *, today=None, emit=lambda _: None):
    exceptions = exception_map(entries, today or datetime.now(timezone.utc).date())
    used, blockers = set(), []
    for item in sorted(set(findings)):
        key = item.identity()
        label = f"{item.scanner}/{item.target} {item.advisory} {item.package}@{item.version} {item.severity}"
        if item.blocking and key in exceptions:
            used.add(key)
            emit(f"EXCEPTION until {exceptions[key]} {label}")
        elif item.blocking:
            blockers.append(item)
            emit(f"BLOCK {label}")
        else:
            emit(f"REPORT {label}")
    if any(key[2] in targets and key not in used for key in exceptions):
        raise ScanError("one or more scoped scanner exceptions are stale or unused")
    return blockers


def read_text(path):
    try:
        with path.open(encoding="utf-8") as stream:
            data = stream.read(32 * 1024 * 1024 + 1)
        if not data or len(data) > 32 * 1024 * 1024:
            raise ScanError("scanner report is empty or oversized")
        return data
    except (OSError, ValueError) as error:
        raise ScanError("scanner report could not be read") from error


def load_allowlist(path):
    try:
        data = json_document(read_text(path))
        require(set(data) == {"schema", "exceptions"} and data["schema"] == 1)
        return data["exceptions"]
    except (ValueError, KeyError, TypeError, ScanError) as error:
        raise ScanError("invalid scanner exception file") from error


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scanner", choices=OWNED, required=True)
    parser.add_argument("--target", required=True)
    parser.add_argument("--status", type=int, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--scope", choices=("owned", "upstream"), default="owned")
    parser.add_argument("--allowlist", type=Path, default=ROOT / "security/vuln-allowlist.json")
    args = parser.parse_args(argv)
    try:
        lock = json_document(read_text(ROOT / "web/package-lock.json")) if args.scanner == "npm" else None
        findings = normalize(args.scanner, args.target, args.status, read_text(args.report), scope=args.scope, lock=lock)
        blockers = review(findings, load_allowlist(args.allowlist), {args.target}, emit=print)
        return int(bool(blockers))
    except (ScanError, ValueError) as error:
        print("vulnerability gate: scanner report or exception verification failed", file=sys.stderr)
        if isinstance(error, ScanError):
            print(str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
