# G08 — C interop header and aligned struct round-trip

Complete the `cinterop` Blood package (`package.blood`, `layout.blood`, `api.blood`).

Requirements:
- `ScoreIn` is a `@repr(C)` `@derive(abi.C, Copy)` struct with `count: u64` and an over-aligned field `@align(32) value: u64`.
- `@export("cinterop_score") pub fn cinterop_score(s: ScoreIn) -> u64` returns `s.count + s.value`.
- `package.blood` declares `abi` and per-target `Ffi.links` (an all-target `Link { libs: ["m"] }` plus a `linux-x64` link), and `ffi.symbols` admits `cinterop_score`.
- The package must pass `blood test`, `blood check`, `blood lint`; the generated C header must compile with `clang -fsyntax-only` and contain `BLOOD_ALIGNAS`.
