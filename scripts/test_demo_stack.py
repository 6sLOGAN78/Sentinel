"""Verify the isolated demo overlay using real Compose rendering."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bench"))

import stack


class DemoStackTests(unittest.TestCase):
    def test_only_private_validated_project_argv_can_attach_dashboard(self):
        for run in ("sentinel", "sentinel-p4-demo-fixture", "../fixture", "fixture --help"):
            with self.subTest(run=run), self.assertRaises(stack.BenchError):
                stack.compose_argv(run, "config", dashboard=True)
        base = stack.compose_argv("fixture", "config")
        demo = stack.compose_argv("fixture", "config", dashboard=True)
        self.assertEqual(demo[:5], ["docker", "compose", "-p", "sentinel-bench-fixture", "-f"])
        self.assertEqual(demo[-3:], ["--env-file", ".local/bench/fixture/env", "config"])
        overlay = "deployments/compose/docker-compose.demo.yml"
        self.assertIn(overlay, demo)
        self.assertNotIn(overlay, base)

    def test_real_compose_overlay_keeps_services_private_and_web_has_no_secrets(self):
        with tempfile.TemporaryDirectory() as directory:
            env_path = stack.create_env("fixture", stack.BenchSettings(git_sha="a" * 40), root=Path(directory))
            argv = stack.compose_argv("fixture", "config", "--format", "json", dashboard=True)
            argv[argv.index("--env-file") + 1] = str(env_path)
            value = stack.run_command(argv, cwd=ROOT, env=stack.child_environment("docker"), timeout=15)
            project = json.loads(value)
            self.assertEqual(project["name"], "sentinel-bench-fixture")
            services = project["services"]
            for service in (*stack.INFRA_SERVICES, *stack.APP_SERVICES, *stack.OBSERVABILITY_SERVICES):
                self.assertIn(service, services)
                for port in services[service].get("ports", []):
                    self.assertEqual(port["host_ip"], "127.0.0.1")
            self.assertEqual(services["detector"]["deploy"]["replicas"], 3)
            web = services["web"]
            self.assertNotIn("image", web)
            self.assertNotIn("environment", web)
            self.assertNotIn("env_file", web)
            self.assertNotIn("volumes", web)
            self.assertEqual(len(web["ports"]), 1)
            port = web["ports"][0]
            self.assertEqual((port["host_ip"], port["published"], port["target"]), ("127.0.0.1", "38088", 8080))
            self.assertEqual(web["user"], "101:101")
            self.assertTrue(web["read_only"])
            self.assertEqual(web["cap_drop"], ["ALL"])
            self.assertIn("/healthz", " ".join(web["healthcheck"]["test"]))
            self.assertEqual(web["depends_on"]["query-api"]["condition"], "service_healthy")
            self.assertEqual(web["build"]["labels"]["org.opencontainers.image.revision"], "a" * 40)
            for password in stack.read_env("fixture", root=Path(directory)).values():
                if len(password) >= 43 and len(password) != 40:
                    self.assertNotIn(password, json.dumps(web))

    def test_owned_teardown_includes_the_dashboard_overlay(self):
        runner = Mock()
        with patch.object(stack, "read_env") as read:
            stack.down("fixture", runner=runner, dashboard=True)
        read.assert_called_once()
        self.assertEqual(runner.call_count, 2)
        for call in runner.call_args_list:
            argv = call.args[0]
            self.assertIn("deployments/compose/docker-compose.demo.yml", argv)
            self.assertEqual(argv[:4], ["docker", "compose", "-p", "sentinel-bench-fixture"])
