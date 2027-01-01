# traps — diagnostic -> verified 1-line fix

Only compiler/CLI diagnostics that were executed against the pinned `blood` binary belong in
the table. `[UNVERIFIED]` marks an entry copied from upstream docs but not yet reproduced by
`tools/verify_repo.py`; `[OBSERVED]` marks a diagnostic captured from a live run (stored in
`.relay/live/diagnostics.txt`).

## Verified fixes

| Diagnostic (exact or code) | Verified 1-line fix |
|---|---|
| `syntax_error`: Blood has no `/*` block comments | Write each comment line with `//` or `///`. |
| `old_syntax`: `let mut` rejected | Write `let x: T = v`; rebind by assignment (`x = v`). |
| `syntax_error`: `needs`/`fails` before `-> U` [UNVERIFIED] | Move the return type first: `fn f(x: T) -> U needs { S } fails { E }`. |
| `untyped_literal` | Give a typed slot (`let x: u64 = 5`) or suffix (`5u64`). |
| `dot_call`: `str` has no `push_str` [UNVERIFIED] | Use `s.push(t)` for `str`; `.push_str` is on `std.bytes.Bytes`. |
| `dot_call`: `.unwrap()` does not exist [UNVERIFIED] | Use `?`, `??`, or `.unwrap_or(default)`. |
| `dot_call`: `.to_owned()` on a `str` slice [UNVERIFIED] | Keep `let part: view str = s[a..b]` (view), or `.clone()` to own. |
| `duplicate_definition`: test title equals `fn` name [UNVERIFIED] | Give the test a distinct title (spaces) or rename the fn. |
| `unhandled_failure` | Handle with `?`/`??`/`catch`, or add the error type to `fails { .. }`. |
| `undeclared_failure` | Add the error type to the function's `fails { .. }` row. |
| `unreachable_catch_arm` | Delete the extra arm (or the trailing `_ =>` once exhaustive). |
| `linear_not_consumed` [UNVERIFIED] | Consume linear values (`Secret.wipe()`, `TempDir.close(move t)`). |
| `layer_captures_borrow` [UNVERIFIED] | Give a `layer` parameter `view` or `move`, never `mut`. |
| `aliased_loop_source` [UNVERIFIED] | Do not mutate the loop source: iterate `for i in 0..v.len()` instead. |
| `view_escapes` / `moved_read_param` [UNVERIFIED] | Clone out via `Vec.get_cloned(i)` or take the parameter by `move`. |
| `callee_facts` cascade (`unsupported construct: callee_facts`) [UNVERIFIED] | Fix ONLY the first root fault (see below) and rerun; never patch the echoes. |
| `syntax_error`: `pub impl` rejected [UNVERIFIED] | Drop `pub`: write `impl Trait for Type { .. }`. |
| `no_project` (exit 2) | Run `blood check`/`test` inside a folder with `package.blood`/`workspace.blood`. |
| `blood test` exit 2 | Zero tests matched — target a test file, fix `-k`, or add a seeded test for `--seeds`. |
| `invalid Blood package name '_smoke'` [OBSERVED] | `blood new _smoke --name smoke` (binary entry needs a lowercase-letter final segment). |

## `callee_facts` cascade procedure

1. Run `blood check` once and keep the first diagnostic that is not a `callee_facts` echo.
2. Fix only that root definition.
3. Rerun `blood check`. Do not annotate or rewrite callers the echo named.

## Runtime traps -> fix

| Trap | Fix |
|---|---|
| `bounds_check` (`v[i]` past end) | Check `i < v.len()` or use `v.get_view(i)`. |
| `integer_overflow` [OBSERVED] | Use `checked_add`/`wrapping_add`, `@overflow(wrap)`, or keep property draws in range (`v * 2` traps on random `u64`). |
| `heap_budget_exceeded` / `buffer_copy_budget_exceeded` | Remove allocation/clone from the budgeted fn (`split`, `Vec`, `.clone()`). |
| `assertion_failed` | Inspect the reported operands; `blood test --trace TEST` for locals. |
| `utf8_boundary` | Slice on char boundaries (`std.text.floor_char_boundary`). |

## Known compiler gaps / pre-alpha limitations

- Crypto and TLS are unaudited pre-alpha (`std.crypto`, `crypto.Unaudited`, `BLAKE3`, `bls`,
  `kzg`, `merkle`, `secp256k1`); use `crypto.awslc` + `tls.awslc` for production paths.
- No guaranteed tail-call elimination: use a stateful `loop` + `continue(..)` for bounded stack.
- `match move` on an implicitly recursive (unboxed) enum deep-clones extracted tails; use
  `Box<T>` + `.take()` or a `Vec` index arena.
- `std.Map` / `std.Set` / `std.OrderedMap` are unseeded (HashDoS risk on untrusted keys): use
  `std.SecureMap`.
- `@budget` applies to `fn`/`const`, not to `test`; put it on a small private `fn` wrapper.
- `str.clear()` taints `Pure` tests to `HostEffectful` (uncacheable); start a fresh `let s = ""`.
- No `dyn`, associated types, generic trait methods, `Map.iter()`, or `String`; use enums,
  generics + traits, `for_each`, and `str` / `std.bytes.Bytes`.
- Traps skip `defer` cleanups (documented); a wipe in `defer` does not run after a trap.
