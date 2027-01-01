# G04 — Bounded scheduler model proof

Implement the bounded scheduler model in `model.blood` for the `schedmodel` package (which already
depends on `verify` as a test dependency).

Requirements:
- `SchedState { queued: u8, active: u8 }`, actions `Submit`, `Start`, `Finish`, model cap `u8`.
- `Submit` is enabled while `queued + active < cap`; `Start` moves one queued job to active when
  nothing is active; `Finish` clears the active job.
- Implement `verify.Named<...>` and `verify.Model<...>` with an invariant rejecting `active > 1` or
  `queued + active > cap` via `verify.FailureId.invariant(...)`.
- A `verify.spec(...).try_explore(.{ name: "scheduler", deadlock: true })` test must prove `Proved`
  with at least one reachable state.
