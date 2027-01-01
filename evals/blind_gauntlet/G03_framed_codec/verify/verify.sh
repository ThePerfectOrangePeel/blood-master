#!/usr/bin/env bash
set -uo pipefail
export PATH="$HOME/.blood/bin:$PATH"
ROOT="${BLOOD_MASTER_ROOT:?}"
bash "$ROOT/tools/blood_loop.sh" --pkg-verify || exit 1
python3 "$ROOT/tools/blood_audit.py" . || exit 1
echo "G03 verified"
