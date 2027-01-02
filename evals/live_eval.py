#!/usr/bin/env python3
"""Real blind LLM evaluation harness for blood-master v2 (OpenAI-compatible API).

Requires environment variables (never committed):
  EVAL_BASE_URL  e.g. https://api.example.com/v1
  EVAL_API_KEY   bearer token
  EVAL_MODEL     model name

If credentials are absent, prints/writes NOT_RUN_NO_API_KEY and fabricates nothing.
Metrics recorded are REAL_LLM: pass@1, pass@k, retries/tool steps, tokens, wall time,
blood_audit violations, doc/guide lookups and calls.jsonl repeated-lookup waste.

Usage:
  python3 evals/live_eval.py --mode baseline --trials 2
  python3 evals/live_eval.py --mode master --trials 2 --tasks G01_log_analyzer
  python3 evals/live_eval.py --status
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
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GAUNTLET = ROOT / "evals" / "blind_gauntlet"
REPORT = ROOT / "evals" / "live_eval_report.json"
COLD = ROOT / "evals" / "COLD_PROMPTS"


def env_blood():
    e = os.environ.copy()
    e.pop("EVAL_API_KEY", None)
    e["BLOOD_CALLS"] = "1"
    e["BLOOD_JOBS"] = "2"
    e["BLOOD_TOOLCHAIN"] = "local"
    e["BLOOD_TOOLCHAIN_AUTO"] = "0"
    e["MAX_BUILD_JOBS"] = "2"
    e["PATH"] = str(Path.home() / ".blood" / "bin") + ":" + e.get("PATH", "")
    return e


def system_prompt(mode: str) -> str:
    if mode == "baseline":
        official = Path.home() / ".blood" / "toolchains" / "v0.0.30" / "share" / "skill" / "SKILL.md"
        if not official.exists():
            official = ROOT / ".relay" / "upstream" / "SKILL.md"
        text = official.read_text(errors="replace") if official.exists() else ""
        return (
            "You are a Blood engineer working in an isolated repository. Use the official "
            "anomalyco/blood skill below. You may run shell commands (blood test/check/lint etc). "
            "Fix all compiler errors and make the package pass tests.\n\n" + text
        )
    overlay = []
    for rel in ("SKILL.md", "AGENT_LOOP.md", "rules/first-try.md", "rules/traps.md"):
        p = ROOT / rel
        if p.exists():
            overlay.append(f"--- {rel} ---\n" + p.read_text(errors="replace"))
    return (
        "You are a Blood engineer working in an isolated repository using blood-master v2. "
        "Prefer the single inner-loop command `bash "
        + str(ROOT / "tools" / "blood_loop.sh")
        + "` (runs blood test/check/lint + static audit; exit 2 from blood test means FAIL). "
        "Read the overlay below and keep changes minimal.\n\n" + "\n\n".join(overlay)
    )


def chat_completion(url: str, key: str, model: str, messages: list, tools: list):
    body = json.dumps(
        {"model": model, "messages": messages, "tools": tools, "tool_choice": "auto", "temperature": 0}
    ).encode()
    req = urllib.request.Request(
        url.rstrip("/") + "/chat/completions",
        data=body,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "run_command",
            "description": "Run a bash command in the isolated task workspace.",
            "parameters": {
                "type": "object",
                "properties": {"command": {"type": "string"}},
                "required": ["command"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Write a file (relative path) in the isolated task workspace.",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read a file (relative path) from the isolated task workspace.",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
            },
        },
    },
]


def count_calls_before():
    p = Path.home() / ".blood" / "calls.jsonl"
    try:
        return sum(1 for _ in p.open("r", errors="replace")) if p.exists() else 0
    except OSError:
        return 0


def calls_since(before: int):
    p = Path.home() / ".blood" / "calls.jsonl"
    if not p.exists():
        return []
    try:
        lines = p.read_text(errors="replace").splitlines()[before:]
    except OSError:
        return []
    out = []
    for line in lines:
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    return out


def run_agent(work: Path, task_prompt: str, mode: str, url: str, key: str, model: str, max_steps: int = 40):
    messages = [
        {"role": "system", "content": system_prompt(mode)},
        {"role": "user", "content": task_prompt},
    ]
    tokens_in = 0
    tokens_out = 0
    steps = 0
    saw_token_usage = False
    while steps < max_steps:
        steps += 1
        try:
            resp = chat_completion(url, key, model, messages, TOOLS)
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError) as exc:
            return {"ok": False, "error": f"api: {exc}", "steps": steps, "tokens_in": tokens_in, "tokens_out": tokens_out}
        usage = resp.get("usage") or {}
        if "prompt_tokens" in usage or "completion_tokens" in usage:
            saw_token_usage = True
            tokens_in += int(usage.get("prompt_tokens") or 0)
            tokens_out += int(usage.get("completion_tokens") or 0)
        msg = (resp.get("choices") or [{}])[0].get("message") or {}
        tool_calls = msg.get("tool_calls") or []
        if msg.get("content") is not None:
            messages.append({"role": "assistant", "content": msg.get("content") or "", "tool_calls": tool_calls})
        if not tool_calls:
            break
        for tc in tool_calls:
            fn = (tc.get("function") or {})
            name = fn.get("name", "")
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except ValueError:
                args = {}
            result = ""
            if name == "run_command":
                cmd = str(args.get("command", ""))
                try:
                    proc = subprocess.run(
                        cmd, shell=True, executable="/bin/bash", cwd=str(work), env=env_blood(),
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", timeout=180,
                    )
                    result = (proc.stdout or "")[-4000:]
                    if len(proc.stdout or "") > 4000:
                        result = "…" + result
                    result = f"exit={proc.returncode}\n{result}"
                except subprocess.TimeoutExpired:
                    result = "exit=124\n[TIMEOUT]"
            elif name == "write_file":
                rel = str(args.get("path", "")).lstrip("/")
                root = work.resolve()
                target = (work / rel).resolve()
                if target == root or root in target.parents:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text(str(args.get("content", "")))
                    result = "written"
                else:
                    result = "rejected: path outside workspace"
            elif name == "read_file":
                rel = str(args.get("path", "")).lstrip("/")
                root = work.resolve()
                target = (work / rel).resolve()
                if target.is_file() and (target == root or root in target.parents):
                    result = target.read_text(errors="replace")[:6000]
                else:
                    result = "not found"
            else:
                result = f"unknown tool: {name}"
            messages.append({"role": "tool", "tool_call_id": tc.get("id", ""), "content": result})
    return {"ok": True, "steps": steps, "tokens_in": tokens_in, "tokens_out": tokens_out, "saw_usage": saw_token_usage}


def grade_work(task_dir: Path, work: Path):
    for p in (task_dir / "verify").rglob("*"):
        if p.is_file():
            dest = work / p.relative_to(task_dir / "verify")
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, dest)
    env = env_blood()
    env["BLOOD_MASTER_ROOT"] = str(ROOT)
    env["STARTER_DIR"] = str(task_dir / "starter")
    try:
        proc = subprocess.run(
            ["bash", "verify.sh"], cwd=str(work), env=env, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, errors="replace", timeout=900,
        )
        return proc.returncode == 0, proc.stdout[-1500:]
    except subprocess.TimeoutExpired:
        return False, "[TIMEOUT]"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["baseline", "master"], default="baseline")
    ap.add_argument("--trials", type=int, default=2)
    ap.add_argument("--tasks", default="")
    ap.add_argument("--max-steps", type=int, default=40)
    ap.add_argument("--status", action="store_true")
    args = ap.parse_args(argv)

    base_url = os.environ.get("EVAL_BASE_URL", "")
    api_key = os.environ.get("EVAL_API_KEY", "")
    model = os.environ.get("EVAL_MODEL", "")
    ready = bool(base_url and api_key and model)
    if args.status or not ready:
        status = "READY" if ready else "NOT_RUN_NO_API_KEY"
        live = ROOT / ".relay" / "live"
        live.mkdir(parents=True, exist_ok=True)
        (live / "live-eval-status.txt").write_text(
            f"status={status} base_url_set={bool(base_url)} api_key_set={bool(api_key)} model_set={bool(model)}\n"
        )
        if not REPORT.exists() or not ready:
            REPORT.write_text(json.dumps({
                "harness_kind": "NOT_RUN",
                "status": status,
                "metric_kind": "NOT_RUN_NO_API_KEY" if not ready else "REAL_LLM_READY",
                "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
                "note": "Run with EVAL_BASE_URL, EVAL_API_KEY, EVAL_MODEL to collect REAL_LLM metrics.",
            }, indent=2) + "\n")
        print(f"LIVE_EVAL status={status}")
        return 0

    tasks = sorted([p for p in GAUNTLET.glob("G[0-9][0-9]*") if p.is_dir()])
    only = {x.strip() for x in args.tasks.split(",") if x.strip()}
    if only:
        tasks = [t for t in tasks if t.name in only]
    results = []
    start_all = time.time()
    for t in tasks:
        prompt = (t / "task.md").read_text()
        for trial in range(args.trials):
            before_calls = count_calls_before()
            t0 = time.time()
            with tempfile.TemporaryDirectory(prefix=f"bm-live-{t.name}-") as td:
                work = Path(td) / t.name
                shutil.copytree(t / "starter", work)
                agent = run_agent(work, prompt, args.mode, base_url, api_key, model, args.max_steps)
                passed, tail = grade_work(t, work) if agent.get("ok") else (False, agent.get("error", ""))
                audit_rc, audit_out = 1, ""
                if agent.get("ok"):
                    ap_res = subprocess.run(
                        ["python3", str(ROOT / "tools" / "blood_audit.py"), "."],
                        cwd=str(work), env=env_blood(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                    )
                    audit_rc = ap_res.returncode
                    audit_out = ap_res.stdout or ""
            recs = calls_since(before_calls)
            doc_lookups = 0
            doc_counts = {}
            for rec in recs:
                cmd = str(rec.get("cmd", rec.get("command", rec.get("args", ""))))
                if any(k in cmd for k in ("guide", "show", "pkg search", "pkg info", " map ")):
                    doc_lookups += 1
                    doc_counts[cmd] = doc_counts.get(cmd, 0) + 1
            repeated = {k: v for k, v in doc_counts.items() if v > 1}
            violations = len([l for l in audit_out.splitlines() if "] -> " in l])
            results.append({
                "task": t.name,
                "trial": trial + 1,
                "mode": args.mode,
                "passed": passed,
                "steps": agent.get("steps", 0),
                "tokens_in": agent.get("tokens_in"),
                "tokens_out": agent.get("tokens_out"),
                "token_usage_reported": agent.get("saw_usage", False),
                "wall_s": round(time.time() - t0, 2),
                "audit_violations": violations,
                "audit_rc": audit_rc,
                "doc_lookup_calls": doc_lookups,
                "repeated_doc_lookups": repeated,
                "calls_records": len(recs),
                "tail": tail,
            })
            print(f"LIVE_EVAL {args.mode} {t.name} trial={trial+1} passed={passed} steps={agent.get('steps')} wall={results[-1]['wall_s']}s")
    total = len(results)
    pass1 = sum(1 for r in results if r["passed"])
    pass_by_task = {}
    for r in results:
        pass_by_task.setdefault(r["task"], False)
        pass_by_task[r["task"]] = pass_by_task[r["task"]] or r["passed"]
    report = {
        "harness_kind": "REAL_LLM",
        "status": "REAL_LLM",
        "metric_kind": "REAL_LLM",
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "mode": args.mode,
        "model": model,
        "trials": args.trials,
        "tasks": len(tasks),
        "runs": total,
        "pass_at_1_count": pass1,
        "pass_at_1": round(pass1 / total, 4) if total else 0.0,
        "pass_at_k_count": sum(1 for v in pass_by_task.values() if v),
        "pass_at_k": round(sum(1 for v in pass_by_task.values() if v) / len(pass_by_task), 4) if pass_by_task else 0.0,
        "avg_steps": round(sum(r["steps"] for r in results) / total, 2) if total else 0.0,
        "tokens_in": sum((r["tokens_in"] or 0) for r in results),
        "tokens_out": sum((r["tokens_out"] or 0) for r in results),
        "wall_s": round(time.time() - start_all, 2),
        "audit_violations_total": sum(r["audit_violations"] for r in results),
        "doc_lookup_calls_total": sum(r["doc_lookup_calls"] for r in results),
        "repeated_doc_lookup_runs": sum(1 for r in results if r["repeated_doc_lookups"]),
        "results": results,
    }
    REPORT.write_text(json.dumps(report, indent=2) + "\n")
    print(f"LIVE_EVAL_DONE mode={args.mode} pass@1={report['pass_at_1_count']}/{total} pass@k={report['pass_at_k']} wall={report['wall_s']}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
