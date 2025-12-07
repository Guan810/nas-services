#!/bin/bash
set -euo pipefail

SCRIPT_DIR="$(dirname "$(readlink -f "$0")")"
PY_SCRIPT="$SCRIPT_DIR/ensure_volumes.py"

[[ ! -f "$PY_SCRIPT" ]] && { echo "Error: $PY_SCRIPT not found"; exit 1; }

sudo -v || { echo "Error: Failed to obtain sudo"; exit 1; }
exec sudo python3 "$PY_SCRIPT" "$@"
