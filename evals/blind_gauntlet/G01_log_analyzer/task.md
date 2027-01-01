# G01 — Multi-file CLI log analyzer

Complete the `logscan` Blood package in this repository. It has three source files:
`config.blood` (typed CLI arguments), `parse.blood` (log-line field parsing), and
`report.blood` (counting and logging).

Requirements:
- Parse `-l/--level` through the derived `cli.Command` struct `ScanArgs` (field `level`, default `"error"`).
- `first_field(line: str) -> view str` returns the first space-delimited field as a zero-allocation borrowed view (if there is no space, return the whole line).
- `count_level(lines: [str], want: str) -> u64 needs { std.Log }` counts lines whose first field equals `want`, emits one `std.Log.info("scan", [.Uint("hits", hits)])` event with the final count, and returns the count.
- Keep all three files and the declared function signatures; tests must pass with `provide { std.Log.Sim }`.
