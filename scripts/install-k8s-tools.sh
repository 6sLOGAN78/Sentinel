#!/usr/bin/env bash
# Install the Phase 6 tools privately, verifying the bytes before execution.
set -euo pipefail
umask 077

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
bin="$root/.local/bin"
kind_version=v0.33.0
kubectl_version=v1.37.2
kind_sha=aee6151561422756b764a4ae28e7f44cda5af5a9eead3cc9985112b1de8d8e0d
kubectl_sha=c04487523e7aa7d1493f7808174c899db93d7a9cf57531420cd76b9bd415f8f4

fail() { printf 'k8s tools: %s\n' "$*" >&2; exit 1; }
[[ $# -eq 0 || ( $# -eq 1 && "$1" == --check ) ]] || fail "usage: install-k8s-tools.sh [--check]"
[[ "$(uname -s)" == Linux && "$(uname -m)" == x86_64 ]] || fail "verified binaries require Linux amd64"
[[ ! -L "$root/.local" && ! -L "$bin" ]] || fail "tool directory must not use symlinks"

check_digest() {
  local path="$1" name="$2" sha="$3"
  [[ -f "$path" && ! -L "$path" ]] || fail "$name is missing or uses a symlink"
  printf '%s  %s\n' "$sha" "$path" | sha256sum --check --status ||
    fail "$name checksum mismatch"
}

check_versions() {
  local directory="$1" output
  check_digest "$directory/kind" kind "$kind_sha"
  check_digest "$directory/kubectl" kubectl "$kubectl_sha"
  [[ -x "$directory/kind" && -x "$directory/kubectl" ]] || fail "tools are not executable"
  output="$("$directory/kind" version)" || fail "cannot read kind version"
  [[ "$output" == "kind $kind_version "* ]] || fail "unexpected kind version"
  "$directory/kubectl" version --client -o json |
    python3 -c 'import json,sys; sys.exit(json.load(sys.stdin)["clientVersion"]["gitVersion"] != sys.argv[1])' "$kubectl_version" ||
    fail "unexpected kubectl version"
}

download() {
  local name="$1" sha="$2" url="$3"
  local target="$staging/$name"
  curl --fail --silent --show-error --location --connect-timeout 10 --max-time 90 \
    --proto '=https' --proto-redir '=https' --output "$target" "$url" ||
    fail "could not download $name"
  check_digest "$target" "$name" "$sha"
  chmod 0700 "$target"
}

if [[ $# -eq 1 ]]; then
  check_versions "$bin"
else
  mkdir -p "$bin"
  [[ ! -L "$bin/kind" && ! -L "$bin/kubectl" ]] || fail "tool paths must not use symlinks"
  staging="$(mktemp -d "$bin/.install.XXXXXXXX")"
  trap 'rm -f -- "$staging/kind" "$staging/kubectl"; rmdir -- "$staging"' EXIT
  download kind "$kind_sha" "https://github.com/kubernetes-sigs/kind/releases/download/$kind_version/kind-linux-amd64"
  download kubectl "$kubectl_sha" "https://dl.k8s.io/release/$kubectl_version/bin/linux/amd64/kubectl"
  check_versions "$staging"
  mv -T -- "$staging/kind" "$bin/kind"
  mv -T -- "$staging/kubectl" "$bin/kubectl"
fi

printf 'PASS: kind %s and kubectl %s verified\n' "$kind_version" "$kubectl_version"
