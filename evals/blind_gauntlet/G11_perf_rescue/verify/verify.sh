#!/usr/bin/env bash
set -uo pipefail
export PATH="$HOME/.blood/bin:$PATH"
ROOT="${BLOOD_MASTER_ROOT:?}"
bash "$ROOT/tools/blood_loop.sh" --budget || exit 1
python3 "$ROOT/tools/blood_audit.py" . || exit 1
grep -q '@budget(max_heap_allocs: 0, max_buffer_copies: 0)' core.blood || { echo "@budget missing"; exit 1; }
if grep -q '\.clone()' core.blood; then
  echo "clone remains in budgeted fn"; exit 1
fi
python3 - "$STARTER_DIR" "$PWD" <<'PY' || exit 1
import sys
from pathlib import Path
starter, cur = Path(sys.argv[1]), Path(sys.argv[2])
for f in sorted(starter.rglob("*.blood")):
    rel = f.relative_to(starter)
    for line in f.read_text(errors="replace").splitlines():
        if line.startswith("pub fn "):
            target = cur / rel
            if not target.exists() or line not in target.read_text(errors="replace").splitlines():
                print(f"SIGNATURE FAIL missing `{line}` in {rel}")
                sys.exit(1)
print("SIGNATURES preserved")
PY
echo "G11 verified"
