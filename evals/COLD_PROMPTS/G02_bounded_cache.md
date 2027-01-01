# G02 — Bounded cache with zero-heap lookup

Implement the bounded cache in the `boundedcache` Blood package (`cache.blood`).

Requirements:
- `put(mut map: std.SecureMap<str, u64>, cap: u64, key: str, value: u64)` inserts `key`/`value` only when `key` is already present or `map.len() < cap` (never grows past `cap`; updating an existing key stays within the cap).
- `cached(map: std.SecureMap<str, u64>, key: view str) -> bool` probes the map with no heap allocation and is guarded by `@budget(max_heap_allocs: 0, max_buffer_copies: 0)`.
- Use `std.SecureMap` (unseeded `Map`/`Set` are not acceptable on these keys) and keep the declared signatures.
