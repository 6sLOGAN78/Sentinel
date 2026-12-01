"""Fail-closed checks for the executable isolated demo."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import demo
from k8s_common import K8sError


class DemoTests(unittest.TestCase):
    def test_restart_requires_full_partition_coverage_even_with_zero_observed_lag(self):
        self.assertFalse(demo.recovered({0: 0}, {0, 1}))
        self.assertFalse(demo.recovered({0: 0, 1: 1}, {0, 1}))
        self.assertFalse(demo.recovered({}, {0, 1}))
        self.assertTrue(demo.recovered({0: 0, 1: 0}, {0, 1}))

    def test_grafana_requires_numeric_series_for_each_panel(self):
        frame = {"schema": {"fields": [{"type": "time"}, {"type": "number"}]},
                 "data": {"values": [[1700000000000], [1.2]]}}
        self.assertTrue(demo.has_panel_data({"status": 200, "frames": [frame]}))
        self.assertFalse(demo.has_panel_data({"status": 400, "frames": [frame], "error": "query failed"}))
        self.assertFalse(demo.has_panel_data({"status": 200, "frames": []}))
        self.assertFalse(demo.has_panel_data({"status": 200, "frames": [
            {"schema": frame["schema"], "data": {"values": [[1700000000000], [None]]}}]}))

    def test_preflight_refuses_busy_port_and_existing_paths_before_start(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            probes = Mock()
            probes.port_free.return_value = False
            with patch.object(demo.stack, "preflight") as check, self.assertRaisesRegex(K8sError, "port"):
                demo.preflight(root, "fixture", Mock(), probes)
            check.assert_not_called()
            probes.port_free.return_value = True
            run = root / ".local/demo/fixture"
            run.mkdir(parents=True)
            with self.assertRaisesRegex(K8sError, "already exists"):
                demo.preflight(root, "fixture", Mock(), probes)

    def test_step_counters_are_sequential_and_every_step_is_required(self):
        ledger = demo.Steps()
        with self.assertRaises(K8sError):
            ledger.pass_step(2, "invalid")
        ledger.pass_step(1, "ready")
        with self.assertRaises(K8sError):
            ledger.finish()
        for step in range(2, 10):
            ledger.pass_step(step, "fixture")
        ledger.finish()

    def test_cleanup_failure_fails_the_demo_and_does_not_purge_an_unknown_run(self):
        runner = Mock()
        with (
            patch.object(demo.stack, "down", side_effect=demo.stack.BenchError("fixture failed")) as down,
            patch.object(demo.stack, "purge") as purge,
        ):
            with self.assertRaisesRegex(K8sError, "teardown"):
                demo.cleanup(Path("/fixture"), "sample", runner)
        down.assert_called_once_with("sample", root=Path("/fixture"), runner=runner, dashboard=True)
        purge.assert_not_called()

    def test_overload_uses_the_same_docker_context_as_the_demo(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with (
                patch.dict(os.environ, {"DOCKER_CONTEXT": "demo-context", "GOCACHE": "/private/go-cache"}),
                patch.object(demo.stack.subprocess, "run", return_value=Mock(returncode=0)) as subprocess_run,
                self.assertRaisesRegex(K8sError, "no unique reconciled report"),
            ):
                demo.overload(root, "sample", demo.stack.run_command, root)
            self.assertIn(str(root / "bench/run.py"), subprocess_run.call_args.args[0])
            self.assertIn(str(root), subprocess_run.call_args.args[0])
            self.assertEqual(subprocess_run.call_args.kwargs["env"]["DOCKER_CONTEXT"], "demo-context")
            self.assertEqual(subprocess_run.call_args.kwargs["env"]["GOCACHE"], "/private/go-cache")

    def test_retention_evidence_requires_original_measured_result(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(K8sError):
                demo.explain_benchmarks(Path(directory))
