"""Local lifecycle safety and cluster-accounting tests."""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

import k8s
from k8s_common import K8sError


class LifecycleTests(unittest.TestCase):
    def test_check_renders_both_profiles_with_no_mutating_commands(self):
        runner = Mock(return_value=b"render")
        k8s.check_profiles(Path("/fixture"), runner)
        commands = [call.args[0] for call in runner.call_args_list]
        self.assertEqual(len(commands), 5)
        self.assertIn("--check", commands[0])
        for command in commands[1:]:
            self.assertTrue("kustomize" in command or "./tools/k8scheck" in command)

    def test_apply_receipt_requires_all_workloads_and_completed_jobs(self):
        receipt = b"deployment.apps/web\nstatefulset.apps/kafka\njob.batch/pg-migrate\n"
        self.assertEqual(k8s.workload_receipt(receipt), {
            "deployment/web", "statefulset/kafka", "job/pg-migrate",
        })
        with self.assertRaises(K8sError):
            k8s.workload_receipt(b"service/web\n")
        with self.assertRaises(K8sError):
            k8s.verify_inventory({"deployment/web", "job/pg-migrate"}, {"job/pg-migrate"})

    def test_preexisting_run_cannot_create_another_cluster(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            home = root / ".local/k8s/fixture"
            home.mkdir(parents=True)
            runner = Mock()
            with self.assertRaisesRegex(K8sError, "already exists"):
                k8s.refuse_existing(root, "fixture", runner)
            runner.assert_not_called()
        runner = Mock(return_value=b"sentinel-k8s-fixture\n")
        with self.assertRaisesRegex(K8sError, "already exists"):
            k8s.refuse_existing(Path("/fixture"), "fixture", runner)

    def test_attached_node_must_match_recorded_identity_before_down(self):
        runner = Mock(side_effect=[b"sentinel-k8s-fixture-control-plane\n", b"b" * 64])
        with self.assertRaisesRegex(K8sError, "identity differs"):
            k8s.require_node(Path("/fixture"), "fixture", runner, "a" * 64)
        self.assertTrue(all("delete" not in call.args[0] for call in runner.call_args_list))

    def test_image_digest_requires_checked_out_revision_and_content(self):
        sha = "a" * 40
        digest = "sha256:" + "b" * 64
        record = [{"Id": digest, "Config": {"Labels": {"org.opencontainers.image.revision": sha}}}]
        runner = Mock(return_value=json.dumps(record).encode())
        self.assertEqual(k8s.image_ids(runner, f"sentinel-app:{sha}", sha), [digest])
        manifest = "sha256:" + "a" * 64
        record[0]["Descriptor"] = {"digest": manifest}
        runner.return_value = json.dumps(record).encode()
        self.assertEqual(k8s.image_ids(runner, f"sentinel-app:{sha}", sha), [digest, manifest])
        with self.assertRaisesRegex(K8sError, "image revision"):
            k8s.image_ids(runner, "sentinel-app:" + "c" * 40, "c" * 40)

    def test_subprocess_timeout_fails_with_scrubbed_error(self):
        def fail(*args, **kwargs):
            raise subprocess.TimeoutExpired(args[0], 1, stderr=b"fixture private details")

        runner = k8s.BoundedRunner(2, execute=fail)
        with self.assertRaisesRegex(K8sError, "^deployment step failed or timed out$"):
            runner(["probe"], "deployment step", limit=1)
