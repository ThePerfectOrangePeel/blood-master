# blood-master — Compiler-Verified Coding Overlay (`anomalyco/blood`)

> **STOP — DISAMBIGUATION:** This skill is EXCLUSIVELY for **`anomalyco/blood`**
> (v0.0.30 pinned in `.relay/upstream_pin.json`; historical v0.0.29 delta notes preserved).
> NEVER use `jkindrix/blood` syntax or Rust syntax.

## 1. Context Discipline (Hard Rules)
- NEVER `cat` entire `references/*.md`, `blood guide`, or `~/blood-src` docs upfront.
- Before writing new helpers, check reuse first:
  `blood pkg search <q>`, `blood pkg info <p>`, `blood map --sig 'std.**'`,
  `blood show --sig|--docs|--callers|--expanded <sym>`, `blood guide <topic>`.
- Targeted lookups on UNSEEN APIs are expected (not context bloat): one
  `blood pkg search <q>`, `blood show --docs <sym>`, or `blood guide <topic>` at a time.
- Read ONLY the single `rules/*.md` file matching your current task or compiler fault.

## 2. Single Inner-Loop Command (Mechanical Moat)
Run the bundled loop for EVERY Blood edit (from this repo or an installed skill):
```sh
bash tools/blood_loop.sh
```
It runs, in order: `blood test` (exit 2 = zero matches = **FAIL**, never green),
`blood check`, `blood lint --fix --dry-run`, `blood lint --dead`, and `tools/blood_audit.py`
(static policy gate: block comments, `.unwrap()`, `let mut`, `@derive(Clone)`, `.push_str(`,
`crypto.Unaudited`/`tls.Unaudited`, unseeded `Map` on marked untrusted paths, `~impl:` store keys,
missing awslc caps, trailing `_ =>` in `catch`, stale `0.0.29` claims, exit-2-as-pass scripts).
- Output is at most 40 lines: ONLY the **first root fault** + total error count. On `callee_facts`
  cascades, fix ONLY the first root fault and rerun; never patch echoed callers.
- Optional flags: `--budget` (fails on any `*_budget_exceeded` trap) and `--pkg-verify`
  (requires the `verify` test dependency and a real passing property/model test).
- `BLOOD_CALLS=1` telemetry is captured automatically (`~/.blood/calls.jsonl`).

## 3. Manual Runtime Loop (when the loop script is unavailable)
1. **Scout**: one `blood guide list` topic or `blood map --sig` lookup.
2. **Design**: lock ownership (`borrow` vs `mut` vs `move`), return-first signature
   `fn f(x: T) -> U needs { S } fails { E }`, and security/perf gates
   (`std.SecureMap`, `crypto.awslc` + `allow_ffi: true` + `caps: [.Random]`, `@budget`).
3. **Edit**: minimal vertical slice, one statement per line, `//` or `///` comments ONLY.
   No `.unwrap()`, no `let mut`, no `@derive(Clone)`, no `.push_str(` on `str`.
   Test-only helpers are `priv fn` (bare `fn` triggers `unwired_export`).
4. **Exit gate**: `blood_loop.sh` PASS (or manual `blood check` + `blood lint --fix --dry-run`
   + `blood lint --dead` + zero banned patterns); `blood build` for deliverables.
5. **Ratchet**: same diagnostic twice -> add one verified `diagnostic -> fix` line to
   `rules/traps.md`; keep `SKILL.md` strictly under 100 lines.

## 4. First-Try Syntax & Ownership Checklist
- Bindings: `let` (no `let mut`). Params: bare borrow vs `mut` vs `move`; pass `mut x`/`move x` at call sites.
- Strings: `s.push(t)` (NOT `.push_str`). `s[a..b]` has type `str` and borrows `s`;
  write `let v: view str = s[a..b]` for a zero-alloc view. `.clone()` owns a `str`;
  `.to_owned()` is for `view str` / `view T` only.
- Effects: return type FIRST — `fn f(x: T) -> U needs { S } fails { E }`; tests infer `fails`.
  Handle via `?`, `??`, qualified `catch`, or `try f()`. No trailing `_ =>` when exhaustive.
- Collections & loops: no aliasing in `for x in mut xs` (no push/remove of the source);
  no stored `fn(..)` capture; no `layer` mut-borrow; `get_view` -> `get_cloned(i)` for generic clone.
- Enums & secrets: plain `match` copies payloads; `match move` deep-clones recursive tails
  (use `Box` + `.take()` or an index arena with a bounded loop); `std.crypto.Secret<T>` is linear
  (`from_mut` -> `with_bytes` -> `.wipe()`), scratch buffers use `std.mem.volatile_zero`.
- Tests & cleanup: `test "..."` shares the `fn` namespace; `defer` runs on structured exits
  (not traps); `@budget` goes on a `fn`, not on a `test`; `blood test` exit 2 is not green.
- v0.0.29+ deltas (verified on v0.0.30): `@sealed` stricter impl visibility (`~impl:` reserved in
  store keys; no `pub impl`); `std.Log.Sim` for log tests; `Ffi.links` per-target linking
  (`blood rewrite --pass ffi-links --apply`); `crypto.awslc` needs `allow_ffi: true` +
  `caps: [.Random]` (`tls.awslc`: `caps: [.Fs, .Random]`); headers emit `BLOOD_ALIGNAS(N)` for
  over-aligned fields (`@align(32)` on the field, not the struct).

## 5. Lazy Lookup Router (Symptom / Task -> Single Read)
- Syntax / borrow / effect / enum compiler error -> `rules/first-try.md` or grep `rules/traps.md`
- Need CLI flag, package lookup, or offline guide card -> `rules/cli-routing.md`
- Untrusted map keys, crypto, TLS, FFI, `BLOOD_ALIGNAS` -> `rules/security-ffi.md`
- `@budget`, `blood bench`, `blood profile`, `pkg/verify`, `std.Log.Sim` -> `rules/perf-verify.md`
- Working minimal proof packages (all `blood test` green) -> `examples/`
- Version bump / migration -> `tools/sync_blood.sh`; repo truth -> `tools/verify_skill.py`
