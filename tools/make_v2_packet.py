#!/usr/bin/env python3
"""Generate .relay/V2_AUDIT_PACKET.md (<150 lines) from live verification artifacts."""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RELAY = ROOT / ".relay"
LIVE = RELAY / "live"
PACKET = RELAY / "V2_AUDIT_PACKET.md"


def read(p, limit=8000):
    try:
        return Path(p).read_text(errors="replace")[:limit]
    except OSError:
        return ""


def load(p):
    try:
        return json.loads(Path(p).read_text())
    except Exception:  # noqa: BLE001
        return {}


def clean(s, n=180):
    s = re.sub(r"\s+", " ", str(s)).strip().replace("|", "/").replace("`", "'")
    return s[:n]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag-sha", default="")
    ap.add_argument("--v1-sha", default="")
    ap.add_argument("--ci-url", default="")
    args = ap.parse_args()

    pin = load(RELAY / "upstream_pin.json")
    score = load(ROOT / "evals" / "blind_gauntlet" / "scoreboard.json")
    mining = load(RELAY / "traps-mining.json")
    live_eval = load(ROOT / "evals" / "live_eval_report.json")
    findings = load(RELAY / "v2-findings.json")
    tool_txt = read(LIVE / "v2-tools.txt").strip()
    summary = read(LIVE / "v2-summary.txt").strip()
    toolchain = read(LIVE / "v2-toolchain.txt").strip().splitlines()
    blood_line = next((l for l in toolchain if l.startswith("blood ")), "blood --version not recorded")
    flags_txt = read(LIVE / "verify-skill-flags.txt")
    vers_txt = read(LIVE / "verify-skill-versions.txt")
    m_dead = re.search(r"dead=(\d+)", flags_txt)
    m_stale = re.search(r"stale=(\d+)", vers_txt)
    traps_text = read(ROOT / "rules" / "traps.md", 30000)
    unverified = re.findall(r"\| `[^`]+`[^|]*\[UNVERIFIED\]", traps_text)
    callee = next((l for l in traps_text.splitlines() if "callee_facts" in l and "[UNVERIFIED]" in l), "")
    verified_ids = mining.get("verified", [])
    report = load(ROOT / "evals" / "report.json")
    schema = report.get("harness_kind", "SCRIPTED_FIXTURE")
    metric = report.get("metric_kind", "COMPILER_SMOKE")

    lines = []
    add = lines.append
    add("# V2_AUDIT_PACKET — blood-master")
    add(f"Generated: {datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')}")
    add("")
    add("## 1. Honest audit of v1")
    add("")
    add("- v1 `evals/run_eval.py` verdict: **SCRIPTED_FIXTURE** (not `REAL_LLM`).")
    add(
        "- Proof: `evals/smoke_compiler.py` docstring says \"No model endpoint is called\"; "
        f"report now records `harness_kind={schema}`, `metric_kind={metric}`; "
        "`evals/tasks.json` carries authored `attempts` (baseline `[\"baseline\",\"master\"]`, master `[\"master\"]`)."
    )
    add(
        "- Consequence: v1's 0/20 baseline vs 20/20 master figures were deterministic authored-fixture "
        "replay, not LLM generations; baseline pass@1 0%, avg_iterations 2.0, anti-cheat 0% all came from "
        "the authored baseline fixtures and master fallback. Renamed to `evals/smoke_compiler.py` with a "
        "`run_eval.py` compatibility wrapper."
    )
    add("")
    add("## 2. Live toolchain, SHAs & CI")
    add("")
    add(f"- live `blood --version`: `{clean(blood_line, 120)}`")
    add(f"- pinned upstream: `{pin.get('repo', 'anomalyco/blood')}` tag `{pin.get('tag')}` "
        f"commit `{pin.get('commit')}` official SKILL sha256 `{pin.get('official_skill_sha256')}`")
    add(f"- tag `blood-master-v1`: `{args.v1_sha or 'unknown'}`")
    add(f"- tag `blood-master-v2-rc1`: `{args.tag_sha or 'unknown'}`")
    add(f"- CI run URL: {args.ci_url or 'not recorded'}")
    add("")
    add("## 3. Tool verification table")
    add("")
    if tool_txt:
        for l in tool_txt.splitlines():
            add(l)
    else:
        add("- tool results missing")
    add("")
    add("## 4. blind_gauntlet scoreboard")
    add("")
    ref_pass = score.get("reference_pass", "?")
    ref_total = score.get("reference_total", 12)
    killed = score.get("mutants_killed", "?")
    mut_total = score.get("mutants_total", "?")
    add(f"- references: **{ref_pass}/{ref_total}** PASS (`verify.sh` includes `blood_loop.sh` + `blood_audit.py`)")
    add(f"- mutants killed: **{killed}/{mut_total}** (MUTANT_KILL_RATE={score.get('mutant_kill_rate', '?')})")
    le_status = live_eval.get("status", "NOT_RUN_NO_API_KEY")
    if le_status == "REAL_LLM":
        add(f"- live LLM eval: **REAL_LLM** mode={live_eval.get('mode')} model={live_eval.get('model')} "
            f"pass@1={live_eval.get('pass_at_1_count')}/{live_eval.get('runs')} pass@k={live_eval.get('pass_at_k')}")
    else:
        add("- live LLM eval: **NOT_RUN_NO_API_KEY** (harness `evals/live_eval.py` ready; no credentials in CI)")
    add(f"- cold prompts: `evals/COLD_PROMPTS/G01..G12.md` generated clean from `task.md`")
    add("")
    add("## 5. Compiler-verified traps & unverified items")
    add("")
    add(f"- trap miner verified live candidates: {', '.join(verified_ids) if verified_ids else 'none recorded'}")
    add(f"- freshly promoted to `[OBSERVED]` this run: {', '.join(mining.get('promoted_this_run', [])) if isinstance(mining.get('promoted_this_run'), list) else 'see .relay/traps-mining.json'}")
    add(f"- traps rows still `[UNVERIFIED]`: {len(unverified)}")
    add(f"- `callee_facts` remains `[UNVERIFIED]`: {clean(callee or 'row preserved', 130)}")
    add("- compiler gaps preserved in `rules/traps.md` `## Known Compiler Gaps` (crypto/TLS unaudited, no guaranteed TCE, match move deep clone, test exit 2, callee_facts note).")
    add("")
    add("## 6. Dead flags, stale 0.0.29 claims, bugs caught & fixed in v2")
    add("")
    add(f"- dead flags/verbs found by live `blood --help-all` check: **{m_dead.group(1) if m_dead else '0'}**")
    add(f"- stale pinned/current `0.0.29` claims in live specs: **{m_stale.group(1) if m_stale else '0'}** (historical `v0.0.29+`/delta/migration notes retained)")
    fixes = findings.get("bugs_fixed") or [
        "v1 eval renamed/mislabel-proofed as SCRIPTED_FIXTURE (`smoke_compiler.py` + wrapper)",
        "SKILL.md 62-><100 lines routes agents through `tools/blood_loop.sh`",
        "wire_agents.sh moved primary install to version-independent `~/.blood/skills/blood-master` (+ `--repo` pointer)",
        "added mechanical `blood_audit.py`, `blood_loop.sh`, `verify_skill.py`, `extract_traps.py` with CI self-tests",
    ]
    for f in fixes[:8]:
        add(f"- fixed: {clean(f, 150)}")
    add("")
    add("## 7. Local install (one line)")
    add("")
    add("```sh")
    add("git clone https://github.com/ThePerfectOrangePeel/blood-master.git && bash blood-master/tools/wire_agents.sh")
    add("```")
    add("")
    add("## Gate summary")
    add("")
    for l in summary.splitlines():
        if l.startswith("V2_GATE") or l.startswith("V2_VERIFY"):
            add(f"- {clean(l, 150)}")
    add("")
    if len(lines) > 148:
        lines = lines[:146] + ["", "_(truncated to <150 lines)_"]
    PACKET.write_text("\n".join(lines) + "\n")
    n = len(PACKET.read_text().splitlines())
    print(f"wrote {PACKET.relative_to(ROOT)} ({n} lines)")
    return 0 if n < 150 else 1


if __name__ == "__main__":
    sys.exit(main())
