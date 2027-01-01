# G09 — Secret token signer with audited HMAC

Complete the `secretsign` package (`package.blood`, `sign.blood`, `verify.blood`).

Requirements:
- Use `crypto.awslc` as the production crypto backend: the manifest must grant `allow_ffi: true` and `caps: [.Random]` on the `crypto.awslc` dependency (plus the direct `crypto` dependency), and no production source or manifest may reference `crypto.Unaudited` or `tls.Unaudited`.
- `sign_with_wipe(mut key: [u8; 32], msg: [u8]) -> Signed needs { crypto.Crypto } fails { crypto.Error }` computes the HMAC-SHA-256 tag, wraps the key in `std.crypto.Secret<[u8; 32]>` via `from_mut`, reads its length through `with_bytes`, zeroes a scratch buffer with `std.mem.volatile_zero`, wipes the secret (`secret.wipe()`), and returns the tag plus `key_len`.
- `tag_matches(key: [u8], msg: [u8], tag: [u8; 32]) -> bool needs { crypto.Crypto }` verifies with `std.crypto.ct_eq`.
- Tests provide `{ std.sys.Random.Live, crypto.awslc.Sys, crypto.awslc.Live }` and check positive/negative tag verification and that the original key bytes were wiped.
