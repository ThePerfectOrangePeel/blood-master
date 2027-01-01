# blood-master

## One-line local install

```sh
git clone https://github.com/ThePerfectOrangePeel/blood-master.git && bash blood-master/tools/wire_agents.sh
```

Overlay coding skill, mechanical tooling and runtime loop for **`anomalyco/blood`** (pinned v0.0.30).
It sits beside the official `blood` skill, never edits it, and ships deterministic verification tools.

## Layout

| Path | Purpose |
|---|---|
| `SKILL.md` | Overlay entry point (<100 lines), routes agents through `tools/blood_loop.sh` |
| `AGENT_LOOP.md` | Runtime loop addendum (<60 lines) |
| `tools/blood_loop.sh` | Single-command inner loop: test, check, lint, audit, first-root-fault truncation |
| `tools/blood_audit.py` | Static policy gate with `--self-test` (zero false positives on `examples/`) |
| `tools/verify_skill.py` | Truth-checker: code blocks compile/reject, live CLI flags, stale version claims |
| `tools/extract_traps.py` | Live compiler-verified trap miner (upstream sparse tests + calls.jsonl) |
| `tools/wire_agents.sh` | Version-independent wiring (`~/.blood/skills/blood-master` + agent dirs + `--repo`) |
| `rules/` | Lazy-loaded rules (`first-try`, `traps`, `cli-routing`, `security-ffi`, `perf-verify`) |
| `examples/` | Minimal proof packages, all `blood test` green on CI |
| `evals/smoke_compiler.py` | SCRIPTED_FIXTURE compiler regression suite (v1's deterministic replay) |
| `evals/live_eval.py` | Real LLM harness (OpenAI-compatible; `NOT_RUN_NO_API_KEY` until credentials exist) |
| `evals/blind_gauntlet/` | 12 multi-file tasks with references, verify suites and 24 mutants |
| `evals/COLD_PROMPTS/` | Clean blind prompts generated from `blind_gauntlet/*/task.md` |
| `.github/workflows/blood-v2.yml` | CI: truth checks, gauntlet, tagging `blood-master-v2-rc1`, audit packet |
| `.github/workflows/blood-sync.yml` | Daily upstream check; draft PR on newer release, never auto-merges |

## Verification model

- `evals/smoke_compiler.py` metrics are labelled `COMPILER_SMOKE` / `SCRIPTED_FIXTURE`: authored
  baseline and master fixtures replayed through the real compiler, not LLM generations.
- `evals/live_eval.py` labels results `REAL_LLM` only when actually run with `EVAL_BASE_URL`,
  `EVAL_API_KEY`, `EVAL_MODEL`; otherwise `NOT_RUN_NO_API_KEY`.
- `evals/blind_gauntlet/scoreboard.json` reports `MUTANT_KILL_RATE` and reference pass rate.
