# AUDIT_PACKET — blood-master

Generated: 2027-01-01T06:43:12+00:00

## 1. Toolchain facts

- blood 0.0.30 (#b47e811c, store vintage #0a10e4f8)
- Ubuntu clang version 18.1.3 (1ubuntu1)
- Mem: 15 1 13 0 1 14
- 4
- VER=0.0.30
- TOOL=/home/runner/.blood/toolchains/v0.0.30
- upstream: `anomalyco/blood` tag `v0.0.30` commit `c28f09053cb2`
- upstream_pin.json: version `0.0.30`, official SKILL.md sha256 `ddf990fdcd3b6954…`, lines `239`
- RAM cap: 16 GB runner < 24 GB -> MAX_BUILD_JOBS=2, BLOOD_JOBS=2, sequential `blood load .`

## 2. Baseline vs blood-master A/B

Deterministic compiler-backed replay of authored first-try attempts (no model endpoint in CI).

| Metric | baseline | master |
|---|---|---|
| pass@1 | n/a | n/a |
| final pass@k | n/a | n/a |
| avg attempts/retries | n/a | n/a |
| anti-cheat pass % | n/a | n/a |
| @budget gate % | n/a | n/a |
| blood test/check invocations | n/a | n/a |
| wall-clock s | n/a | n/a |

- `baseline` calls.jsonl: records `0`, doc/guide lookups `0`, repeated doc lookups `0`
- `master` calls.jsonl: records `0`, doc/guide lookups `0`, repeated doc lookups `0`

## 3. Repeated diagnostics & remaining failures

- none recorded
- master failing tasks: none

## 4. Repo state & rule files

- commit: 2bf6987 chore: fix new --name, calls parser, guide topics; add eval harness and tools
- last commit stat: .github/workflows/blood-master.yml / 90 +++++++; .gitignore / 4 +; .relay/SYNC_DELTA.md / 1 +; .relay/live/calls-head.txt / 6 +; .relay/live/guide-list.txt / 20 ++; .relay/live/help-all.txt / 29 ++; .relay/live/help.txt / 19 ++; .relay/live/migrations-ls.txt / 11 +
- working diff --stat: .relay/live/calls-head.txt / 8 ++++---- .relay/live/new-out.txt / 8 +++++++- .relay/live/smoke.txt / 32 ++++++++++++++++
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
- CLI verification: fails=?
- example verification failures: 0

## 6. Paths

- `blood-master/` = repository root (overlay skill folder: SKILL.md, rules/, examples/, evals/, tools/)
- installed skill pointer: `AGENTS.md` + `README.md` (copy/symlink beside official `share/skill/`, e.g. `~/.blood/toolchains/<ver>/share/skills/blood-master`)
- official skill untouched: `~/.blood/toolchains/<ver>/share/skill/`

