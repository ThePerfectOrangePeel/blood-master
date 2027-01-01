# security-ffi — untrusted keys, audited crypto, FFI links and headers

Read this file for: untrusted map keys, crypto/TLS wiring, `Secret`, FFI blocks, `Ffi.links`,
`BLOOD_ALIGNAS(N)`, or capability grants.

## 1. Untrusted map keys -> `std.SecureMap`

`std.Map`, `std.Set`, `std.OrderedMap` hash with a fixed unseeded hash (HashDoS). Use
`std.SecureMap<K, V>` (SipHash-1-3, random `SipKey`) for request data, headers, file paths and
any attacker-chosen keys. In `caps: []` code use `std.BTreeMap` / `std.BTreeSet`.

```blood
namespace snippet;

priv fn counts(keys: [str]) -> std.SecureMap<str, u64> needs { std.sys.Random } fails { std.sys.IoError } {
    let m: std.SecureMap<str, u64> = std.SecureMap.new<str, u64>()?
    for i in 0..keys.len() {
        let k = keys[i]
        let cur: u64 = m.get_cloned_str(k) ?? 0
        m.insert(k.clone(), cur + 1)
    }
    m
}
```

- `SecureMap.new` needs `std.sys.Random` and fails `std.sys.IoError`.
- `get` / `get_cloned` clone; `get_view` / `get_view_str` borrow; `contains_str` and
  `ensure_str` probe by borrowed view with zero allocation.
- `std.SecureMap<T, ()>` is a set.

## 2. Audited crypto: `crypto.awslc` (+ `tls.awslc`)

`pkg/crypto` has **no default backend**. `crypto.Unaudited` / `tls.Unaudited` are pure-Blood,
unaudited, test-only. Production apps wire AWS-LC:

```blood
Package {
    name: "app"
    caps: [.Random]
    deps: [
        Dep { name: "crypto", source: .Blood }
        Dep { name: "crypto.awslc", source: .Blood, allow_ffi: true, caps: [.Random] }
    ]
}
```

```blood
namespace snippet;

priv fn issue(secret: [u8], msg: [u8]) -> [u8; 32] needs { crypto.Crypto } fails { crypto.Error } {
    let tag: [u8; 32] = crypto.hmac.sha256(secret, msg)?
    tag
}

test "aws-lc hmac round-trip" {
    provide { crypto.awslc.Sys, crypto.awslc.Live } {
        let tag = issue(b"secret-key", b"msg")?
        assert std.crypto.ct_eq(tag, tag)
    }
}
```

- `crypto.awslc` declares `caps: [.Random]`; every downstream `Dep`/`Grant` must grant it and
  set `allow_ffi: true`. `tls.awslc` declares `caps: [.Fs, .Random]` (also `allow_ffi: true`).
- Transitive dependency grants go in the root manifest:
  `Grant { via: ["http", "tls"], source: .Blood, caps: [.Fs, .Random], allow_ffi: true }`.
- `crypto.awslc.Live` does not need `std.sys.Random` in `needs` and ignores mocked randomness.
- Compare MAC tags with `std.crypto.ct_eq` rather than `==`.
- Entropy comes from `std.sys.Random.bytes(n) -> Vec<u8> fails { std.os.Errno }`; wipe
  temporary key buffers with `std.mem.volatile_zero` / `std.crypto.Wipe`.

### Secrets: `std.crypto.Secret<T>`

`Secret<T>` is `linear`: it must be consumed exactly once (`secret.wipe()`), or the compiler
reports `linear_not_consumed`. Borrow bytes with `Secret.with_bytes(secret, { b => .. })` and
avoid copying payloads out via patterns (plain `match` copies enum/scalar payloads). Zero
scratch buffers with `std.mem.volatile_zero(mut buf)`.

## 3. FFI manifest and `Ffi.links`

`extern service`, `@export`/`@c_fn`, and `std.os.Libc` need `ffi: Ffi { symbols: [...] }`
(exact or trailing `*`; `"@indirect"` is not matched by `*`). External FFI deps need
`allow_ffi: true` on the `Dep` or root `Grant`.

Per-target linking (v0.0.29+) uses `Ffi.links`:

```blood
ffi: Ffi {
    symbols: ["acme_*"]
    links: [
        Link { libs: ["m"] }                       // every target
        Link { target: "linux-x64", libs: ["dl"] } // canonical target
        Link { target: "apple", frameworks: ["Foundation"] }
        Link { target: "linux", ld_flags: ["-pthread"] } // lowercase OS word
    ]
}
```

- Selector: omitted (all), `"apple"`, one of the lowercase OS words (`linux`, `macos`,
  `windows`, ...), or a canonical target name (`linux-x64`, `macos-arm64`, `wasm32-wasi`).
- Legacy `common:` / `macos:` / `linux:` / `windows:` sections still parse during cutover;
  migrate with `blood rewrite --pass ffi-links --apply` (omit `--apply` to preview).
- A comment inside or bordering a legacy OS section blocks the pass (fail-closed); move it.
- `Link` fields: `c_sources`, `include_dirs`, `c_flags`, `libs`, `lib_dirs`, `frameworks`,
  `ld_flags`. `Ffi.archives` entries name `target`, `url`, `sha256` (pinned, verified).

## 4. `BLOOD_ALIGNAS(N)` and headers

`--emit-header` and `@derive(abi.C)` emit guarded `BLOOD_ALIGNAS(N)` (not bare C11
`_Alignas(N)`) for over-aligned fields and non-native SIMD fallback lanes; a struct-level
`@align(N)` emits `BLOOD_ALIGN(N)` on the C struct specifier. `BLOOD_ALIGNAS` and
`blood_alignas_defined` are reserved names. Check a field's portable macro in a test:

```blood
namespace snippet;

@repr(C)
@derive(abi.C, Copy)
pub struct AlignedFields {
    pub tag: u64
    @align(32) pub value: u64
}

test "portable alignment macro" {
    let decl = abi.C.c_decl(Option<AlignedFields>.None)
    assert decl.contains("BLOOD_ALIGNAS")
}
```

(`abi` is `pkg/abi`: add `Dep { name: "abi", source: .Blood }`.)

## 5. Capability checklist before finishing

- [ ] No `crypto.Unaudited` / `tls.Unaudited` in production paths.
- [ ] `allow_ffi: true` + `caps: [.Random]` (and `.Fs` for TLS) on `crypto.awslc` / `tls.awslc`.
- [ ] No unseeded `Map`/`Set`/`OrderedMap` on request/user-controlled keys.
- [ ] `SecureMap.new` callers have `std.sys.Random` in `needs` and a provider in tests.
- [ ] `Secret` values are wiped (linear consumption) and scratch buffers use `volatile_zero`.
- [ ] FFI manifests use `links:` (not legacy OS keys) and pass the `ffi-links` rewrite preview.
