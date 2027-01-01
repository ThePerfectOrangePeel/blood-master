#!/usr/bin/env bash
# Non-destructive runtime wiring for blood-master. Wires the overlay beside the untouched
# upstream share/skill/ directory and into any already-existing coding-agent skill directory.
# Never overwrites unrelated files and never edits the upstream share/skill/ tree.
set -uo pipefail
export PATH="$HOME/.blood/bin:$PATH"
REPO="${BLOOD_MASTER_REPO:-}"
if [ -z "$REPO" ]; then
  REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
fi
FAILS=0
for f in AGENTS.md SKILL.md AGENT_LOOP.md rules/traps.md; do
  if [ ! -r "$REPO/$f" ]; then
    echo "WIRE_FAIL repo missing $f ($REPO)"
    FAILS=$((FAILS + 1))
  fi
done
[ "$FAILS" -eq 0 ] || exit 1

skill_lines=$(wc -l < "$REPO/SKILL.md" | tr -d ' ')
loop_lines=$(wc -l < "$REPO/AGENT_LOOP.md" | tr -d ' ')
echo "WIRE_REPO path=$REPO SKILL.md_lines=$skill_lines AGENT_LOOP.md_lines=$loop_lines entry=AGENTS.md->SKILL.md->AGENT_LOOP.md"

VER=$(blood --version 2>/dev/null | awk '{print $2}')
TOOL="$HOME/.blood/toolchains/v$VER"
UPSTREAM="$TOOL/share/skill/SKILL.md"
if [ -r "$UPSTREAM" ]; then
  echo "UPSTREAM untouched=$UPSTREAM sha256=$(sha256sum "$UPSTREAM" | awk '{print $1}')"
else
  echo "WIRE_WARN upstream skill not found at $UPSTREAM"
fi

link_one() {
  dest="$1"
  parent=$(dirname -- "$dest")
  mkdir -p -- "$parent" 2>/dev/null || true
  if [ -e "$dest" ] || [ -L "$dest" ]; then
    resolved=$(readlink -f -- "$dest" 2>/dev/null || true)
    if [ "$resolved" = "$REPO" ]; then
      echo "WIRE_OK $dest -> $REPO (existing)"
    else
      echo "WIRE_SKIP $dest exists and resolves elsewhere: ${resolved:-unknown}"
    fi
  else
    if ln -s -- "$REPO" "$dest" 2>/dev/null; then
      echo "WIRE_OK $dest -> $REPO (symlink)"
    else
      mkdir -p -- "$dest/rules"
      cp -- "$REPO/AGENTS.md" "$REPO/SKILL.md" "$REPO/AGENT_LOOP.md" "$dest/"
      cp -R -- "$REPO/rules/." "$dest/rules/" 2>/dev/null || true
      echo "WIRE_OK $dest -> copied overlay"
    fi
  fi
  if [ -r "$dest/SKILL.md" ] && [ -r "$dest/AGENT_LOOP.md" ] && [ -r "$dest/AGENTS.md" ]; then
    s=$(wc -l < "$dest/SKILL.md" | tr -d ' ')
    l=$(wc -l < "$dest/AGENT_LOOP.md" | tr -d ' ')
    echo "WIRE_TEST $dest SKILL.md=${s}l AGENT_LOOP.md=${l}l READABLE"
  else
    echo "WIRE_FAIL $dest unreadable after wiring"
    FAILS=$((FAILS + 1))
  fi
}

# 1) Always beside the untouched upstream share/skill/ (sibling share/skills/, upstream untouched).
if [ -n "$VER" ] && [ -d "$TOOL/share" ]; then
  link_one "$TOOL/share/skills/blood-master"
else
  echo "WIRE_WARN toolchain share dir missing for version ${VER:-unknown}"
fi

# 2) Existing coding-agent skill directories (only already-present dirs; never creates config).
for d in \
  "$HOME/.codex/skills" \
  "$HOME/.config/opencode/skills" \
  "$HOME/.config/opencode/skill" \
  "$HOME/.hermes/skills" \
  "$HOME/.claude/skills" \
  "$HOME/.agents/skills" \
  "$HOME/.local/share/freemilk/skills" \
  "$HOME/.freemilk/skills"; do
  if [ -d "$d" ]; then
    link_one "$d/blood-master"
  else
    echo "WIRE_DISCOVERED_MISSING $d"
  fi
done

# 3) Workspace-level agent skill dirs inside the project, when present.
for d in "$REPO/.agents/skills" "$REPO/.freemilk/skills"; do
  if [ -d "$d" ]; then
    link_one "$d/blood-master"
  fi
done

echo "WIRE_SUMMARY fails=$FAILS"
[ "$FAILS" -eq 0 ]
