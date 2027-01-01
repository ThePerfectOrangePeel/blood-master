#!/usr/bin/env bash
# Idempotency + upgrade-survival test for tools/wire_agents.sh using a fake HOME.
set -uo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FAKE="$(mktemp -d)"
trap 'rm -rf "$FAKE"' EXIT
export HOME="$FAKE"
mkdir -p "$HOME/.codex/skills" "$HOME/.claude/skills" "$HOME/.agents/skills" \
         "$HOME/.config/opencode/skills" "$HOME/.hermes/skills"
mkdir -p "$HOME/.blood/toolchains/v0.0.30/share/skill"
printf 'official untouched\n' > "$HOME/.blood/toolchains/v0.0.30/share/skill/SKILL.md"
mkdir -p "$HOME/project-existing" "$HOME/project-new"
printf 'existing project rules\n' > "$HOME/project-existing/AGENTS.md"
FAILS=0
OUT1=$(bash "$REPO/tools/wire_agents.sh" --repo "$HOME/project-existing" 2>&1)
rc1=$?
OUT2=$(bash "$REPO/tools/wire_agents.sh" --repo "$HOME/project-existing" 2>&1)
rc2=$?
OUT3=$(bash "$REPO/tools/wire_agents.sh" --repo "$HOME/project-new" 2>&1)
OUT4=$(bash "$REPO/tools/wire_agents.sh" --repo "$HOME/project-new" 2>&1)
[ "$rc1" -eq 0 ] || { echo "WIRE_TEST_FAIL first run rc=$rc1"; echo "$OUT1"; FAILS=$((FAILS + 1)); }
[ "$rc2" -eq 0 ] || { echo "WIRE_TEST_FAIL second run rc=$rc2"; echo "$OUT2"; FAILS=$((FAILS + 1)); }
for p in "$HOME/.blood/skills/blood-master/SKILL.md" \
         "$HOME/.claude/skills/blood-master/SKILL.md" \
         "$HOME/.agents/skills/blood-master/SKILL.md" \
         "$HOME/.codex/skills/blood-master/SKILL.md" \
         "$HOME/.config/opencode/skills/blood-master/SKILL.md" \
         "$HOME/.hermes/skills/blood-master/SKILL.md"; do
  [ -r "$p" ] || { echo "WIRE_TEST_FAIL unreadable $p"; FAILS=$((FAILS + 1)); }
done
[ "$(grep -c 'blood-master/SKILL.md' "$HOME/project-existing/AGENTS.md")" = "1" ] || {
  echo "WIRE_TEST_FAIL existing AGENTS pointer not exactly once"; FAILS=$((FAILS + 1)); }
grep -q 'existing project rules' "$HOME/project-existing/AGENTS.md" || {
  echo "WIRE_TEST_FAIL existing AGENTS content lost"; FAILS=$((FAILS + 1)); }
[ "$(grep -c 'blood-master/SKILL.md' "$HOME/project-new/AGENTS.md")" = "1" ] || {
  echo "WIRE_TEST_FAIL new AGENTS pointer not exactly once"; FAILS=$((FAILS + 1)); }
# Upgrade survival: a new toolchain version appears; version-independent link must still work.
mkdir -p "$HOME/.blood/toolchains/v9.9.9/share/skill"
printf 'new official\n' > "$HOME/.blood/toolchains/v9.9.9/share/skill/SKILL.md"
[ -r "$HOME/.blood/skills/blood-master/SKILL.md" ] || {
  echo "WIRE_TEST_FAIL link orphaned after toolchain change"; FAILS=$((FAILS + 1)); }
grep -q 'official untouched' "$HOME/.blood/toolchains/v0.0.30/share/skill/SKILL.md" || {
  echo "WIRE_TEST_FAIL upstream skill modified"; FAILS=$((FAILS + 1)); }
mkdir -p "$REPO/.relay/live"
{
  echo "WIRE_IDEMPOTENCY $([ "$FAILS" -eq 0 ] && echo PASS || echo FAIL) fake_home=$FAKE fails=$FAILS"
  echo "$OUT1" | grep -E 'WIRE_OK|WIRE_TEST|WIRE_REPO_POINTER|WIRE_SUMMARY' | head -n 12
  echo "$OUT3" | grep -E 'WIRE_REPO_POINTER|WIRE_SUMMARY'
} > "$REPO/.relay/live/wire-test.txt"
cat "$REPO/.relay/live/wire-test.txt"
[ "$FAILS" -eq 0 ]
