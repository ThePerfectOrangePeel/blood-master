# G06 — Three-file effect-injected service

Complete the `effectflow` package split across `services.blood`, `layers.blood`, and `work.blood`.

Requirements:
- Services `Store.load(key) -> u64 fails { KeyError }` and `Clock.now_ms() -> u64` are declared in `services.blood`; in-memory `Store.Memory` (`alpha -> 10`, `beta -> 20`, otherwise fails `KeyError`) and fixed `Clock.Fixed` (`100`) live in `layers.blood`.
- `stamp(key: str) -> u64 needs { Store, Clock } fails { KeyError }` returns `Clock.now_ms() + Store.load(key)?` (return-first signature order).
- `safe(key: str) -> u64 needs { Store, Clock }` handles `KeyError` with an exhaustive qualified `catch` and returns `0` on failure.
- Tests must run with `provide { Store.Memory, Clock.Fixed }` and verify both success and failure paths.
