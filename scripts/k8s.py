#!/usr/bin/env python3
"""Render, start, verify or tear down an isolated Sentinel kind deployment."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from k8s_common import (
    K8sError, NAMESPACE, ROOT, cluster_name, cluster_uid, kube_argv, open_run_directory,
    owned_kube, read_private, run_directory, validate_kube_config, write_private,
)

SHA = re.compile(r"[0-9a-f]{40}")
ID = re.compile(r"[0-9a-f]{64}")
DIGEST = re.compile(r"sha256:[0-9a-f]{64}")
JOBS = {"job/topic-init", "job/pg-migrate", "job/ch-migrate"}
PROFILE_PATH = {"base": "deployments/k8s/base", "kind": "deployments/k8s/overlays/kind"}
IMAGE_BUILD = {"sentinel-app": "Dockerfile", "sentinel-web": "web.Dockerfile"}
SOURCE_PATHS = ("backend", "web", "api", "config", "deployments", "observability", "scripts", ".dockerignore")


class BoundedRunner:
    def __init__(self, seconds, *, execute=subprocess.run, clock=time.monotonic):
        self.clock = clock
        self.end = clock() + seconds
        self.execute = execute

    def __call__(self, argv, label, *, limit=60, cwd=ROOT, payload=None):
        remaining = self.end - self.clock()
        if remaining <= 0:
            raise K8sError("deployment exceeded its total time limit")
        try:
            result = self.execute(
                [str(item) for item in argv], cwd=cwd, input=payload, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, check=True, timeout=min(limit, remaining),
            )
        except (OSError, subprocess.SubprocessError) as error:
            raise K8sError(f"{label} failed or timed out") from error
        return result.stdout


def tool(root, name):
    return root / ".local/bin" / name


def check_profiles(root, runner):
    runner(["bash", root / "scripts/install-k8s-tools.sh", "--check"], "verified Kubernetes tools", cwd=root)
    for profile, path in PROFILE_PATH.items():
        rendered = runner([tool(root, "kubectl"), "kustomize", root / path], f"render {profile}", cwd=root)
        runner(
            ["go", "run", "./tools/k8scheck", "--profile", profile], f"policy for {profile}",
            cwd=root / "backend", limit=120, payload=rendered,
        )
        print(f"PASS: {profile} render and manifest policy", flush=True)


def source_sha(root, runner):
    dirty = runner(
        ["git", "status", "--porcelain", "--untracked-files=all", "--", *SOURCE_PATHS],
        "source working tree check", cwd=root,
    )
    if dirty.strip():
        raise K8sError("deployment requires committed build and manifest inputs")
    sha = runner(["git", "rev-parse", "HEAD"], "source revision check", cwd=root).decode().strip()
    if not SHA.fullmatch(sha):
        raise K8sError("invalid source revision")
    return sha


def image_evidence(runner, image, sha, build_config=None):
    try:
        media, = json.loads(runner(["docker", "image", "inspect", image], "image inspection"))
        if media["Config"]["Labels"]["org.opencontainers.image.revision"] != sha:
            raise K8sError("image revision differs from the source SHA")
        image_id = media["Id"]
        digests = {image_id}
        digests.update(item.rpartition("@")[2] for item in (media.get("RepoDigests") or []))
        descriptor = media.get("Descriptor") or {}
        if manifest := descriptor.get("digest"):
            digests.add(manifest)
        # Classic Docker stores the config as Id. The containerd store uses a
        # manifest or index Id and may publish the config in the descriptor.
        config = (descriptor.get("annotations") or {}).get("config.digest")
        if not descriptor:
            config = image_id
        if config and build_config and config != build_config:
            raise K8sError("loaded image config differs from the build receipt")
        config = config or build_config
        if not config or not all(DIGEST.fullmatch(item) for item in (*digests, config)):
            raise ValueError
    except (KeyError, TypeError, AttributeError, ValueError) as error:
        raise K8sError("invalid inspected image identity") from error
    # Keep the Docker ID first for scanners. The config digest is runtime-neutral.
    return {"docker_ids": [image_id, *sorted(digests - {image_id})], "config_digest": config}


def build_images(root, runner, sha):
    images = {}
    with tempfile.TemporaryDirectory(prefix="sentinel-build-") as directory:
        for name, dockerfile in IMAGE_BUILD.items():
            image = f"{name}:{sha}"
            receipt = Path(directory) / f"{name}.json"
            runner([
                "docker", "buildx", "build", "--load", "--provenance=false", "--progress=quiet",
                "--metadata-file", receipt, "--label", f"org.opencontainers.image.revision={sha}",
                "-f", root / "deployments/docker" / dockerfile, "-t", image, root,
            ], f"build {name}", cwd=root, limit=900)
            try:
                build_config = json.loads(receipt.read_text()).get("containerimage.config.digest")
            except (OSError, AttributeError, ValueError) as error:
                raise K8sError("build did not return readable image metadata") from error
            evidence = image_evidence(runner, image, sha, build_config)
            images[image] = evidence
            print(f"PASS: {image} image configuration {evidence['config_digest']}", flush=True)
    return images


def clusters(root, runner):
    output = runner([tool(root, "kind"), "get", "clusters"], "list kind clusters", cwd=root)
    return set(output.decode().splitlines())


def refuse_existing(root, run, runner):
    path = run_directory(root, run)
    if path.exists() or path.is_symlink() or cluster_name(run) in clusters(root, runner):
        raise K8sError("kind cluster or private run directory already exists")


def require_node(root, run, runner, expected=None):
    name = cluster_name(run)
    nodes = runner([tool(root, "kind"), "get", "nodes", "--name", name], "list owned kind nodes", cwd=root)
    node = f"{name}-control-plane"
    if nodes.decode().split() != [node]:
        raise K8sError("kind deployment does not contain exactly the owned control-plane node")
    identity = runner(
        ["docker", "inspect", "--type", "container", "--format", "{{.Id}}", node],
        "kind control-plane identity",
    ).decode().strip()
    if not ID.fullmatch(identity) or (expected is not None and identity != expected):
        raise K8sError("kind control-plane identity differs from the recorded owner")
    return identity


def protected_snapshot(runner):
    """Identify protected Compose containers, networks and volumes without dumping labels."""
    snapshot = set()
    for kind, fields in (
        ("container", "{{.ID}}|{{.Label \"com.docker.compose.project\"}}|{{.State}}"),
        ("volume", "{{.Name}}|{{.Labels}}"),
        ("network", "{{.ID}}|{{.Labels}}"),
    ):
        all_containers = ["--all"] if kind == "container" else []
        output = runner(
            ["docker", kind, "ls", *all_containers, "--filter", "label=com.docker.compose.project", "--format", fields],
            f"snapshot protected {kind}s",
        ).decode()
        for line in output.splitlines():
            identity, _, labels = line.partition("|")
            candidate, _, state = labels.partition("|")
            if kind == "container":
                project = candidate
            else:
                project = next((field.partition("=")[2] for field in candidate.split(",")
                                if field.startswith("com.docker.compose.project=")), "")
            if project == "sentinel" or project.startswith("sentinel-p4-demo-"):
                snapshot.add((kind, identity, project, state))
    return snapshot


@contextmanager
def preserve_protected(runner):
    baseline = protected_snapshot(runner)
    try:
        yield
    finally:
        if protected_snapshot(runner) != baseline:
            raise K8sError("protected Compose resource identities changed during the run")


@contextmanager
def staged_profiles(root, sha):
    """Copy the complete repository-local resources before introducing build tags."""
    with tempfile.TemporaryDirectory(prefix="sentinel-k8s-render-") as directory:
        staging = Path(directory)
        for relative in ("deployments/k8s", "observability"):
            source = root / relative
            if source.is_symlink() or any(path.is_symlink() for path in source.rglob("*")):
                raise K8sError("Kustomize resources must stay inside the repository")
            shutil.copytree(source, staging / relative)
        for path in PROFILE_PATH.values():
            kustomization = staging / path / "kustomization.yaml"
            with kustomization.open("a", encoding="utf-8") as stream:
                stream.write("images:\n")
                for image in IMAGE_BUILD:
                    stream.write(f"  - name: {image}\n    newTag: {sha}\n")
        yield staging


def workload_receipt(output):
    resources = set()
    for line in output.decode().splitlines():
        kind, _, name = line.strip().partition("/")
        family = kind.partition(".")[0]
        if family in ("deployment", "statefulset", "job") and re.fullmatch(r"[a-z0-9-]+", name):
            resources.add(f"{family}/{name}")
    if not resources:
        raise K8sError("deployment returned no workload inventory")
    return resources


def verify_inventory(expected, actual):
    if expected != actual:
        raise K8sError("live workload and Job inventory differs from the applied profile")


def get_live_workloads(kube, runner):
    response = runner(
        [*kube, "-n", NAMESPACE, "get", "deployments,statefulsets,jobs", "-o", "name"],
        "list all workload and Job resources",
    )
    return workload_receipt(response)


def wait_workloads(kube, runner, expected):
    verify_inventory(expected, get_live_workloads(kube, runner))
    for job in sorted(JOBS):
        runner(
            [*kube, "-n", NAMESPACE, "wait", "--for=condition=complete", "--timeout=300s", job],
            f"wait for {job}", limit=310,
        )
        print(f"PASS: {job} completed", flush=True)
    for workload in sorted(expected - JOBS):
        runner(
            [*kube, "-n", NAMESPACE, "rollout", "status", "--timeout=300s", workload],
            f"wait for {workload}", limit=310,
        )
        print(f"PASS: {workload} ready", flush=True)


def check_pod_images(kube, runner, images, node):
    raw = runner([*kube, "-n", NAMESPACE, "get", "pods", "-o", "json"], "check loaded pod images")
    try:
        seen = set()
        for pod in json.loads(raw)["items"]:
            declared = {container["name"]: container["image"] for container in pod["spec"]["containers"]}
            for container in pod.get("status", {}).get("containerStatuses", []):
                image = declared[container["name"]]
                if image not in images:
                    if image.startswith(("sentinel-app:", "sentinel-web:")):
                        raise K8sError("pod references a Sentinel image from a different revision")
                    continue
                reference = container.get("imageID", "").removeprefix("containerd://")
                if not re.fullmatch(r"(?:[a-z0-9./:_-]+@)?sha256:[0-9a-f]{64}", reference):
                    raise K8sError("pod did not report a content-addressed image")
                config = images[image]["config_digest"]
                if reference != config:
                    # Some runtimes report a manifest reference for the pod. Inspect
                    # the exact container to obtain the config ID used when it was created.
                    prefix, _, container_id = container.get("containerID", "").partition("://")
                    if prefix != "containerd" or not ID.fullmatch(container_id):
                        raise K8sError("pod did not report its containerd container ID")
                    result = runner(
                        ["docker", "exec", node, "crictl", "inspect", "--quiet", "--output", "json", container_id],
                        "inspect the pod container in the owned runtime",
                    )
                    status = json.loads(result)["status"]
                    if (status["id"] != container_id or reference not in (status.get("imageRef"), status.get("imageId"))
                            or status.get("imageId") != config):
                        raise K8sError("pod image content differs from the checked-out source build")
                seen.add(image)
        if seen != images.keys():
            raise K8sError("no ready pod from one of the two owned images was observed")
    except (KeyError, TypeError, ValueError) as error:
        raise K8sError("cannot read pod image identities") from error
    print("PASS: pod image content matches the recorded builds", flush=True)


def apply_namespace(kube, runner, name):
    payload = json.dumps({"apiVersion": "v1", "kind": "Namespace", "metadata": {"name": name}}).encode()
    runner([*kube, "apply", "-f", "-"], f"apply {name} namespace", payload=payload)


def apply_profile(kube, runner, staging):
    output = runner(
        [*kube, "apply", "--validate=strict", "-k", staging / PROFILE_PATH["kind"], "-o", "name"],
        "apply owned kind overlay", limit=120,
    )
    workloads = workload_receipt(output)
    if {name for name in workloads if name.startswith("job/")} != JOBS:
        raise K8sError("kind overlay did not apply all three required Jobs")
    return workloads


def schema_dry_runs(kube, runner, staging):
    for profile, path in PROFILE_PATH.items():
        namespace = f"sentinel-schema-{profile}"
        apply_namespace(kube, runner, namespace)
        dry_root = staging / f"dry-{profile}"
        dry_root.mkdir()
        (dry_root / "kustomization.yaml").write_text(
            "apiVersion: kustomize.config.k8s.io/v1beta1\nkind: Kustomization\n"
            f"namespace: {namespace}\nresources: [../{path}]\n", encoding="utf-8",
        )
        runner(
            [*kube, "apply", "--dry-run=server", "--validate=strict", "-k", dry_root],
            f"strict server dry-run for {profile}", limit=120,
        )
        print(f"PASS: strict server dry-run for {profile}", flush=True)


def up(root, run, runner):
    refuse_existing(root, run, runner)
    runner(["bash", root / "scripts/check-resources.sh"], "host resource preflight", cwd=root)
    check_profiles(root, runner)
    sha = source_sha(root, runner)
    cluster = cluster_name(run)
    home = run_directory(root, run)
    with preserve_protected(runner), staged_profiles(root, sha) as staging:
        images = build_images(root, runner, sha)
        fd = open_run_directory(root, run, create=True)
        node = None
        try:
            runner([
                tool(root, "kind"), "create", "cluster", "--name", cluster,
                "--config", root / "deployments/k8s/kind-cluster.yaml",
                "--wait", "120s", "--kubeconfig", home / "kubeconfig",
            ], "create owned kind cluster", cwd=root, limit=240)
            node = require_node(root, run, runner)
            read_private(fd, "kubeconfig")
            kube = kube_argv(root, run)
            validate_kube_config(kube, cluster)
            marker = {"cluster": cluster, "node": node, "kube_system_uid": cluster_uid(kube), "sha": sha, "images": images}
            write_private(fd, "owner.json", json.dumps(marker).encode())
            for image in images:
                runner([tool(root, "kind"), "load", "docker-image", "--name", cluster, image],
                       "load owned source image", cwd=root, limit=180)
            apply_namespace(kube, runner, NAMESPACE)
            runner([
                sys.executable, "-B", root / "scripts/k8s-secrets.py",
                "--context", f"kind-{cluster}", "--namespace", NAMESPACE, "--directory", home,
            ], "provision private deployment credentials", cwd=root, limit=110)
            workloads = apply_profile(kube, runner, staging)
            write_private(fd, "workloads.json", json.dumps(sorted(workloads)).encode())
            wait_workloads(kube, runner, workloads)
            check_pod_images(kube, runner, images, node)
        except BaseException:
            if node is not None:
                cleanup = BoundedRunner(90) if isinstance(runner, BoundedRunner) else runner
                require_node(root, run, cleanup, node)
                cleanup([tool(root, "kind"), "delete", "cluster", "--name", cluster, "--kubeconfig", home / "kubeconfig"],
                        "clean up failed owned kind deployment", cwd=root, limit=80)
            raise
        finally:
            os.close(fd)


def load_owner(root, run, fd, runner):
    kube = owned_kube(root, run, fd)
    try:
        owner = json.loads(read_private(fd, "owner.json"))
        require_node(root, run, runner, owner["node"])
        if not ID.fullmatch(owner["node"]):
            raise ValueError
    except (KeyError, TypeError, ValueError) as error:
        raise K8sError("invalid ownership marker") from error
    return owner, kube


def verify(root, run, runner, repeat_bootstrap):
    check_profiles(root, runner)
    fd = open_run_directory(root, run)
    try:
        owner, kube = load_owner(root, run, fd, runner)
        sha = source_sha(root, runner)
        images = owner.get("images")
        if sha != owner.get("sha") or not isinstance(images, dict) or images.keys() != {f"{name}:{sha}" for name in IMAGE_BUILD}:
            raise K8sError("deployment was built from a different source revision")
        for image, evidence in images.items():
            if image_evidence(runner, image, sha, evidence["config_digest"]) != evidence:
                raise K8sError("local built image identity changed after deployment")
        expected = set(json.loads(read_private(fd, "workloads.json")))
        if {item for item in expected if item.startswith("job/")} != JOBS:
            raise K8sError("private workload inventory is incomplete")
        with preserve_protected(runner), staged_profiles(root, sha) as staging:
            wait_workloads(kube, runner, expected)
            schema_dry_runs(kube, runner, staging)
            if repeat_bootstrap:
                runner([*kube, "-n", NAMESPACE, "delete", *sorted(JOBS), "--wait=true", "--timeout=90s"],
                       "recreate only the owned bootstrap Jobs", limit=100)
                verify_inventory(expected, apply_profile(kube, runner, staging))
                wait_workloads(kube, runner, expected)
                print("PASS: topic and migration Jobs converge when rerun", flush=True)
            check_pod_images(kube, runner, images, owner["node"])
            try:
                output = runner([
                    "bash", root / "scripts/k8s-smoke.sh", "--context", f"kind-{cluster_name(run)}", "--run", run,
                ], "event, alert and nginx SSE smoke", cwd=root, limit=610)
            except K8sError as error:
                failure = error.__cause__
                if isinstance(failure, subprocess.CalledProcessError):
                    for line in (*failure.stdout.splitlines(), *failure.stderr.splitlines()):
                        if re.fullmatch(rb"(?:PASS|k8s smoke): [a-zA-Z0-9 ,.-]{1,150}", line):
                            print(line.decode(), flush=True)
                raise
            print(output.decode().strip(), flush=True)
    finally:
        os.close(fd)


def diagnostics(root, run, runner):
    if cluster_name(run) not in clusters(root, runner):
        print("No owned kind cluster is available for diagnostics", flush=True)
        return
    fd = open_run_directory(root, run)
    try:
        _, kube = load_owner(root, run, fd, runner)
        output = runner(
            [*kube, "-n", NAMESPACE, "get", "pods",
             "-o", "custom-columns=NAME:.metadata.name,PHASE:.status.phase,READY:.status.containerStatuses[*].ready"],
            "read sanitized workload status",
        )
        print(output.decode().strip(), flush=True)
    finally:
        os.close(fd)


def down(root, run, runner, if_present=False):
    if if_present and cluster_name(run) not in clusters(root, runner):
        print("No owned kind cluster remains", flush=True)
        return
    fd = open_run_directory(root, run)
    try:
        cluster = cluster_name(run)
        load_owner(root, run, fd, runner)
        with preserve_protected(runner):
            runner([
                tool(root, "kind"), "delete", "cluster", "--name", cluster,
                "--kubeconfig", run_directory(root, run) / "kubeconfig",
            ], "delete owned kind cluster", cwd=root, limit=120)
            if cluster in clusters(root, runner):
                raise K8sError("owned kind cluster remains after teardown")
        print(f"PASS: removed owned kind cluster {cluster}", flush=True)
    finally:
        os.close(fd)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check")
    for command in ("up", "verify", "down", "diagnostics"):
        sub = commands.add_parser(command)
        sub.add_argument("--run", required=True)
        if command == "verify":
            sub.add_argument("--repeat-bootstrap", action="store_true")
        if command == "down":
            sub.add_argument("--if-present", action="store_true")
    args = parser.parse_args()
    try:
        runner = BoundedRunner(1700 if args.command in ("up", "verify") else 150)
        if args.command == "check":
            check_profiles(ROOT, runner)
        elif args.command == "up":
            up(ROOT, args.run, runner)
        elif args.command == "verify":
            verify(ROOT, args.run, runner, args.repeat_bootstrap)
        elif args.command == "diagnostics":
            diagnostics(ROOT, args.run, runner)
        else:
            down(ROOT, args.run, runner, args.if_present)
    except K8sError as error:
        print(f"k8s: {error}", file=sys.stderr)
        return 1
    except (OSError, KeyError, TypeError, ValueError):
        print("k8s: invalid or unavailable private deployment state", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
