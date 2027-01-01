#!/usr/bin/env bash
set -uo pipefail
export PATH="$HOME/.blood/bin:$PATH"
ROOT="${BLOOD_MASTER_ROOT:?}"
bash "$ROOT/tools/blood_loop.sh" --pkg-verify || exit 1
python3 "$ROOT/tools/blood_audit.py" . || exit 1
grep -q 'verify.spec<SchedModel, SchedState, SchedAct>' acceptance_tests.blood || { echo "spec proof missing"; exit 1; }
grep -q 'verify.FailureId.invariant' model.blood || { echo "invariant missing"; exit 1; }
echo "G04 verified"
