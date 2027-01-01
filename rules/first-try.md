# first-try — Blood syntax, ownership and effect checklist

Grounded in `anomalyco/blood` v0.0.30 (`upstream_pin.json`). Read this file only when writing
fresh Blood or fixing a syntax/ownership/effect diagnostic.

## 1. Signatures and effects (return type FIRST)

```blood
namespace snippet;

pub struct TagError {
    pub code: u64
}

priv fn stamp(x: u64) -> u64 fails { TagError } {
    if x == 0 { fail TagError { code: 1 } }
    x + 1
}

test "return-first signature" {
    assert (stamp(4) ?? 0) == 5
}
```

```blood
// EXPECT_FAIL
namespace snippet;

pub struct BadError {
    pub at: u64
}

pub service Clock {
    fn now() -> u64;
}

pub fn bad(x: u64) needs { Clock } fails { BadError } -> u64 {
    x
}
```

- `-> U` comes first. `needs { .. }` then `fails { .. }` follow the return type. Writing
  `needs`/`fails` before `-> U` is wrong.
- `fails` names error structs/enums only (`invalid_error_type` otherwise). A `fail` whose type
  is not in the row is `undeclared_failure`; a `?` whose error is not handled is
  `unhandled_failure`.
- Tests infer their `fails` row. `test` blocks can use `?`, `provide`, and `assert`.
- `needs { S }` names services or composite layers only (never a concrete layer, value or fn —
  `effect_kind_mismatch`). Helpers that call host services must declare them; non-`main`
  functions are not capability roots (`service_wiring`).
- A root `main` provides default layers; tests write `provide { Layer } { .. }` explicitly.
- Single-service layer is bare: `provide { std.sys.Clock.Fixed }`; reserve `Service = Layer`
  for disambiguation.

## 2. Ownership and parameters

- `let x: u64 = 0` is mutable; `let mut` is rejected (`old_syntax`).
- Parameters: bare = read borrow, `mut` = exclusive borrow, `move` = owned.
  At call sites write `f(mut x)` / `f(move x)` (`convention_mismatch` otherwise); dot calls
  supply the receiver convention themselves.
- To return an owner from a borrowed heap parameter, take it by `move` or `.clone()`.
  Return `view T` to lend it instead; a view must not outlive its lender (`view_escapes`).
- Views: `view str` / `view T` are borrowed. Own a view with `.to_owned()`; `.clone()` on a
  `str` makes an owned copy (structural clone, no `@derive(Clone)`, no explicit
  `impl std.Clone`).
- Loops: `for x in xs` borrows; `for x in mut xs` mutates elements in place and forbids
  aliasing `xs` in the body (`aliased_loop_source` — e.g. no `xs.push(..)` inside it);
  `for x in move xs` consumes a `Vec` and hands items to the loop body.
- Indexing: `v[i]` borrows and traps `bounds_check`; `v.get(i)` clones and fails `NotFound`;
  `v.get_view(i) -> Option<view T>` borrows; `v.get_cloned(i) -> Option<T>` clones. Use
  `get_cloned(i)` when a generic `T: std.Clone` value must escape a `get_view` borrow
  (avoids `view_escapes` / `moved_read_param`).
- No `move v[i]`: use `std.Vec.replace(mut v, i, move x)` or `std.Vec.take(mut v, i)`.
- `linear` types (e.g. `std.crypto.Secret<T>`) must be consumed exactly once
  (`linear_not_consumed`, `linear_copy`). Prefer `Secret.from_mut` + `with_bytes` + `wipe`.

## 3. Strings, bytes, comments

- Build text in place: `s.push(t)` (not `.push_str`). `std.text.push_u64(mut s, n)` appends
  digits; `std.bytes.Bytes` has `.push_str`, `.push_bytes`, `.push_u64`, `.to_str()?`.
- `s[a..b]` on `str` has type `str` and borrows `s`; annotate `let part: view str = s[a..b]`
  so it stays a zero-allocation view. `s[a..b]` traps `utf8_boundary` on a split scalar.
- No `+` on `str`; use `"hi $name (${expr})"` or `s.push(..)`.
- Comments are `//` and `///` only; `/* */` is refused (`syntax_error`). One statement per
  line. No trailing `;` needed (allowed, not idiomatic).
- Char literals take the slot's integer type: `let c: u8 = ','`; `b'x'` does not exist.
- Literals need a type from slot/suffix: `let x: u64 = 5` or `5u64` (`untyped_literal`).

## 4. Failures, catch, options

- Struct error: `fail E { .. }`; enum error: `fail .Variant` or `fail Variant { .. }`.
- `?` propagates; `??` supplies a default for any failure/`.None`; `try f()` returns
  `Result<T, E>` (one error) or, with an `Option<T>` slot, maps concrete errors to `.None`.
- `catch` must cover every failure the body can raise (or end with `_ => ?` / `_ => v`).
  Qualify enum variants in arms: unit `E.V => ..`, record `E.V { .. } => ..`. Do not add a
  trailing `_ =>` when every case is already covered.
- Prefer `if x is .Some(v)` / `let .Some(v) = x else { .. }` over two-arm matches.

## 5. Tests, packages, lint

- `test "title" { .. }` shares the `fn` namespace: a test titled `foo` collides with
  `fn foo` (`duplicate_definition`). Titles with spaces never collide.
- `blood test` exit codes: 0 pass, 1 failure/trap, 2 = no tests matched (not green).
- Sibling `*_tests.blood` files are the normal place for tests; inline `test` blocks also work.
- Test-only helpers: `priv fn` (bare `fn` / `pub fn` reached only by tests triggers
  `unwired_export` in binary packages).
- Package manifest: `Package { name: "pkg" }` in `package.blood`; `namespace pkg` at the top of
  each file. Add deps with `Dep { name: "x", source: .Blood }`; test deps in `test_deps`.
- Formatting/visibility: `pub` on exported items/fields, `priv` on hidden ones. Bare items
  parse as public today; mark hidden items `priv`. `pub impl` and visibility on impl/layer
  ops are rejected in v0.0.29+ (`syntax_error`).

## 6. v0.0.29 / v0.0.30 deltas

- `@sealed` on a `trait`, non-extern `service` or `struct`: outside its home nobody can
  implement, provide a layer for, construct, update or destructure it. `priv impl` with an
  all-public head is `privacy_violation`; `~impl:` is reserved in store keys (do not name a
  test `"~impl:..."`).
- Scoped `check` / `test` / `build` stage only the target package's dependency closure onto
  per-package store heads in multi-package workspaces.
- `std.Log.Sim` captures structured logs in memory for tests (`std.sim.Log.events/spans`).
- `Ffi.links` lists `Link { target: "...", .. }` entries (see `rules/security-ffi.md`);
  migrate old OS keys with `blood rewrite --pass ffi-links --apply`.
- `crypto.awslc`: `Dep { name: "crypto.awslc", allow_ffi: true, caps: [.Random] }` (transitive:
  matching root `Grant`). `tls.awslc`: `caps: [.Fs, .Random]`. `crypto.awslc.Live` does not
  need `std.sys.Random` in `needs`.
- Upgrades: `CACHE_FORMAT` moved 47 -> 52; re-run `blood load .` after upgrading. Header
  emitters use `BLOOD_ALIGNAS(N)` instead of bare `_Alignas(N)`; `BLOOD_ALIGNAS` and
  `blood_alignas_defined` are reserved names.
