#!/usr/bin/env python3
"""Generate .relay/AUDIT_PACKET.md (strictly <150 lines) from live verification artifacts."""

import datetime
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RELAY = ROOT / ".relay"
LIVE = RELAY / "live"
PACKET = RELAY / "AUDIT_PACKET.md"
EXPECTED_REPO = "anomalyco/blood"


def sh(cmd, cwd=None):
    try:
        p = subprocess.run(
            cmd,
            shell=True,
            executable="/bin/bash",
            cwd=str(cwd or ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
            timeout=60,
        )
        return p.returncode, p.stdout.strip()
    except Exception as exc:  # noqa: BLE001
        return 1, f"error: {exc}"


def read_text(path, limit=4000):
    try:
        return Path(path).read_text(errors="replace")[:limit]
    except OSError:
        return ""


def load_json(path):
    try:
        return json.loads(Path(path).read_text())
    except Exception:  # noqa: BLE001
        return {}


def clean(s, n=150):
    s = re.sub(r"\s+", " ", str(s)).strip().replace("|", "/").replace("`", "'")
    return s[:n]


def main():
    lines = []

    def add(s=""):
        lines.append(s)

    pin = load_json(RELAY / "upstream_pin.json")
    report = load_json(ROOT / "evals" / "report.json")
    toolchain = read_text(LIVE / "toolchain.txt", 1200)
    cli = read_text(LIVE / "cli-verified.txt", 4000)
    examples = read_text(LIVE / "examples-verified.txt", 4000)
    traps = read_text(ROOT / "rules" / "traps.md", 20000)

    add("# AUDIT_PACKET — blood-master")
    add("")
    add(f"Generated: {datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')}")
    add("")

    # 1. Toolchain facts
    add("## 1. Toolchain facts")
    add("")
    tc_lines = toolchain.splitlines()
    blood_line = next((l for l in tc_lines if l.startswith("blood ")), "blood version unknown")
    clang_line = next((l for l in tc_lines if "clang version" in l), "clang version unknown")
    add(f"- {clean(blood_line, 120)}")
    add(f"- {clean(clang_line, 120)}")
    _, nproc = sh("nproc")
    _, mem_gb = sh("free -g | awk '/Mem:/{print $2}'")
    add(f"- nproc: {clean(nproc, 16)}; RAM: {clean(mem_gb, 16)} GB (<24 GB -> RAM cap)")
    add(
        f"- upstream: `{pin.get('repo', EXPECTED_REPO)}` tag `{pin.get('tag', 'unknown')}` "
        f"commit `{str(pin.get('commit', 'unknown'))[:12]}` released `{pin.get('released_at', '?')}`"
    )
    add(
        f"- upstream_pin.json: version `{pin.get('version', 'unknown')}`, "
        f"official SKILL.md sha256 `{str(pin.get('official_skill_sha256', 'unknown'))[:16]}…`, "
        f"lines `{pin.get('official_skill_lines', '?')}`"
    )
    add("- RAM cap applied: MAX_BUILD_JOBS=2, BLOOD_JOBS=2, sequential `blood load .`")
    add("")
    # 2. A/B table
    add("## 2. Baseline vs blood-master A/B")
    add("")
    add("Deterministic compiler-backed replay of authored first-try attempts (no model endpoint in CI).")
    add("")
    add("| Metric | baseline | master |")
    add("|---|---|---|")
    modes = report.get("modes", {})
    keys = [
        ("pass@1", "pass_at_1", "pct"),
        ("final pass@k", "pass_at_k", "pct"),
        ("avg attempts/retries", "avg_iterations", "num"),
        ("anti-cheat pass %", "anti_cheat_pass_rate", "pct"),
        ("@budget gate %", "budget_gate_pass_rate", "pct"),
        ("blood test/check invocations", "blood_test_check_invocations", "num"),
        ("wall-clock s", "wall_s", "num"),
    ]
    for label, key, kind in keys:
        row = [label]
        for mode in ("baseline", "master"):
            val = modes.get(mode, {}).get("summary", {}).get(key)
            if val is None:
                row.append("n/a")
            elif kind == "pct":
                row.append(f"{float(val) * 100:.1f}%")
            else:
                row.append(str(val))
        add(f"| {row[0]} | {row[1]} | {row[2]} |")
    add("")
    for mode in ("baseline", "master"):
        calls = modes.get(mode, {}).get("summary", {}).get("calls", {})
        add(
            f"- `{mode}` calls.jsonl: records `{calls.get('records', 0)}`, doc/guide lookups "
            f"`{calls.get('doc_lookup_calls', 0)}`, repeated doc lookups "
            f"`{len(calls.get('repeated_doc_lookups', {}))}` (context-bloat waste)"
        )
        slow = calls.get("slowest", [])[:2]
        if slow:
            add("  - slowest: " + "; ".join(clean(f"{s['cmd']} ({s['ms']} ms)", 70) for s in slow))
        failing = calls.get("failing_commands", {})
        if failing:
            top = list(failing.items())[:2]
            add("  - failing: " + "; ".join(clean(f"{k} x{v}", 70) for k, v in top))
    add("")

    # 3. Diagnostics
    add("## 3. Repeated diagnostics & remaining failures")
    add("")
    diag_counts = {}
    remaining = []
    for mode in ("baseline", "master"):
        for rec in modes.get(mode, {}).get("tasks", []):
            if not rec.get("first_try_pass"):
                for attempt in rec.get("attempts", [])[:1]:
                    for f in attempt.get("failures", []):
                        if f.get("stage") == "cmd":
                            for d in f.get("diags", []):
                                if re.match(r"(listed=|query-v2|rerun:|note:|TIMEOUT)", d):
                                    continue
                                base = d.split(" at ")[0] if " at " in d else d
                                key = clean(base, 130)
                                diag_counts[key] = diag_counts.get(key, 0) + 1
                        elif f.get("stage") == "anti_cheat":
                            key = clean("anti-cheat: " + "; ".join(f.get("detail", [])), 130)
                            diag_counts[key] = diag_counts.get(key, 0) + 1
                        elif f.get("stage") == "budget":
                            key = "budget trap hit"
                            diag_counts[key] = diag_counts.get(key, 0) + 1
        if mode == "master":
            for rec in modes.get(mode, {}).get("tasks", []):
                if not rec.get("pass_at_k"):
                    remaining.append(rec.get("id", "?"))
    top = sorted(diag_counts.items(), key=lambda kv: kv[1], reverse=True)[:8]
    if top:
        for key, cnt in top:
            add(f"- x{cnt}: `{key}`")
    else:
        add("- none recorded")
    add(f"- master failing tasks: {', '.join(remaining) if remaining else 'none'}")
    add("")

    # 4. Diff / rules state
    add("## 4. Repo state & rule files")
    add("")
    _, head = sh("git log --oneline -4")
    for line in head.splitlines()[:4]:
        add(f"- commit: {clean(line, 120)}")
    _, ratchet = sh("git log --oneline -4 -- rules/traps.md evals/tasks.json SKILL.md rules/")
    add("- ratchet rounds (rules/traps.md, rules/, evals/tasks.json): " + clean(" | ".join(ratchet.splitlines()[:3]) or "initial", 180))
    _, rounds_stat = sh("git diff --stat HEAD~4 HEAD 2>/dev/null")
    if rounds_stat:
        add("- rounds diff --stat (HEAD~4..HEAD): " + clean(rounds_stat.splitlines()[-1], 120))
    _, stat = sh("git show --stat --format= HEAD")
    stat_lines = [l for l in stat.splitlines() if l.strip()][:8]
    add("- last commit stat: " + ("; ".join(clean(l, 60) for l in stat_lines) or "n/a"))
    _, wdiff = sh("git diff --stat")
    add(f"- working diff --stat: {clean(wdiff or 'clean', 120)}")
    for rule in sorted((ROOT / "rules").glob("*.md")):
        txt = rule.read_text(errors="replace")
        add(f"- rules/{rule.name}: {len(txt.splitlines())} lines, sha256 {sh(f'sha256sum {rule}')[1][:12]}")
    skill_lines = len((ROOT / "SKILL.md").read_text().splitlines())
    add(f"- SKILL.md lines: {skill_lines} (<150 gate: {'PASS' if skill_lines < 150 else 'FAIL'})")
    add("")

    # 5. Unverified / gaps
    add("## 5. Unverified items & known compiler gaps")
    add("")
    unverified = re.findall(r"\| `[^`]+`[^|]*\[UNVERIFIED\]", traps)
    table_rows = sum(1 for l in traps.splitlines() if l.startswith("| ") and not l.startswith("| Diagnostic") and not l.startswith("|---") and not l.startswith("| Trap"))
    add(f"- rules/traps.md rows marked [UNVERIFIED]: {len(unverified)} of {table_rows} diagnostic rows")
    for u in unverified[:4]:
        add(f"  - {clean(u.strip('| '), 110)}")
    gaps = []
    in_gaps = False
    for line in traps.splitlines():
        if line.lower().startswith("## known compiler gaps"):
            in_gaps = True
            continue
        if in_gaps and line.startswith("## "):
            break
        if in_gaps and line.strip().startswith("- "):
            gaps.append(line.strip()[2:])
    for g in gaps[:3] + gaps[-2:]:
        add(f"- gap: {clean(g, 140)}")
    cli_fail = [l for l in cli.splitlines() if l.startswith("  expected ") or l.startswith("FAIL")]
    m_fails = re.search(r"fails=(\d+)", cli)
    cli_fail_count = m_fails.group(1) if m_fails else "?"
    add(
        f"- CLI verification: fails={cli_fail_count}"
        + (f"; issues: {clean('; '.join(cli_fail[:2]), 80)}" if cli_fail else "")
    )
    ex_fail = [l for l in examples.splitlines() if l.startswith("FAIL")]
    add(f"- example verification failures: {len(ex_fail)}" + (f" ({clean('; '.join(ex_fail[:2]), 90)})" if ex_fail else ""))
    iso = read_text(LIVE / "isolation-check.txt", 400).strip()
    add(f"- eval isolation: {clean(iso or 'not recorded', 130)}")
    sync_lines = read_text(LIVE / "sync-check.txt", 400).splitlines()
    add(f"- sync drift check: {clean(next((l for l in sync_lines if l.startswith('SYNC_CHECK')), 'not recorded'), 110)}")
    add("")

    # 6. Paths
    add("## 6. Paths")
    add("")
    add("- `blood-master/` = repository root (overlay skill folder: SKILL.md, rules/, examples/, evals/, tools/)")
    add("- installed skill pointer: `AGENTS.md` + `README.md` (copy/symlink beside official `share/skill/`, e.g. `~/.blood/toolchains/<ver>/share/skills/blood-master`)")
    add("- official skill untouched: `~/.blood/toolchains/<ver>/share/skill/`")
    wiring = read_text(LIVE / "wiring.txt", 4000)
    wired = [l for l in wiring.splitlines() if l.startswith("WIRE_OK ")]
    for w in wired[:4]:
        add(f"- wired: `{clean(w[len('WIRE_OK '):], 130)}`")
    add("")

    if len(lines) > 148:
        lines = lines[:146] + ["", "_(truncated to <150 lines)_"]
    PACKET.parent.mkdir(parents=True, exist_ok=True)
    PACKET.write_text("\n".join(lines) + "\n")
    n = len(PACKET.read_text().splitlines())
    print(f"wrote {PACKET.relative_to(ROOT)} ({n} lines)")
    return 0 if n < 150 else 1


if __name__ == "__main__":
    sys.exit(main())
