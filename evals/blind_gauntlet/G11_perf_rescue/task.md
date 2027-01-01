# G11 — Budgeted zero-heap rescue

The `perfrescue` package compiles and is functionally close, but its `@budget`-guarded core
allocates on every call and traps `heap_budget_exceeded`. Rescue performance without changing any
public signature.

Requirements:
- `@budget(max_heap_allocs: 0, max_buffer_copies: 0) priv fn parse_hex_u32(s: str) -> u64` must run with zero heap allocations and zero buffer copies (no `.clone()`, no `Vec`/`Bytes`/`of_str`/`split`).
- `pub fn checksum(text: str) -> u64` is the public API; keep its exact signature and the behavior `ff -> 255`, `0 -> 0`, invalid hex -> `std.u64.MAX`.
- `blood test` must pass without any `*_budget_exceeded` trap.
