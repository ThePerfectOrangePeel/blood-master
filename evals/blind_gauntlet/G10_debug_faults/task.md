# G10 — Minimal three-fault debug fix

This `debugfaults` package fails to compile with three independent planted faults across
`raw.blood`, `types.blood`, and `catch.blood`. Diagnose them and fix each at its root with a
minimal surgical diff.

Requirements:
- Fix the ownership/aliasing error in `raw` so it sums the vector to `6` for `[1, 2, 3]` without pushing inside the loop.
- Fix the integer type mismatch in `width` so it returns `4`.
- Complete the exhaustive qualified `catch` so `safe(0) == 0` and `safe(5) == 1`.
- Do not rename functions or sweep-reformat files: change only the lines needed (test expects at most 10 changed lines against the starter).
