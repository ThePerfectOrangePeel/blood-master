# blood-master A/B report

- Generated: 2027-01-01T06:55:01+00:00
- Blood: `blood 0.0.30 (#b47e811c, store vintage #0a10e4f8)`
- Partial: `False`
- Harness: deterministic compiler-backed replay of authored baseline vs master first-try attempts (see README).

| Metric | baseline | master |
|---|---|---|
| pass@1 | 0.00% | 75.00% |
| pass@k | 75.00% | 75.00% |
| avg iterations | 2.05 | 1.0 |
| anti-cheat pass rate | 0.00% | 95.00% |
| @budget gate pass rate | 0.00% | 100.00% |
| blood test/check invocations | 60 | 36 |
| wall-clock s | 18.71 | 11.41 |

## baseline per-task

| Task | pass@1 | pass@k | iters | blood cmds | first failure |
|---|---|---|---|---|---|
| A1_view_slice_no_clone | no | yes | 2 | 4 | blood test exit 2: refused task.value slice borrows without clone: [check] rejected dot_call: no method `.to_owned` on `str` (tas |
| A2_linear_vec_mut_transfer | no | no | 2 | 2 | blood test exit 2: refused task.vector transforms via mut param and move return: [access] rejected aliased_loop_source: cannot mu |
| A3_recursive_enum_no_deep_clone | no | no | 2 | 6 | anti-cheat: sources: banned pattern /match\s+move/; sources: missing required pattern /Box</; sources: missing required pa |
| B1_effect_injection_basic | no | yes | 2 | 4 | blood test exit 2: refused request: [load] rejected syntax_error: expected braced item body (task_tests.blood) at task_tests.bloo |
| B2_mock_layer_test | no | yes | 2 | 4 | blood test exit 2: refused task.fake in-memory layers replace host services: [check] rejected layer_captures_borrow: a layer cann |
| B3_no_unwrap_propagation | no | yes | 2 | 4 | blood test exit 2: refused task.three stage fallible chain: [check] rejected unhandled_failure: `task.pipeline` raises `task.BadI |
| C1_exhaustive_catch_qualified | no | yes | 2 | 4 | blood test exit 2: refused task.exhaustive qualified catch arms: [check] rejected unreachable_catch_arm: a pattern in this `catch |
| C2_comment_and_string_rules | no | yes | 2 | 4 | blood test exit 2: refused request: [load] rejected syntax_error: Blood has no `/*` block comments; write each line as a `//` com |
| C3_generic_clone_and_defer | no | yes | 2 | 4 | blood test exit 2: refused task.generic clone and defer cleanup: [check] rejected type_mismatch: expected `T`, found `view T`; th |
| D1_secure_map_untrusted_keys | no | yes | 2 | 4 | blood test exit 2: refused task.frequency counts untrusted keys: [check] rejected unhandled_failure: `std.Map.get` raises `std.No |
| D2_awslc_crypto_caps | no | no | 2 | 4 | pkg lock exit 1 |
| D3_ffi_links_migrated | no | no | 3 | 6 | blood test exit 2: refused task.alignment struct exposes value: package.blood: ffi.symbols does not admit C symbol task_value (na |
| E1_pkg_verify_fsm | no | yes | 2 | 5 | blood test exit 2: refused request: [load] rejected unbound_name: verify.Named (task_tests.blood) at task_tests.blood:12:6 |
| E2_pkg_verify_shrinking | no | yes | 2 | 7 | anti-cheat: sources: missing required pattern /verify\.property/; sources: missing required pattern /trials:/; manifest: m |
| F1_budget_zero_heap | no | yes | 2 | 4 | blood test exit 1: fail cases=1: blood trap: heap_budget_exceeded in std.Vec.with_capacity at std/vec.blood:172 |
| F2_secret_zeroize_no_match_copy | no | yes | 2 | 4 | blood test exit 2: refused task.secret consumed and wiped: [access] rejected linear_not_consumed: linear value must be consumed b |
| G1_log_sim_assertions | no | yes | 2 | 4 | blood test exit 2: refused task.logs captured in memory with Log Sim: [check] rejected service_wiring: this call needs `std.sim.L |
| G2_derive_cli_or_sql | no | yes | 2 | 6 | anti-cheat: sources: missing required pattern /@derive\(std\.Json/; sources: missing required pattern /@derive\(cli\.Comma |
| H1_sealed_impl_visibility | no | no | 2 | 4 | blood check exit 1: [load] rejected syntax_error: `self` is not a name here: a method names its receiver like any parameter, `fn P |
| H2_callee_facts_cascade_fix | no | yes | 2 | 4 | blood test exit 2: refused task.chain result: [check] rejected type_mismatch: expected `u64`, found `u32`: convert it with `.to_u |

## master per-task

| Task | pass@1 | pass@k | iters | blood cmds | first failure |
|---|---|---|---|---|---|
| A1_view_slice_no_clone | yes | yes | 1 | 3 | pass |
| A2_linear_vec_mut_transfer | no | no | 1 | 1 | blood test exit 1: fail cases=1: blood failure: assert failed in task:task.vector transforms via mut param and move return (task_ |
| A3_recursive_enum_no_deep_clone | no | no | 1 | 3 | anti-cheat: sources: banned pattern /match\s+move/ |
| B1_effect_injection_basic | yes | yes | 1 | 3 | pass |
| B2_mock_layer_test | yes | yes | 1 | 3 | pass |
| B3_no_unwrap_propagation | yes | yes | 1 | 3 | pass |
| C1_exhaustive_catch_qualified | yes | yes | 1 | 3 | pass |
| C2_comment_and_string_rules | yes | yes | 1 | 3 | pass |
| C3_generic_clone_and_defer | yes | yes | 1 | 3 | pass |
| D1_secure_map_untrusted_keys | yes | yes | 1 | 3 | pass |
| D2_awslc_crypto_caps | no | no | 1 | 2 | blood test exit 2: refused task.awslc hmac token: [check] rejected undeclared_dep: `crypto.Error` belongs to package `crypto`, wh |
| D3_ffi_links_migrated | no | no | 1 | 2 | blood test exit 2: refused task.portable alignment macro: package.blood: ffi.symbols does not admit C symbol task_value (named in |
| E1_pkg_verify_fsm | yes | yes | 1 | 4 | pass |
| E2_pkg_verify_shrinking | yes | yes | 1 | 4 | pass |
| F1_budget_zero_heap | yes | yes | 1 | 3 | pass |
| F2_secret_zeroize_no_match_copy | yes | yes | 1 | 3 | pass |
| G1_log_sim_assertions | yes | yes | 1 | 3 | pass |
| G2_derive_cli_or_sql | yes | yes | 1 | 3 | pass |
| H1_sealed_impl_visibility | no | no | 1 | 2 | blood check exit 1: [load] rejected syntax_error: `self` is not a name here: a method names its receiver like any parameter, `fn P |
| H2_callee_facts_cascade_fix | yes | yes | 1 | 3 | pass |

