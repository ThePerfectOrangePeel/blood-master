# blood-master

Overlay coding skill and runtime execution loop for **`anomalyco/blood`** (pinned v0.0.30).
It sits beside the official `blood` skill, never edits it, and adds compiler-verified rules,
traps, security/perf gates, and a CI-verified A/B eval harness.

## Layout

| Path | Purpose |
|---|---|
| `SKILL.md` | Overlay entry point (<150 lines) |
| `AGENT_LOOP.md` | Runtime loop addendum for coding chats |
| `AGENTS.md` | Pointer snippet for agent skill directories |
| `rules/` | Lazy-loaded rule files (`first-try`, `traps`, `cli-routing`, `security-ffi`, `perf-verify`) |
| `examples/` | Minimal proof packages, all `blood test` green on CI |
| `evals/` | `tasks.json` (20 standalone tasks), fixtures, `run_eval.py`, reports |
| `tools/` | `verify_cli.sh`, `verify_repo.py`, `sync_blood.sh`, `make_audit_packet.py` |
| `.relay/` | `upstream_pin.json`, `AUDIT_PACKET.md` (<150 lines), `SYNC_DELTA.md`, `live/` facts |
| `.github/workflows/blood-master.yml` | Installs pinned Blood + Clang, verifies everything, runs A/B eval, writes the audit packet |

## Trigger the verifier

Push to `main` (or run **Actions → blood-master verify → Run workflow**). The job installs
`blood` v0.0.30 with Clang + `wasm-ld`, sets `BLOOD_CALLS=1`, verifies the CLI list, examples
and eval fixtures, runs `evals/run_eval.py` in baseline and master modes, then commits
`.relay/` + `evals/report.{json,md}` back to the branch.

Local use: `curl -fsSL https://raw.githubusercontent.com/anomalyco/blood/v0.0.30/tools/install/install.sh | sh`,
`export PATH="$HOME/.blood/bin:$PATH" BLOOD_CALLS=1`, then `python3 tools/verify_repo.py`.

## Install the skill

Copy or symlink this folder beside the official skill (never edit the toolchain folder):

- `~/.blood/toolchains/<ver>/share/skills/blood-master` (beside `share/skill/`)
- `~/.agents/skills/blood-master` (Codex/OpenCode/Hermes-style skill dirs)
- FreeMilk: add the folder as a skill in Integrations.
