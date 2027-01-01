#!/usr/bin/env python3
"""Orchestrator for all blood-master v2 CI truth gates.

Runs and records:
  py_compile, blood_audit self-test + examples zero-FP, extract_traps, verify_skill,
  smoke_compiler (SCRIPTED_FIXTURE), blind_gauntlet references+mutants, wire_agents
  idempotency, live_eval status, and existing example packages.
Writes compact .relay/live/v2-summary.txt and .relay/live/v2-tools.txt.
"""
from __future__ import annotations

import datetime
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIVE = ROOT / ".relay" / "live"
PROBLEMS: list[str] = []


def env():
    e = os.environ.copy()
    e["BLOOD_CALLS"] = "1"
    e["BLOOD_JOBS"] = "2"
    e["BLOOD_TOOLCHAIN"] = "local"
    e["BLOOD_TOOLCHAIN_AUTO"] = "0"
    e["MAX_BUILD_JOBS"] = "2"
    e["PATH"] = str(Path.home() / ".blood" / "bin") + ":" + e.get("PATH", "")
    return e


def run(cmd, cwd=None, timeout=3600):
    try:
        p = subprocess.Popen(
            cmd,
            shell=True,
            executable="/bin/bash",
            cwd=str(cwd or ROOT),
            env=env(),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
            start_new_session=True,
        )
    except OSError as exc:
        return 127, f"[spawn error] {exc}"
    try:
        out, _ = p.communicate(timeout=timeout)
        return p.returncode, out or ""
    except subprocess.TimeoutExpired:
        try:
            os.killpg(os.getpgid(p.pid), signal.SIGKILL)
        except OSError:
            p.kill()
        try:
            out, _ = p.communicate(timeout=10)
        except Exception:  # noqa: BLE001
            out = ""
        return 124, (out or "") + "\n[TIMEOUT]"


def verify_examples():
    lines = []
    ok_all = True
    for d in sorted((ROOT / "examples").iterdir()):
        if not d.is_dir() or not ((d / "package.blood").exists() or (d / "workspace.blood").exists()):
            continue
        with tempfile.TemporaryDirectory(prefix="bm-example-") as td:
            dest = Path(td) / d.name
            shutil.copytree(d, dest)
            manifest_text = ""
            for p in dest.rglob("package.blood"):
                manifest_text += p.read_text(errors="replace")
            cmds = []
            if re.search(r"\b(deps|test_deps)\s*:\s*\[", manifest_text):
                cmds.append("blood pkg lock")
            cmds += ["blood test", "blood check", "blood lint"]
            if (dest / "verify.sh").exists():
                cmds.append("bash verify.sh")
            ok = True
            first_fail = ""
            for c in cmds:
                rc, out = run(c, dest, timeout=600)
                if rc != 0:
                    ok = False
                    first_fail = f"{c} exit {rc}: " + " | ".join(out.strip().splitlines()[-2:])[:180]
                    break
            lines.append(f"{'PASS' if ok else 'FAIL'} {d.name}" + (f" :: {first_fail}" if first_fail else ""))
            print(f"example {'PASS' if ok else 'FAIL'} {d.name}")
            if not ok:
                ok_all = False
                PROBLEMS.append(f"example failed: {d.name}: {first_fail}")
    (LIVE / "examples-verified.txt").write_text("\n".join(lines) + "\n")
    return ok_all


def main() -> int:
    LIVE.mkdir(parents=True, exist_ok=True)
    summary: list[tuple[str, bool, str]] = []
    py_files = sorted(
        [str(p.relative_to(ROOT)) for p in (ROOT / "tools").glob("*.py")]
        + [str(p.relative_to(ROOT)) for p in (ROOT / "evals").glob("*.py")]
        + ["evals/blind_gauntlet/grade.py"]
    )
    gates = [
        ("py_compile", "python3 -m py_compile " + " ".join(py_files)),
        ("audit_selftest", "python3 tools/blood_audit.py --self-test"),
        ("audit_examples", "python3 tools/blood_audit.py examples"),
        ("extract_traps", "python3 tools/extract_traps.py"),
        ("verify_skill", "python3 tools/verify_skill.py"),
        ("smoke_compiler", "python3 evals/smoke_compiler.py --mode both"),
        ("blind_gauntlet", "python3 evals/blind_gauntlet/grade.py --write-cold-prompts"),
        ("wire_idempotency", "bash tools/test_wire_agents.sh"),
        ("live_eval_status", "python3 evals/live_eval.py --status"),
        ("evidence_g3_g5", "bash tools/audit_evidence.sh"),
    ]
    failures: list[str] = []
    for name, cmd in gates:
        rc, out = run(cmd, timeout=3600)
        (LIVE / f"v2-{name}.txt").write_text(out[-20000:])
        ok = rc == 0
        tail = ""
        if not ok:
            PROBLEMS.append(f"{name} failed rc={rc}")
            tail = " | ".join(out.strip().splitlines()[-3:])[:260]
            if name == "blind_gauntlet":
                picked = [l for l in out.splitlines() if re.search(r"GAUNTLET_REF .* FAIL|REFDIAG|SURVIVED|MUTDIAG", l)]
            elif name == "verify_skill":
                picked = [l for l in out.splitlines() if re.search(r"BLOCK .* FAIL|SKILL_BLOCKS|DEAD_FLAG|STALE_VERSION|VERIFY_SKILL", l)]
            else:
                picked = [l for l in out.splitlines() if re.search(r"FAIL|FAILED|Error|error:|PROBLEM", l)]
            if not picked:
                picked = out.strip().splitlines()[-25:]
            failures.append(f"### {name} (rc={rc})")
            failures.extend(picked[:60])
        summary.append((name, ok, tail))
        print(f"V2_GATE {name} {'PASS' if ok else 'FAIL'} rc={rc}")
        if not ok:
            for line in out.strip().splitlines()[-12:]:
                print("  DIAG " + line[:220])
    ok_examples = verify_examples()
    summary.append(("examples", ok_examples, "" if ok_examples else "one or more examples failed"))

    # Tool verification table artifact.
    selftest = (LIVE / "v2-audit_selftest.txt").read_text(errors="replace") if (LIVE / "v2-audit_selftest.txt").exists() else ""
    m_selftest = re.search(r"(blood_audit self-test: \S+.*)", selftest)
    skill_blocks = (LIVE / "verify-skill-blocks.txt").read_text(errors="replace") if (LIVE / "verify-skill-blocks.txt").exists() else ""
    n_blocks = len([l for l in skill_blocks.splitlines() if l.strip()])
    n_bad_blocks = len([l for l in skill_blocks.splitlines() if " PASS " not in l and " REJECTED " not in l])
    flags_txt = (LIVE / "verify-skill-flags.txt").read_text(errors="replace") if (LIVE / "verify-skill-flags.txt").exists() else ""
    m_flags = re.search(r"dead=(\d+)", flags_txt)
    vers_txt = (LIVE / "verify-skill-versions.txt").read_text(errors="replace") if (LIVE / "verify-skill-versions.txt").exists() else ""
    m_vers = re.search(r"stale=(\d+)", vers_txt)
    traps_txt = (LIVE / "v2-extract_traps.txt").read_text(errors="replace") if (LIVE / "v2-extract_traps.txt").exists() else ""
    m_traps = re.search(r"TRAPS_MINE[^\n]*", traps_txt)
    grade_txt = (LIVE / "v2-blind_gauntlet.txt").read_text(errors="replace") if (LIVE / "v2-blind_gauntlet.txt").exists() else ""
    m_grade = re.search(r"GAUNTLET[^\n]*", grade_txt)
    wire_txt = (LIVE / "wire-test.txt").read_text(errors="replace") if (LIVE / "wire-test.txt").exists() else ""
    m_wire = re.search(r"WIRE_IDEMPOTENCY[^\n]*", wire_txt)
    # count gauntlet verify scripts calling blood_loop.sh
    loop_users = 0
    for v in (ROOT / "evals" / "blind_gauntlet").glob("G*/verify/verify.sh"):
        if "blood_loop.sh" in v.read_text(errors="replace"):
            loop_users += 1
    tool_lines = [
        "| Tool | Verification | Result |",
        "|---|---|---|",
        f"| `tools/blood_audit.py` | {m_selftest.group(1) if m_selftest else 'selftest ran'} | {'PASS' if summary[1][1] else 'FAIL'} |",
        f"| `tools/blood_loop.sh` | called by {loop_users}/12 gauntlet verify suites; first-root-fault truncation <=40 lines | {'PASS' if summary[6][1] else 'FAIL'} |",
        f"| `tools/verify_skill.py` | skill blocks={n_blocks} failed={n_bad_blocks}; dead_flags={m_flags.group(1) if m_flags else '?'}; stale_versions={m_vers.group(1) if m_vers else '?'} | {'PASS' if summary[4][1] else 'FAIL'} |",
        f"| `tools/extract_traps.py` | {m_traps.group(0) if m_traps else 'mining ran'} | {'PASS' if summary[3][1] else 'FAIL'} |",
        f"| `tools/wire_agents.sh` | {m_wire.group(0) if m_wire else 'idempotency ran'} | {'PASS' if summary[7][1] else 'FAIL'} |",
    ]
    (LIVE / "v2-tools.txt").write_text("\n".join(tool_lines) + "\n")

    _, blood_ver = run("blood --version", timeout=30)
    _, clang_ver = run("clang --version | head -n 2", timeout=30)
    (LIVE / "v2-toolchain.txt").write_text(
        (blood_ver.strip() or "blood unknown") + "\n" + (clang_ver.strip() or "clang unknown") + "\n"
    )
    lines = [
        f"V2_SUMMARY generated_at={datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')}",
        f"V2_SUMMARY blood={blood_ver.strip()}",
        f"V2_SUMMARY gauntlet={m_grade.group(0) if m_grade else 'n/a'}",
        f"V2_SUMMARY traps={m_traps.group(0) if m_traps else 'n/a'}",
        f"V2_SUMMARY skill_blocks={n_blocks} failed={n_bad_blocks} dead_flags={m_flags.group(1) if m_flags else '?'} stale={m_vers.group(1) if m_vers else '?'}",
    ]
    for name, ok, tail in summary:
        lines.append(f"V2_GATE {name} {'PASS' if ok else 'FAIL'}" + (f" :: {tail}" if tail else ""))
    (LIVE / "v2-summary.txt").write_text("\n".join(lines) + "\n")
    (LIVE / "v2-failures.txt").write_text("\n".join(failures[:90]) + ("\n" if failures else "no failures\n"))
    print(f"V2_VERIFY {'PASS' if not PROBLEMS else 'FAIL'} gates={len(summary)} problems={len(PROBLEMS)}")
    for p in PROBLEMS:
        print(f"V2_PROBLEM {p}")
    return 0 if not PROBLEMS else 1


if __name__ == "__main__":
    sys.exit(main())
