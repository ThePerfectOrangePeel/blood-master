# G07 — Legacy FFI/visibility refactor

Modernize this legacy Blood package with a minimal, surgical diff. The package uses old-style
`common:`/`linux:` FFI link sections, a struct-level alignment attribute that does not emit the
portable field macro, and an outdated `impl` visibility modifier.

Requirements:
- Migrate `package.blood` to per-target `Ffi.links` (`Link { libs: ["m"] }` plus a `linux-x64`
  entry) with `blood rewrite --pass ffi-links` reporting a clean preview (`0 files would change`).
- Move the 32-byte alignment onto the `Pair.value` field so `abi.C.c_decl(...)` contains `BLOOD_ALIGNAS`.
- Fix `impl Marker for Tag` visibility (no `pub impl`/`priv impl`).
- Keep all existing names, exports, and behavior; do not reformat or rewrite untouched lines.
