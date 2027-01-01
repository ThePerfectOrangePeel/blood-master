# G03 — Framed binary codec with shrinking round-trip proof

Implement the framed binary codec in the `framecodec` Blood package (`types.blood`, `codec.blood`).
The package already has `verify` in `test_deps`.

Frame format: one magic byte `0xa5`, one length byte (`data.len()` must fit in `u8`), then the payload bytes.
- `encode(b: Blob) -> Vec<u8>` produces that frame.
- `decode(raw: [u8]) -> Blob fails { std.Malformed }` validates magic, length and exact size, failing `std.Malformed { at: 0 }` on malformed input; valid frames round-trip.
- Keep the declared types/signatures. A seeded `verify.property` round-trip test and a malformed-input corpus (empty, bad magic, truncated) must pass.
