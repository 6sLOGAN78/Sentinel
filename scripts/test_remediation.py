"""Check the approved Phase 6 dependency and build inputs."""

import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
GO_IMAGE = "golang:1.26.11@sha256:4165ee6bf3b7811fd7b40373290405c83d0167dcb87ee5f29c427cdcef45ff8f"
NGINX_IMAGE = "nginx:1.30.7-alpine@sha256:caf4e1e032a20f9c3c5e28fc7f25ffd768ad8677b4975c54193075997b3a97e3"


class TestRemediation(unittest.TestCase):
    def test_go(self) -> None:
        go_mod = (ROOT / "backend/go.mod").read_text()
        with self.subTest(input="backend/go.mod toolchain"):
            self.assertRegex(go_mod, r"(?m)^toolchain go1\.26\.11$")
            self.assertRegex(go_mod, r"(?m)^go 1\.26\.0$")
            self.assertNotRegex(go_mod, r"(?m)^replace\b")
        for module, version in (
            ("github.com/labstack/echo/v4", "v4.16.6"),
            ("github.com/andybalholm/brotli", "v1.2.7"),
            ("github.com/klauspost/compress", "v1.20.2"),
        ):
            with self.subTest(input=f"backend/go.mod {module}"):
                match = re.search(rf"(?m)^\s*{re.escape(module)}\s+(\S+)", go_mod)
                self.assertIsNotNone(match)
                self.assertEqual(match[1], version)
        with self.subTest(input="deployments/docker/Dockerfile"):
            dockerfile = (ROOT / "deployments/docker/Dockerfile").read_text()
            self.assertIn(f"FROM {GO_IMAGE} AS build", dockerfile.splitlines())

    def test_client_dependencies(self) -> None:
        npm_lock = json.loads((ROOT / "web/package-lock.json").read_text())["packages"]
        for package, expected in (("undici", "8.12.2"), ("zod", "4.6.6")):
            with self.subTest(input=f"web/package-lock.json {package}"):
                entries = [
                    entry for path, entry in npm_lock.items()
                    if path.endswith(f"node_modules/{package}")
                ]
                self.assertTrue(entries)
                for entry in entries:
                    self.assertEqual(entry["version"], expected)
                    self.assertRegex(entry["integrity"], r"^sha512-[A-Za-z0-9+/=]+$")
        with self.subTest(input="web/package.json scripts"):
            scripts = json.loads((ROOT / "web/package.json").read_text())["scripts"]
            for script in scripts.values():
                if re.search(r"\bnpm\s+audit\s+fix\b", script):
                    self.assertNotRegex(script, r"(?<!\S)(?:--force|-f)(?!\S)")

        uv_lock = (ROOT / "generator/uv.lock").read_text()
        certifi = next(
            (package for package in uv_lock.split("[[package]]") if '\nname = "certifi"\n' in package),
            "",
        )
        locked_version = re.search(r'(?m)^version = "([^"]+)"$', certifi)
        with self.subTest(input="generator/uv.lock certifi version"):
            self.assertIsNotNone(locked_version)
            self.assertEqual(locked_version[1], "2026.10.18")
        with self.subTest(input="generator/requirements.txt certifi"):
            requirements = (ROOT / "generator/requirements.txt").read_text().replace("\\\n", "")
            match = re.search(r"(?m)^certifi==([^\s]+)([^\n]*)$", requirements)
            self.assertIsNotNone(match)
            self.assertEqual(match[1], "2026.10.18")
            self.assertEqual(
                set(re.findall(r"--hash=(sha256:[0-9a-f]{64})", match[2])),
                set(re.findall(r'hash = "(sha256:[0-9a-f]{64})"', certifi)),
            )
        with self.subTest(input="deployments/compose/phase4-acceptance.yml"):
            proxy = (ROOT / "deployments/compose/phase4-acceptance.yml").read_text()
            self.assertIn(f"image: {NGINX_IMAGE}", [line.strip() for line in proxy.splitlines()])
