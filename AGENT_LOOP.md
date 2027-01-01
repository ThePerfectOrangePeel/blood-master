# AGENT_LOOP — runtime addendum for Blood coding chats

Use with `SKILL.md` (the overlay entry point). This file is the short runtime loop; it never
replaces the official `blood` skill.

1. **Load once.** Read `SKILL.md`; open only the one `rules/*.md` file that matches the task
   or the first compiler fault. Never dump `blood guide` or `references/*.md` into context.
2. **Scout.** Before writing a helper: `blood pkg search <kw>` and `blood map --sig 'std.*<kw>*'`
   (one or two commands). Existing std/pkg APIs win over hand-rolled code.
3. **Design lock.** Decide ownership (borrow / `mut` / `move`), write the signature
   return-first: `fn f(x: T) -> U needs { S } fails { E }`. Choose the security gate
   (`std.SecureMap` for untrusted keys; `crypto.awslc` for audited crypto) and the perf gate
   (`@budget` on the small private hot fn).
4. **Edit slice.** One vertical slice, one statement per line, `//` / `///` comments only.
   No `let mut`, no `.unwrap()`, no `.push_str` on `str`, no `@derive(Clone)`.
5. **Inner loop.** `blood test` (exit 2 = zero matches, never green). Fix only the first root
   fault on `callee_facts` cascades. Run `--all-reaching` only past the 500-test cap.
6. **Exit gate.** `blood check` + `blood lint --fix --dry-run` + `blood lint --dead`; scan for
   banned patterns (`Unaudited` in prod, unseeded `Map` on untrusted keys, stray `.clone()` in
   hot paths, `/* */`, `let mut`, `.unwrap()`); `blood build` for deliverables.
7. **Ratchet.** Same diagnostic twice -> add one verified `diagnostic -> fix` line to
   `rules/traps.md`; remove rules that never fire. Keep `SKILL.md` under 150 lines.

## Environment facts

- No shell in the phone app: you have file tools, GitHub, and this repo's CI workflow
  (`.github/workflows/blood-master.yml`) which installs the pinned `blood`, verifies every
  example/eval fixture, and writes `.relay/AUDIT_PACKET.md` + `evals/report.json`.
- Local/desktop shells: install with the official installer, then `export BLOOD_CALLS=1` and
  `BLOOD_JOBS=2` on machines with under 24 GB RAM; run `blood load .` sequentially.
- The overlay lives beside the official skill; never edit `~/.blood/toolchains/<ver>/share/skill/`.
