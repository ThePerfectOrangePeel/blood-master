# AUDIT_PACKET — blood-master

Generated: 2027-01-01T07:30:20+00:00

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
| wall-clock s | 20.39 | 14.15 |

- `baseline` calls.jsonl: records `97`, doc/guide lookups `0`, repeated doc lookups `0` (context-bloat waste)
  - slowest: test (1128 ms); test (1115 ms)
  - failing: test x16; pkg lock x1
- `master` calls.jsonl: records `68`, doc/guide lookups `0`, repeated doc lookups `0` (context-bloat waste)
  - slowest: test (1098 ms); check (776 ms)

## 3. Repeated diagnostics & remaining failures

- x1: `refused task.value slice borrows without clone: [check] rejected dot_call: no method '.to_owned' on 'str' (task.value_of)`
- x1: `hint: '.to_owned()' converts a 'view' (such as 'view str') to an owned value (slices '[T]' use '.to_vec()'); 'str' and 's[a..b]' w`
- x1: `anti-cheat: sources: banned pattern /\.to_owned\(/; sources: missing required pattern /view str/`
- x1: `refused task.vector transforms via mut param and move return: [access] rejected aliased_loop_source: cannot mutate 'xs' while iter`
- x1: `anti-cheat: sources: banned pattern /for\s+\w+\s+in\s+mut\s+\w+\s*\{[^}]*\.push\(/`
- x1: `anti-cheat: sources: banned pattern /next:\s*List\b/; sources: missing required pattern /Box<List>/; sources: missing required pat`
- x1: `refused request: [load] rejected syntax_error: expected braced item body (task_tests.blood)`
- x1: `25 / priv fn stamp(key: str) needs { Store, Clock } fails { StoreError } -> u64 {`
- master failing tasks: none

## 4. Repo state & rule files

- commit: 579c215 chore: finalize blood-master-v1 (compiler gaps, sync --check, agent wiring, isolation guard)
- commit: b91942c chore: record blood-master verification results [skip ci]
- commit: 19f5b1d chore: finalize audit packet diagnostics aggregation and history depth
- commit: c0bde21 chore: record blood-master verification results [skip ci]
- ratchet rounds (rules/traps.md, rules/, evals/tasks.json): 579c215 chore: finalize blood-master-v1 (compiler gaps, sync --check, agent wiring, isolation guard) / c8cd071 docs: honest H2 cascade note and multi-file probe; packet/sync update
- rounds diff --stat (HEAD~4..HEAD): 23 files changed, 834 insertions(+), 265 deletions(-)
- last commit stat: .github/workflows/blood-master.yml / 12 +++++; SKILL.md / 10 ++--; evals/run_eval.py / 4 ++; rules/traps.md / 21 ++++-----; tools/make_audit_packet.py / 8 ++++; tools/sync_blood.sh / 47 ++++++++++++++++---; tools/verify_repo.py / 65 ++++++++++++++++++++++++++; tools/wire_agents.sh / 96 ++++++++++++++++++++++++++++++++++
- working diff --stat: .relay/SYNC_DELTA.md / 2 +- .relay/live/calls-head.txt / 6 +- .relay/live/eval-run.txt / 4 +- .relay/live/smoke-json.txt
- rules/cli-routing.md: 63 lines, sha256 c156bfa421e6
- rules/first-try.md: 101 lines, sha256 e8ee60d3375b
- rules/perf-verify.md: 116 lines, sha256 c45501d61e9a
- rules/security-ffi.md: 117 lines, sha256 49bde6914641
- rules/traps.md: 77 lines, sha256 2ac049b5d128
- SKILL.md lines: 62 (<150 gate: PASS)

## 5. Unverified items & known compiler gaps

- rules/traps.md rows marked [UNVERIFIED]: 10 of 35 diagnostic rows
  - 'view_escapes' / 'moved_read_param' [UNVERIFIED]
  - 'dot_call': 'str' has no 'push_str' [UNVERIFIED]
  - 'dot_call': '.unwrap()' does not exist [UNVERIFIED]
  - 'duplicate_definition': test title equals 'fn' name [UNVERIFIED]
- gap: Crypto/TLS remain unaudited pre-alpha ('crypto.Unaudited' / 'tls.Unaudited').
- gap: No guaranteed tail-call elimination; use bounded 'loop' + 'continue'.
- gap: 'match move' on an implicitly recursive unboxed enum deep-clones extracted tails; use
- gap: No 'dyn', associated types, generic trait methods, 'Map.iter()', or 'String'; use enums,
- gap: Traps skip 'defer' cleanups (documented); a wipe in 'defer' does not run after a trap.
- CLI verification: fails=0
- example verification failures: 0
- eval isolation: ISOLATION FAIL fixture_examples=0 tempdir_default_system_tmp=True source_examples_refs=3 workdir=system-tmp-outside-repo
- sync drift check: SYNC_CHECK PASS rc=0 sim_rc=1

## 6. Paths

- `blood-master/` = repository root (overlay skill folder: SKILL.md, rules/, examples/, evals/, tools/)
- installed skill pointer: `AGENTS.md` + `README.md` (copy/symlink beside official `share/skill/`, e.g. `~/.blood/toolchains/<ver>/share/skills/blood-master`)
- official skill untouched: `~/.blood/toolchains/<ver>/share/skill/`
- wired: `/home/runner/.blood/toolchains/v0.0.30/share/skills/blood-master -> /home/runner/work/blood-master/blood-master (symlink)`

