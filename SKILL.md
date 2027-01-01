# blood-master — Compiler-Verified Coding Overlay (`anomalyco/blood`)

> **STOP — DISAMBIGUATION:** This skill is EXCLUSIVELY for **`anomalyco/blood`**
> (v0.0.30 pinned in `.relay/upstream_pin.json`; v0.0.29+ rules apply).
> NEVER use `jkindrix/blood` syntax or Rust syntax.

## 1. Context Discipline (Hard Rules)
- NEVER `cat` entire `references/*.md`, `blood guide`, or `~/blood-src` docs upfront.
- Before writing new helpers, check reuse first:
  `blood pkg search <q>`, `blood pkg info <p>`, `blood map --sig 'std.**'`,
  `blood show --sig|--docs|--callers|--expanded <sym>`, `blood guide <topic>`.
- Targeted lookups on UNSEEN APIs are expected (not context bloat): one
  `blood pkg search <q>`, `blood show --docs <sym>`, or `blood guide <topic>` at a time.
- Read ONLY the single `rules/*.md` file matching your current task or compiler fault.

## 2. Mandatory Runtime Agent Loop (Every Blood Edit)
1. **Scout**: Check existing std/pkg APIs & `blood guide list` topic (1 command max).
2. **Design**: Lock ownership (`borrow` vs `mut` vs `move`), return-first signature
   `fn f(x: T) -> U needs { S } fails { E }`, and security/perf gate
   (`std.SecureMap`, `awslc` + `caps: [.Random]`, `@budget`).
3. **Edit**: Minimal vertical slice. One statement per line. `//` or `///` comments ONLY
   (`/* */` rejected). No `.unwrap()`. No `let mut`. No `@derive(Clone)`.
   Test-only helpers are `priv fn` (bare `fn` triggers `unwired_export`).
4. **Inner loop**: Run `blood test` (note: exit code 2 = zero matches, NOT green).
   Use `--all-reaching` / `BLOOD_TEST_ALL_REACHING=1` only past the 500-test cap.
5. **Cascade rule**: On `callee_facts` cascades, fix ONLY the first root fault and rerun.
6. **Exit gate**: `blood check` + `blood lint --fix --dry-run` + `blood lint --dead`
   + verify zero banned patterns (`Unaudited` in prod, unseeded `Map` on untrusted keys,
   unrequested `.clone()` in hot paths). Run `blood build` for deliverables.
7. **Ratchet**: If the same diagnostic occurs >=2 times, append `diagnostic -> 1-line fix`
   to `rules/traps.md` once verified passing.

## 3. First-Try Syntax & Ownership Checklist
- Bindings: `let` (no `let mut`). Params: bare borrow vs `mut` vs `move`.
- Strings: `s.push(t)` (NOT `.push_str`). `s[a..b]` has type `str` and borrows `s`;
  write `let v: view str = s[a..b]` for a zero-alloc view. `.clone()` owns/stores a `str`;
  `.to_owned()` is for `view str` / `view T` only.
- Effects: return type FIRST — `fn f(x: T) -> U needs { S } fails { E }` (never before `-> U`);
  tests infer `fails`. Handle via `?`, `??`, `catch`, `try f()`.
- Failures: struct `fail E {}` vs enum `fail .V`; qualified `catch` arms (unit `E.V`,
  record `E.V { .. }`); NO trailing `_ =>` when exhaustive.
- Collections & loops: no aliasing in `for x in mut xs` (no push/remove of the source);
  no stored `fn(..)` capture; no `layer` mut-borrow (`layer_captures_borrow`);
  use `get_view` -> `get_cloned(i)` for generic clone.
- Enums & secrets: `match` copies enum payloads (`std.crypto.Secret` -> `volatile_zero`);
  `match move` deep-clones unboxed recursive tails (use `Box` + `.take()` or index arena).
- Tests & cleanup: `test "..."` shares the `fn` namespace (distinct names); `defer` runs on
  structured exits (not traps). `@budget` goes on a `fn`, not on a `test`.
- v0.0.29+ deltas (verified on v0.0.30): `@sealed` stricter impl visibility (`~impl:` reserved in
  store keys; no `pub impl`; no `priv impl` with all-public head); scoped `check`/`test`/`build`
  per-package store heads; `std.Log.Sim` for log tests; `Ffi.links` per-target linking
  (`blood rewrite --pass ffi-links --apply`); `crypto.awslc` needs `allow_ffi: true` +
  `caps: [.Random]` in `Dep`/`Grant` (`tls.awslc`: `caps: [.Fs, .Random]`);
  `CACHE_FORMAT` 47->52 (re-run `blood load .` after upgrades); headers emit `BLOOD_ALIGNAS(N)`.

## 4. Lazy Lookup Router (Symptom / Task -> Single Read)
- Syntax/borrow/effect/enum compiler error -> `rules/first-try.md` or grep `rules/traps.md`
- Need CLI flag, package lookup, or offline guide card -> `rules/cli-routing.md`
- Untrusted map keys, crypto, TLS, FFI, `BLOOD_ALIGNAS` -> `rules/security-ffi.md`
- `@budget`, `blood bench`, `blood profile`, `pkg/verify`, `std.Log.Sim` -> `rules/perf-verify.md`
- Working minimal proof snippets (all `blood test` green) -> `examples/`
- Version bump / migration (`365` v0.0.29 rules: `.Rename`/`.Note`) -> `tools/sync_blood.sh`
