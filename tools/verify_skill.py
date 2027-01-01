#!/usr/bin/env python3
"""CI truth-checker for the blood-master overlay itself.

1. SKILL.md < 100 lines and AGENT_LOOP.md < 60 lines.
2. Every ```blood block in SKILL.md and rules/*.md is compiled live:
   - plain blocks must pass `blood check` (+ `blood test` when they contain tests);
   - blocks tagged `// BAD` or `// EXPECT_FAIL` must be REJECTED by the compiler.
3. Every `blood <subcommand> --<flag>` in SKILL.md / rules/cli-routing.md is checked
   against live `blood --help-all`; dead flags or verbs fail CI.
4. No stale pinned/current 0.0.29 claims outside historical notes.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIVE = ROOT / ".relay" / "live"
SKILL = ROOT / "SKILL.md"
RULES = sorted((ROOT / "rules").glob("*.md"))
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


def run(cmd, cwd, timeout=180):
    try:
        p = subprocess.run(
            cmd,
            shell=True,
            executable="/bin/bash",
            cwd=str(cwd),
            env=env(),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
            timeout=timeout,
        )
        return p.returncode, p.stdout or ""
    except subprocess.TimeoutExpired:
        return 124, "[TIMEOUT]"


def check_sizes():
    n = len(SKILL.read_text().splitlines())
    if n >= 100:
        PROBLEMS.append(f"SKILL.md has {n} lines (must be <100)")
    loop = ROOT / "AGENT_LOOP.md"
    ln = len(loop.read_text().splitlines()) if loop.exists() else 999
    if ln >= 60:
        PROBLEMS.append(f"AGENT_LOOP.md has {ln} lines (must be <60)")
    print(f"SIZES SKILL.md={n}l AGENT_LOOP.md={ln}l")


def manifest_for(block: str) -> str:
    caps = []
    deps = []
    test_deps = []
    if "crypto.awslc" in block:
        caps.append(".Random")
        deps.append('Dep { name: "crypto", source: .Blood }')
        deps.append('Dep { name: "crypto.awslc", source: .Blood, allow_ffi: true, caps: [.Random] }')
    elif "crypto." in block:
        deps.append('Dep { name: "crypto", source: .Blood }')
    if "abi." in block:
        deps.append('Dep { name: "abi", source: .Blood }')
    if "verify." in block:
        test_deps.append('Dep { name: "verify", source: .Blood }')
    lines = ["Package {", '    name: "snippet"']
    if caps:
        lines.append("    caps: [.Random]")
    for key, items in (("deps", deps), ("test_deps", test_deps)):
        if items:
            lines.append(f"    {key}: [")
            for it in items:
                lines.append(f"        {it}")
            lines.append("    ]")
    lines.append("}")
    return "\n".join(lines) + "\n"


def verify_block(src: str, idx: int, block: str) -> tuple[bool, str]:
    first = next((l.strip() for l in block.splitlines() if l.strip()), "")
    expect_fail = ("// BAD" in block) or ("// EXPECT_FAIL" in block)
    with tempfile.TemporaryDirectory(prefix="bm-skill-") as td:
        root = Path(td)
        stripped = block.strip()
        if re.match(r"^(Package|Workspace)\s*\{", stripped):
            (root / "package.blood").write_text(block)
            m = re.search(r'name:\s*"([^"]+)"', block)
            name = m.group(1) if m else "snippet"
            (root / "code.blood").write_text(
                f"namespace {name};\n\npriv fn ok() -> u64 {{ 1 }}\n\ntest \"smoke ok\" {{ assert ok() == 1 }}\n"
            )
            if re.search(r"\b(deps|test_deps)\s*:", block):
                lock_rc, lock_out = run("blood pkg lock", root)
                if lock_rc != 0:
                    tail = " | ".join(lock_out.strip().splitlines()[-2:])
                    return False, f"FAIL pkg_lock rc={lock_rc} :: {tail[:220]}"
        elif re.match(r"^ffi\s*:\s*Ffi\s*\{", stripped):
            (root / "package.blood").write_text(
                'Package {\n    name: "snippet"\n    ' + block + "\n}\n"
            )
            (root / "code.blood").write_text(
                'namespace snippet;\n\npriv fn ok() -> u64 { 1 }\n\ntest "smoke ok" { assert ok() == 1 }\n'
            )
        else:
            m = re.search(r"^\s*namespace\s+([A-Za-z_][A-Za-z0-9_]*)\s*;", block, re.M)
            name = m.group(1) if m else "snippet"
            code = block if m else f"namespace {name};\n\n{block}\n"
            manifest = manifest_for(block)
            (root / "package.blood").write_text(manifest)
            (root / "code.blood").write_text(code)
            if re.search(r'name:\s*"(crypto|abi|verify)', manifest):
                lock_rc, lock_out = run("blood pkg lock", root, timeout=300)
                if lock_rc != 0:
                    tail = " | ".join(lock_out.strip().splitlines()[-2:])
                    return False, f"FAIL pkg_lock rc={lock_rc} :: {tail[:220]}"
        rc, out = run("blood check", root)
        has_tests = 'test "' in block
        test_rc, test_out = (0, "")
        if has_tests:
            test_rc, test_out = run("blood test", root)
        if expect_fail:
            # The compiler must actually reject the BAD/EXPECT_FAIL block.
            rejected = (rc != 0) or (has_tests and test_rc == 1)
            if rc == 0 and has_tests and test_rc == 0:
                rejected = False
            tail = (out + "\n" + test_out).strip().splitlines()[-2:]
            return rejected, f"{'REJECTED' if rejected else 'NOT_REJECTED'} check_rc={rc} test_rc={test_rc} :: {' | '.join(tail)[:220]}"
        ok = rc == 0 and (not has_tests or test_rc == 0)
        tail = out.strip().splitlines()[-3:]
        return ok, f"{'PASS' if ok else 'FAIL'} check_rc={rc} test_rc={test_rc} :: {' | '.join(tail)[:220]}"


def check_blocks():
    sources = [SKILL] + RULES
    results = []
    total = 0
    for src in sources:
        text = src.read_text(errors="replace")
        for i, m in enumerate(re.finditer(r"```blood\s*\n(.*?)```", text, re.S), 1):
            total += 1
            ok, msg = verify_block(src, i, m.group(1))
            line = f"{src.relative_to(ROOT)}:block{i} {msg}"
            results.append(line)
            print("BLOCK " + line)
            if not ok:
                PROBLEMS.append(f"skill code block failed: {src.relative_to(ROOT)} block {i}: {msg[:140]}")
    LIVE.mkdir(parents=True, exist_ok=True)
    (LIVE / "verify-skill-blocks.txt").write_text("\n".join(results) + "\n")
    print(f"SKILL_BLOCKS total={total} failed={sum(1 for r in results if ' PASS ' not in r and ' REJECTED ' not in r)}")


def live_help_all() -> str:
    with tempfile.TemporaryDirectory(prefix="bm-help-") as td:
        rc, out = run("blood --help-all", Path(td), timeout=60)
    return out if rc == 0 else ""


def check_flags():
    help_txt = live_help_all()
    allowed_flags = set(re.findall(r"(?<![\w-])--?[A-Za-z][A-Za-z0-9-]*", help_txt))
    allowed_flags.update({"--version", "--help", "--help-all"})
    verbs = set(re.findall(r"^\s*blood\s+([a-z][a-z0-9-]*)", help_txt, re.M))
    verbs.update({"help", "version"})
    pkg_sub = set()
    for line in help_txt.splitlines():
        if re.match(r"^\s*blood\s+pkg\s+", line):
            rest = line.split("blood pkg", 1)[1]
            pkg_sub.update(re.findall(r"[a-z][a-z0-9-]*", rest.split("  ")[0]))
    dead = []
    checked = 0
    files = [SKILL, ROOT / "rules" / "cli-routing.md"]
    for src in files:
        text = src.read_text(errors="replace")
        cmds = set()
        for m in re.finditer(r"`([^`]*\bblood\s+[^`]*)`", text):
            cmds.add(m.group(1))
        for line in text.splitlines():
            if re.match(r"^\s*blood\s+", line):
                cmds.add(line.strip())
        for cmd in sorted(cmds):
            cmd = cmd.strip()
            # stop at shell separators / explanatory prose
            cmd = re.split(r"\s(?:&&|\|\||;|\|)\s", cmd)[0]
            toks = re.findall(r"'[^']*'|\"[^\"]*\"|\S+", cmd)
            if not toks or toks[0] != "blood":
                continue
            i = 1
            # skip global flags before the verb
            while i < len(toks) and toks[i].startswith("-"):
                flag = toks[i].split("=", 1)[0].rstrip(".,;:)")
                if flag.startswith("-"):
                    checked += 1
                    if flag not in allowed_flags:
                        dead.append(f"{src.relative_to(ROOT)}: flag {flag} in `{cmd}`")
                i += 1
            if i >= len(toks):
                continue
            verb = toks[i].rstrip(".,;:)")
            if verb in ("-", "--"):
                continue
            if re.match(r"^[a-z][a-z0-9-]*$", verb):
                if verb not in verbs and verb not in ("list", "topics"):
                    dead.append(f"{src.relative_to(ROOT)}: verb blood {verb} in `{cmd}`")
                if verb == "pkg" and i + 1 < len(toks):
                    sub = toks[i + 1].rstrip(".,;:)")
                    if re.match(r"^[a-z][a-z0-9-]*$", sub) and pkg_sub and sub not in pkg_sub:
                        dead.append(f"{src.relative_to(ROOT)}: subcommand blood pkg {sub} in `{cmd}`")
            for tok in toks[i + 1:]:
                for part in tok.split("|"):
                    if part in ("-", "--") or not part.startswith("-"):
                        continue
                    flag = part.split("=", 1)[0].rstrip(".,;:)")
                    if flag.startswith("--") or len(flag) == 2:
                        checked += 1
                        if flag not in allowed_flags:
                            dead.append(f"{src.relative_to(ROOT)}: flag {flag} in `{cmd}`")
    LIVE.mkdir(parents=True, exist_ok=True)
    (LIVE / "verify-skill-flags.txt").write_text(
        f"flags_checked={checked} allowed_flags={len(allowed_flags)} dead={len(dead)}\n"
        + "\n".join(dead)
        + ("\n" if dead else "")
    )
    print(f"CLI_FLAGS checked={checked} allowed={len(allowed_flags)} dead={len(dead)}")
    for d in dead:
        print("DEAD_FLAG " + d)
        PROBLEMS.append(f"dead flag/verb: {d}")


def check_versions():
    pin = ROOT / ".relay" / "upstream_pin.json"
    pinned = "0.0.30"
    try:
        import json

        pinned = json.loads(pin.read_text()).get("version", pinned)
    except Exception:  # noqa: BLE001
        pass
    stale_re = re.compile(
        r"\b(?:pinned(?:\s+(?:at|to|on))?|current(?:ly)?(?:\s+pinned)?|targets?|uses?)\s+[`'\"]?v?(\d+\.\d+\.\d+)\b",
        re.I,
    )
    allow_re = re.compile(r"\b(history|historical|legacy|before|older|upgrade|migration|delta|from)\b", re.I)
    hits = []
    for src in [SKILL, ROOT / "AGENT_LOOP.md", ROOT / "AGENTS.md", *RULES]:
        if not src.exists():
            continue
        for i, line in enumerate(src.read_text(errors="replace").splitlines(), 1):
            for m in stale_re.finditer(line):
                if m.group(1) != pinned and not allow_re.search(line):
                    hits.append(f"{src.relative_to(ROOT)}:{i}: stale claim {m.group(1)} (pinned {pinned})")
    if not re.search(rf"v?{re.escape(pinned)}", SKILL.read_text(errors="replace")):
        hits.append(f"SKILL.md does not mention pinned {pinned}")
    LIVE.mkdir(parents=True, exist_ok=True)
    (LIVE / "verify-skill-versions.txt").write_text(
        f"pinned={pinned} stale={len(hits)}\n" + "\n".join(hits) + ("\n" if hits else "")
    )
    print(f"VERSIONS pinned={pinned} stale={len(hits)}")
    for h in hits:
        print("STALE_VERSION " + h)
        PROBLEMS.append(f"stale version claim: {h}")


def main() -> int:
    check_sizes()
    check_versions()
    check_flags()
    check_blocks()
    if PROBLEMS:
        print("VERIFY_SKILL FAIL")
        for p in PROBLEMS:
            print(f"- {p}")
        return 1
    print("VERIFY_SKILL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
