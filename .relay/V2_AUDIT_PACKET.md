# V2_AUDIT_PACKET — blood-master
Generated: 2027-01-01T16:40:04Z

## 1. Honest audit of v1

- v1 `evals/run_eval.py` verdict: **SCRIPTED_FIXTURE** (not `REAL_LLM`).
- Proof: `evals/smoke_compiler.py` docstring says "No model endpoint is called"; report now records `harness_kind=SCRIPTED_FIXTURE`, `metric_kind=COMPILER_SMOKE`; `evals/tasks.json` carries authored `attempts` (baseline `["baseline","master"]`, master `["master"]`).
- Consequence: v1's 0/20 baseline vs 20/20 master figures were deterministic authored-fixture replay, not LLM generations; baseline pass@1 0%, avg_iterations 2.0, anti-cheat 0% all came from the authored baseline fixtures and master fallback. Renamed to `evals/smoke_compiler.py` with a `run_eval.py` compatibility wrapper.

## 2. Live toolchain, SHAs & CI

- live `blood --version`: `blood 0.0.30 (#b47e811c, store vintage #0a10e4f8)`
- pinned upstream: `anomalyco/blood` tag `v0.0.30` commit `c28f09053cb2fdabfd3bd6ee6aa8222ad3614309` official SKILL sha256 `ddf990fdcd3b6954d68ced200714067e38cd4de005b2ad1c4ba00a7b4b846565`
- tag `blood-master-v1` (untouched): `f0afd58601c0a20b71411f3964396e59ed7885bf`
- tag `blood-master-v2-rc1` (preserved): `e5b20957b31368bc91474c4eec659ce066ab43d5`
- candidate tag `blood-master-v2-rc2`: `0d5a27d5300094f439d4cbd18ad4f424ca07c126` (annotated; matches tested_head_sha)
- CI run: `databaseId=53167122891`, `url=https://github.com/ThePerfectOrangePeel/blood-master/actions/runs/53167122891`, `status: completed`, `conclusion: success (GREEN)`, `tested_head_sha=0d5a27d5300094f439d4cbd18ad4f424ca07c126`, `updatedAt=2027-01-01T16:40:04Z`
- final packet commit uses `[skip ci]` so `tested_head_sha` stays exact at the rc2 tag target.

## 3. Tool verification table

| Tool | Verification | Result |
|---|---|---|
| `tools/blood_audit.py` | blood_audit self-test: PASS caught=13/13 failures=0 | PASS |
| `tools/blood_loop.sh` | called by 12/12 gauntlet verify suites; first-root-fault truncation <=40 lines; exit-2 reproducer PASS (see G3 evidence) | PASS |
| `tools/verify_skill.py` | skill blocks=11 failed=0; dead_flags=0; stale_versions=0 | PASS |
| `tools/extract_traps.py` | TRAPS_MINE candidates=4 verified=4 promoted=0 upstream_files=20 calls_failing=1 | PASS |
| `tools/wire_agents.sh` | WIRE_IDEMPOTENCY PASS fake_home=/tmp/tmp.efJ5Eh0iZS fails=0 | PASS |

### G3 exit-2 evidence (verbatim `.relay/live/g3-exit2.txt`)

```text
G3_EXIT2_TEST
setup=temp package exit2probe with refused-at-load broken_tests.blood (block comment)
blood_test_cmd=blood test
blood_test_rc=2
blood_loop_cmd=bash tools/blood_loop.sh
blood_loop_rc=1
blood_loop_lines=11 (max 40)
blood_loop_output_begin
BLOOD_LOOP FAIL stage=test failures=5 calls=4
errors=5 (first root fault only; ignore cascade echoes)
blood test exit 2 = zero tests matched (NOT green)
refused request: [load] rejected syntax_error: Blood has no `/*` block comments; write each line as a `//` comment (broken_tests.blood) at broken_tests.blood:3:1
 --> broken_tests.blood:3:1
  |
3 | /* refused block comment at load (Blood has no block comments) */

listed=0 picked=0 executed=0 passed=0 failed=0 skipped=0 refused=1
audit:
broken_tests.blood:3 [block-comment] -> replace /* */ with // or /// lines
blood_loop_output_end
g3_exit2_status=PASS
```

## 4. blind_gauntlet scoreboard

- references: **12/12** PASS (`verify.sh` includes `blood_loop.sh` + `blood_audit.py`)
- mutants killed: **24/24** (MUTANT_KILL_RATE=1.0)
- live LLM eval: **NOT_RUN_NO_API_KEY** (harness `evals/live_eval.py` ready; no credentials in CI; no LLM lift claimed)
- cold prompts: `evals/COLD_PROMPTS/G01..G12.md` generated clean from `task.md`

## 5. Compiler-verified traps, safety & unverified items

- trap miner verified live candidates: unwrap_method, str_push_str, duplicate_test_fn_name, moved_read_param
- promoted to `[OBSERVED]`: unwrap_method, str_push_str, duplicate_test_fn_name, moved_read_param (rc2 rerun promoted_this_run=0; already observed)
- traps rows still `[UNVERIFIED]`: 6
- `callee_facts` remains `[UNVERIFIED]`: / 'callee_facts' cascade: '[access] unsupported construct: callee_facts' [UNVERIFIED] / Fix ONLY the first refused root body (stag
- compiler gaps preserved in `rules/traps.md` `## Known Compiler Gaps` (crypto/TLS unaudited, no guaranteed TCE, match move deep clone, test exit 2, callee_facts note).

### G5 safety evidence (verbatim `.relay/live/g5-safety.txt`)

```text
G5_SAFETY
upstream_pin_json_path=.relay/upstream_pin.json
pin_sha256=ddf990fdcd3b6954d68ced200714067e38cd4de005b2ad1c4ba00a7b4b846565
live_skill_path=/home/runner/.blood/toolchains/v0.0.30/share/skill/SKILL.md
live_skill_sha256=ddf990fdcd3b6954d68ced200714067e38cd4de005b2ad1c4ba00a7b4b846565
sha256_match=yes
share_skill_tree_before=1a41ca00f9808651b750abdb1b0adff348b8b960aca7b2b69d45c560835890e2
share_skill_tree_after=1a41ca00f9808651b750abdb1b0adff348b8b960aca7b2b69d45c560835890e2
share_skill_unchanged_after_wire_agents=yes
source_mutation_scope=tools/*.sh tools/*.py .github/workflows/*.yml evals/*.py evals/blind_gauntlet/*.py (excluding fake-HOME test_wire_agents.sh and audit_evidence.sh)
checked_files=19
mutating_hits=0
blood_sync_draft_only_file_lines:
  .github/workflows/blood-sync.yml:95:          BRANCH="blood-sync-v${VER}"
  .github/workflows/blood-sync.yml:98:          git checkout -b "$BRANCH"
  .github/workflows/blood-sync.yml:122:          git push origin "$BRANCH"
  .github/workflows/blood-sync.yml:128:            gh pr create --draft --base main --head "$BRANCH" --title "Upstream sync: anomalyco/blood ${VER}" --body "$BODY"
auto_merge_calls=0
g5_safety_status=PASS
```

## 6. Dead flags, stale 0.0.29 claims, bugs caught & fixed in v2

- dead flags/verbs found by live `blood --help-all` check: **0**
- stale pinned/current `0.0.29` claims in live specs: **0** (historical `v0.0.29+`/delta/migration notes retained)
- fixed: v1 evals/run_eval.py mislabeled deterministic authored-fixture replay as an A/B LLM eval; renamed to smoke_compiler.py with SCRIPTED_FIXTURE/COMPILER_
- fixed: CI caught verify_skill.py syntax error (blank line removed between stale-claim loop and pinned mention check) -> fixed; py_compile gate now covers all
- fixed: CI caught blind_gauntlet glob G[0-9][0-9] matching 0 suffixed task dirs -> changed to G[0-9][0-9]* and generated 12 clean COLD_PROMPTS
- fixed: CI caught verify_skill manifest verification smoke test colliding with helper fn name (test "ok" vs fn ok -> duplicate_definition) -> renamed test "sm
- fixed: CI caught bare '''blood 'ffi: Ffi' doc block failing as a code unit -> verify_skill now wraps ffi: blocks into a Package manifest and checks them live
- fixed: CI caught blind gauntlet references with external deps (G03/G04/G07/G08/G09) failing with 'needs blood pkg lock' -> blood_loop.sh now auto-runs 'blood
- fixed: CI caught G04 verify.Model impl in production model.blood needing verify in 'deps' (not test_deps) -> manifest fixed to deps
- fixed: CI caught G07 lint --dead failing on unused sealed trait/struct -> acceptance test now calls Tag.score() and constructs Tag, making them live
- fixed: CI caught rc2 tag step missing git identity before `git tag -a` -> git config moved before tag creation; rc2 tag created at tested SHA

## 7. Local install (one line)

```sh
git clone https://github.com/ThePerfectOrangePeel/blood-master.git && bash blood-master/tools/wire_agents.sh
```

## Gate summary

- V2_GATE py_compile PASS
- V2_GATE audit_selftest PASS
- V2_GATE audit_examples PASS
- V2_GATE extract_traps PASS
- V2_GATE verify_skill PASS
- V2_GATE smoke_compiler PASS
- V2_GATE blind_gauntlet PASS
- V2_GATE wire_idempotency PASS
- V2_GATE live_eval_status PASS
- V2_GATE evidence_g3_g5 PASS
- V2_GATE examples PASS
