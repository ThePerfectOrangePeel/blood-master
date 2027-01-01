#!/usr/bin/env bash
# Exercises every CLI flag listed in rules/cli-routing.md inside a fresh `blood new _smoke`
# package. Records per-command exit codes to .relay/live/cli-verified.txt and fails on any
# required command that did not exit 0 (or the expected code).
set -uo pipefail
export PATH="$HOME/.blood/bin:$PATH"
export BLOOD_CALLS=1
REPO="$PWD"
OUT="$REPO/.relay/live/cli-verified.txt"
mkdir -p "$(dirname "$OUT")"
: > "$OUT"
TMP=$(mktemp -d)
cd "$TMP" || exit 1

if ! blood new _smoke --name smoke >/dev/null 2>&1; then
  echo "FAIL blood new _smoke --name smoke" | tee -a "$OUT"
  exit 1
fi
cd _smoke || exit 1
ENTRY=$(grep -o 'entry: *"[^"]*"' package.blood 2>/dev/null | head -n 1 | sed 's/.*"\(.*\)"/\1/' || true)
cat > seed_tests.blood <<'EOF'
namespace smoke

test "seeded sweep" (seed: u64) {
    assert seed < 64
}
EOF

FAILS=0

run_expect() {
  local want="$1" label="$2"
  shift 2
  local out rc
  out=$(timeout 180 "$@" 2>&1)
  rc=$?
  echo "[$rc] $label :: $*" >> "$OUT"
  if [ "$rc" -ne "$want" ]; then
    FAILS=$((FAILS + 1))
    echo "  expected $want" >> "$OUT"
    printf '%s\n' "$out" | tail -n 4 | sed 's/^/  | /' >> "$OUT"
  fi
}

run_ok() {
  local label="$1"
  shift
  run_expect 0 "$label" "$@"
}

run_any() {
  local label="$1"
  shift
  local out rc
  out=$(timeout 180 "$@" 2>&1)
  rc=$?
  echo "[$rc] $label :: $*" >> "$OUT"
}

run_ok version blood --version
run_ok help blood --help
run_any help_all blood --help-all
run_ok guide_list blood guide list
run_ok guide_effects blood guide effects
run_ok test blood test
run_ok check blood check
run_ok check_all_errors blood check --all-errors
run_ok check_json blood --json check
run_ok lint blood lint
run_ok lint_fix_dry blood lint --fix --dry-run
run_ok lint_dead blood lint --dead
run_ok test_list blood test --list
run_expect 2 test_k_no_match blood test -k zzz_no_match_xyz
run_ok test_slowest blood test --slowest 5
run_ok test_engine_vm blood test --engine vm
run_ok test_all_reaching blood test --all-reaching
run_ok test_seeds blood test --seeds 0:1
run_ok map_sig blood map --sig 'std.*'
run_ok map_sig_text blood map --sig 'std.text.*'
run_ok show_docs blood show --docs std.text.join
run_ok show_sig blood show --sig std.text.join
run_ok pkg_search blood pkg search verify
run_ok pkg_add_dry blood pkg add csv --dry-run
run_ok rewrite_list blood rewrite --list
run_ok cache_prune_dry blood cache prune --dry-run
run_ok toolchain_list blood toolchain list
run_ok load_dot blood load .
run_any update_check blood update --check
if [ -n "$ENTRY" ]; then
  run_ok build blood build "$ENTRY" -o ./demo
  run_any run blood run "$ENTRY"
else
  echo "[skip] no entry in smoke package.blood" >> "$OUT"
fi

echo "fails=$FAILS" >> "$OUT"
echo "cli verify done: fails=$FAILS ($OUT)"
[ "$FAILS" -eq 0 ]
