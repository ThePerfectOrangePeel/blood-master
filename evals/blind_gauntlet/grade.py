#!/usr/bin/env python3
"""Blind gauntlet grader (SCRIPTED_FIXTURE; no LLM required).

For each G01..G12 task:
  - reference/ must PASS verify/verify.sh 100% (which runs tools/blood_loop.sh + blood_audit.py)
  - every mutants/<name>/ overlay on reference/ must FAIL verify.sh
Writes evals/blind_gauntlet/scoreboard.json and prints compact lines.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
GAUNTLET = Path(__file__).resolve().parent
SCORE = GAUNTLET / "scoreboard.json"
COLD = ROOT / "evals" / "COLD_PROMPTS"


def env_for(starter: Path):
    e = os.environ.copy()
    e["BLOOD_CALLS"] = "1"
    e["BLOOD_JOBS"] = "2"
    e["BLOOD_TOOLCHAIN"] = "local"
    e["BLOOD_TOOLCHAIN_AUTO"] = "0"
    e["MAX_BUILD_JOBS"] = "2"
    e["PATH"] = str(Path.home() / ".blood" / "bin") + ":" + e.get("PATH", "")
    e["BLOOD_MASTER_ROOT"] = str(ROOT)
    e["STARTER_DIR"] = str(starter)
    return e


def run_verify(task_dir: Path, candidate: Path, timeout=900):
    with tempfile.TemporaryDirectory(prefix=f"bm-gauntlet-{task_dir.name}-") as td:
        work = Path(td) / task_dir.name
        shutil.copytree(candidate, work)
        vdir = task_dir / "verify"
        for p in vdir.rglob("*"):
            if p.is_file():
                dest = work / p.relative_to(vdir)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, dest)
        script = work / "verify.sh"
        try:
            proc = subprocess.run(
                ["bash", str(script)],
                cwd=str(work),
                env=env_for(task_dir / "starter"),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                errors="replace",
                timeout=timeout,
            )
            return proc.returncode, proc.stdout or ""
        except subprocess.TimeoutExpired:
            return 124, "[TIMEOUT]"


def overlay_candidate(task_dir: Path, mutant_dir: Path, dest: Path):
    shutil.copytree(task_dir / "reference", dest)
    for p in mutant_dir.rglob("*"):
        if p.is_file():
            target = dest / p.relative_to(mutant_dir)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, target)


def write_cold_prompts(tasks):
    COLD.mkdir(parents=True, exist_ok=True)
    written = 0
    for t in tasks:
        src = t / "task.md"
        if src.exists():
            (COLD / f"{t.name}.md").write_text(src.read_text())
            written += 1
    print(f"COLD_PROMPTS written={written} dir={COLD.relative_to(ROOT)}")


def live_llm_info():
    rep = ROOT / "evals" / "live_eval_report.json"
    try:
        data = json.loads(rep.read_text())
    except Exception:  # noqa: BLE001
        data = {}
    if data.get("status") == "REAL_LLM":
        return {
            "kind": "REAL_LLM",
            "mode": data.get("mode"),
            "model": data.get("model"),
            "pass_at_1": data.get("pass_at_1"),
            "pass_at_k": data.get("pass_at_k"),
            "runs": data.get("runs"),
            "report": "evals/live_eval_report.json",
        }
    return {"kind": "NOT_RUN_NO_API_KEY", "report": "evals/live_eval_report.json"}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks", default="", help="comma-separated task ids")
    ap.add_argument("--write-cold-prompts", action="store_true")
    args = ap.parse_args(argv)
    tasks = sorted([p for p in GAUNTLET.glob("G[0-9][0-9]*") if p.is_dir()])
    only = {x.strip() for x in args.tasks.split(",") if x.strip()}
    if only:
        tasks = [t for t in tasks if t.name in only]
    for t in tasks:
        for req in ("task.md", "starter", "verify/verify.sh", "reference", "mutants"):
            if not (t / req).exists():
                print(f"GAUNTLET FAIL {t.name} missing {req}")
                return 1
    if args.write_cold_prompts:
        write_cold_prompts(tasks)

    results = []
    ref_pass = 0
    mut_total = 0
    mut_killed = 0
    for t in tasks:
        rc, out = run_verify(t, t / "reference")
        ref_ok = rc == 0
        if ref_ok:
            ref_pass += 1
        lines = out.strip().splitlines()
        tail_lines = lines[:10] + (["..."] if len(lines) > 12 else []) + lines[-2:]
        tail = "\n".join(tail_lines)
        print(f"GAUNTLET_REF {t.name} {'PASS' if ref_ok else 'FAIL'} rc={rc}")
        if not ref_ok:
            for line in tail.splitlines():
                print(f"  REFDIAG {line[:200]}")
        mutants = sorted([d for d in (t / "mutants").iterdir() if d.is_dir()])
        mut_results = []
        for m in mutants:
            mut_total += 1
            with tempfile.TemporaryDirectory(prefix=f"bm-mut-{t.name}-{m.name}-") as td:
                cand = Path(td) / "cand"
                overlay_candidate(t, m, cand)
                mrc, mout = run_verify(t, cand)
            killed = mrc != 0
            if killed:
                mut_killed += 1
            mt = "\n".join(mout.strip().splitlines()[-4:])
            print(f"GAUNTLET_MUTANT {t.name}/{m.name} {'KILLED' if killed else 'SURVIVED'} rc={mrc}")
            if not killed:
                for line in mt.splitlines():
                    print(f"  MUTDIAG {line[:200]}")
            mut_results.append({"name": m.name, "killed": killed, "rc": mrc, "tail": mt})
        results.append(
            {
                "id": t.name,
                "reference_pass": ref_ok,
                "reference_rc": rc,
                "reference_tail": tail,
                "mutants": mut_results,
            }
        )

    kill_rate = round(mut_killed / mut_total, 4) if mut_total else 0.0
    score = {
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "harness_kind": "SCRIPTED_FIXTURE",
        "metric_kind": "MUTANT_KILL_RATE",
        "blood_version": subprocess.run(
            "blood --version", shell=True, executable="/bin/bash", stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, env=env_for(GAUNTLET)
        ).stdout.strip(),
        "tasks": len(tasks),
        "reference_pass": ref_pass,
        "reference_total": len(tasks),
        "mutants_total": mut_total,
        "mutants_killed": mut_killed,
        "mutant_kill_rate": kill_rate,
        "live_llm": live_llm_info(),
        "results": results,
    }
    SCORE.write_text(json.dumps(score, indent=2) + "\n")
    print(
        f"GAUNTLET refs={ref_pass}/{len(tasks)} mutants_killed={mut_killed}/{mut_total} "
        f"kill_rate={kill_rate:.2%}"
    )
    return 0 if ref_pass == len(tasks) and mut_killed == mut_total and mut_total >= 24 else 1


if __name__ == "__main__":
    sys.exit(main())
