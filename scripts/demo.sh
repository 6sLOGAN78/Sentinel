#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
cd "$root"
exec timeout --signal=TERM --kill-after=15s 2685s uv run --project generator --locked python -B scripts/demo.py "$@"
