"""Exercise the credential file and kubectl boundaries with private fixtures."""

import importlib.util
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import k8s_common as common

SPEC = importlib.util.spec_from_file_location("k8s_secrets", common.ROOT / "scripts/k8s-secrets.py")
assert SPEC is not None and SPEC.loader is not None
secrets_command = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(secrets_command)

RUN = "test-run"
CONTEXT = f"kind-{common.cluster_name(RUN)}"
UID = "11111111-1111-1111-1111-111111111111"


class SecretTests(unittest.TestCase):
    def setUp(self):
        fixture = tempfile.TemporaryDirectory()
        self.addCleanup(fixture.cleanup)
        self.root = Path(fixture.name)
        self.directory = common.run_directory(self.root, RUN)
        self.directory.mkdir(parents=True, mode=0o700)
        self.directory.parent.chmod(0o700)
        self.marker = self.directory / "owner.json"
        self.marker.write_text(json.dumps({"cluster": common.cluster_name(RUN), "kube_system_uid": UID}))
        self.marker.chmod(0o600)
        self.config = self.directory / "kubeconfig"
        self.config.write_text("private fixture")
        self.config.chmod(0o600)
        self.config_view = {
            "current-context": CONTEXT,
            "contexts": [{"name": CONTEXT, "context": {"cluster": CONTEXT, "user": CONTEXT}}],
            "clusters": [{"name": CONTEXT, "cluster": {"server": "https://127.0.0.1:12345"}}],
            "users": [{"name": CONTEXT, "user": {"client-certificate-data": "REDACTED"}}],
        }

    def fake_kubectl(self, argv, **kwargs):
        self.assertIn(CONTEXT, argv)
        if "config" in argv:
            output = json.dumps(self.config_view).encode()
        elif "get" in argv:
            output = UID.encode()
        else:
            self.assertIn("--server-side", argv)
            self.assertEqual(argv[-2:], ["-f", "-"])
            payload = json.loads(kwargs["input"])
            self.assertEqual(payload["metadata"]["name"], "sentinel-secrets")
            self.assertEqual(payload["metadata"]["namespace"], "sentinel")
            self.assertEqual(payload["stringData"].keys(), set(common.SECRET_KEYS))
            for value in payload["stringData"].values():
                self.assertNotIn(value, argv)
            output = b"apply fixture"
        return subprocess.CompletedProcess(argv, 0, stdout=output)

    def apply(self):
        secrets_command.apply_secret(CONTEXT, "sentinel", self.directory, root=self.root)

    def test_new_credentials_reuse_private_file_and_go_over_stdin_only(self):
        private = self.directory / "env"
        with patch("k8s_common.subprocess.run", side_effect=self.fake_kubectl) as runner:
            self.apply()
            original = private.read_bytes()
            self.apply()
        self.assertEqual(original, private.read_bytes())
        self.assertEqual(private.stat().st_mode & 0o777, 0o600)
        self.assertEqual(runner.call_args_list[2].kwargs["input"], runner.call_args_list[5].kwargs["input"])

    def test_refuses_symlink_permissive_file_and_invalid_content(self):
        private = self.directory / "env"
        outside = self.root / "outside"
        outside.write_text("untouched")
        private.symlink_to(outside)
        with patch("k8s_common.subprocess.run", side_effect=self.fake_kubectl):
            with self.assertRaises(OSError):
                self.apply()
            private.unlink()
            private.write_text("fixture=wrong")
            private.chmod(0o644)
            with self.assertRaisesRegex(common.K8sError, "private regular file"):
                self.apply()
            private.chmod(0o600)
            with self.assertRaisesRegex(common.K8sError, "invalid keys"):
                self.apply()
        self.assertEqual(outside.read_text(), "untouched")

    def test_refuses_wrong_context_external_server_and_unowned_cluster(self):
        with self.assertRaisesRegex(common.K8sError, "outside"):
            secrets_command.apply_secret("external", "sentinel", self.directory, root=self.root)
        self.config_view["clusters"][0]["cluster"]["server"] = "https://example.invalid:6443"
        with patch("k8s_common.subprocess.run", side_effect=self.fake_kubectl) as runner:
            with self.assertRaisesRegex(common.K8sError, "loopback"):
                self.apply()
            self.assertEqual(runner.call_count, 1)
        self.config_view["clusters"][0]["cluster"]["server"] = "https://127.0.0.1:12345"
        self.marker.write_text(json.dumps({
            "cluster": common.cluster_name(RUN), "kube_system_uid": "22222222-2222-2222-2222-222222222222",
        }))
        with patch("k8s_common.subprocess.run", side_effect=self.fake_kubectl) as runner:
            with self.assertRaisesRegex(common.K8sError, "identity differs"):
                self.apply()
            self.assertEqual(runner.call_count, 2)
        self.assertFalse((self.directory / "env").exists())

    def test_kubectl_failure_does_not_report_stderr_or_secret_data(self):
        def fail_apply(argv, **kwargs):
            if "apply" in argv:
                raise subprocess.CalledProcessError(1, argv, stderr=b"synthetic private material")
            return self.fake_kubectl(argv, **kwargs)

        with patch("k8s_common.subprocess.run", side_effect=fail_apply):
            with self.assertRaisesRegex(common.K8sError, "^kubectl failed during secret apply$"):
                self.apply()
