"""Private run files and ownership checks shared by the local kind commands."""

from __future__ import annotations

import json
import os
import re
import secrets
import stat
import subprocess
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
NAMESPACE = "sentinel"
SECRET_NAME = "sentinel-secrets"
SECRET_KEYS = (
    "SENTINEL_POSTGRES_PASSWORD",
    "SENTINEL_CLICKHOUSE_PASSWORD",
    "SENTINEL_AUTH_JWT_SECRET",
    "SENTINEL_GRAFANA_ADMIN_PASSWORD",
)
RUN_ID = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,30}[a-z0-9])?")
UID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
FILE_LIMIT = 64 * 1024


class K8sError(RuntimeError):
    pass


def cluster_name(run: str) -> str:
    if not RUN_ID.fullmatch(run):
        raise K8sError("run ID must contain 1–32 lowercase letters, digits or interior hyphens")
    return f"sentinel-k8s-{run}"


def run_directory(root: Path, run: str) -> Path:
    cluster_name(run)
    return root / ".local" / "k8s" / run


def open_run_directory(root: Path, run: str, *, create: bool = False) -> int:
    """Open a run directory without following symlinks or widening permissions."""
    run_directory(root, run)
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open(root, flags)
    try:
        for name in (".local", "k8s", run):
            if create:
                try:
                    os.mkdir(name, 0o700, dir_fd=fd)
                except FileExistsError:
                    if name == run:
                        raise
            child = os.open(name, flags, dir_fd=fd)
            os.close(fd)
            fd = child
            info = os.fstat(fd)
            if info.st_uid != os.geteuid() or (name != ".local" and stat.S_IMODE(info.st_mode) != 0o700):
                raise K8sError("kind run directories must be private and user-owned")
        return fd
    except BaseException:
        os.close(fd)
        raise


def read_private(directory: int, name: str) -> bytes:
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(name, flags, dir_fd=directory), "rb") as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or stat.S_IMODE(info.st_mode) != 0o600
                or info.st_uid != os.geteuid() or info.st_nlink != 1):
            raise K8sError("kind run file must be a private regular file")
        content = stream.read(FILE_LIMIT + 1)
    if len(content) > FILE_LIMIT:
        raise K8sError("kind run file exceeds its size limit")
    return content


def write_private(directory: int, name: str, data: bytes) -> None:
    """Publish a complete file atomically and refuse to replace an existing file."""
    if len(data) > FILE_LIMIT:
        raise K8sError("kind run file exceeds its size limit")
    temp = f".write-{secrets.token_hex(12)}"
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory)
    try:
        with os.fdopen(fd, "wb") as stream:
            os.fchmod(stream.fileno(), 0o600)
            stream.write(data)
        os.link(temp, name, src_dir_fd=directory, dst_dir_fd=directory, follow_symlinks=False)
    finally:
        os.unlink(temp, dir_fd=directory)


def kube_argv(root: Path, run: str) -> list[str]:
    cluster = cluster_name(run)
    return [
        str(root / ".local/bin/kubectl"), "--kubeconfig", str(run_directory(root, run) / "kubeconfig"),
        "--context", f"kind-{cluster}", "--request-timeout=15s",
    ]


def quiet_kube(argv: list[str], operation: str, *, payload: bytes | None = None) -> bytes:
    try:
        return subprocess.run(
            argv, input=payload, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            check=True, timeout=25,
        ).stdout
    except (OSError, subprocess.SubprocessError) as error:
        raise K8sError(f"kubectl failed during {operation}") from error


def validate_kube_config(argv: list[str], cluster: str) -> None:
    try:
        raw = quiet_kube([*argv, "config", "view", "--minify", "-o", "json"], "private context check")
        cfg = json.loads(raw)
        context = f"kind-{cluster}"
        current, = cfg["contexts"]
        entry, = cfg["clusters"]
        user, = cfg["users"]
        settings = entry["cluster"]
        server = urlsplit(settings["server"])
        if not (
            cfg["current-context"] == current["name"] == entry["name"] == user["name"] == context
            and current["context"]["cluster"] == current["context"]["user"] == context
            and server.scheme == "https" and server.hostname == "127.0.0.1" and server.port
            and not (server.username or server.path or server.query or server.fragment)
            and not settings.get("insecure-skip-tls-verify") and "proxy-url" not in settings
            and not {"exec", "auth-provider", "tokenFile"} & user["user"].keys()
        ):
            raise ValueError
    except (KeyError, TypeError, AttributeError, ValueError) as error:
        raise K8sError("kubeconfig must describe exactly the owned loopback kind context") from error


def cluster_uid(argv: list[str]) -> str:
    output = quiet_kube(
        [*argv, "get", "namespace", "kube-system", "-o", "jsonpath={.metadata.uid}"],
        "cluster identity check",
    )
    uid = output.decode("ascii", errors="replace").strip()
    if not UID.fullmatch(uid):
        raise K8sError("kind cluster did not report a valid identity")
    return uid


def owned_kube(root: Path, run: str, directory: int) -> list[str]:
    cluster = cluster_name(run)
    try:
        marker = json.loads(read_private(directory, "owner.json"))
        read_private(directory, "kubeconfig")
        uid = marker["kube_system_uid"]
        if marker["cluster"] != cluster or not UID.fullmatch(uid):
            raise ValueError
    except (OSError, KeyError, TypeError, ValueError) as error:
        raise K8sError("missing or invalid kind ownership files") from error
    argv = kube_argv(root, run)
    validate_kube_config(argv, cluster)
    if cluster_uid(argv) != uid:
        raise K8sError("kind cluster identity differs from the recorded owner")
    return argv
