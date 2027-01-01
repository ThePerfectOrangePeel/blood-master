#!/usr/bin/env bash
# Upstream drift check for blood-master. Compares the installed toolchain with
# .relay/upstream_pin.json, writes .relay/SYNC_DELTA.md (<120 lines), and supports:
#   --check                 gate mode: exit 0 when installed matches pin, 1 on drift
#   --simulate-drift VER    treat VER as pinned (exercises the drift branch; writes
#                           .relay/live/sync-drift-simulated.md and exits 1)
set -uo pipefail
export PATH="$HOME/.blood/bin:$PATH"
REPO="$PWD"
PIN="$REPO/.relay/upstream_pin.json"
OUT="$REPO/.relay/SYNC_DELTA.md"
MODE="run"
SIM_DRIFT=""
while [ $# -gt 0 ]; do
  case "$1" in
    --check) MODE="check"; shift ;;
    --simulate-drift)
      SIM_DRIFT="${2:-}"
      MODE="check"
      shift 2 || { echo "--simulate-drift needs a version" >&2; exit 2; }
      ;;
    *) echo "sync_blood: unknown argument: $1" >&2; exit 2 ;;
  esac
done
mkdir -p "$REPO/.relay" "$REPO/.relay/live"
[ -n "$SIM_DRIFT" ] && OUT="$REPO/.relay/live/sync-drift-simulated.md"

VER=$(blood --version 2>/dev/null | awk '{print $2}')
PIN_VER=$(python3 - "$PIN" <<'PY' 2>/dev/null || true
import json, sys
try:
    print(json.load(open(sys.argv[1])).get("version", ""))
except Exception:
    print("")
PY
)
PIN_VER_REAL="$PIN_VER"
[ -n "$SIM_DRIFT" ] && PIN_VER="$SIM_DRIFT"
OLD_SHA=$(python3 - "$PIN" <<'PY' 2>/dev/null || true
import json, sys
try:
    print(json.load(open(sys.argv[1])).get("official_skill_sha256", ""))
except Exception:
    print("")
PY
)

LINES=()
add() { LINES+=("$1"); }
add "# SYNC_DELTA"
add ""
add "- generated_at: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
add "- installed_version: \`${VER:-unknown}\`"
add "- pinned_version: \`${PIN_VER:-unknown}\`"
[ -n "$SIM_DRIFT" ] && add "- mode: simulated drift (installed vs pinned $PIN_VER)"

UPD=$(timeout 60 blood update --check 2>&1)
UPD_RC=$?
add "- blood update --check: exit \`$UPD_RC\` (0 current/no rollout, 1 available, 2 error)"
add "- update output: \`$(printf '%s' "$UPD" | head -n 1 | tr '`' "'" | cut -c1-120)\`"

VER_DIR="$HOME/.blood/toolchains/v$VER"
SHA_MATCH="unknown"
if [ -f "$VER_DIR/share/skill/SKILL.md" ]; then
  NOW_SHA=$(sha256sum "$VER_DIR/share/skill/SKILL.md" | awk '{print $1}')
  NOW_LINES=$(wc -l < "$VER_DIR/share/skill/SKILL.md" | tr -d ' ')
  add "- official SKILL.md sha256: \`$NOW_SHA\` (lines $NOW_LINES)"
  if [ -n "$OLD_SHA" ] && [ "$NOW_SHA" = "$OLD_SHA" ]; then
    SHA_MATCH="yes"
    add "- matches pin: yes"
  else
    SHA_MATCH="no"
    add "- matches pin: NO"
  fi
fi
for f in UPGRADE.md api-diff.txt; do
  if [ -f "$VER_DIR/share/migrations/$f" ]; then
    add "- migrations/$f sha256: \`$(sha256sum "$VER_DIR/share/migrations/$f" | awk '{print $1}')\`"
  fi
done
if [ -f "$VER_DIR/share/guide/topics.tsv" ]; then
  add "- guide/topics.tsv sha256: \`$(sha256sum "$VER_DIR/share/guide/topics.tsv" | awk '{print $1}')\`"
fi

# Keep a pinned snapshot of the upstream skill/migration/guide files for future drift diffs.
SNAP="$REPO/.relay/upstream"
mkdir -p "$SNAP"
[ -f "$VER_DIR/share/skill/SKILL.md" ] && [ ! -f "$SNAP/SKILL.md" ] && cp "$VER_DIR/share/skill/SKILL.md" "$SNAP/SKILL.md" || true
[ -f "$VER_DIR/share/migrations/UPGRADE.md" ] && [ ! -f "$SNAP/UPGRADE.md" ] && cp "$VER_DIR/share/migrations/UPGRADE.md" "$SNAP/UPGRADE.md" || true
[ -f "$VER_DIR/share/migrations/api-diff.txt" ] && [ ! -f "$SNAP/api-diff.txt" ] && cp "$VER_DIR/share/migrations/api-diff.txt" "$SNAP/api-diff.txt" || true
[ -f "$VER_DIR/share/guide/topics.tsv" ] && [ ! -f "$SNAP/topics.tsv" ] && cp "$VER_DIR/share/guide/topics.tsv" "$SNAP/topics.tsv" || true

DRIFT=0
[ -z "$PIN_VER_REAL" ] && DRIFT=1
[ -n "$PIN_VER" ] && [ "$VER" != "$PIN_VER" ] && DRIFT=1
[ "$SHA_MATCH" = "no" ] && DRIFT=1
[ "$UPD_RC" -eq 1 ] && DRIFT=1

if [ "$DRIFT" -eq 1 ]; then
  add ""
  add "## Drift actions"
  add "- diff old pin vs installed: share/skill/SKILL.md, share/migrations/UPGRADE.md, api-diff.txt, guide/topics.tsv"
  for pair in \
    "SKILL.md:$VER_DIR/share/skill/SKILL.md" \
    "UPGRADE.md:$VER_DIR/share/migrations/UPGRADE.md" \
    "api-diff.txt:$VER_DIR/share/migrations/api-diff.txt" \
    "topics.tsv:$VER_DIR/share/guide/topics.tsv"; do
    name=${pair%%:*}
    newp=${pair#*:}
    if [ -f "$SNAP/$name" ] && [ -f "$newp" ]; then
      add "### $name (first 14 diff lines)"
      diff -u "$SNAP/$name" "$newp" 2>/dev/null | head -n 14 | while IFS= read -r dl; do
        add "  - \`$(printf '%s' "$dl" | tr '`' "'" | cut -c1-140)\`"
      done
    fi
  done
  TMP=$(mktemp -d)
  cat > "$TMP/package.blood" <<EOF
Package {
    name: "syncprobe"
    toolchain: "$PIN_VER"
}
EOF
  echo 'namespace syncprobe' > "$TMP/lib.blood"
  ( cd "$TMP" && BLOOD_TOOLCHAIN=local timeout 120 blood rewrite --to "$VER" --from "$PIN_VER" 2>&1 | head -n 24 ) > "$TMP/rewrite.txt" || true
  add "- dry-run rewrite (\`--to $VER --from $PIN_VER\`):"
  while IFS= read -r l; do
    [ -n "$l" ] && add "  - \`$(printf '%s' "$l" | cut -c1-140)\`"
  done < "$TMP/rewrite.txt"
  add "- run \`BLOOD_TOOLCHAIN=local blood pkg update\` and \`blood load .\` in a pinned project when the store format bumps"
  add "- update \`.relay/upstream_pin.json\` after reviewing the delta"
else
  add ""
  add "No version drift: installed toolchain matches the pin."
fi

printf '%s\n' "${LINES[@]}" | head -n 118 > "$OUT"
echo "SYNC_CHECK drift=$DRIFT installed=${VER:-unknown} pinned=${PIN_VER:-unknown} skill_sha_match=$SHA_MATCH out=$OUT"
if [ "$MODE" = "check" ]; then
  [ "$DRIFT" -eq 0 ] && exit 0 || exit 1
fi
exit 0
