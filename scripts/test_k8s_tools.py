"""Exercise the real installer against synthetic downloads."""

import hashlib
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KIND = b"#!/bin/sh\nprintf 'kind v0.33.0 go1.26.11 linux/amd64\\n'\n"
KUBECTL = b"""#!/bin/sh
printf '%s\\n' '{"clientVersion":{"gitVersion":"v1.37.2"}}'
"""


class ToolInstallerTests(unittest.TestCase):
    def setUp(self):
        fixture = tempfile.TemporaryDirectory()
        self.addCleanup(fixture.cleanup)
        self.root = Path(fixture.name)
        self.scripts = self.root / "scripts"
        self.scripts.mkdir()
        self.stubs = self.root / "stubs"
        self.stubs.mkdir()
        self.bin = self.root / ".local/bin"
        self.installer = self.scripts / "install-k8s-tools.sh"
        self.log = self.root / "downloads"
        text = (ROOT / "scripts/install-k8s-tools.sh").read_text()
        for tool, fixture in (("kind", KIND), ("kubectl", KUBECTL)):
            text = self.replace_digest(text, tool, fixture)
            (self.root / tool).write_bytes(fixture)
        self.installer.write_text(text)
        self.stub("curl", """#!/bin/sh
while [ "$1" != --output ]; do shift; done
case "$3" in
  *kind-linux-amd64) tool=kind ;;
  *linux/amd64/kubectl) tool=kubectl ;;
  *) exit 90 ;;
esac
printf '%s\\n' "$tool" >>"$INSTALL_TEST_LOG"
cp "$INSTALL_TEST_ROOT/$tool" "$2"
test "${INSTALL_FAIL_TOOL:-}" != "$tool"
""")

    @staticmethod
    def replace_digest(text, tool, fixture):
        lines = text.splitlines()
        index = next(i for i, line in enumerate(lines) if line.startswith(f"{tool}_sha="))
        lines[index] = f"{tool}_sha={hashlib.sha256(fixture).hexdigest()}"
        return "\n".join(lines) + "\n"

    def stub(self, name, text):
        path = self.stubs / name
        path.write_text(text)
        path.chmod(0o700)

    def install(self, *args, **env):
        return subprocess.run(
            ["bash", str(self.installer), *args], capture_output=True, text=True, timeout=10,
            env={**os.environ, "PATH": f"{self.stubs}:{os.environ['PATH']}",
                 "INSTALL_TEST_ROOT": str(self.root), "INSTALL_TEST_LOG": str(self.log), **env},
        )

    def test_install_verifies_both_tools_and_check_is_offline(self):
        first = self.install()
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertTrue(os.access(self.bin / "kind", os.X_OK))
        self.assertTrue(os.access(self.bin / "kubectl", os.X_OK))
        self.assertEqual(self.install("--check").returncode, 0)
        self.assertEqual(self.log.read_text().splitlines(), ["kind", "kubectl"])
        (self.bin / "kind").write_bytes(b"changed")
        result = self.install("--check")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("checksum mismatch", result.stderr)

    def test_mismatch_and_interrupted_download_leave_previous_install(self):
        self.assertEqual(self.install().returncode, 0)
        self.assertNotEqual(self.install(INSTALL_FAIL_TOOL="kubectl").returncode, 0)
        self.assertEqual(list(sorted(path.name for path in self.bin.iterdir())), ["kind", "kubectl"])
        self.assertEqual(self.install("--check").returncode, 0)
        (self.root / "kubectl").write_bytes(b"wrong")
        result = self.install()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("checksum mismatch", result.stderr)
        self.assertEqual(self.install("--check").returncode, 0)

    def test_refuses_unverified_architecture_before_download(self):
        self.stub("uname", "#!/bin/sh\ncase \"$1\" in -s) echo Linux ;; *) echo aarch64 ;; esac\n")
        result = self.install()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Linux amd64", result.stderr)
        self.assertFalse(self.log.exists())
