# G05 — Iterative arena AST evaluator

Implement the iterative expression evaluator in the `astarena` package (`ast.blood`, `eval.blood`).

Requirements:
- `Expr` nodes are stored in a flat `Vec<Expr>` arena; children refer to earlier nodes by `u32` index (`Lit { value }`, `Add { left, right }`, `Mul { left, right }`).
- `eval_last(nodes: [Expr], root: u32) -> u64` evaluates with an explicit bounded loop and a `Vec<u64>` of computed values (no recursion, no `match move` deep clones). Root is the last expression's index.
- Keep types/signatures; `eval_last` must return the correct value for literals and nested add/multiply trees.
