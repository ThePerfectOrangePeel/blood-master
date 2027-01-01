#!/usr/bin/env bash
set -uo pipefail
export PATH="$HOME/.blood/bin:$PATH"
ROOT="${BLOOD_MASTER_ROOT:?}"
bash "$ROOT/tools/blood_loop.sh" || exit 1
python3 "$ROOT/tools/blood_audit.py" . || exit 1
grep -q 'links:' package.blood || { echo "Ffi.links missing"; exit 1; }
grep -q 'target: "linux-x64"' package.blood || { echo "linux-x64 link missing"; exit 1; }
blood build cinterop --emit cdylib --emit-header header.h -o libcinterop.so || exit 1
grep -q "BLOOD_ALIGNAS" header.h || { echo "BLOOD_ALIGNAS missing in header"; exit 1; }
printf '#include "header.h"\nint main(void) { return 0; }\n' > harness.c
clang -fsyntax-only -I. harness.c || { echo "generated header failed C syntax check"; exit 1; }
echo "G08 verified"
