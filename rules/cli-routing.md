# cli-routing — Blood CLI answers (verified against the pinned binary)

Every command and flag listed below is executed by `tools/verify_cli.sh` inside a fresh
`blood new _smoke` package on the CI runner; failures are dropped from this file. The live
`--help` dumps and verification log are written to `.relay/live/`.

## Rules of the CLI

- `blood check`, `blood test` (without `--update`) and `blood build` never edit source files.
- `blood test` exit codes: 0 pass, 1 failure/trap, 2 **no tests matched** (not green).
- Outside a project (`package.blood` / `workspace.blood`) store verbs exit 2 (`no_project`).
- `--read-only-store` requires an accepted head: run `blood check` first.
- `BLOOD_CALLS=1` records calls to `~/.blood/calls.jsonl`; `BLOOD_JOBS` caps compiler workers.

## Question -> command

| Need | Command |
|---|---|
| Start a package | `blood new _smoke --name smoke` (dir names starting with `_` need `--name`; also `--lib` / `--workspace`) |
| Learn / list guides | `blood guide list`, `blood guide <topic>` |
| Bind a checkout / refresh store | `blood load .` (re-run after upgrades: `CACHE_FORMAT` 47->52) |
| Check | `blood check`, `blood check --all-errors`, `blood check --json` |
| Lint | `blood lint`, `blood lint --fix --dry-run`, `blood lint --dead` |
| Rewrite / migrate | `blood rewrite --list`, `blood rewrite --pass ffi-links` (preview), `--apply` |
| Signatures | `blood map --sig 'std.*'`, `blood map --sig 'std.text.*'`, `blood show --docs <sym>`, `blood show --sig <sym>` |
| Tests | `blood test`, `blood test --list`, `blood test -k NAME`, `blood test --seeds 0:1`, `blood test --slowest 5`, `blood test --engine vm`, `blood test --all-reaching` |
| Build / run | `blood build app.main -o ./demo`, `blood run app.main -- arg`, `blood build --emit ir` |
| Measure | `blood bench -k SUBSTR`, `blood profile app.main --alloc` |
| Packages | `blood pkg search <kw>`, `blood pkg add <name> --dry-run`, `blood pkg info <name>`, `blood pkg lock`, `blood pkg fetch` |
| Cache / toolchain | `blood cache prune --dry-run`, `blood toolchain list`, `blood update --check` |
| JSON / diagnostics | `blood --json check` |

## Offline guide topics (`blood guide list`)

`overview`, `std`, `language`, `ownership`, `effects`, `bytes`, `packages`, `concurrency`,
`resilience`, `http`, `telemetry`, `testing`, `ui`, `perf`, `ffi`, `style`, `naming`, `traps`,
`upgrading`.

Read one card only when the matching `rules/*.md` file is not enough:
`blood guide <topic>`. Never dump `blood guide` output into context.

## Package lookup order (before hand-rolling a helper)

1. `blood pkg search <kw>` — offline catalog (fast, no network).
2. `blood pkg add <name> --dry-run` — prints needed `Dep`/`Grant`/`--allow-ffi` lines.
3. `blood map --sig '<pkg>.*'` / `blood show --docs <sym>` — exact signatures.
4. `blood pkg info <name>` — lockfile/workspace only (a miss is not proof of absence).

## Selected flag notes

- `blood test --all-reaching` / `BLOOD_TEST_ALL_REACHING=1`: only needed when a bare name
  selects more than 500 tests or widening passes 500.
- `blood test --seeds START:COUNT`: run a seeded sweep without `--fuzz`/`--replay`.
- `blood test --replay TOKEN`: a `bt1_` token alone, no targets/`-k`/tags.
- `blood rewrite --apply` requires a clean Git tree (or `--allow-dirty`); preview without it.
- `blood update --check`: exit 0 = current/paused/no rollout, 1 = newer available, 2 = error.
- `blood pkg update` / `blood load .`: run after a toolchain bump; `BLOOD_TOOLCHAIN=local`
  when a checkout pin is older than the running compiler's floor.

## Verification

The commands above are exercised in `_smoke` by `tools/verify_cli.sh`; see
`.relay/live/cli-verified.txt` for the per-command exit codes of the latest run.
