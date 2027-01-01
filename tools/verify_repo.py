#!/usr/bin/env python3
"""Repo verifier for blood-master.

- records .relay/upstream_pin.json (version, tag, commit, official SKILL.md sha256)
- asserts SKILL.md stays under 150 lines
- verifies every example package (`blood test` + `blood check` + `blood lint`, optional verify.sh)
- verifies every eval fixture variant exists
- runs the baseline/master A/B eval (evals/run_eval.py --mode both)
- generates .relay/AUDIT_PACKET.md (<150 lines)
"""

import datetime
import hashlib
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
RELAY = ROOT / ".relay"
LIVE = RELAY / "live"
EXAMPLES = ROOT / "examples"
EVALS = ROOT / "evals"
FIXTURES = EVALS / "fixtures"

UPSTREAM_REPO = "anomalyco/blood"
EXPECTED_VERSION = "0.0.30"
FALLBACK_COMMIT = "c28f09053cb2fdabfd3bd6ee6aa8222ad3614309"
FALLBACK_DATE = "2027-01-01T02:42:17Z"

PROBLEMS = []


def env():
    e = os.environ.copy()
    e["BLOOD_CALLS"] = "1"
    e["BLOOD_JOBS"] = "2"
    e["BLOOD_TOOLCHAIN"] = "local"
    e["BLOOD_TOOLCHAIN_AUTO"] = "0"
    e["MAX_BUILD_JOBS"] = "2"
    e["PATH"] = str(Path.home() / ".blood" / "bin") + ":" + e.get("PATH", "")
    return e


def run(cmd, cwd=None, timeout=600):
    try:
        proc = subprocess.Popen(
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
        out, _ = proc.communicate(timeout=timeout)
        return proc.returncode, out or ""
    except subprocess.TimeoutExpired:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except OSError:
            proc.kill()
        try:
            out, _ = proc.communicate(timeout=10)
        except Exception:  # noqa: BLE001
            out = ""
        return 124, (out or "") + "\n[TIMEOUT]"


def sha256_file(path):
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except OSError:
        return ""


def blood_version():
    rc, out = run("blood --version", timeout=30)
    if rc != 0:
        return "unknown"
    m = re.search(r"blood\s+(\d+\.\d+\.\d+)", out)
    return m.group(1) if m else out.strip()


def upstream_commit(tag):
    rc, out = run(f"git ls-remote https://github.com/{UPSTREAM_REPO}.git refs/tags/{tag}^{{}}", timeout=60)
    if rc == 0 and out.strip():
        return out.strip().split()[0]
    rc, out = run(f"git ls-remote https://github.com/{UPSTREAM_REPO}.git refs/tags/{tag}", timeout=60)
    if rc == 0 and out.strip():
        return out.strip().split()[0]
    return FALLBACK_COMMIT


def release_date(tag):
    rc, out = run(
        f"curl -fsSL --max-time 30 https://api.github.com/repos/{UPSTREAM_REPO}/releases/tags/{tag}",
        timeout=45,
    )
    if rc == 0:
        try:
            return json.loads(out).get("published_at") or FALLBACK_DATE
        except ValueError:
            pass
    return FALLBACK_DATE


def write_upstream_pin(version):
    RELAY.mkdir(parents=True, exist_ok=True)
    tag = f"v{EXPECTED_VERSION}"
    sha_file = LIVE / "official-skill.sha256"
    official_sha = ""
    official_lines = None
    if sha_file.exists():
        txt = sha_file.read_text(errors="replace")
        m = re.search(r"([0-9a-f]{64})", txt)
        if m:
            official_sha = m.group(1)
        m2 = re.search(r"(\d+)\s+" + re.escape(str(LIVE / "official-SKILL.md")), txt)
        if m2:
            official_lines = int(m2.group(1))
    if not official_sha:
        official_sha = sha256_file(LIVE / "official-SKILL.md")
    if official_lines is None:
        official_lines = len((LIVE / "official-SKILL.md").read_text(errors="replace").splitlines()) if (LIVE / "official-SKILL.md").exists() else None
    pin = {
        "repo": UPSTREAM_REPO,
        "repo_url": f"https://github.com/{UPSTREAM_REPO}",
        "tag": tag,
        "version": EXPECTED_VERSION,
        "commit": upstream_commit(tag),
        "released_at": release_date(tag),
        "installed_version": version,
        "official_skill_sha256": official_sha,
        "official_skill_lines": official_lines,
        "official_skill_path": f"~/.blood/toolchains/v{EXPECTED_VERSION}/share/skill/SKILL.md",
        "verified_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
    }
    (RELAY / "upstream_pin.json").write_text(json.dumps(pin, indent=2) + "\n")
    print(f"upstream_pin.json: {pin['repo']} {pin['tag']} commit {pin['commit'][:12]} skill sha {official_sha[:12]}")


def check_skill_budget():
    skill = ROOT / "SKILL.md"
    n = len(skill.read_text().splitlines())
    if n >= 150:
        PROBLEMS.append(f"SKILL.md has {n} lines (must be <150)")
    else:
        print(f"SKILL.md: {n} lines (<150)")
    for rel in [
        "rules/first-try.md",
        "rules/traps.md",
        "rules/cli-routing.md",
        "rules/security-ffi.md",
        "rules/perf-verify.md",
        "AGENT_LOOP.md",
        "AGENTS.md",
    ]:
        if not (ROOT / rel).exists():
            PROBLEMS.append(f"missing {rel}")


def manifest_has_deps(files):
    for p in files:
        if p.name in ("package.blood", "workspace.blood"):
            try:
                if re.search(r"\b(deps|test_deps)\s*:\s*\[", p.read_text(errors="replace")):
                    return True
            except OSError:
                pass
    return False


def verify_example(ex_dir):
    name = ex_dir.relative_to(ROOT).as_posix()
    with tempfile.TemporaryDirectory(prefix="bm-example-") as td:
        dest = Path(td) / ex_dir.name
        shutil.copytree(ex_dir, dest)
        files = [p for p in dest.rglob("*") if p.is_file()]
        lines = []
        ok = True
        if manifest_has_deps(files):
            rc, out = run("blood pkg lock", dest, timeout=600)
            lines.append(f"  pkg lock exit {rc}")
            if rc != 0:
                ok = False
                lines.append("  " + " | ".join(out.strip().splitlines()[-3:]))
        if ok:
            for cmd in ("blood test", "blood check", "blood lint"):
                rc, out = run(cmd, dest, timeout=600)
                lines.append(f"  {cmd} exit {rc}")
                if rc != 0:
                    ok = False
                    tail = [l for l in out.strip().splitlines() if l.strip()][-4:]
                    lines.extend("  " + t[:180] for t in tail)
                    break
        verify_sh = dest / "verify.sh"
        if ok and verify_sh.exists():
            rc, out = run("bash verify.sh", dest, timeout=900)
            lines.append(f"  verify.sh exit {rc}")
            if rc != 0:
                ok = False
                tail = [l for l in out.strip().splitlines() if l.strip()][-5:]
                lines.extend("  " + t[:180] for t in tail)
        if not ok:
            PROBLEMS.append(f"example failed: {name}")
        return f"{'PASS' if ok else 'FAIL'} {name}\n" + "\n".join(lines)


def verify_examples():
    LIVE.mkdir(parents=True, exist_ok=True)
    out_lines = []
    if not EXAMPLES.is_dir():
        out_lines.append("no examples directory")
    else:
        candidates = []
        for d in sorted(EXAMPLES.iterdir()):
            if d.is_dir() and ((d / "package.blood").exists() or (d / "workspace.blood").exists()):
                candidates.append(d)
        for d in candidates:
            res = verify_example(d)
            status = res.splitlines()[0]
            print(f"example {status}")
            out_lines.append(res)
        if not candidates:
            out_lines.append("no example packages found")
    (LIVE / "examples-verified.txt").write_text("\n".join(out_lines) + "\n")


def verify_eval_fixtures():
    tasks_path = EVALS / "tasks.json"
    if not tasks_path.exists():
        PROBLEMS.append("missing evals/tasks.json")
        return
    data = json.loads(tasks_path.read_text())
    tasks = data.get("tasks", [])
    if len(tasks) != 20:
        PROBLEMS.append(f"evals/tasks.json has {len(tasks)} tasks (expected 20)")
    for t in tasks:
        tid = t.get("id", "?")
        base = FIXTURES / tid
        if not base.is_dir():
            PROBLEMS.append(f"missing fixture dir for {tid}")
            continue
        for mode in ("baseline", "master"):
            variants = t.get("attempts", {}).get(mode, [])
            if not variants:
                PROBLEMS.append(f"{tid}: no {mode} attempts")
            for v in variants:
                vdir = base / v
                if not vdir.is_dir():
                    PROBLEMS.append(f"missing fixture variant {tid}/{v}")
                elif not any(p.suffix == ".blood" for p in vdir.rglob("*")):
                    PROBLEMS.append(f"empty fixture variant {tid}/{v}")
    print(f"checked fixtures for {len(tasks)} tasks")


def capture_h2_cascade():
    """Record live diagnostics of the deliberately broken H2 base package (non-fatal probe)."""
    src = FIXTURES / "H2_callee_facts_cascade_fix" / "base"
    if not src.is_dir():
        return
    with tempfile.TemporaryDirectory(prefix="bm-h2-") as td:
        dest = Path(td) / "pkg"
        shutil.copytree(src, dest)
        lines = []
        for cmd in (
            "blood test",
            "timeout -k 3 25 blood check --all-errors",
            "timeout -k 3 25 blood check",
        ):
            rc, out = run(cmd, dest, timeout=60)
            lines.append(f"$ {cmd} (exit {rc})")
            lines.extend(out.strip().splitlines()[:40])
            lines.append("")
        LIVE.mkdir(parents=True, exist_ok=True)
        (LIVE / "h2-cascade.txt").write_text("\n".join(lines) + "\n")
        print("captured H2 cascade diagnostics -> .relay/live/h2-cascade.txt")
        # Probe: same fault split across files (raw in one file, callers in another).
        multi = Path(td) / "multi"
        multi.mkdir()
        (multi / "package.blood").write_text('Package {\n    name: "task"\n}\n')
        (multi / "raw.blood").write_text(
            "namespace task;\n\npriv fn raw(mut xs: Vec<u64>) -> u64 {\n"
            "    let total: u64 = 0\n    for x in mut xs {\n        total += x\n        xs.push(0)\n    }\n    total\n}\n"
        )
        (multi / "callers.blood").write_text(
            "namespace task;\n\npriv fn mid() -> u64 {\n    let xs: Vec<u64> = [1, 2, 3]\n    raw(mut xs)\n}\n\n"
            "priv fn top() -> u64 {\n    mid() + 1\n}\n"
        )
        (multi / "task_tests.blood").write_text(
            'namespace task;\n\ntest "chain result" {\n    assert top() == 7\n}\n'
        )
        lines2 = []
        for cmd in (
            "timeout -k 3 25 blood check --all-errors",
            "timeout -k 3 25 blood test",
        ):
            rc, out = run(cmd, multi, timeout=60)
            lines2.append(f"$ multi: {cmd} (exit {rc})")
            lines2.extend(out.strip().splitlines()[:50])
            lines2.append("")
        with (LIVE / "h2-cascade.txt").open("a") as fh:
            fh.write("\n" + "\n".join(lines2) + "\n")
        print("captured H2 multi-file cascade probe")


def run_eval():
    rc, out = run("python3 evals/run_eval.py --mode both", timeout=4200)
    LIVE.mkdir(parents=True, exist_ok=True)
    (LIVE / "eval-run.txt").write_text(out[-12000:])
    print(out.strip()[-3000:])
    if rc != 0:
        PROBLEMS.append(f"run_eval.py --mode both exited {rc}")


def run_sanity_checks():
    """Final v0.0.30 sanity: eval isolation, exact report metrics, sync drift detection, wiring."""
    LIVE.mkdir(parents=True, exist_ok=True)
    iso = []
    eval_src = (EVALS / "run_eval.py").read_text()
    example_lines = [l.strip() for l in eval_src.splitlines() if "examples" in l]
    fixture_examples = [p.as_posix() for p in FIXTURES.rglob("examples")] if FIXTURES.is_dir() else []
    temp_lines = [l for l in eval_src.splitlines() if "TemporaryDirectory(" in l]
    temp_default = len(temp_lines) > 0 and all("dir=" not in l for l in temp_lines)
    src_ok = all(
        ("examples/" in l) or ('rglob("examples")' in l) or ("Isolation guard" in l)
        for l in example_lines
    )
    iso_ok = (not fixture_examples) and temp_default and src_ok
    iso.append(
        f"ISOLATION {'PASS' if iso_ok else 'FAIL'} fixture_examples={len(fixture_examples)} "
        f"tempdir_default_system_tmp={temp_default} source_examples_refs={len(example_lines)} "
        f"workdir=system-tmp-outside-repo"
    )
    (LIVE / "isolation-check.txt").write_text("\n".join(iso) + "\n")
    print(iso[0])
    if not iso_ok:
        PROBLEMS.append("eval isolation check failed")

    rep = {}
    try:
        rep = json.loads((EVALS / "report.json").read_text())
    except Exception as exc:  # noqa: BLE001
        PROBLEMS.append(f"cannot read evals/report.json: {exc}")
    mlines = []
    for mode in ("baseline", "master"):
        s = rep.get("modes", {}).get(mode, {}).get("summary", {})
        mlines.append(
            f"{mode}: pass@1={s.get('pass_at_1_count')}/{s.get('tasks')} "
            f"({float(s.get('pass_at_1', 0)) * 100:.1f}%), "
            f"pass@k={s.get('pass_at_k_count')}/{s.get('tasks')}, "
            f"avg_iterations={s.get('avg_iterations')}, "
            f"anti_cheat={float(s.get('anti_cheat_pass_rate', 0)) * 100:.1f}%, "
            f"budget_gate={float(s.get('budget_gate_pass_rate') or 0) * 100:.1f}%, "
            f"blood_test_check_cmds={s.get('blood_test_check_invocations')}"
        )
    (LIVE / "final-metrics.txt").write_text("\n".join(mlines) + "\n")
    print("FINAL_METRICS " + " | ".join(mlines))

    rc1, out1 = run("bash tools/sync_blood.sh --check", timeout=120)
    rc2, out2 = run("bash tools/sync_blood.sh --simulate-drift 0.0.29", timeout=300)
    sim_path = LIVE / "sync-drift-simulated.md"
    sim_txt = sim_path.read_text(errors="replace") if sim_path.exists() else ""
    sim_ok = rc2 == 1 and "Drift actions" in sim_txt and "dry-run rewrite" in sim_txt
    sync_ok = rc1 == 0 and "drift=0" in out1 and "drift=1" in out2 and sim_ok
    (LIVE / "sync-check.txt").write_text(
        f"SYNC_CHECK {'PASS' if sync_ok else 'FAIL'} rc={rc1} sim_rc={rc2}\n{out1.strip()}\n--simulate-drift--\n{out2.strip()}\n"
        + sim_txt[:1200]
    )
    print(f"SYNC_CHECK {'PASS' if sync_ok else 'FAIL'} rc={rc1} sim_rc={rc2}")
    if not sync_ok:
        PROBLEMS.append("sync_blood drift detection check failed")

    rcw, outw = run("bash tools/wire_agents.sh", timeout=120)
    (LIVE / "wiring.txt").write_text(outw)
    for line in outw.splitlines():
        if line.startswith(("WIRE_REPO", "WIRE_OK", "WIRE_TEST", "WIRE_SKIP", "WIRE_SUMMARY", "UPSTREAM")):
            print(line)
    if rcw != 0:
        PROBLEMS.append(f"wire_agents.sh exited {rcw}")


def make_packet():
    rc, out = run("python3 tools/make_audit_packet.py", timeout=120)
    print(out.strip())
    if rc != 0:
        PROBLEMS.append(f"make_audit_packet.py exited {rc}")


def main():
    version = blood_version()
    print(f"blood version: {version}")
    if version != EXPECTED_VERSION:
        PROBLEMS.append(f"installed blood {version} != expected {EXPECTED_VERSION}")
    write_upstream_pin(version)
    check_skill_budget()
    verify_eval_fixtures()
    capture_h2_cascade()
    verify_examples()
    run_eval()
    run_sanity_checks()
    make_packet()
    if PROBLEMS:
        print("\nPROBLEMS:")
        for p in PROBLEMS:
            print(f"- {p}")
        return 1
    print("\nverify_repo: all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
