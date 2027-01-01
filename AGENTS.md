# AGENTS.md — pointer to the blood-master overlay

For any task touching `.blood` files, `package.blood`, `workspace.blood`, or a Blood diagnostic:

1. Read `~/.blood/skills/blood-master/SKILL.md` (or this repo's `SKILL.md`).
2. Read `AGENT_LOOP.md` (runtime loop for coding chats).
3. Run the single inner loop: `bash ~/.blood/skills/blood-master/tools/blood_loop.sh`.
4. On a compiler fault, read ONE matching `rules/*.md` file
   (`first-try.md`, `traps.md`, `cli-routing.md`, `security-ffi.md`, `perf-verify.md`).

Upstream disambiguation: this overlay targets **`anomalyco/blood`** only (pinned in
`.relay/upstream_pin.json`), never `jkindrix/blood` and never Rust syntax.

Install pointer (keep the official skill folder untouched):

- Permanent version-independent location: `~/.blood/skills/blood-master` (symlink or copy).
- Wired automatically into existing agent dirs (`~/.claude/skills`, `~/.agents/skills`,
  `~/.codex/skills`, `~/.config/opencode/skills`, `~/.hermes/skills`, FreeMilk skill dirs).
- Add the pointer to any project: `bash tools/wire_agents.sh --repo /path/to/project`.
