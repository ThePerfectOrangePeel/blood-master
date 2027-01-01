# AGENT_LOOP — runtime addendum for Blood coding chats

Use with `SKILL.md` (the overlay entry point). This file is the short runtime loop; it never
replaces the official `blood` skill.

1. **Load once.** Read `SKILL.md`; open only the one `rules/*.md` file matching the task or the
   first compiler fault. Never dump `blood guide` or `references/*.md` into context.
2. **Scout.** Before writing a helper: `blood pkg search <kw>` and `blood map --sig 'std.*<kw>*'`
   (one or two commands). Existing std/pkg APIs win over hand-rolled code.
3. **Design lock.** Decide ownership (borrow / `mut` / `move`), return-first signature
   `fn f(x: T) -> U needs { S } fails { E }`, security gate (`std.SecureMap` for untrusted keys;
   `crypto.awslc` + `allow_ffi: true` + `caps: [.Random]`), and perf gate (`@budget` on a small
   private hot fn).
4. **Edit slice.** One vertical slice, one statement per line, `//` / `///` comments only.
   No `let mut`, no `.unwrap()`, no `.push_str(` on `str`, no `@derive(Clone)`.
5. **Inner loop.** Run `bash tools/blood_loop.sh` (or `~/.blood/skills/blood-master/tools/blood_loop.sh`).
   It runs test (exit 2 = FAIL), check, lint fix dry-run, lint dead, and `blood_audit.py`, printing
   only the first root fault (<=40 lines). Fix only the first root fault on cascades.
   Use `--budget` for budgeted tasks and `--pkg-verify` for property/model tasks.
6. **Exit gate.** `BLOOD_LOOP PASS` (or `blood check` + lint clean + no policy traps); `blood build`
   for deliverables.
7. **Ratchet.** Same diagnostic twice -> add one verified `diagnostic -> fix` line to
   `rules/traps.md`; remove rules that never fire. Keep `SKILL.md` under 100 lines.

## Environment facts

- No shell in the phone app: file tools + GitHub + `.github/workflows/blood-v2.yml` (installs the
  pinned Blood toolchain, runs audit/traps/skill truth/smoke compiler/blind gauntlet/wiring tests).
- Local/desktop shells: `git clone https://github.com/ThePerfectOrangePeel/blood-master.git && bash blood-master/tools/wire_agents.sh`
  then export `BLOOD_CALLS=1`; use `BLOOD_JOBS=2` / `MAX_BUILD_JOBS=2` under 24 GB RAM.
- The overlay lives beside the official skill; never edit `~/.blood/toolchains/<ver>/share/skill/`.
