#!/usr/bin/env python3
"""Compiler-verified trap miner for blood-master v2.

Sources:
  - targeted shallow clone of anomalyco/blood v0.0.30 test files (sparse checkout, no full dump)
  - local ~/.blood/calls.jsonl failing commands (if present)
  - curated minimal reproducers for rows still marked [UNVERIFIED] in rules/traps.md

Each candidate is compiled against the live pinned binary: the broken form must be rejected
with the expected diagnostic, and the minimal fixed form must pass. Only then is its row
promoted from [UNVERIFIED] to [OBSERVED] (or a new row appended). `callee_facts` stays
[UNVERIFIED] unless the live compiler actually reproduces the caller echo.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TRAPS = ROOT / "rules" / "traps.md"
LIVE = ROOT / ".relay" / "live"
STATE = ROOT / ".relay" / "traps-mining.json"
UPSTREAM = "https://github.com/anomalyco/blood.git"
VERSION = "0.0.30"


def env():
    e = os.environ.copy()
    e["BLOOD_CALLS"] = "1"
    e["BLOOD_JOBS"] = "2"
    e["BLOOD_TOOLCHAIN"] = "local"
    e["BLOOD_TOOLCHAIN_AUTO"] = "0"
    e["MAX_BUILD_JOBS"] = "2"
    e["PATH"] = str(Path.home() / ".blood" / "bin") + ":" + e.get("PATH", "")
    return e


def sh(cmd, cwd=None, timeout=180):
    try:
        p = subprocess.run(
            cmd,
            shell=True,
            executable="/bin/bash",
            cwd=str(cwd) if cwd else None,
            env=env(),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
            timeout=timeout,
        )
        return p.returncode, p.stdout or ""
    except Exception as exc:  # noqa: BLE001
        return 1, f"[error: {exc}]"


def mine_upstream():
    src = Path.home() / "blood-src"
    if not (src / ".git").is_dir():
        rc, out = sh(
            f"git clone --depth 1 --branch v{VERSION} --filter=blob:none --sparse {UPSTREAM} {src}",
            timeout=180,
        )
        if rc != 0:
            return {"files": 0, "diagnostic_snippets": 0, "note": f"clone failed: {out.strip().splitlines()[-1:]} "}
    rc, listing = sh("git ls-tree -r --name-only HEAD", cwd=src, timeout=60)
    if rc != 0:
        return {"files": 0, "diagnostic_snippets": 0, "note": "ls-tree failed"}
    paths = [
        p
        for p in listing.splitlines()
        if re.search(r"(^|/)tests?/.*\.(blood|txt)$|compile_fail|diagnostic.*\.blood$", p)
    ]
    # Keep the checkout tiny: cap at 20 targeted test files.
    paths = paths[:20]
    if not paths:
        return {"files": 0, "diagnostic_snippets": 0, "note": "no test files matched in sparse tree"}
    sh("git sparse-checkout init --no-cone", cwd=src, timeout=60)
    quoted = " ".join(f"'{p}'" for p in paths)
    sh(f"git sparse-checkout set {quoted}", cwd=src, timeout=120)
    snippets = 0
    codes = {}
    for p in paths:
        f = src / p
        if not f.is_file():
            continue
        try:
            txt = f.read_text(errors="replace")
        except OSError:
            continue
        snippets += len(re.findall(r"(?://|#)\s*(?:expect|error|diag)[^\n]*", txt))
        for code in re.findall(r"(?:rejected|error:)\s+([a-z][a-z0-9_]+)", txt):
            codes[code] = codes.get(code, 0) + 1
    return {"files": len(paths), "diagnostic_snippets": snippets, "top_codes": sorted(codes.items(), key=lambda kv: -kv[1])[:8]}


def mine_calls():
    p = Path.home() / ".blood" / "calls.jsonl"
    if not p.exists():
        return {"records": 0, "failing": 0}
    records = 0
    failing = 0
    try:
        for line in p.read_text(errors="replace").splitlines():
            if not line.strip():
                continue
            records += 1
            try:
                rec = json.loads(line)
                ex = rec.get("exit", rec.get("exit_code", rec.get("code", rec.get("status", 0))))
                if ex not in (0, "0", None, "ok", "success"):
                    failing += 1
            except ValueError:
                pass
    except OSError:
        pass
    return {"records": records, "failing": failing}


CANDIDATES = [
    {
        "id": "unwrap_method",
        "row_regex": r"`\.unwrap\(\)` does not exist",
        "expect": r"unwrap",
        "bad": (
            "namespace probe;\n\npriv fn pick(x: Option<u64>) -> u64 {\n    x.unwrap()\n}\n"
        ),
        "good": "namespace probe;\n\npriv fn pick(x: Option<u64>) -> u64 {\n    x ?? 0\n}\n",
    },
    {
        "id": "str_push_str",
        "row_regex": r"`str` has no `push_str`",
        "expect": r"push_str",
        "bad": (
            'namespace probe;\n\npriv fn add() -> str {\n    let s: str = ""\n    s.push_str("a")\n    s\n}\n'
        ),
        "good": 'namespace probe;\n\npriv fn add() -> str {\n    let s: str = ""\n    s.push("a")\n    s\n}\n',
    },
    {
        "id": "duplicate_test_fn_name",
        "row_regex": r"test title equals `fn` name",
        "expect": r"duplicate_definition|duplicate|foo",
        "bad": (
            "namespace probe;\n\npriv fn foo() -> u64 { 1 }\n\ntest \"foo\" {\n    assert foo() == 1\n}\n"
        ),
        "good": (
            "namespace probe;\n\npriv fn foo() -> u64 { 1 }\n\ntest \"foo works\" {\n    assert foo() == 1\n}\n"
        ),
    },
    {
        "id": "moved_read_param",
        "row_regex": r"view_escapes` / `moved_read_param",
        "expect": r"moved_read_param|view_escapes",
        "bad": "namespace probe;\n\npriv fn take(xs: Vec<u64>) -> Vec<u64> {\n    xs\n}\n",
        "good": "namespace probe;\n\npriv fn take(move xs: Vec<u64>) -> Vec<u64> {\n    move xs\n}\n",
    },
]


def probe_source(src: str) -> tuple[int, str]:
    with tempfile.TemporaryDirectory(prefix="bm-trap-") as td:
        root = Path(td)
        (root / "package.blood").write_text('Package {\n    name: "probe"\n}\n')
        (root / "code.blood").write_text(src)
        rc, out = sh("blood check", root, timeout=120)
        if rc == 0 and 'test "' in src:
            rc, out = sh("blood test", root, timeout=120)
        return rc, out


def verify_candidate(c):
    bad_rc, bad_out = probe_source(c["bad"])
    good_rc, good_out = probe_source(c["good"])
    matched = re.search(c["expect"], bad_out, re.I) is not None
    rejected = bad_rc != 0 and matched
    good = good_rc == 0
    first_diag = ""
    for line in bad_out.splitlines():
        if re.search(r"rejected|error:|dot_call|duplicate|moved", line):
            first_diag = line.strip()[:200]
            break
    return {
        "id": c["id"],
        "verified": bool(rejected and good),
        "bad_rc": bad_rc,
        "good_rc": good_rc,
        "matched": matched,
        "diagnostic": first_diag,
    }


def promote_rows(verified_ids: list[str]):
    lines = TRAPS.read_text().splitlines()
    changed = []
    for c in CANDIDATES:
        if c["id"] not in verified_ids:
            continue
        rx = re.compile(c["row_regex"])
        for i, line in enumerate(lines):
            if rx.search(line) and "[UNVERIFIED]" in line:
                lines[i] = line.replace("[UNVERIFIED]", "[OBSERVED]")
                changed.append(c["id"])
                break
    if changed:
        TRAPS.write_text("\n".join(lines) + "\n")
    return changed


def main() -> int:
    LIVE.mkdir(parents=True, exist_ok=True)
    upstream = mine_upstream()
    calls = mine_calls()
    results = [verify_candidate(c) for c in CANDIDATES]
    verified_ids = [r["id"] for r in results if r["verified"]]
    promoted = promote_rows(verified_ids)

    state = {}
    if STATE.exists():
        try:
            state = json.loads(STATE.read_text())
        except ValueError:
            state = {}
    state.setdefault("verified", [])
    for cid in verified_ids:
        if cid not in state["verified"]:
            state["verified"].append(cid)
    state["candidate_results"] = results
    state["promoted_this_run"] = promoted
    state["callee_facts_unverified_preserved"] = "callee_facts" in TRAPS.read_text() and "[UNVERIFIED]" in next(
        (l for l in TRAPS.read_text().splitlines() if "callee_facts" in l), ""
    )
    STATE.write_text(json.dumps(state, indent=2) + "\n")

    lines = []
    lines.append(f"upstream_sparse {json.dumps(upstream, sort_keys=True)}")
    lines.append(f"calls_jsonl {json.dumps(calls, sort_keys=True)}")
    lines.append(f"candidates={len(results)} verified={len(verified_ids)} promoted_this_run={len(promoted)}")
    for r in results:
        lines.append(
            f"TRAP {r['id']} verified={r['verified']} bad_rc={r['bad_rc']} good_rc={r['good_rc']} "
            f"matched={r['matched']} diag={r['diagnostic'][:150]}"
        )
    lines.append(f"callee_facts_preserved_unverified={state['callee_facts_unverified_preserved']}")
    (LIVE / "traps-mined.txt").write_text("\n".join(lines) + "\n")
    print(f"TRAPS_MINE candidates={len(results)} verified={len(verified_ids)} promoted={len(promoted)} "
          f"upstream_files={upstream.get('files', 0)} calls_failing={calls.get('failing', 0)}")
    for r in results:
        print(f"TRAP {r['id']} verified={r['verified']} diag={r['diagnostic'][:110]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
