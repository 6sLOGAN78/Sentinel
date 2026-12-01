"""Scanner response and dated exception policy tests."""

import json
import unittest
from datetime import date

from vuln_gate import ScanError, normalize, review


def blob(value):
    return json.dumps(value)


class GateTests(unittest.TestCase):
    def test_go_reports_package_findings_and_blocks_reachable_findings(self):
        config = {"config": {"protocol_version": "v1.0.0", "scan_level": "symbol"}}
        osv = {"osv": {"id": "GO-2026-1000"}}
        finding = {"osv": "GO-2026-1000", "trace": [{"module": "example.test/module", "version": "v1.0.0"}]}
        report = "\n".join(map(blob, (config, osv, {"finding": finding})))
        finding_set = normalize("go", "go-default", 0, report)
        self.assertFalse(review(finding_set, [], {"go-default"}))
        finding["trace"][0]["function"] = "Read"
        report = "\n".join(map(blob, (config, osv, {"finding": finding})))
        self.assertTrue(review(normalize("go", "go-default", 0, report), [], {"go-default"}))
        with self.assertRaises(ScanError):
            normalize("go", "go-default", 1, report)

    def test_trivy_distinguishes_owned_high_and_upstream_reporting(self):
        value = {"SchemaVersion": 2, "ArtifactType": "container_image", "ArtifactName": "fixture", "Metadata": {},
                 "Results": [{"Target": "fixture", "Class": "os-pkgs", "Type": "alpine", "Vulnerabilities": [
                     {"VulnerabilityID": "CVE-2026-1000", "PkgName": "fixture", "InstalledVersion": "1.0",
                      "Severity": "HIGH"}]}]}
        owned = normalize("trivy", "sentinel-app", 0, blob(value))
        upstream = normalize("trivy", "postgres", 0, blob(value), scope="upstream")
        self.assertTrue(review(owned, [], {"sentinel-app"}))
        self.assertFalse(review(upstream, [], {"postgres"}))
        with self.assertRaises(ScanError):
            normalize("trivy", "postgres", 1, blob(value), scope="upstream")
        with self.assertRaises(ScanError):
            normalize("trivy", "sentinel-app", 0, blob(value), scope="upstream")
        value["Results"][0]["Vulnerabilities"][0]["Severity"] = "UNKNOWN"
        with self.assertRaises(ScanError):
            normalize("trivy", "sentinel-app", 0, blob(value))

    def test_pip_exit_must_match_complete_data_and_allowlist_must_be_exact(self):
        value = {"dependencies": [{"name": "fixture", "version": "1", "vulns": [{"id": "PYSEC-2026-1"}]}], "fixes": []}
        findings = normalize("pip", "python", 1, blob(value))
        row = {"scanner": "pip", "scope": "owned", "target": "python", "advisory": "PYSEC-2026-1",
               "package": "fixture", "version": "1", "accepted": "2026-11-30", "expires": "2026-12-30",
               "reason": "Reviewed compensating control with an owner and a narrow version scope."}
        today = date(2026, 12, 1)
        self.assertFalse(review(findings, [row], {"python"}, today=today))
        for entries in ([dict(row, version="2")], [dict(row, accepted="2026-11-01", expires="2026-11-30")],
                        [dict(row, version="*")], [row, row]):
            with self.subTest(entries=entries), self.assertRaises(ScanError):
                review(findings, entries, {"python"}, today=today)
        for status, report in ((0, value), (1, {"dependencies": [], "fixes": []}),
                               (0, {"dependencies": [{"name": "fixture", "skip_reason": "unknown"}]})):
            with self.subTest(status=status, report=report), self.assertRaises(ScanError):
                normalize("pip", "python", status, blob(report))

    def test_npm_validates_counts_lock_versions_and_transitive_advisories(self):
        vuln = {"severity": "moderate", "via": [{"source": 1, "severity": "moderate"}], "nodes": ["node_modules/a"]}
        value = {
            "auditReportVersion": 2,
            "vulnerabilities": {"a": vuln, "b": {"severity": "moderate", "via": ["a"], "nodes": ["node_modules/b"]}},
            "metadata": {"vulnerabilities": {"info": 0, "low": 0, "moderate": 2, "high": 0, "critical": 0, "total": 2}},
        }
        lock = {"packages": {"node_modules/a": {"version": "1.0.0"}, "node_modules/b": {"version": "2.0.0"}}}
        results = normalize("npm", "npm", 1, blob(value), lock=lock)
        self.assertEqual({item.version for item in results}, {"1.0.0", "2.0.0"})
        self.assertFalse(review(results, [], {"npm"}))
        for report in ("{}", blob(value)[:-1], blob({"error": {"code": "E503"}})):
            with self.assertRaises(ScanError):
                normalize("npm", "npm", 1, report, lock=lock)


if __name__ == "__main__":
    unittest.main()
