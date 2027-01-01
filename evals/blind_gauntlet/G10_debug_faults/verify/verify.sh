#!/usr/bin/env bash
set -uo pipefail
export PATH="$HOME/.blood/bin:$PATH"
ROOT="${BLOOD_MASTER_ROOT:?}"
bash "$ROOT/tools/blood_loop.sh" || exit 1
python3 "$ROOT/tools/blood_audit.py" . || exit 1
python3 - "$STARTER_DIR" "$PWD" <<'PY' || exit 1
import difflib, sys
from pathlib import Path
starter, cur = Path(sys.argv[1]), Path(sys.argv[2])
changed = 0
for f in sorted(starter.rglob("*")):
    if not f.is_file():
        continue
    rel = f.relative_to(starter)
    a = f.read_text(errors="replace").splitlines()
    target = cur / rel
    b = target.read_text(errors="replace").splitlines() if target.exists() else []
    sm = difflib.SequenceMatcher(None, a, b)
    changed += sum(max(i2 - i1, j2 - j1) for tag, i1, i2, j1, j2 in sm.get_opcodes() if tag != "equal")
print(f"MINIMAL_DIFF changed_lines={changed}")
if changed > 10:
    print("MINIMAL_DIFF FAIL > 10 changed lines (sweeping rewrite)")
    sys.exit(1)
PY
echo "G10 verified"
