#!/usr/bin/env bash
set -uo pipefail
export PATH="$HOME/.blood/bin:$PATH"
ROOT="${BLOOD_MASTER_ROOT:?}"
bash "$ROOT/tools/blood_loop.sh" || exit 1
python3 "$ROOT/tools/blood_audit.py" . || exit 1
grep -q 'crypto.awslc.Live' acceptance_tests.blood || { echo "awslc live provider missing"; exit 1; }
grep -q 'Secret.from_mut' sign.blood || { echo "Secret.from_mut missing"; exit 1; }
grep -q 'Secret.with_bytes' sign.blood || { echo "Secret.with_bytes missing"; exit 1; }
grep -q 'volatile_zero' sign.blood || { echo "volatile_zero missing"; exit 1; }
grep -q '\.wipe()' sign.blood || { echo "secret.wipe missing"; exit 1; }
echo "G09 verified"
