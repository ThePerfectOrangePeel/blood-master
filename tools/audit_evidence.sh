#!/usr/bin/env bash
# Live evidence for G3 (blood_loop.sh fails on blood test exit code 2) and
# G5 (untouched upstream share/skill/ + draft-only blood-sync.yml).
# Writes raw evidence to .relay/live/g3-exit2.txt and .relay/live/g5-safety.txt.
set -uo pipefail
export PATH="$HOME/.blood/bin:$PATH"
export BLOOD_CALLS=1
export BLOOD_JOBS="${BLOOD_JOBS:-2}"
export MAX_BUILD_JOBS="${MAX_BUILD_JOBS:-2}"
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LIVE="$REPO/.relay/live"
mkdir -p "$LIVE"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
FAILS=0

# ---------------- G3: blood_loop.sh must FAIL on blood test exit code 2 ----------------
PKG="$TMP/exit2probe"
mkdir -p "$PKG"
cat > "$PKG/package.blood" <<'EOF'
Package {
    name: "exit2probe"
}
EOF
cat > "$PKG/broken_tests.blood" <<'EOF'
namespace exit2probe;

/* refused block comment at load (Blood has no block comments) */
test "never runs" {
    assert true
}
EOF
(
  cd "$PKG" || exit 1
  blood test > "$TMP/blood_test.out" 2>&1
  echo $? > "$TMP/blood_test.rc"
  bash "$REPO/tools/blood_loop.sh" > "$TMP/blood_loop.out" 2>&1
  echo $? > "$TMP/blood_loop.rc"
)
BLOOD_TEST_RC="$(cat "$TMP/blood_test.rc" 2>/dev/null || echo 255)"
BLOOD_LOOP_RC="$(cat "$TMP/blood_loop.rc" 2>/dev/null || echo 255)"
LOOP_LINES="$(wc -l < "$TMP/blood_loop.out" | tr -d ' ')"
G3_STATUS="PASS"
[ "$BLOOD_TEST_RC" -eq 2 ] || G3_STATUS="FAIL"
[ "$BLOOD_LOOP_RC" -ne 0 ] || G3_STATUS="FAIL"
[ "$LOOP_LINES" -le 40 ] || G3_STATUS="FAIL"
grep -q "BLOOD_LOOP FAIL stage=test" "$TMP/blood_loop.out" || G3_STATUS="FAIL"
grep -q "blood test exit 2 = zero tests matched (NOT green)" "$TMP/blood_loop.out" || G3_STATUS="FAIL"
grep -Eq "refused|rejected|error:" "$TMP/blood_loop.out" || G3_STATUS="FAIL"
{
  echo "G3_EXIT2_TEST"
  echo "setup=temp package exit2probe with refused-at-load broken_tests.blood (block comment)"
  echo "blood_test_cmd=blood test"
  echo "blood_test_rc=$BLOOD_TEST_RC"
  echo "blood_loop_cmd=bash tools/blood_loop.sh"
  echo "blood_loop_rc=$BLOOD_LOOP_RC"
  echo "blood_loop_lines=$LOOP_LINES (max 40)"
  echo "blood_loop_output_begin"
  cat "$TMP/blood_loop.out"
  echo "blood_loop_output_end"
  echo "g3_exit2_status=$G3_STATUS"
} > "$LIVE/g3-exit2.txt"
[ "$G3_STATUS" = "PASS" ] || FAILS=$((FAILS + 1))

# ---------------- G5: upstream share/skill/ untouched + draft-only sync PR ----------------
PIN_SHA="$(python3 - "$REPO/.relay/upstream_pin.json" <<'PY'
import json, sys
print(json.load(open(sys.argv[1])).get("official_skill_sha256", ""))
PY
)"
BLOOD_VER="$(blood --version 2>/dev/null | awk '{print $2}')"
TOOL="$HOME/.blood/toolchains/v$BLOOD_VER"
SKILL="$TOOL/share/skill/SKILL.md"
G5_STATUS="PASS"
if [ ! -r "$SKILL" ]; then
  G5_STATUS="FAIL"
  LIVE_SHA="missing"
else
  LIVE_SHA="$(sha256sum "$SKILL" | awk '{print $1}')"
  [ "$LIVE_SHA" = "$PIN_SHA" ] || G5_STATUS="FAIL"
fi
if [ -d "$TOOL/share/skill" ]; then
  BEFORE="$(cd "$TOOL/share/skill" && find . -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum | awk '{print $1}')"
else
  BEFORE="missing"
fi
bash "$REPO/tools/wire_agents.sh" > "$TMP/wire.out" 2>&1 || G5_STATUS="FAIL"
if [ -d "$TOOL/share/skill" ]; then
  AFTER="$(cd "$TOOL/share/skill" && find . -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum | awk '{print $1}')"
else
  AFTER="missing"
fi
[ "$BEFORE" = "$AFTER" ] || G5_STATUS="FAIL"

# Scan production scripts/workflows for writes whose destination is .../share/skill/.
python3 - "$REPO" > "$TMP/mutation_scan.txt" <<'PY'
import re, sys
from pathlib import Path
root = Path(sys.argv[1]).resolve()
skip = {"test_wire_agents.sh", "audit_evidence.sh"}
files = []
for pat in ("tools/*.sh", "tools/*.py", ".github/workflows/*.yml", "evals/*.py", "evals/blind_gauntlet/*.py"):
    for f in sorted(root.glob(pat)):
        if f.is_file() and f.name not in skip:
            files.append(f)
hits = []
for f in files:
    for n, line in enumerate(f.read_text(errors="replace").splitlines(), 1):
        if "share/skill/" not in line:
            continue
        s = line.strip()
        if s.startswith("#"):
            continue
        mut = False
        # shell redirection / tee target
        for m in re.finditer(r"(?:>>?|\btee\b)\s+([^\s;&|]+)", line):
            if "share/skill/" in m.group(1):
                mut = True
        # cp / mv destination is the last non-option argument
        if re.search(r"(^|[;&|]\s*)(cp|mv)\s+", line):
            toks = line.replace('"', "").replace("'", "").split()
            for i, t in enumerate(toks):
                if t in ("cp", "mv"):
                    args = [x for x in toks[i + 1:] if not x.startswith("-") and x not in ("||", "&&", ";")]
                    if len(args) >= 2 and "share/skill/" in args[-1]:
                        mut = True
        # rm / touch / mkdir / sed -i / install with share/skill token
        if re.search(r"\b(rm|touch|mkdir|install)\b|\bsed\s+-i\b", line):
            toks = line.replace('"', "").replace("'", "").split()
            if any("share/skill/" in t for t in toks):
                mut = True
        # python write targeting share/skill
        if re.search(r"write_text\(|open\([^)]*['\"]w", line) and "share/skill/" in line:
            mut = True
        if mut:
            hits.append(f"{f.relative_to(root)}:{n}: {s}")
print(f"checked_files={len(files)}")
for h in hits:
    print(h)
print(f"mutating_hits={len(hits)}")
PY
MUT_HITS="$(grep '^mutating_hits=' "$TMP/mutation_scan.txt" | tail -n 1 | cut -d= -f2)"
[ "$MUT_HITS" = "0" ] || G5_STATUS="FAIL"

SYNC="$REPO/.github/workflows/blood-sync.yml"
grep -nE 'BRANCH="blood-sync|checkout -b|push origin "\$BRANCH"|gh pr create' "$SYNC" > "$TMP/sync_lines.txt" || G5_STATUS="FAIL"
AUTO_MERGE="$(grep -cE 'gh pr merge|--auto([^a-z]|$)|merge_method' "$SYNC" || true)"
[ "$AUTO_MERGE" = "0" ] || G5_STATUS="FAIL"
grep -q 'gh pr create --draft --base main --head "\$BRANCH"' "$SYNC" || G5_STATUS="FAIL"
{
  echo "G5_SAFETY"
  echo "upstream_pin_json_path=.relay/upstream_pin.json"
  echo "pin_sha256=$PIN_SHA"
  echo "live_skill_path=$SKILL"
  echo "live_skill_sha256=$LIVE_SHA"
  echo "sha256_match=$([ "$PIN_SHA" = "$LIVE_SHA" ] && echo yes || echo no)"
  echo "share_skill_tree_before=$BEFORE"
  echo "share_skill_tree_after=$AFTER"
  echo "share_skill_unchanged_after_wire_agents=$([ "$BEFORE" = "$AFTER" ] && echo yes || echo no)"
  echo "source_mutation_scope=tools/*.sh tools/*.py .github/workflows/*.yml evals/*.py evals/blind_gauntlet/*.py (excluding fake-HOME test_wire_agents.sh and audit_evidence.sh)"
  cat "$TMP/mutation_scan.txt"
  echo "blood_sync_draft_only_file_lines:"
  sed 's/^/  .github\/workflows\/blood-sync.yml:/' "$TMP/sync_lines.txt"
  echo "auto_merge_calls=$AUTO_MERGE"
  echo "g5_safety_status=$G5_STATUS"
} > "$LIVE/g5-safety.txt"
[ "$G5_STATUS" = "PASS" ] || FAILS=$((FAILS + 1))

echo "AUDIT_EVIDENCE g3_status=$G3_STATUS blood_test_rc=$BLOOD_TEST_RC blood_loop_rc=$BLOOD_LOOP_RC blood_loop_lines=$LOOP_LINES"
echo "AUDIT_EVIDENCE g5_status=$G5_STATUS sha256_match=$([ "$PIN_SHA" = "$LIVE_SHA" ] && echo yes || echo no) mutating_hits=$MUT_HITS auto_merge_calls=$AUTO_MERGE"
[ "$FAILS" -eq 0 ]
