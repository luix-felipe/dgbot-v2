#!/usr/bin/env bash
# Stable bootstrap; each attempt executes its own captured shell worker.
set -eo pipefail
ci_repo="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
exec python3 "$ci_repo/scripts/ci_evidence.py" "$@"
