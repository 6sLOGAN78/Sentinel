#!/usr/bin/env python3
"""Create or reuse private credentials for an owned Sentinel kind cluster."""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import sys
from pathlib import Path

from k8s_common import (
    K8sError, NAMESPACE, ROOT, SECRET_KEYS, SECRET_NAME, cluster_name, open_run_directory,
    owned_kube, quiet_kube, read_private, run_directory, write_private,
)

SECRET_VALUE = re.compile(r"[A-Za-z0-9_-]{43}")


def credentials(directory: int) -> dict[str, str]:
    try:
        raw = read_private(directory, "env")
    except FileNotFoundError:
        fresh = {key: secrets.token_urlsafe(32) for key in SECRET_KEYS}
        try:
            write_private(directory, "env", "".join(f"{k}={v}\n" for k, v in fresh.items()).encode("ascii"))
        except FileExistsError:
            pass
        raw = read_private(directory, "env")
    try:
        lines = raw.decode("ascii").splitlines()
        values = dict(line.split("=", 1) for line in lines)
        if (len(lines) != len(SECRET_KEYS) or values.keys() != set(SECRET_KEYS)
                or not all(SECRET_VALUE.fullmatch(value) for value in values.values())):
            raise ValueError
    except ValueError as error:
        raise K8sError("private kind credential file has invalid keys or values") from error
    return values


def apply_secret(context: str, namespace: str, directory: Path, *, root: Path = ROOT) -> None:
    run = directory.name
    if (namespace != NAMESPACE or context != f"kind-{cluster_name(run)}"
            or Path(os.path.abspath(directory)) != run_directory(root, run)):
        raise K8sError("refusing a context, namespace or directory outside the owned kind run")
    fd = open_run_directory(root, run)
    try:
        argv = owned_kube(root, run, fd)
        data = {
            "apiVersion": "v1", "kind": "Secret", "type": "Opaque",
            "metadata": {"name": SECRET_NAME, "namespace": namespace},
            "stringData": credentials(fd),
        }
        quiet_kube(
            [*argv, "-n", namespace, "apply", "--server-side", "--field-manager=sentinel-local", "-f", "-"],
            "secret apply", payload=json.dumps(data).encode("utf-8"),
        )
    finally:
        os.close(fd)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--context", required=True)
    parser.add_argument("--namespace", required=True)
    parser.add_argument("--directory", type=Path, required=True)
    args = parser.parse_args()
    try:
        apply_secret(args.context, args.namespace, args.directory)
    except K8sError as error:
        print(f"k8s secrets: {error}", file=sys.stderr)
        return 1
    except OSError:
        print("k8s secrets: cannot safely access the owned kind run files", file=sys.stderr)
        return 1
    print("PASS: applied the private Sentinel Secret")
    return 0


if __name__ == "__main__":
    sys.exit(main())
