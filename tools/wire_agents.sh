#!/usr/bin/env bash
# Non-destructive permanent wiring for blood-master (v2).
# - Always links the overlay at ~/.blood/skills/blood-master (version-independent: future
#   ~/.blood/toolchains/vX upgrades never orphan it).
# - Wires already-present coding-agent skill dirs (.codex/.claude/.agents/opencode/hermes/...).
# - Optional --repo PATH appends the 1-line pointer to PATH/AGENTS.md without overwriting it.
# Never overwrites unrelated files and never edits the upstream share/skill/ tree.
set -uo pipefail
export PATH="$HOME/.blood/bin:$PATH"
REPO="${BLOOD_MASTER_REPO:-}"
if [ -z "$REPO" ]; then
  REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
fi
TARGET_REPO=""
while [ $# -gt 0 ]; do
  case "$1" in
    --repo)
      TARGET_REPO="${2:-}"
      shift 2 || { echo "WIRE_FAIL --repo needs a path"; exit 2; }
      ;;
    *) echo "wire_agents: unknown argument: $1" >&2; exit 2 ;;
  esac
done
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
if [ -n "$VER" ]; then
  UPSTREAM="$HOME/.blood/toolchains/v$VER/share/skill/SKILL.md"
  if [ -r "$UPSTREAM" ]; then
    echo "UPSTREAM untouched=$UPSTREAM sha256=$(sha256sum "$UPSTREAM" | awk '{print $1}')"
  else
    echo "WIRE_WARN upstream skill not found at $UPSTREAM"
  fi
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

# 1) Version-independent permanent install location (outside toolchains/vX/).
link_one "$HOME/.blood/skills/blood-master"

# 2) Compat sibling beside the untouched upstream share/skill/ (never touches share/skill/).
if [ -n "$VER" ] && [ -d "$HOME/.blood/toolchains/v$VER/share" ]; then
  link_one "$HOME/.blood/toolchains/v$VER/share/skills/blood-master"
fi

# 3) Detected existing coding-agent skill directories.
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

# 4) Workspace-level agent skill dirs inside the overlay repo, when present.
for d in "$REPO/.agents/skills" "$REPO/.freemilk/skills"; do
  if [ -d "$d" ]; then
    link_one "$d/blood-master"
  fi
done

# 5) Optional 1-line pointer into a project's AGENTS.md (never overwrites existing content).
if [ -n "$TARGET_REPO" ]; then
  if [ ! -d "$TARGET_REPO" ]; then
    echo "WIRE_FAIL --repo target missing: $TARGET_REPO"
    FAILS=$((FAILS + 1))
  else
    AG="$TARGET_REPO/AGENTS.md"
    POINTER='For Blood (.blood) work read `~/.blood/skills/blood-master/SKILL.md`, `AGENT_LOOP.md`, and one matching `rules/*.md` (anomalyco/blood only).'
    if [ ! -e "$AG" ]; then
      printf '%s\n' "$POINTER" > "$AG"
      echo "WIRE_REPO_POINTER created=$AG"
    elif grep -qF 'blood-master' "$AG"; then
      echo "WIRE_REPO_POINTER exists=$AG (already references blood-master)"
    else
      if [ -s "$AG" ] && [ "$(tail -c 1 "$AG" | wc -l | tr -d ' ')" = "0" ]; then
        printf '\n' >> "$AG"
      fi
      printf '%s\n' "$POINTER" >> "$AG"
      echo "WIRE_REPO_POINTER appended=$AG"
    fi
    if grep -qF 'blood-master/SKILL.md' "$AG"; then
      echo "WIRE_TEST $AG pointer READABLE"
    else
      echo "WIRE_FAIL $AG pointer missing after wiring"
      FAILS=$((FAILS + 1))
    fi
  fi
fi

echo "WIRE_SUMMARY fails=$FAILS"
[ "$FAILS" -eq 0 ]
