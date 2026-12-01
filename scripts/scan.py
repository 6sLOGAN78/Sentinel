#!/usr/bin/env python3
"""Collect complete Sentinel security scan reports and apply the scoped gate."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

from k8s import BoundedRunner, IMAGE_BUILD, K8sError, build_images, source_sha
from vuln_gate import ScanError, json_document, load_allowlist, normalize, read_text, review

ROOT = Path(__file__).resolve().parents[1]
GROUPS = ("dependencies", "owned-images", "upstream-images")
PIN = re.compile(r"[a-z0-9][a-z0-9./_:-]*:[A-Za-z0-9][A-Za-z0-9._-]*@sha256:[0-9a-f]{64}")
OWNED_TAG = re.compile(r"sentinel-(app|web):[0-9a-f]{40}")
HEX = re.compile(r"[0-9a-f]{64}")


def config():
    try:
        data = json_document(read_text(ROOT / "security/scanners.json"))
        tool = data["trivy"]
        if not (
            data["schema"] == 1 and re.fullmatch(r"golang\.org/x/vuln/cmd/govulncheck@v\d+\.\d+\.\d+", data["go"])
            and re.fullmatch(r"pip-audit==\d+\.\d+\.\d+", data["pip"])
            and re.fullmatch(r"\d+\.\d+\.\d+", tool["version"])
            and HEX.fullmatch(tool["archive_sha256"]) and HEX.fullmatch(tool["checksums_sha256"])
            and set(data["owned_images"]) == IMAGE_BUILD.keys()
            and len(data["owned_images"]) == len(IMAGE_BUILD)
        ):
            raise ValueError
        return data
    except (KeyError, TypeError, ValueError) as error:
        raise ScanError("invalid scanner version or inventory configuration") from error


def verify_inventory(root, data):
    found = set()
    paths = list((root / "deployments").rglob("*")) + list((root / "observability").rglob("*"))
    for path in paths:
        if not path.is_file() or not (path.suffix in {".yaml", ".yml"} or path.name.endswith("Dockerfile")):
            continue
        for line in path.read_text().splitlines():
            if not re.match(r"^\s*(?:image:\s*|FROM\s+)", line):
                continue
            image = re.sub(r"^\s*(?:image:\s*|FROM\s+)", "", line).split(maxsplit=1)
            if not image:
                raise ScanError("image inventory contains an empty image declaration")
            ref = image[0].strip("'\"")
            if OWNED_TAG.fullmatch(ref):
                continue
            if not PIN.fullmatch(ref) or ":latest@" in ref:
                raise ScanError("image inventory contains an unpinned image")
            found.add(ref)
    declared = data["upstream_images"]
    if set(declared) != found or len(declared) != len(found) or not found:
        raise ScanError("upstream image inventory differs from deployment and build files")
    if len({item.rpartition("@")[2] for item in found}) != len(found):
        raise ScanError("upstream inventory repeats an image digest")


def verify_hash(path, expected):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != expected:
        raise ScanError("scanner download checksum mismatch")


def verify_requirements(data):
    packages = 0
    for line in data.replace("\\\n", "").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not re.match(r"^[a-zA-Z0-9_.-]+==[^\s;]+", line) or not re.search(r"--hash=sha256:[0-9a-f]{64}(?:\s|$)", line):
            raise ScanError("locked Python export has an unpinned package or missing hash")
        packages += 1
    if not packages:
        raise ScanError("locked Python export did not contain any package hashes")
    return packages


def verify_image_subject(data, subject, scope):
    artifact = data.get("ArtifactName")
    details = data.get("Metadata", {})
    if scope == "owned":
        if subject not in {artifact, details.get("ImageID"), *((details.get("RepoDigests") or []))}:
            if not any(str(ref).endswith(f"@{subject}") for ref in (details.get("RepoDigests") or [])):
                raise ScanError("owned image scan does not match the inspected source content")
    elif not isinstance(artifact, str) or not artifact.endswith("@" + subject.rpartition("@")[2]):
        raise ScanError("upstream image scan does not match the pinned source digest")


def install_trivy(settings, runner, scratch):
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise ScanError("the verified Trivy archive requires Linux amd64")
    version = settings["version"]
    prefix = f"trivy_{version}"
    name = f"{prefix}_Linux-64bit.tar.gz"
    checksums = scratch / f"{prefix}_checksums.txt"
    archive = scratch / name
    url = f"https://github.com/aquasecurity/trivy/releases/download/v{version}"
    for path, digest in ((checksums, settings["checksums_sha256"]), (archive, settings["archive_sha256"])):
        runner([
            "curl", "--fail", "--silent", "--show-error", "--location", "--connect-timeout", "10",
            "--max-time", "175", "--proto", "=https", "--proto-redir", "=https", "--output", path, f"{url}/{path.name}",
        ], "verified scanner release download", limit=180)
        verify_hash(path, digest)
        if path == checksums and f"{settings['archive_sha256']}  {name}" not in path.read_text().splitlines():
            raise ScanError("pinned archive is missing from the verified checksum manifest")
    directory = ROOT / ".local/bin"
    if directory.is_symlink() or directory.parent.is_symlink():
        raise ScanError("scanner installation directory uses a symlink")
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(dir=directory)
    temp = Path(temp_name)
    try:
        with os.fdopen(fd, "wb") as verified, tarfile.open(archive, "r:gz") as package:
            matches = [member for member in package.getmembers() if member.name.removeprefix("./") == "trivy"]
            if len(matches) != 1 or not matches[0].isfile() or not 0 < matches[0].size <= 250 * 1024 * 1024:
                raise ScanError("verified archive does not contain one bounded Trivy binary")
            with package.extractfile(matches[0]) as source:
                shutil.copyfileobj(source, verified)
        temp.chmod(0o700)
        output = runner([temp, "--version"], "verified scanner version", limit=15)
        if f"Version: {version}".encode() not in output.splitlines():
            raise ScanError("verified scanner reported a different version")
        path = directory / "trivy"
        if path.is_symlink():
            raise ScanError("scanner binary path uses a symlink")
        temp.replace(path)
    finally:
        if temp.exists():
            temp.unlink()
    return path


class Reports:
    def __init__(self, directory, *, seconds=2400, clock=time.monotonic):
        self.directory = directory
        self.clock = clock
        self.end = clock() + seconds
        self.findings = []
        self.targets = set()
        self.failures = []

    def remaining(self, limit):
        left = min(limit, self.end - self.clock())
        if left <= 0:
            raise ScanError("scan group exceeded its time budget")
        return left

    def execute(self, label, argv, cwd):
        report = self.directory / f"{label}.json"
        try:
            with report.open("xb") as stdout, (self.directory / f"{label}.stderr").open("xb") as stderr:
                os.fchmod(stdout.fileno(), 0o600)
                os.fchmod(stderr.fileno(), 0o600)
                result = subprocess.run(
                    [str(piece) for piece in argv], cwd=cwd, stdout=stdout, stderr=stderr,
                    stdin=subprocess.DEVNULL, check=False, timeout=self.remaining(900),
                )
        except (OSError, subprocess.SubprocessError) as error:
            raise ScanError("scanner failed or timed out while writing its private report") from error
        return result.returncode, read_text(report)

    def collect(self, scanner, target, argv, cwd, *, label=None, scope="owned", subject=None):
        status, data = self.execute(label or target, argv, cwd)
        lock = json_document(read_text(ROOT / "web/package-lock.json")) if scanner == "npm" else None
        findings = normalize(scanner, target, status, data, scope=scope, lock=lock)
        if subject is not None:
            verify_image_subject(json_document(data), subject, scope)
        self.findings.extend(findings)
        self.targets.add(target)
        print(f"SCAN {scanner}/{target}: {len(findings)} findings normalized", flush=True)

    def attempt(self, *args, **kwargs):
        name = kwargs.get("label", args[1])
        try:
            self.collect(*args, **kwargs)
        except (ScanError, ValueError, OSError) as error:
            self.failures.append(name)
            print(f"ERROR {name}: {error}", file=sys.stderr)


def dependencies(reports, settings):
    for target, flags in (("go-default", []), ("go-integration", ["-tags=integration"])):
        reports.attempt("go", target, [
            "env", "GOSUMDB=sum.golang.org", "go", "run", settings["go"], "-json", *flags, "./...",
        ], ROOT / "backend")
    reports.attempt("npm", "npm", ["npm", "audit", "--json", "--include=dev", "--audit-level=info"], ROOT / "web")
    runner = BoundedRunner(reports.remaining(180))
    output = runner(
        ["uv", "export", "--locked", "--all-groups", "--no-emit-project", "--format", "requirements-txt"],
        "locked dependency hash export", cwd=ROOT / "generator", limit=75,
    )
    count = verify_requirements(output.decode())
    requirements = reports.directory / "python-requirements.txt"
    requirements.write_bytes(output)
    print(f"PASS: locked Python export included {count} hashed requirement rows", flush=True)
    reports.attempt("pip", "python", [
        "uvx", "--python", "3.13", "--from", settings["pip"], "pip-audit",
        "--require-hashes", "--disable-pip", "--format", "json", "--requirement", requirements,
    ], ROOT)


def scan_images(reports, settings, groups):
    build_runner = BoundedRunner(reports.remaining(1700))
    images = {}
    if "owned-images" in groups:
        images = build_images(ROOT, build_runner, source_sha(ROOT, build_runner))
    with tempfile.TemporaryDirectory(prefix="sentinel-scanner-") as directory:
        scratch = Path(directory)
        binary = install_trivy(settings["trivy"], BoundedRunner(reports.remaining(300)), scratch)
        common = [binary, "image", "--cache-dir", scratch / "cache", "--scanners", "vuln",
                  "--format", "json", "--exit-code", "0", "--timeout", "13m"]
        for image, evidence in images.items():
            subject = evidence["docker_ids"][0]
            target = image.partition(":")[0]
            reports.attempt("trivy", target, [*common, "--image-src", "docker", subject], ROOT, subject=subject)
        if "upstream-images" in groups:
            for index, subject in enumerate(settings["upstream_images"], 1):
                reports.attempt("trivy", subject, [*common, "--image-src", "remote", subject], ROOT,
                                label=f"upstream-{index:02}", scope="upstream", subject=subject)


def report_directory(requested):
    parent = ROOT / ".local/scans"
    for path in (parent.parent, parent):
        if path.is_symlink():
            raise ScanError("private scanner report directory uses a symlink")
        path.mkdir(mode=0o700, exist_ok=True)
    if requested is None:
        return Path(tempfile.mkdtemp(prefix="scan-", dir=parent))
    target = Path(os.path.abspath(requested))
    if target.parent != parent or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9-]{0,63}", target.name):
        raise ScanError("report directory must be a fresh child of .local/scans")
    target.mkdir(mode=0o700)
    return target


def run_reports(settings, groups, directory):
    reports = Reports(directory)
    if "dependencies" in groups:
        dependencies(reports, settings)
    if set(groups) & {"owned-images", "upstream-images"}:
        scan_images(reports, settings, groups)
    allowlist = load_allowlist(ROOT / "security/vuln-allowlist.json")
    blockers = review(reports.findings, allowlist, reports.targets, emit=print)
    print(f"Scan reports: {len(reports.targets)} complete, {len(reports.failures)} failed, {len(blockers)} blocking")
    print(f"Private reports: {directory.relative_to(ROOT)}")
    return int(bool(blockers or reports.failures))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--group", choices=(*GROUPS, "all"))
    choice.add_argument("--inventory", action="store_true")
    parser.add_argument("--report-dir", type=Path)
    args = parser.parse_args(argv)
    try:
        settings = config()
        verify_inventory(ROOT, settings)
        if args.inventory:
            print(json.dumps(settings, indent=2))
            return 0
        groups = GROUPS if args.group == "all" else (args.group,)
        return run_reports(settings, groups, report_directory(args.report_dir))
    except (ScanError, K8sError, OSError, ValueError, tarfile.TarError) as error:
        message = str(error) if isinstance(error, (ScanError, K8sError)) else "invalid or unavailable scanner input"
        print(f"scan: {message}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    os.umask(0o077)
    sys.exit(main())
