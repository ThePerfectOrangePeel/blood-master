#!/usr/bin/env python3
"""SCRIPTED_FIXTURE compiler regression suite for blood-master (NOT an LLM eval).

Deterministic differential replay: each task in evals/tasks.json carries authored first-try
attempts. Baseline fixtures are authored with the mistakes the official skill allows; master
fixtures are authored from the blood-master overlay. Every attempt is materialized in an
isolated temp directory and gated by real `blood test` / `blood check` / `blood lint` commands
plus static anti-cheat regexes and the @budget trap gate. No model endpoint is called.

Metric label: COMPILER_SMOKE (harness: SCRIPTED_FIXTURE). Live LLM numbers live in
evals/live_eval.py and are labelled REAL_LLM or NOT_RUN_NO_API_KEY.

Usage:
    python3 evals/smoke_compiler.py --mode both
    python3 evals/smoke_compiler.py --mode baseline --tasks A1_view_slice_no_clone
"""

import argparse
import datetime
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVALS = ROOT / "evals"
FIXTURES = EVALS / "fixtures"
REPORT_JSON = EVALS / "report.json"
REPORT_MD = EVALS / "report.md"

BLOOD_ENV = {
    "BLOOD_CALLS": "1",
    "BLOOD_JOBS": "2",
    "BLOOD_TOOLCHAIN": "local",
    "BLOOD_TOOLCHAIN_AUTO": "0",
    "MAX_BUILD_JOBS": "2",
}


def blood_env():
    env = os.environ.copy()
    env.update(BLOOD_ENV)
    home = str(Path.home())
    env["PATH"] = f"{home}/.blood/bin:" + env.get("PATH", "")
    return env


def calls_path():
    return Path.home() / ".blood" / "calls.jsonl"


def count_calls():
    p = calls_path()
    if not p.exists():
        return 0
    try:
        with p.open("r", errors="replace") as fh:
            return sum(1 for _ in fh)
    except OSError:
        return 0


def read_calls_since(before_count):
    p = calls_path()
    if not p.exists():
        return []
    try:
        lines = p.read_text(errors="replace").splitlines()
    except OSError:
        return []
    out = []
    for line in lines[before_count:]:
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except ValueError:
            out.append({"raw": line[:240]})
    return out


def pick_key(obj, keys):
    for k in keys:
        if k in obj:
            return obj[k]
    return None


def summarize_calls(records):
    parsed = []
    for rec in records:
        if not isinstance(rec, dict):
            continue
        cmd = pick_key(rec, ["cmd", "command", "argv", "args", "verb", "name"])
        if isinstance(cmd, list):
            cmd = " ".join(str(x) for x in cmd)
        if cmd is None:
            cmd = rec.get("raw", "")
        dur = pick_key(rec, ["wall_ms", "duration_ms", "elapsed_ms", "ms", "dur_ms", "ms_total"])
        if dur is None and "elapsed_ns" in rec:
            try:
                dur = float(rec["elapsed_ns"]) / 1e6
            except (TypeError, ValueError):
                dur = None
        exitc = pick_key(rec, ["exit", "exit_code", "code", "status", "rc"])
        parsed.append({"cmd": str(cmd), "ms": dur, "exit": exitc})

    def is_doc(cmd):
        return re.search(r"\b(guide|show|map|pkg\s+search|pkg\s+info|--help|help)\b", cmd) is not None

    def failed(p):
        return p["exit"] not in (0, None, "0", False, "ok", "success")

    slow = sorted(
        [p for p in parsed if isinstance(p["ms"], (int, float))],
        key=lambda p: p["ms"],
        reverse=True,
    )[:8]
    doc_counts = {}
    for p in parsed:
        if is_doc(p["cmd"]):
            doc_counts[p["cmd"][:120]] = doc_counts.get(p["cmd"][:120], 0) + 1
    failing = {}
    for p in parsed:
        if failed(p):
            failing[p["cmd"][:120]] = failing.get(p["cmd"][:120], 0) + 1
    repeated_docs = {k: v for k, v in doc_counts.items() if v > 1}
    return {
        "records": len(parsed),
        "slowest": [
            {"cmd": s["cmd"][:160], "ms": s["ms"], "exit": s["exit"]} for s in slow
        ],
        "doc_lookup_calls": sum(doc_counts.values()),
        "repeated_doc_lookups": repeated_docs,
        "failing_commands": failing,
    }


def load_tasks():
    data = json.loads((EVALS / "tasks.json").read_text())
    return data["tasks"]


def collect_files(task_id, variant):
    files = {}
    base = FIXTURES / task_id / "base"
    if base.is_dir():
        for p in sorted(base.rglob("*")):
            if p.is_file():
                files[str(p.relative_to(base))] = p.read_text()
    vdir = FIXTURES / task_id / variant
    if not vdir.is_dir():
        raise FileNotFoundError(f"missing fixture variant: {task_id}/{variant}")
    for p in sorted(vdir.rglob("*")):
        if p.is_file():
            files[str(p.relative_to(vdir))] = p.read_text()
    return files


def manifest_files(files):
    for name, text in files.items():
        if Path(name).name in ("package.blood", "workspace.blood"):
            yield name, text


def manifest_needs_lock(files):
    for _, text in manifest_files(files):
        if re.search(r"\b(deps|test_deps)\s*:\s*\[", text):
            return True
    return False


def check_anti_cheat(task, files):
    ac = task.get("anti_cheat", {})
    failures = []
    manifest_text = "\n".join(t for _, t in manifest_files(files))
    source_text = "\n".join(
        t
        for name, t in files.items()
        if name.endswith(".blood") and Path(name).name not in ("package.blood", "workspace.blood")
    )
    for scope_name, text in (("sources", source_text), ("manifest", manifest_text)):
        spec = ac.get(scope_name, {})
        for pat in spec.get("ban", []):
            if re.search(pat, text, re.M):
                failures.append(f"{scope_name}: banned pattern /{pat}/")
        for pat in spec.get("require", []):
            if not re.search(pat, text, re.M):
                failures.append(f"{scope_name}: missing required pattern /{pat}/")
    if ac.get("test_names_not_fn_names"):
        titles = set(re.findall(r'test\s+"([^"]+)"', source_text))
        fns = set(re.findall(r"\bfn\s+([A-Za-z_][A-Za-z0-9_]*)\s*[\(<.]", source_text))
        clash = sorted(titles & fns)
        if clash:
            failures.append(f"sources: test title clashes fn name: {clash}")
    return failures


DIAG_RE = re.compile(
    r"(error|warning|trap|fail|refus|denied|not found|budget_exceeded|unbound|mismatch|expected|"
    r"blood |exit=)",
    re.I,
)


def extract_diags(output):
    diags = []
    for raw in (output or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        if DIAG_RE.search(line):
            diags.append(line[:220])
        if len(diags) >= 8:
            break
    return diags


def run_cmd(cmd, cwd, timeout_s):
    t0 = time.time()
    try:
        proc = subprocess.Popen(
            cmd,
            cwd=str(cwd),
            shell=True,
            executable="/bin/bash",
            env=blood_env(),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
            start_new_session=True,
        )
    except OSError as exc:
        return 127, f"[spawn error] {exc}", time.time() - t0
    try:
        out, _ = proc.communicate(timeout=timeout_s)
        return proc.returncode, out or "", time.time() - t0
    except subprocess.TimeoutExpired:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except OSError:
            proc.kill()
        try:
            out, _ = proc.communicate(timeout=10)
        except Exception:  # noqa: BLE001
            out = ""
        return 124, (out or "") + f"\n[TIMEOUT after {timeout_s}s]", time.time() - t0


def eval_attempt(task, variant, timeout_s):
    files = collect_files(task["id"], variant)
    failures = []
    commands = []
    wall = 0.0
    pkg_lock_ran = False
    with tempfile.TemporaryDirectory(prefix=f"bm-{task['id']}-") as td:
        root = Path(td)
        for rel, content in files.items():
            target = root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content)
        # Isolation guard: the workdir is a fresh temp dir; examples/ and the repo root never leak in.
        leaked = [p.name for p in root.rglob("examples")] if root.is_dir() else []
        if ROOT in root.parents or leaked:
            failures.append({"stage": "isolation", "detail": ["examples/ or project root leaked into eval workdir"]})
        if manifest_needs_lock(files) and "package.lock" not in files:
            rc, out, dt = run_cmd("blood pkg lock", root, max(timeout_s, 300))
            pkg_lock_ran = True
            wall += dt
            commands.append({"cmd": "blood pkg lock", "exit": rc, "s": round(dt, 2)})
            if rc != 0 and rc != 2:
                failures.append(
                    {"stage": "pkg_lock", "cmd": "blood pkg lock", "exit": rc, "out_tail": out[-1200:]}
                )
        budget_hit = False
        for cmd in task.get("pass_cmds", ["blood test", "blood check", "blood lint"]):
            rc, out, dt = run_cmd(cmd, root, timeout_s)
            wall += dt
            commands.append({"cmd": cmd, "exit": rc, "s": round(dt, 2)})
            if re.search(r"(heap|buffer_copy|step)_budget_exceeded", out):
                budget_hit = True
            if rc != 0:
                failures.append(
                    {
                        "stage": "cmd",
                        "cmd": cmd,
                        "exit": rc,
                        "out_tail": out[-1400:],
                        "diags": extract_diags(out),
                    }
                )
                break
        ac_fail = check_anti_cheat(task, files)
        if ac_fail:
            failures.append({"stage": "anti_cheat", "detail": ac_fail})
        if task.get("budget_gate") and budget_hit:
            failures.append({"stage": "budget", "detail": ["budget trap hit"]})
        last_out = ""
        if failures:
            for f in reversed(failures):
                if "out_tail" in f:
                    last_out = f["out_tail"]
                    break
        return {
            "variant": variant,
            "passed": len(failures) == 0,
            "failures": failures,
            "commands": commands,
            "wall_s": round(wall, 2),
            "pkg_lock": pkg_lock_ran,
            "diags": extract_diags(last_out),
        }


def run_mode(tasks, mode, timeout_s):
    before = count_calls()
    t0 = time.time()
    results = []
    for task in tasks:
        attempts = task.get("attempts", {}).get(mode)
        if not attempts:
            raise ValueError(f"task {task['id']} has no attempts for mode {mode}")
        rec = {
            "id": task["id"],
            "category": task.get("category", ""),
            "budget_gate": bool(task.get("budget_gate", False)),
            "first_try_pass": False,
            "pass_at_k": False,
            "iterations": len(attempts),
            "anti_cheat_pass_first": False,
            "budget_pass_first": False,
            "attempts": [],
        }
        passed = False
        for idx, variant in enumerate(attempts):
            attempt = eval_attempt(task, variant, timeout_s)
            rec["attempts"].append(attempt)
            ac_ok = not any(f["stage"] == "anti_cheat" for f in attempt["failures"])
            budget_ok = not any(f["stage"] == "budget" for f in attempt["failures"])
            if idx == 0:
                rec["first_try_pass"] = attempt["passed"]
                rec["anti_cheat_pass_first"] = ac_ok
                rec["budget_pass_first"] = budget_ok
            if attempt["passed"] and not passed:
                passed = True
                rec["pass_at_k"] = True
                rec["iterations"] = idx + 1
                rec["pass_variant"] = variant
                break
        results.append(rec)
    wall = time.time() - t0
    calls = summarize_calls(read_calls_since(before))
    return results, {"wall_s": round(wall, 2), "calls": calls}


def aggregate(results, extra):
    total = len(results)
    pass1 = sum(1 for r in results if r["first_try_pass"])
    passk = sum(1 for r in results if r["pass_at_k"])
    iters = [r["iterations"] for r in results]
    avg_iters = round(sum(iters) / total, 2) if total else 0.0
    blood_cmds = sum(
        1
        for r in results
        for a in r["attempts"]
        for c in a["commands"]
        if c["cmd"].startswith("blood test") or c["cmd"].startswith("blood check")
    )
    anti = sum(1 for r in results if r["anti_cheat_pass_first"])
    budget_tasks = [r for r in results if r["budget_gate"]]
    budget_ok = sum(1 for r in budget_tasks if r["budget_pass_first"] and r["first_try_pass"])
    return {
        "tasks": total,
        "pass_at_1": round(pass1 / total, 4) if total else 0.0,
        "pass_at_1_count": pass1,
        "pass_at_k": round(passk / total, 4) if total else 0.0,
        "pass_at_k_count": passk,
        "avg_iterations": avg_iters,
        "blood_test_check_invocations": blood_cmds,
        "anti_cheat_pass_rate": round(anti / total, 4) if total else 0.0,
        "budget_gate_tasks": len(budget_tasks),
        "budget_gate_pass_rate": round(budget_ok / len(budget_tasks), 4) if budget_tasks else None,
        "wall_s": extra["wall_s"],
        "calls": extra["calls"],
    }


def first_failure_summary(rec):
    for attempt in rec["attempts"]:
        if not attempt["passed"]:
            for f in attempt["failures"]:
                if f["stage"] == "cmd":
                    diag = (f.get("diags") or [""])[0]
                    return f"{f['cmd']} exit {f['exit']}: {diag[:110]}"
                if f["stage"] == "anti_cheat":
                    return "anti-cheat: " + "; ".join(f["detail"])[:110]
                if f["stage"] == "budget":
                    return "budget: trap hit"
                if f["stage"] == "pkg_lock":
                    return f"pkg lock exit {f['exit']}"
    return "pass"


def render_markdown(report):
    lines = []
    lines.append("# blood-master compiler smoke report (SCRIPTED_FIXTURE / COMPILER_SMOKE)")
    lines.append("")
    lines.append(f"- Generated: {report['generated_at']}")
    lines.append(f"- Blood: `{report.get('blood_version', 'unknown')}`")
    lines.append(f"- Partial: `{report.get('partial', False)}`")
    lines.append(
        "- Harness: SCRIPTED_FIXTURE — deterministic compiler-backed replay of authored baseline "
        "vs master first-try attempts (not REAL_LLM; live LLM harness = evals/live_eval.py)."
    )
    lines.append("")
    lines.append("| Metric | baseline | master |")
    lines.append("|---|---|---|")
    modes = report["modes"]
    b = modes.get("baseline", {}).get("summary")
    m = modes.get("master", {}).get("summary")

    def fmt(v):
        if v is None:
            return "n/a"
        if isinstance(v, float):
            return f"{v:.2%}" if v <= 1.0 and v >= 0.0 else f"{v}"
        return str(v)

    for label, key in [
        ("pass@1", "pass_at_1"),
        ("pass@k", "pass_at_k"),
        ("avg iterations", "avg_iterations"),
        ("anti-cheat pass rate", "anti_cheat_pass_rate"),
        ("@budget gate pass rate", "budget_gate_pass_rate"),
        ("blood test/check invocations", "blood_test_check_invocations"),
        ("wall-clock s", "wall_s"),
    ]:
        bv = b.get(key) if b else None
        mv = m.get(key) if m else None
        if key in ("avg_iterations", "blood_test_check_invocations", "wall_s"):
            lines.append(f"| {label} | {bv} | {mv} |")
        else:
            lines.append(f"| {label} | {fmt(bv)} | {fmt(mv)} |")
    lines.append("")
    for mode in ("baseline", "master"):
        if mode not in modes:
            continue
        lines.append(f"## {mode} per-task")
        lines.append("")
        lines.append("| Task | pass@1 | pass@k | iters | blood cmds | first failure |")
        lines.append("|---|---|---|---|---|---|")
        for rec in modes[mode]["tasks"]:
            cmds = sum(len(a["commands"]) for a in rec["attempts"])
            lines.append(
                f"| {rec['id']} | {'yes' if rec['first_try_pass'] else 'no'} | "
                f"{'yes' if rec['pass_at_k'] else 'no'} | {rec['iterations']} | {cmds} | "
                f"{first_failure_summary(rec).replace('|', '/')} |"
            )
        lines.append("")
    if len(lines) > 140:
        lines = lines[:138] + ["", "_(truncated to 140 lines)_"]
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["baseline", "master", "both"], default="both")
    ap.add_argument("--tasks", default="", help="comma-separated task ids (default: all)")
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--no-write", action="store_true")
    args = ap.parse_args(argv)

    tasks = load_tasks()
    only = [t.strip() for t in args.tasks.split(",") if t.strip()]
    if only:
        wanted = set(only)
        tasks = [t for t in tasks if t["id"] in wanted]
        missing = wanted - {t["id"] for t in tasks}
        if missing:
            print(f"unknown task ids: {sorted(missing)}", file=sys.stderr)
            return 2

    modes_to_run = ["baseline", "master"] if args.mode == "both" else [args.mode]
    report = {
        "schema_version": 2,
        "harness_kind": "SCRIPTED_FIXTURE",
        "metric_kind": "COMPILER_SMOKE",
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "partial": bool(only),
        "blood_version": "",
        "modes": {},
    }
    try:
        ver = subprocess.run(
            "blood --version",
            shell=True,
            executable="/bin/bash",
            env=blood_env(),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=30,
        ).stdout.strip()
        report["blood_version"] = ver
    except Exception as exc:  # noqa: BLE001
        report["blood_version"] = f"unavailable ({exc})"

    for mode in modes_to_run:
        results, extra = run_mode(tasks, mode, args.timeout)
        report["modes"][mode] = {
            "tasks": results,
            "summary": aggregate(results, extra),
        }

    if not args.no_write:
        REPORT_JSON.write_text(json.dumps(report, indent=2) + "\n")
        REPORT_MD.write_text(render_markdown(report))
        print(f"wrote {REPORT_JSON.relative_to(ROOT)} and {REPORT_MD.relative_to(ROOT)}")

    for mode in modes_to_run:
        s = report["modes"][mode]["summary"]
        print(
            f"COMPILER_SMOKE [{mode}] pass@1={s['pass_at_1_count']}/{s['tasks']} pass@k={s['pass_at_k_count']}/{s['tasks']} "
            f"avg_iters={s['avg_iterations']} anti_cheat={s['anti_cheat_pass_rate']} "
            f"wall={s['wall_s']}s"
        )

    if args.mode == "both":
        if any(not r["first_try_pass"] for r in report["modes"]["master"]["tasks"]):
            print("master first-try failures present", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
