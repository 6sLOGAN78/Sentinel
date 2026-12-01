#!/usr/bin/env bash
# FND-06 verification: pinned images, placeholder-only env, lockfiles, CI hygiene.
# Usage: check-pins.sh [images|env|lockfiles|ci ...]   (no argument runs all)
# Optional: ENV_FILE=<path> checks a different env template than .env.example.
# Optional: COMPOSE_GLOB=<glob> selects the compose files (test seam).
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"

compose_glob="${COMPOSE_GLOB:-deployments/compose/*.yml}"
compose="$(dirname "$compose_glob")/docker-compose.yml"
env_file="${ENV_FILE:-.env.example}"

fail() { echo "FAIL: $*" >&2; exit 1; }
pass() { echo "PASS: $*"; }

check_compose_file() {
  local file="$1" count=0 line p
  while IFS= read -r line; do
    count=$((count + 1))
    case "$line" in
      *@sha256:*) ;;
      *) fail "images: $file: image without sha256 digest: $line" ;;
    esac
    case "$line" in
      *:latest*) fail "images: $file: :latest tag used: $line" ;;
    esac
  done < <(grep -E '^[[:space:]]*image:' "$file" || true)
  # The minimum applies to the base stack only; overlays may add one image.
  if [ "$file" = "$compose" ]; then
    [ "$count" -ge 4 ] || fail "images: expected at least 4 image lines in $file, found $count"
  fi
  # every published port mapping (quoted host:container, including host port
  # ranges such as "127.0.0.1:38080-38082:8080") must bind 127.0.0.1
  while IFS= read -r p; do
    [ -z "$p" ] && continue
    case "$p" in
      '"127.0.0.1:'*) ;;
      *) fail "images: $file: published port not bound to 127.0.0.1: $p" ;;
    esac
  done < <(grep -oE '"([0-9.]+:)?[0-9]+(-[0-9]+)?:[0-9]+"' "$file" || true)
  pass "images: $(basename "$file") pinned by digest, ports bound to 127.0.0.1"
}

check_images() {
  [ -f "$compose" ] || fail "images: $compose does not exist"
  local file found=0
  # shellcheck disable=SC2086 # the glob must expand
  for file in $compose_glob; do
    [ -f "$file" ] || continue
    found=$((found + 1))
    check_compose_file "$file"
  done
  [ "$found" -ge 1 ] || fail "images: no compose files match $compose_glob"
  local dockerfile
  while IFS= read -r dockerfile; do
    if grep -Ei '^#[[:space:]]*syntax[[:space:]]*=' "$dockerfile" |
       grep -vEq '@sha256:[0-9a-f]{64}[[:space:]]*$'; then
      fail "images: $dockerfile uses a mutable Dockerfile frontend"
    fi
  done < <(find deployments/docker -type f -name '*Dockerfile')
  python3 -B scripts/scan.py --inventory >/dev/null ||
    fail "images: deployment and build image inventory is incomplete or unpinned"
  pass "images pinned by digest, ports bound to 127.0.0.1 in $found compose file(s)"
}

check_env() {
  [ -f "$env_file" ] || fail "env: $env_file does not exist"
  local line key value last
  while IFS= read -r line; do
    case "$line" in ''|'#'*) continue ;; esac
    case "$line" in *=*) ;; *) continue ;; esac
    key="${line%%=*}"
    value="${line#*=}"
    last="${key##*.}"
    if [[ "$last" =~ (PASSWORD|SECRET|TOKEN|API_KEY|_KEY)$ ]]; then
      case "$value" in
        change-me*) ;;
        *) fail "env: secret-like key $key must start with change-me" ;;
      esac
    fi
  done <"$env_file"
  if git ls-files --error-unmatch .env >/dev/null 2>&1; then
    fail "env: .env is tracked by git"
  fi
  grep -Eq '^/?\.env$' .gitignore || fail "env: .env not in .gitignore"
  pass "env placeholders only, .env untracked and ignored"
}

check_lockfiles() {
  local f
  for f in backend/go.sum backend/tools.sum web/package-lock.json generator/uv.lock generator/requirements.txt; do
    [ -f "$f" ] || fail "lockfiles: missing $f"
  done
  pass "lockfiles present"
}

check_ci() {
  local wf
  wf="$(ls .github/workflows/*.yml 2>/dev/null)"
  [ -n "$wf" ] || fail "ci: no workflows found"
  # shellcheck disable=SC2086
  if grep -n '[|][|] true' $wf; then fail "ci: forced-success idiom found in workflows"; fi
  # shellcheck disable=SC2086
  if grep -hE '^[[:space:]-]*uses:' $wf | grep -vE 'uses:[[:space:]]*[^[:space:]]+@[0-9a-f]{40}([[:space:]]|$)'; then
    fail "ci: uses: line without a full immutable commit SHA"
  fi
  pass "ci workflows clean"
}

sections=("$@")
[ "${#sections[@]}" -gt 0 ] || sections=(images env lockfiles ci)
for s in "${sections[@]}"; do
  case "$s" in
    images) check_images ;;
    env) check_env ;;
    lockfiles) check_lockfiles ;;
    ci) check_ci ;;
    *) fail "unknown section: $s" ;;
  esac
done
