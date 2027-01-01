#!/usr/bin/env bash
set -uo pipefail
export PATH="$HOME/.blood/bin:$PATH"
ROOT="${BLOOD_MASTER_ROOT:?}"
bash "$ROOT/tools/blood_loop.sh" --budget || exit 1
python3 "$ROOT/tools/blood_audit.py" . || exit 1
grep -q 'std.SecureMap' cache.blood || { echo "SecureMap missing"; exit 1; }
grep -q '@budget(max_heap_allocs: 0, max_buffer_copies: 0)' cache.blood || { echo "@budget missing"; exit 1; }
echo "G02 verified"
