# traps — diagnostic -> verified 1-line fix

Every row marked `[OBSERVED]` was captured from a live run against the pinned `blood`
binary (recorded in `.relay/live/` and `evals/report.json`). `[UNVERIFIED]` marks an entry
from upstream docs that the harness has not reproduced yet.

## Checker / loader fixes

| Diagnostic (exact or code) | Verified 1-line fix |
|---|---|
| `[load] rejected syntax_error: Blood has no \`/*\` block comments; write each line as a \`//\` comment` | Replace `/* .. */` with `//` (or `///` doc) lines. |
| `[load] rejected syntax_error: expected braced item body` [OBSERVED] | Put `-> U` first: `fn f(x: T) -> U needs { S } fails { E }` (never `needs`/`fails` before `-> U`). |
| `[check] rejected dot_call: no method \`.to_owned\` on \`str\`` [OBSERVED] | Keep the slice as `let v: view str = s[a..b]` / `-> view str`; `.to_owned()` only converts views. |
| `[access] rejected aliased_loop_source: cannot mutate \`xs\` while iterating over it` [OBSERVED] | Do not push/remove the loop source inside `for x in mut xs`; use `for i in 0..xs.len()` or split passes. |
| `[check] rejected layer_captures_borrow: a layer cannot capture a \`mut\` parameter` [OBSERVED] | Give layer params `view`/`move`, or hold state in `Mutex<T>`/`Atomic<T>`. |
| `[check] rejected unhandled_failure: \`f\` raises \`E\`, which are not handled here` [OBSERVED] | Add `?`, `??`, `try .. catch`, or declare `fails { E }`. |
| `[check] rejected unreachable_catch_arm: a pattern in this \`catch\` arm can never match` [OBSERVED] | Delete the redundant trailing `_ =>` once every variant is covered. |
| `[check] rejected type_mismatch: expected \`T\`, found \`view T\`` [OBSERVED] | Use `Vec.get_cloned(i)` (or own the view with `.to_owned()`) instead of cloning through `get_view`. |
| `[check] rejected type_mismatch: expected \`u64\`, found \`u32\`: convert it with \`.to_u64()\`` [OBSERVED] | Fix the root binding's type (`let addend: u64 = 1`); do not patch `callee_facts` echoes. |
| `[check] rejected unhandled_failure: \`std.Map.get\` raises \`std.NotFound\`` [OBSERVED] | Use `m.lookup(k) ?? 0` / `get_view`, or handle `NotFound`; for untrusted keys use `std.SecureMap`. |
| `[load] rejected unbound_name: verify.Named` [OBSERVED] | Add the package to `test_deps` (`Dep { name: "verify", source: .Blood }`) or `deps` and run `blood pkg lock`. |
| `[check] rejected undeclared_dep: \`crypto.Error\` belongs to package \`crypto\`, which package \`task\`'s \`package.blood\` does not list in \`deps\` or \`test_deps\`` [OBSERVED] | Add `Dep { name: "crypto", source: .Blood }` beside the backend dep (`crypto.awslc`). |
| `[access] rejected linear_not_consumed: linear value must be consumed before scope exit` [OBSERVED] | Consume it (`secret.wipe()`, `TempDir.close(move t)`) before the scope exits. |
| `[check] rejected service_wiring: this call needs \`std.sim.Log\`, which the enclosing definition does not hold` [OBSERVED] | `provide { std.Log.Sim }` (it supplies both `std.Log` and `std.sim.Log`); not `std.Log.Null`. |
| `[load] rejected syntax_error: \`self\` is not a name here: a method names its receiver like any parameter` [OBSERVED] | Write `fn tag(x: Self) -> u64` (traits/impls use explicit `Self` params, not `self`). |
| `[load] rejected syntax_error: an \`impl\` cannot be marked \`pub\`; omit \`pub\`` [OBSERVED] | Write `impl Marker for Tag { .. }` (also no `priv impl` with an all-public head). |
| `package.blood: ffi.symbols does not admit C symbol task_value (named in task_tests.blood)` [OBSERVED] | Add the exported symbol (or a trailing `*` pattern) to `Ffi.symbols`. |
| `invalid Blood package name '_smoke': binary entry requires the final segment to start with a lowercase ASCII letter` [OBSERVED] | `blood new _smoke --name smoke`. |
| `untyped_literal` | Give a typed slot (`let x: u64 = 5`) or suffix (`5u64`). |
| `unhandled_failure` / `undeclared_failure` | Handle with `?`/`??`/`catch` or add the error type to `fails { .. }`. |
| `linear_not_consumed` | Consume linear values (`Secret.wipe()`, `TempDir.close(move t)`). |
| `view_escapes` / `moved_read_param` [UNVERIFIED] | Clone out via `Vec.get_cloned(i)`, or take the parameter by `move`. |
| `dot_call`: `str` has no `push_str` [UNVERIFIED] | Use `s.push(t)` on `str`; `.push_str` is on `std.bytes.Bytes`. |
| `dot_call`: `.unwrap()` does not exist [UNVERIFIED] | Use `?`, `??`, or `.unwrap_or(default)`. |
| `duplicate_definition`: test title equals `fn` name [UNVERIFIED] | Give the test a distinct title (spaces) or rename the fn. |
| `no_project` (exit 2) [UNVERIFIED] | Run `blood check`/`test` inside a folder with `package.blood`/`workspace.blood`. |
| `blood test` exit 2 | Zero tests matched — target a test file, fix `-k`, or add a seeded test for `--seeds`. |
| `callee_facts` cascade: `[access] unsupported construct: callee_facts` [UNVERIFIED] | Fix ONLY the first refused root body (stage `[access]` means an ownership/alias fault in the callee); rerun; never patch callers. |

## `callee_facts` cascade procedure

1. Run `blood check` once; keep the first diagnostic that is not a `callee_facts` echo.
2. Fix only that root definition (an ownership fault in the callee leaves it with no `FactsSig`).
3. Rerun `blood check` once; do not annotate or rewrite the caller echoes.

## Runtime traps -> fix

| Trap | Fix |
|---|---|
| `heap_budget_exceeded` (e.g. `in std.Vec.with_capacity`) [OBSERVED] | Remove allocation from the budgeted fn: no `Vec`/`Bytes`/`of_str`/`split`; parse by indexing `s.byte(i)`. |
| `buffer_copy_budget_exceeded` [UNVERIFIED] | Copy by slicing views (`[u8]` borrows) instead of cloning/`to_vec`. |
| `step_budget_exceeded` [UNVERIFIED] | Bound loops or move work out of the budgeted fn. |
| `integer_overflow` [OBSERVED] | Use `checked_add`/`wrapping_add`, `@overflow(wrap)`, or keep random inputs in range (`v * 2` traps on `u64`). |
| `bounds_check` (`v[i]` past end) [UNVERIFIED] | Check `i < v.len()` or use `v.get_view(i)`. |
| `assertion_failed` [OBSERVED] | Inspect the reported operands (`12 != 6`); `blood test --trace TEST` shows locals. |
| `utf8_boundary` [UNVERIFIED] | Slice on char boundaries (`std.text.floor_char_boundary`). |

## Known Compiler Gaps

Pre-alpha limitations and upstream doc drift observed against the pinned binary (not hidden
with invented rules):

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
- `blood test` runs tests natively by default; a test file refused at load reports exit 2 and
  zero picked tests, which is not green.
- Upstream docs describe `[lower] unsupported construct: callee_facts` echoes on callers of a
  refused callee; on v0.0.30 an ownership fault in a callee produced only the root diagnostic
  (`error: 1 definition(s) refused`) in `blood check` and `blood test` for single-file packages
  (`[UNVERIFIED]` echo; see `.relay/live/h2-cascade.txt`).
