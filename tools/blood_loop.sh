#!/usr/bin/env bash
# Single-command agent inner loop for Blood packages (blood-master v2).
# Runs: blood test (exit 2 = FAIL: zero tests matched), blood check, blood lint --fix --dry-run,
# blood lint --dead, tools/blood_audit.py, plus optional --budget and --pkg-verify checks.
# Captures BLOOD_CALLS=1 telemetry and prints at most 40 lines: only the FIRST root fault.
# Usage: bash tools/blood_loop.sh [--budget] [--pkg-verify]
set -uo pipefail
export PATH="$HOME/.blood/bin:$PATH"
export BLOOD_CALLS=1
export BLOOD_JOBS="${BLOOD_JOBS:-2}"
export MAX_BUILD_JOBS="${MAX_BUILD_JOBS:-2}"

BUDGET=0
PKG_VERIFY=0
for arg in "$@"; do
  case "$arg" in
    --budget) BUDGET=1 ;;
    --pkg-verify) PKG_VERIFY=1 ;;
    *) echo "blood_loop: unknown argument: $arg" >&2; exit 2 ;;
  esac
done

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
AUDIT="$ROOT/tools/blood_audit.py"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

CALLS_FILE="$HOME/.blood/calls.jsonl"
calls_before=0
[ -f "$CALLS_FILE" ] && calls_before=$(wc -l < "$CALLS_FILE" | tr -d ' ')

if [ ! -f package.blood ] && [ ! -f workspace.blood ]; then
  echo "blood_loop: FAIL no package.blood or workspace.blood in $PWD"
  exit 2
fi

FAILS=0
FAIL_STAGE=""
run_stage() {
  local label="$1"; shift
  local out="$TMP/$label.out" rc
  timeout 300 "$@" >"$out" 2>&1
  rc=$?
  eval "rc_$label=$rc"
  eval "out_$label=\"$out\""
  if [ "$label" = "test" ] && [ "$rc" -ne 0 ]; then
    FAILS=$((FAILS + 1)); [ -z "$FAIL_STAGE" ] && FAIL_STAGE="test"
  elif [ "$rc" -ne 0 ]; then
    FAILS=$((FAILS + 1)); [ -z "$FAIL_STAGE" ] && FAIL_STAGE="$label"
  fi
  return 0
}

if [ ! -f package.lock ] && [ -f package.blood ] && grep -Eq '(deps|test_deps)[[:space:]]*:[[:space:]]*\[' package.blood 2>/dev/null; then
  run_stage pkg_lock blood pkg lock
fi
run_stage test blood test
run_stage check blood check
run_stage lint_fix blood lint --fix --dry-run
run_stage lint_dead blood lint --dead
run_stage audit python3 "$AUDIT" .

if [ "$BUDGET" -eq 1 ]; then
  if grep -Eq '(heap|buffer_copy|step)_budget_exceeded' "$TMP/test.out" "$TMP/check.out" 2>/dev/null; then
    FAILS=$((FAILS + 1)); [ -z "$FAIL_STAGE" ] && FAIL_STAGE="budget"
  fi
  cp "$TMP/test.out" "$TMP/budget.out" 2>/dev/null || true
fi

if [ "$PKG_VERIFY" -eq 1 ]; then
  : > "$TMP/pkgverify.out"
  if ! grep -Eq 'test_deps[^]]*name: "verify"|name: "verify"' package.blood 2>/dev/null; then
    echo "missing verify in test_deps" >> "$TMP/pkgverify.out"
    FAILS=$((FAILS + 1)); [ -z "$FAIL_STAGE" ] && FAIL_STAGE="pkg-verify"
  fi
  if ! grep -Eq 'passed=[1-9]' "$TMP/test.out" 2>/dev/null; then
    echo "no passed tests observed (verify property/model test did not run)" >> "$TMP/pkgverify.out"
    FAILS=$((FAILS + 1)); [ -z "$FAIL_STAGE" ] && FAIL_STAGE="pkg-verify"
  fi
fi

calls_after=$calls_before
[ -f "$CALLS_FILE" ] && calls_after=$(wc -l < "$CALLS_FILE" | tr -d ' ')
calls_delta=$((calls_after - calls_before))

if [ "$FAILS" -eq 0 ]; then
  extra=""
  [ "$BUDGET" -eq 1 ] && extra="$extra budget-ok"
  [ "$PKG_VERIFY" -eq 1 ] && extra="$extra pkg-verify-ok"
  echo "BLOOD_LOOP PASS stages=$([ -f "$TMP/pkg_lock.out" ] && echo pkg-lock,)test,check,lint-fix,lint-dead,audit$extra calls=$calls_delta"
  exit 0
fi

report="$TMP/report.txt"
: > "$report"
{
  echo "BLOOD_LOOP FAIL stage=$FAIL_STAGE failures=$FAILS calls=$calls_delta"
  first_out=""
  case "$FAIL_STAGE" in
    pkg_lock) first_out="$TMP/pkg_lock.out" ;;
    test) first_out="$TMP/test.out" ;;
    check) first_out="$TMP/check.out" ;;
    lint_fix) first_out="$TMP/lint_fix.out" ;;
    lint_dead) first_out="$TMP/lint_dead.out" ;;
    audit) first_out="$TMP/audit.out" ;;
    budget) first_out="$TMP/test.out" ;;
    pkg-verify) first_out="$TMP/pkgverify.out" ;;
    *) first_out="$TMP/test.out" ;;
  esac
  # total error count across compiler outputs
  err_count=$(grep -Ech 'rejected|error:|refused|blood trap:|fail cases=' "$TMP/test.out" "$TMP/check.out" 2>/dev/null | awk '{s+=$1} END{print s+0}')
  echo "errors=$err_count (first root fault only; ignore cascade echoes)"
  if [ "$FAIL_STAGE" = "test" ] && [ "${rc_test:-0}" -eq 2 ]; then
    echo "blood test exit 2 = zero tests matched (NOT green)"
  fi
  # Extract first root fault block: first diagnostic line + a few following context lines.
  if [ -s "$first_out" ]; then
    line_no=$(grep -En 'refused|error:|blood trap:|fail cases=|\[load\] rejected|\[check\] rejected|\[access\] rejected|^[^ ]+\.blood:[0-9]+' "$first_out" | head -n 1 | cut -d: -f1)
    [ -z "${line_no:-}" ] && line_no=1
    sed -n "${line_no},$((line_no + 11))p" "$first_out"
  else
    echo "(no output captured)"
  fi
  # Audit violations are already one line each; show at most 6.
  if [ "$FAIL_STAGE" != "audit" ] && [ -s "$TMP/audit.out" ]; then
    echo "audit:"
    grep -E '\[.+\] -> ' "$TMP/audit.out" | head -n 6
  fi
} > "$report" 2>&1
head -n 40 "$report"
exit 1
