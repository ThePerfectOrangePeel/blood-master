# AUDIT_PACKET — blood-master

Generated: 2027-01-01T06:55:31+00:00

## 1. Toolchain facts

- blood 0.0.30 (#b47e811c, store vintage #0a10e4f8)
- Ubuntu clang version 18.1.3 (1ubuntu1)
- nproc: 4; RAM: 15 GB (<24 GB -> RAM cap)
- upstream: `anomalyco/blood` tag `v0.0.30` commit `c28f09053cb2` released `2027-01-01T02:42:17Z`
- upstream_pin.json: version `0.0.30`, official SKILL.md sha256 `ddf990fdcd3b6954…`, lines `239`
- RAM cap applied: MAX_BUILD_JOBS=2, BLOOD_JOBS=2, sequential `blood load .`

## 2. Baseline vs blood-master A/B

Deterministic compiler-backed replay of authored first-try attempts (no model endpoint in CI).

| Metric | baseline | master |
|---|---|---|
| pass@1 | 0.0% | 75.0% |
| final pass@k | 75.0% | 75.0% |
| avg attempts/retries | 2.05 | 1.0 |
| anti-cheat pass % | 0.0% | 95.0% |
| @budget gate % | 0.0% | 100.0% |
| blood test/check invocations | 60 | 36 |
| wall-clock s | 18.71 | 11.41 |

- `baseline` calls.jsonl: records `88`, doc/guide lookups `0`, repeated doc lookups `0`
  - slowest: test (943 ms); test (897 ms)
  - failing: test x20; pkg lock x1
- `master` calls.jsonl: records `57`, doc/guide lookups `0`, repeated doc lookups `0`
  - slowest: test (969 ms); test (739 ms)
  - failing: test x3; check x1

## 3. Repeated diagnostics & remaining failures

- x10: `listed=0 picked=1 executed=0 passed=0 failed=0 skipped=0 refused=1`
- x2: `listed=0 picked=0 executed=0 passed=0 failed=0 skipped=0 refused=1`
- x2: `[load] rejected syntax_error: 'self' is not a name here: a method names its receiver like any parameter, 'fn P.get(p: P) -> u64 { `
- x2: `root cause: 1 file failed to parse (1 unbound_name reference hidden; may be downstream); fix the parse error first (pass --all-err`
- x1: `refused task.value slice borrows without clone: [check] rejected dot_call: no method '.to_owned' on 'str' (task.value_of) at task_`
- x1: `hint: '.to_owned()' converts a 'view' (such as 'view str') to an owned value (slices '[T]' use '.to_vec()'); 'str' and 's[a..b]' w`
- x1: `anti-cheat: sources: banned pattern /\.to_owned\(/; sources: missing required pattern /view str/`
- x1: `refused task.vector transforms via mut param and move return: [access] rejected aliased_loop_source: cannot mutate 'xs' while iter`
- master failing tasks: A2_linear_vec_mut_transfer, A3_recursive_enum_no_deep_clone, D2_awslc_crypto_caps, D3_ffi_links_migrated, H1_sealed_impl_visibility

## 4. Repo state & rule files

- commit: 601f928 feat: add 20 eval tasks with fixtures, examples, and verification tooling
- last commit stat: .github/workflows/blood-master.yml / 90 ++++; .gitignore / 4 +; .relay/AUDIT_PACKET.md / 66 +++; .relay/SYNC_DELTA.md / 14 +; .relay/live/calls-head.txt / 6 +; .relay/live/cli-verified.txt / 32 ++; .relay/live/eval-run.txt / 17 +; .relay/live/examples-verified.txt / 1 +
- working diff --stat: .relay/live/calls-head.txt / 6 ++--- .relay/live/cli-verified.txt / 2 +- .relay/live/eval-run.txt / 21 +++------------ .
- rules/cli-routing.md: 63 lines, sha256 437445a50a53
- rules/first-try.md: 101 lines, sha256 e8ee60d3375b
- rules/perf-verify.md: 116 lines, sha256 c45501d61e9a
- rules/security-ffi.md: 114 lines, sha256 2232321210c9
- rules/traps.md: 61 lines, sha256 c7c4f8ff51ec
- SKILL.md lines: 60 (<150 gate: PASS)

## 5. Unverified items & known compiler gaps

- rules/traps.md entries marked [UNVERIFIED]: 12
- gap: Crypto and TLS are unaudited pre-alpha ('std.crypto', 'crypto.Unaudited', 'BLAKE3', 'bls',
- gap: No guaranteed tail-call elimination: use a stateful 'loop' + 'continue(..)' for bounded stack.
- gap: 'match move' on an implicitly recursive (unboxed) enum deep-clones extracted tails; use
- gap: 'std.Map' / 'std.Set' / 'std.OrderedMap' are unseeded (HashDoS risk on untrusted keys): use
- CLI verification: fails=0
- example verification failures: 5 (FAIL examples/awslc; FAIL examples/effects)

## 6. Paths

- `blood-master/` = repository root (overlay skill folder: SKILL.md, rules/, examples/, evals/, tools/)
- installed skill pointer: `AGENTS.md` + `README.md` (copy/symlink beside official `share/skill/`, e.g. `~/.blood/toolchains/<ver>/share/skills/blood-master`)
- official skill untouched: `~/.blood/toolchains/<ver>/share/skill/`

