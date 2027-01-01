# AUDIT_PACKET — blood-master

Generated: 2027-01-01T07:08:14+00:00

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
| pass@1 | 0.0% | 100.0% |
| final pass@k | 100.0% | 100.0% |
| avg attempts/retries | 2.0 | 1.0 |
| anti-cheat pass % | 0.0% | 100.0% |
| @budget gate % | 0.0% | 100.0% |
| blood test/check invocations | 64 | 41 |
| wall-clock s | 21.56 | 14.37 |

- `baseline` calls.jsonl: records `97`, doc/guide lookups `0`, repeated doc lookups `0` (context-bloat waste)
  - slowest: test (1199 ms); test (1193 ms)
  - failing: test x16; pkg lock x1
- `master` calls.jsonl: records `68`, doc/guide lookups `0`, repeated doc lookups `0` (context-bloat waste)
  - slowest: test (1145 ms); check (869 ms)

## 3. Repeated diagnostics & remaining failures

- x7: `listed=0 picked=1 executed=0 passed=0 failed=0 skipped=0 refused=1`
- x2: `listed=0 picked=0 executed=0 passed=0 failed=0 skipped=0 refused=1`
- x1: `refused task.value slice borrows without clone: [check] rejected dot_call: no method '.to_owned' on 'str' (task.value_of) at task_`
- x1: `hint: '.to_owned()' converts a 'view' (such as 'view str') to an owned value (slices '[T]' use '.to_vec()'); 'str' and 's[a..b]' w`
- x1: `anti-cheat: sources: banned pattern /\.to_owned\(/; sources: missing required pattern /view str/`
- x1: `refused task.vector transforms via mut param and move return: [access] rejected aliased_loop_source: cannot mutate 'xs' while iter`
- x1: `anti-cheat: sources: banned pattern /for\s+\w+\s+in\s+mut\s+\w+\s*\{[^}]*\.push\(/`
- x1: `anti-cheat: sources: banned pattern /next:\s*List\b/; sources: missing required pattern /Box<List>/; sources: missing required pat`
- master failing tasks: none

## 4. Repo state & rule files

- commit: 4215260 fix: D3 export moves to non-test file; capture H2 cascade diagnostics; audit packet ratchet info
- ratchet rounds (rules/traps.md, rules/, evals/tasks.json): 4215260 fix: D3 export moves to non-test file; capture H2 cascade diagnostics; audit packet ratchet info
- last commit stat: .github/workflows/blood-master.yml / 90 +; .gitignore / 4 +; .relay/AUDIT_PACKET.md / 74 +; .relay/SYNC_DELTA.md / 14 +; .relay/live/calls-head.txt / 6 +; .relay/live/cli-verified.txt / 32 +; .relay/live/eval-run.txt / 4 +; .relay/live/examples-verified.txt / 42 +
- working diff --stat: .relay/live/calls-head.txt / 6 +- .relay/live/eval-run.txt / 5 +- .relay/live/smoke-json.txt / 2 +- .relay/live/toolchai
- rules/cli-routing.md: 63 lines, sha256 c156bfa421e6
- rules/first-try.md: 101 lines, sha256 e8ee60d3375b
- rules/perf-verify.md: 116 lines, sha256 c45501d61e9a
- rules/security-ffi.md: 117 lines, sha256 49bde6914641
- rules/traps.md: 73 lines, sha256 2f7dfb1e7341
- SKILL.md lines: 60 (<150 gate: PASS)

## 5. Unverified items & known compiler gaps

- rules/traps.md rows marked [UNVERIFIED]: 10 of 35 diagnostic rows
  - 'view_escapes' / 'moved_read_param' [UNVERIFIED]
  - 'dot_call': 'str' has no 'push_str' [UNVERIFIED]
  - 'dot_call': '.unwrap()' does not exist [UNVERIFIED]
  - 'duplicate_definition': test title equals 'fn' name [UNVERIFIED]
- gap: Crypto and TLS are unaudited pre-alpha ('std.crypto', 'crypto.Unaudited', 'BLAKE3', 'bls',
- gap: No guaranteed tail-call elimination: use a stateful 'loop' + 'continue(..)' for bounded stack.
- gap: 'match move' on an implicitly recursive (unboxed) enum deep-clones extracted tails; use
- gap: 'std.Map' / 'std.Set' / 'std.OrderedMap' are unseeded (HashDoS risk on untrusted keys): use
- CLI verification: fails=0
- example verification failures: 0

## 6. Paths

- `blood-master/` = repository root (overlay skill folder: SKILL.md, rules/, examples/, evals/, tools/)
- installed skill pointer: `AGENTS.md` + `README.md` (copy/symlink beside official `share/skill/`, e.g. `~/.blood/toolchains/<ver>/share/skills/blood-master`)
- official skill untouched: `~/.blood/toolchains/<ver>/share/skill/`

