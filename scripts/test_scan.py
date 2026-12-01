"""Exercise scan orchestration without contacting registries or Docker."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import scan
from vuln_gate import ScanError


class ScanTests(unittest.TestCase):
    def test_read_only_inventory_contains_every_image_and_no_runner_calls(self):
        with patch.object(scan, "run_reports") as runner:
            self.assertEqual(scan.main(["--inventory"]), 0)
            runner.assert_not_called()
        config = scan.config()
        self.assertEqual(len(config["upstream_images"]), 12)
        self.assertEqual(set(config["owned_images"]), {"sentinel-app", "sentinel-web"})
        missing = dict(config, upstream_images=config["upstream_images"][1:])
        with self.assertRaisesRegex(ScanError, "inventory"):
            scan.verify_inventory(scan.ROOT, missing)

    def test_bad_hashes_and_unhashed_uv_exports_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            broken = Path(directory) / "download"
            broken.write_bytes(b"modified")
            with self.assertRaisesRegex(ScanError, "checksum"):
                scan.verify_hash(broken, "a" * 64)
        with self.assertRaisesRegex(ScanError, "hash"):
            scan.verify_requirements("some-package==1.2\n")
        self.assertEqual(scan.verify_requirements("some-package==1.2 \\\n  --hash=sha256:" + "a" * 64), 1)

    def test_image_metadata_is_bound_to_exact_owned_content(self):
        data = {"ArtifactName": "sentinel-app:fixture", "Metadata": {"ImageID": "sha256:" + "a" * 64}}
        scan.verify_image_subject(data, "sha256:" + "a" * 64, "owned")
        with self.assertRaisesRegex(ScanError, "source"):
            scan.verify_image_subject(data, "sha256:" + "b" * 64, "owned")

    def test_scanner_errors_cannot_be_accepted_as_findings(self):
        reports = scan.Reports(Path("/fixture"))
        fake = Mock(return_value=(1, json.dumps({"error": "unavailable"})))
        with patch.object(reports, "execute", fake):
            with self.assertRaises(ScanError):
                reports.collect("npm", "npm", ["npm", "audit"], scan.ROOT / "web")
