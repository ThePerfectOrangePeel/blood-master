#!/usr/bin/env bash
# Probe the pinned toolchain facts used by the overlay. Writes .relay/live/*.txt only.
set -uo pipefail
export PATH="$HOME/.blood/bin:$PATH"
REPO="$PWD"
L="$REPO/.relay/live"
mkdir -p "$L"

{
  echo "== toolchain =="
  blood --version
  clang --version | head -n 2
  (wasm-ld --version || true) | head -n 1
  free -g || true
  nproc || true
  df -h . || true
  VER=$(blood --version | awk '{print $2}')
  echo "VER=$VER"
  echo "TOOL=$HOME/.blood/toolchains/v$VER"
} > "$L/toolchain.txt" 2>&1 || true

VER=$(blood --version 2>/dev/null | awk '{print $2}')
TOOL="$HOME/.blood/toolchains/v$VER"
find "$TOOL" -maxdepth 2 -type d 2>/dev/null | sort > "$L/toolchain-dirs.txt" || true
ls -la "$TOOL/share" 2>/dev/null > "$L/toolchain-share-ls.txt" || true
if [ -f "$TOOL/share/skill/SKILL.md" ]; then
  sha256sum "$TOOL/share/skill/SKILL.md" > "$L/official-skill.sha256" || true
  grep -n "snapshot matches" "$TOOL/share/skill/SKILL.md" >> "$L/official-skill.sha256" 2>/dev/null || true
  wc -l "$TOOL/share/skill/SKILL.md" >> "$L/official-skill.sha256" || true
  cp "$TOOL/share/skill/SKILL.md" "$L/official-SKILL.md" || true
fi
if [ -f "$TOOL/share/guide/topics.tsv" ]; then
  cp "$TOOL/share/guide/topics.tsv" "$L/official-topics.tsv" || true
fi
if [ -d "$TOOL/share/migrations" ]; then
  ls -la "$TOOL/share/migrations" > "$L/migrations-ls.txt" || true
fi

blood guide list > "$L/guide-list.txt" 2>&1 || true
blood --help > "$L/help.txt" 2>&1 || true
blood --help-all > "$L/help-all.txt" 2>&1 || true
blood rewrite --list > "$L/rewrite-list.txt" 2>&1 || true

P=$(mktemp -d)
cd "$P" || exit 0

blood new _smoke --name smoke > "$L/new-out.txt" 2>&1
rc=$?
{
  echo "new_exit=$rc"
  find _smoke -type f 2>/dev/null | sort
  echo "--- package.blood"
  cat _smoke/package.blood 2>/dev/null || true
  for f in $(find _smoke -type f -name '*.blood' 2>/dev/null | sort); do
    echo "=== $f"
    cat "$f"
  done
} > "$L/smoke.txt" 2>&1 || true

if [ -d _smoke ]; then
  (cd _smoke && blood test; echo "test_exit=$?"; blood check; echo "check_exit=$?"; blood lint; echo "lint_exit=$?") > "$L/smoke-run.txt" 2>&1 || true
  (cd _smoke && blood load .; echo "load_exit=$?") > "$L/smoke-load.txt" 2>&1 || true
  (cd _smoke && blood check --json; echo "json_exit=$?") > "$L/smoke-json.txt" 2>&1 || true
  (cd _smoke && blood test --list; echo "list_exit=$?") > "$L/smoke-list.txt" 2>&1 || true
fi

mkdir -p probe
cd probe || exit 0
cat > package.blood <<'EOF'
Package {
    name: "task"
}
EOF
cat > task_tests.blood <<'EOF'
namespace task;

priv fn add_one(x: u64) -> u64 { x + 1 }

test "adds one" {
    assert add_one(1) == 2
}
EOF
{
  blood test; echo "test_exit=$?"
  blood check; echo "check_exit=$?"
  blood lint; echo "lint_exit=$?"
} > "$L/probe.txt" 2>&1 || true

mkdir -p ../vprobe
cd ../vprobe || exit 0
cat > package.blood <<'EOF'
Package {
    name: "task"
    test_deps: [Dep { name: "verify", source: .Blood }]
}
EOF
cat > task_tests.blood <<'EOF'
namespace task;

priv fn twice(x: u64) -> u64 { x * 2 }

test "property holds" {
    verify.property(seed: 1, trials: 10) { mut t =>
        let v = t.draw<u64>()
        twice(v) == v * 2
    }
}
EOF
{
  blood pkg lock; echo "lock_exit=$?"
  blood test; echo "test_exit=$?"
  blood check; echo "check_exit=$?"
} > "$L/vprobe.txt" 2>&1 || true

cd "$REPO" || exit 0
if [ -f "$HOME/.blood/calls.jsonl" ]; then
  head -n 3 "$HOME/.blood/calls.jsonl" > "$L/calls-head.txt"
  wc -l "$HOME/.blood/calls.jsonl" >> "$L/calls-head.txt"
else
  echo "no calls.jsonl" > "$L/calls-head.txt"
fi
find "$HOME/.blood" -maxdepth 2 -name 'calls*' >> "$L/calls-head.txt" 2>&1 || true
echo "probe done"
