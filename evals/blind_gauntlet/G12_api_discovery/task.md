# G12 — Discover and use live std.enc hex helpers

Complete the `apidiscover` package (`digit.blood`, `nibble.blood`) using the real live `std.enc`
API from the pinned Blood toolchain (inspect the std package or run `blood show --docs` / `blood map`
to find the exact helper names; do not reimplement them by hand).

Requirements:
- `hex_digit(v: u8) -> u8` returns the lowercase ASCII hex digit for the low nibble (`10 -> 97`, `15 -> 102`) using `std.enc.hex_digit_lower`.
- `hex_nibble(b: u8) -> Option<u8>` returns `Some(0..=15)` for ASCII hex digits of either case and `None` otherwise, using `std.enc.hex_nibble`.
- Keep the declared signatures and pass the acceptance tests.
