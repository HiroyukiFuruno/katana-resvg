#!/usr/bin/env bash
set -euo pipefail
exec python3 "$(dirname "$0")/local_release_verify.py" "$@"
