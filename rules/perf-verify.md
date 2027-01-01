# perf-verify — budgets, profiling, `pkg/verify`, `std.Log.Sim`

Read this file for: `@budget`, zero-allocation hot paths, `blood bench`, `blood profile`,
model checking / property tests (`pkg/verify`), or log assertions in tests.

## 1. `@budget`

`@budget(max_steps: .., max_heap_allocs: .., max_buffer_copies: ..)` limits a `fn` or `const`
(**not** a `test`). Runtime overrun traps with `step_budget_exceeded`,
`heap_budget_exceeded` or `buffer_copy_budget_exceeded` on the offending operation.

```blood
@budget(max_heap_allocs: 0, max_buffer_copies: 0)
priv fn parse_hex_u32(s: str) -> u64 {
    let acc: u64 = 0
    for i in 0..s.len() {
        let c: u8 = s.byte(i)
        let d: u64 = if c >= '0' && c <= '9' { (c - '0').to_u64() }
            else if c >= 'a' && c <= 'f' { (c - 'a' + 10u8).to_u64() }
            else { return std.u64.MAX }
        acc = (acc << 4) | d
    }
    acc
}
```

- Budgets block inlining; keep the budgeted fn small and private; call it from a test wrapper.
- `provide { std.mem.Arena }` allocations are not counted.
- Heap counters (`std.perf.heap_allocs()`, `buffer_copies()`) are cumulative per thread: compare
  deltas across a window.

## 2. `blood bench` and `blood profile`

```blood
pub fn bench_sum(mut b: std.perf.Bencher) -> u64 {
    let acc: u64 = 0u64
    while b.step() { acc = acc.wrapping_add(1u64) }
    acc
}
```

- `blood bench [-k SUBSTR] [--samples N] [--save TAG] [--compare REF]` runs public `bench_*`
  functions (`mut b: std.perf.Bencher -> u64`, no `needs`, `fails`, `requires`, or type params).
- `blood profile ENTRY [--alloc] [--heap-live] [--lines] [--compare TAG|PATH]` finds hot
  functions, allocations and copies; `--static`/`--prove` show remaining traps and checks;
  `--save TAG` / `--compare TAG` exits 2 if instructions, allocations or copies rise.
- Prefer borrowing APIs: `v[i]` / `v.get_view(i)`; reuse buffers with `clear()` /
  `Vec.with_capacity`; avoid `Vec.remove(0)` in loops (use `std.VecDeque.pop_front` or a cursor).

## 3. `pkg/verify` — model checking and property tests

Add via `blood pkg add verify --test` (goes to `test_deps`).

### Property test (seeded, shrinks failures)

```blood
namespace snippet;

@derive(Eq)
priv struct Blob {
    pub data: Vec<u8>
}

priv fn encode(b: Blob) -> Vec<u8> {
    let out: Vec<u8> = Vec.with_capacity<u8>(b.data.len())
    out.push_bytes(b.data)
    move out
}

priv fn decode(raw: [u8]) -> Blob {
    let copy: Vec<u8> = Vec.with_capacity<u8>(raw.len())
    for i in 0..raw.len() { copy.push(raw[i]) }
    Blob { data: move copy }
}

test "codec round-trips" {
    verify.property(seed: 494, trials: 200) { mut t =>
        let raw = t.vec<u8>(64) { mut t => t.draw<u8>() }
        let b = Blob { data: move raw }
        decode(encode(b)).data == b.data
    }
}
```

`verify.property(seed:, trials:) { mut t => bool }`; `std.Tape` draws: `t.draw<T>()`,
`t.pick(n)`, `t.uint_span(lo, hi)`, `t.vec(max, elem)`, `t.bytes(max)`, `t.ascii(max)`,
`t.assume(cond)`. Failures shrink; replay with `replay:` / `regress:` tokens.

### Finite-state model check

Implement `verify.Model<State, Action>` with `init`, `actions`, `step` (`Option<State>`), and
`check` (pushes `verify.FailureId.invariant(..)`); optionally `verify.Symmetric` for folding.
Then:

```text
let sp = verify.spec<Model, State, Act>(Model { .. })
let found = sp.try_explore(.{ name: "model", deadlock: true })
let assert .Proved { stats: .Graph { states, .. } } = found.verdict
assert states > 0
```

- `try_explore` returns `{ verdict, space }`; asserting `Spec.explore(..)` needs `std.test.Asserts`.
- `Proof` variants: `Proved { stats }`, `Bounded { .. }` (never a proof), `Sampled { .. }`,
  `Violated { id, witness, .. }`, `Unknown { .. }`.
- `Spec.linearizable`, `Spec.conform`, `Spec.liveness`, `Spec.campaign` are the other drivers.
- `@budget(max_heap_allocs: 0)` on a budget test wrapper must hold across model actions.

## 4. `std.Log.Sim` — assert logs in memory

`provide { std.Log.Sim }` creates fresh state paired with the `std.sim.Log` control service
(no `pkg/log`, no `std.sys.Clock` needed).

```blood
namespace snippet;

priv fn work(id: u64) -> u64 needs { std.Log } {
    std.Log.info("started", [.Uint("id", id)])
    id + 1
}

test "captures logs" {
    provide { std.Log.Sim } {
        assert work(7) == 8
        let events = std.sim.Log.events()
        assert events.len() == 1
        assert events[0].msg == "started"
        assert events[0].fields[0] == std.log.OwnedField.uint("id", 7)
    }
}
```

- Control ops: `records()`, `events()`, `spans()`, `drain()`, `clear()`, `len()`, `set_min_level(..)`.
- `Span` is `linear`: end it with `span.end()` or `Span.end_with(move span, status, fields)`.
- Production code keeps `needs { std.Log }`; never wire `pkg/log` sinks on top of `Log.Sim`.

## 5. Pre-finish checks

- [ ] `blood test` green (not exit 2), `blood check` clean, `blood lint` clean.
- [ ] Budgeted fn traps nowhere under `blood test` (no `*_budget_exceeded` in output).
- [ ] Model proofs assert `Proved`, not `Bounded`; property tests use a fixed `seed`/`trials`.
- [ ] Log tests use `std.Log.Sim` and assert structured fields, not printed text.
