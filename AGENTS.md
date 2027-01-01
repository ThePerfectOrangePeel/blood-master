# AGENTS.md — pointer to the blood-master overlay

For any task touching `.blood` files, `package.blood`, `workspace.blood`, or a Blood diagnostic:

1. Read `SKILL.md` (overlay entry point, <150 lines).
2. Read `AGENT_LOOP.md` (runtime loop for coding chats).
3. On a compiler fault, read ONE matching `rules/*.md` file
   (`first-try.md`, `traps.md`, `cli-routing.md`, `security-ffi.md`, `perf-verify.md`).

Upstream disambiguation: this overlay targets **`anomalyco/blood`** only (pinned in
`.relay/upstream_pin.json`), never `jkindrix/blood` and never Rust syntax.

Install pointer (keep the official skill folder untouched):

- Copy or symlink this folder beside the official skill folder, e.g.
  `~/.blood/toolchains/<ver>/share/skills/blood-master` or `~/.agents/skills/blood-master`
  (Codex/OpenCode/Hermes-style skill directories read `SKILL.md` from a folder there).
- FreeMilk: add this folder as a skill in Integrations (or keep the repo open and load
  `SKILL.md` from the project).
