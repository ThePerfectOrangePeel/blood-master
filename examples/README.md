# examples — minimal compiler-verified proof packages

Every folder here is a real Blood package (or workspace) verified on CI with
`blood test` + `blood check` + `blood lint` (and `verify.sh` where present).

| Example | Proves |
|---|---|
| `firsttry/` | `view str` slice, `mut`/`move` Vec params, `s.push`, `get_cloned`, `defer` on failure |
| `effects/` | custom services + `provide` layers, return-first `needs`/`fails`, qualified `catch` arms |
| `security/` | `std.SecureMap` on untrusted keys, `Secret.from_mut`/`with_bytes`/`wipe`, `volatile_zero` |
| `awslc/` | `crypto.awslc` wiring with `allow_ffi: true` + `caps: [.Random]`, HMAC + `ct_eq` |
| `verifylog/` | `pkg/verify` finite-state `Model` proof, `verify.property` shrinking, `std.Log.Sim` assertions |
| `ffi_align/` | `Ffi.links` per-target manifest, clean `ffi-links` rewrite preview, `BLOOD_ALIGNAS` header |
| `budget_bench/` | `@budget(max_heap_allocs: 0, max_buffer_copies: 0)`, `bench_*`, `blood build` + `blood profile` |
| `sealed/` | two-member workspace, `@sealed` struct/trait, impl visibility without `pub impl` |
| `clijson/` | `@derive(std.Json)` round-trip and `@derive(cli.Command)` parsing |

Run one locally:

```sh
export PATH="$HOME/.blood/bin:$PATH"
cd examples/firsttry && blood test && blood check && blood lint
```
