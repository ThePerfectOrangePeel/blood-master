#!/usr/bin/env python3
"""Fast static policy gate for Blood repositories (blood-master v2).

Usage:
    python3 tools/blood_audit.py PATH [PATH...]   # exit 1 on violations
    python3 tools/blood_audit.py --self-test      # unit tests + zero-FP check on examples/

Output format: <file>:<line> [<rule>] -> <one-line fix>
"""
from __future__ import annotations

import re
import sys
import tempfile
from pathlib import Path

SKIP_DIRS = {".git", ".relay", "node_modules", "target", "build", "dist", "_research"}
CODE_RULES = (
    "block-comment",
    "unwrap",
    "let-mut",
    "derive-clone",
    "push-str",
    "unaudited",
    "unseeded-map",
    "impl-store-key",
    "awslc-caps",
    "catch-wildcard",
)
TEXT_RULES = ("stale-version", "exit2-as-pass")

FIXES = {
    "block-comment": "replace /* */ with // or /// lines",
    "unwrap": "use ?, ??, or .unwrap_or(default)",
    "let-mut": "write `let x: T = ..` (bindings are mutable without `mut`)",
    "derive-clone": "remove @derive(Clone); Clone is structural or use explicit impl std.Clone",
    "push-str": "use s.push(t) on str; .push_str is on std.bytes.Bytes",
    "unaudited": "replace crypto.Unaudited/tls.Unaudited with crypto.awslc/tls.awslc in production",
    "unseeded-map": "use std.SecureMap on untrusted-key paths",
    "impl-store-key": "do not use the reserved `~impl:` store key in tests/names",
    "awslc-caps": "add allow_ffi: true and caps: [.Random] to the awslc Dep/Grant (tls also .Fs)",
    "catch-wildcard": "delete trailing `_ =>` in catch once arms are exhaustive; qualify enum arms",
    "stale-version": "update the pin/current claim to v0.0.30 (keep history only in UPGRADE notes)",
    "exit2-as-pass": "treat exit 2 (no tests matched) as failure, not pass",
}

SKIP_OWNERS = {"SecureMap", "BTreeMap", "BTreeSet", "BTreeOrderedMap", "OrderedMap"}
UNSEEDED_RE = re.compile(r"(?<![\w.])(?:std\.)?(Map|Set|OrderedMap)\s*<")
MAP_MARKER_RE = re.compile(r"//\s*(?:blood-audit:\s*)?untrusted(?:-keys)?", re.I)
UNTRUSTED_PATH_RE = re.compile(r"(?:request|header|query|untrusted|userkey)", re.I)
STALE_CLAIM_RE = re.compile(
    r"\b(?:pinned(?:\s+(?:at|to|on))?|current(?:ly)?(?:\s+pinned)?|targets?|uses?)\s+[`'\"]?v?0\.0\.29\b",
    re.I,
)
STALE_ALLOW_RE = re.compile(r"\b(history|historical|legacy|before|older|upgrade|migration|delta|from\s+v?0\.0\.29)\b", re.I)
EXIT2_PATTERNS = [
    re.compile(r"blood\s+test[^\n|;]*\|\|\s*(?:true|:|exit\s+0)\b"),
    re.compile(r"\brc\w*\s*(?:==|in\s*[\(\[]?)\s*(?:0\s*,\s*2|2\s*,\s*0|0\s+or\s+2)\b", re.I),
    re.compile(r"\breturncode\s*(?:==|in\s*[\(\[]?)\s*(?:0\s*,\s*2|2\s*,\s*0|0\s+or\s+2)\b", re.I),
]
CATCH_START_RE = re.compile(r"\bcatch\s*\{")


def strip_strings(line: str) -> str:
    out = []
    in_str = False
    esc = False
    for ch in line:
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            out.append(" ")
        elif ch == '"':
            in_str = True
            out.append(" ")
        else:
            out.append(ch)
    return "".join(out)


def code_only(line: str) -> str:
    s = strip_strings(line)
    pos = s.find("//")
    if pos >= 0:
        s = s[:pos]
    return s


def iter_files(path: Path, suffixes: tuple[str, ...]):
    if path.is_file():
        yield path
        return
    for p in sorted(path.rglob("*")):
        if not p.is_file():
            continue
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        if p.suffix in suffixes:
            yield p


def audit_catch_wildcards(path: Path, text: str, add):
    stack: list[bool] = []
    for lineno, raw in enumerate(text.splitlines(), 1):
        s = code_only(raw)
        pending_catch = False
        i = 0
        in_catch = any(stack)
        if "_" in s and re.search(r"_\s*=>", s) and in_catch:
            add(path, lineno, "catch-wildcard")
        while i < len(s):
            if s.startswith("catch", i) and (i == 0 or not (s[i - 1].isalnum() or s[i - 1] == "_")):
                pending_catch = True
                i += 5
                continue
            ch = s[i]
            if ch == "{":
                stack.append(pending_catch)
                pending_catch = False
            elif ch == "}":
                if stack:
                    stack.pop()
            elif not ch.isspace() and pending_catch and ch != "(":
                # catch followed by something else, keep pending across spaces only
                if ch != "{" and ch not in ")]":
                    pending_catch = False
            i += 1
        # catch block opened and wildcard on same line
        if CATCH_START_RE.search(s) and re.search(r"_\s*=>", s) and any(stack):
            add(path, lineno, "catch-wildcard")


def audit_blood_file(path: Path, add):
    try:
        text = path.read_text(errors="replace")
    except OSError:
        return
    if "blood-audit: ignore-file" in "\n".join(text.splitlines()[:3]):
        return
    is_test_file = path.name.endswith("_tests.blood") or "/tests/" in path.as_posix()
    quarantined = "// quarantine" in text
    marker_map = bool(MAP_MARKER_RE.search(text)) or bool(UNTRUSTED_PATH_RE.search(path.name))
    # awslc source reference => manifest requirement
    manifest = path.parent / "package.blood"
    pkg_dir = path.parent
    for parent in [path.parent, *path.parents]:
        if (parent / "package.blood").is_file():
            manifest = parent / "package.blood"
            pkg_dir = parent
            break
    if re.search(r"\b(?:crypto|tls)\.awslc\b", text):
        try:
            mt = manifest.read_text(errors="replace")
        except OSError:
            mt = ""
        if manifest.is_file():
            grants = re.findall(r"\b(?:Dep|Grant)\s*\{[^}]*\}", mt)
            awslc_grants = [g for g in grants if ".awslc" in g]
            has_ffi = any("allow_ffi: true" in g for g in awslc_grants)
            has_rand = any(re.search(r"caps:\s*\[[^\]]*\.Random", g) is not None for g in awslc_grants)
            need_fs = "tls.awslc" in text
            has_fs = any(re.search(r"caps:\s*\[[^\]]*\.Fs", g) is not None for g in awslc_grants)
            if not (has_ffi and has_rand and (has_fs or not need_fs)):
                line = next(
                    (i for i, l in enumerate(text.splitlines(), 1) if "awslc" in l),
                    1,
                )
                add(path, line, "awslc-caps")
    stack: list[bool] = []
    in_test_depth = 0
    for lineno, raw in enumerate(text.splitlines(), 1):
        s = code_only(raw)
        if re.search(r"\btest\s+\"", raw):
            in_test_depth += 1
        # rule checks on code-only text
        if "/*" in s or "*/" in s:
            add(path, lineno, "block-comment")
        if re.search(r"\.unwrap\s*\(", s):
            add(path, lineno, "unwrap")
        if re.search(r"\blet\s+mut\b", s):
            add(path, lineno, "let-mut")
        if re.search(r"@derive\s*\([^)]*\bClone\b", s):
            add(path, lineno, "derive-clone")
        if re.search(r"\.push_str\s*\(", s):
            add(path, lineno, "push-str")
        if not is_test_file and not quarantined:
            unaudited_hit = re.search(r"\b(?:crypto|tls)\.Unaudited\b", s) is not None
            if not unaudited_hit and path.name in ("package.blood", "workspace.blood"):
                unaudited_hit = re.search(r"\"(?:crypto|tls)\.Unaudited\"", raw) is not None
            if unaudited_hit and not any(stack):
                add(path, lineno, "unaudited")
        if re.search(r"~impl\s*:", raw):
            add(path, lineno, "impl-store-key")
        if marker_map and not any(stack):
            for m in UNSEEDED_RE.finditer(s):
                if m.group(1) == "OrderedMap" and m.start() > 0 and s[max(0, m.start() - 9):m.start()].endswith("BTree"):
                    continue
                if m.group(1) == "Map" and s[max(0, m.start() - 6):m.start()].endswith("Secure"):
                    continue
                add(path, lineno, "unseeded-map")
        # brace stack: track test blocks (any brace depth inside test declaration counts)
        pending_test = bool(re.search(r"\btest\s+\"", raw))
        for ch in s:
            if ch == "{":
                stack.append(pending_test)
                pending_test = False
            elif ch == "}":
                if stack:
                    stack.pop()
        if in_test_depth > 0:
            # once test block closes at top level, clear flag
            if not any(stack) and "}" in s:
                in_test_depth = 0
    audit_catch_wildcards(path, text, add)


def audit_text_file(path: Path, add):
    try:
        lines = path.read_text(errors="replace").splitlines()
    except OSError:
        return
    if "blood-audit: ignore-file" in "\n".join(lines[:3]):
        return
    for lineno, line in enumerate(lines, 1):
        if path.suffix == ".md" or path.suffix in (".sh", ".py", ".blood"):
            if STALE_CLAIM_RE.search(line) and not STALE_ALLOW_RE.search(line):
                add(path, lineno, "stale-version")
        if path.suffix in (".sh", ".py"):
            for pat in EXIT2_PATTERNS:
                if pat.search(line):
                    add(path, lineno, "exit2-as-pass")


def audit_paths(paths: list[Path]):
    violations: list[tuple[str, int, str]] = []

    def add(path: Path, line: int, rule: str):
        violations.append((path.as_posix(), line, rule))

    for p in paths:
        for f in iter_files(p, (".blood", ".md", ".sh", ".py")):
            if f.suffix == ".blood":
                audit_blood_file(f, add)
                audit_text_file(f, add)
            else:
                audit_text_file(f, add)
    # dedupe
    seen = set()
    out = []
    for v in sorted(set(violations), key=lambda x: (x[0], x[1], x[2])):
        if v not in seen:
            seen.add(v)
            out.append(v)
    return out


SELF_BAD = {
    "block-comment": ('test.blood', 'namespace t;\n/* bad */\npriv fn a() -> u64 { 1 }\n'),
    "unwrap": ('test.blood', 'namespace t;\npriv fn a(x: Option<u64>) -> u64 { x.unwrap() }\n'),
    "let-mut": ('test.blood', 'namespace t;\npriv fn a() -> u64 {\n let mut x: u64 = 1\n x\n}\n'),
    "derive-clone": ('test.blood', 'namespace t;\n@derive(Clone)\npriv struct S { pub x: u64 }\n'),
    "push-str": ('test.blood', 'namespace t;\npriv fn a(mut s: str) { s.push_str("x") }\n'),
    "unaudited": ('test.blood', 'namespace t;\npriv fn a() -> u64 needs { crypto.Crypto } { crypto.Unaudited.tag() }\n'),
    "unseeded-map": ('test.blood', '// untrusted-keys\nnamespace t;\npriv fn a() -> std.Map<str, u64> { std.Map.new<str, u64>() }\n'),
    "impl-store-key": ('test.blood', 'namespace t;\ntest "~impl:bad" { assert true }\n'),
    "awslc-caps": ('test.blood', 'namespace t;\npriv fn a() -> u64 needs { crypto.Crypto } { crypto.awslc.tag() }\n'),
    "catch-wildcard": ('test.blood', 'namespace t;\npriv fn a() -> u64 {\n try { 1 } catch {\n  _ => 0,\n }\n}\n'),
    "stale-version": ('SPEC.md', 'pinned at 0.0.29 for production\n'),
    "exit2-as-pass": ('run.sh', 'blood test || true\n'),
}
SELF_GOOD = {
    'pkg/package.blood': 'Package {\n name: "pkg"\n caps: [.Random]\n deps: [Dep { name: "crypto.awslc", source: .Blood, allow_ffi: true, caps: [.Random] }]\n}\n',
    'pkg/code.blood': (
        'namespace pkg;\n// untrusted-keys\npriv fn m() -> std.SecureMap<str, u64> needs { std.sys.Random } fails { std.sys.IoError } {\n'
        '    std.SecureMap.new<str, u64>()?\n}\n'
        'priv fn a(s: str) -> u64 {\n    let v: view str = s[0..1]\n'
        '    let b: u64 = 1\n    b\n}\n'
        'test "ok" { assert a("x") == 1 }\n'
    ),
    'pkg/run.sh': 'blood test\ntest "$?" -eq 0\n',
    'pkg/SPEC.md': 'pinned at v0.0.30\n',
}


def self_test() -> int:
    failures = 0
    with tempfile.TemporaryDirectory(prefix="blood-audit-") as td:
        root = Path(td)
        for rule, (name, content) in SELF_BAD.items():
            d = root / ("bad-" + rule)
            d.mkdir(parents=True)
            (d / "package.blood").write_text('Package {\n    name: "bad"\n}\n')
            (d / name).write_text(content)
            got = {v[2] for v in audit_paths([d])}
            if rule not in got:
                print(f"SELF_TEST FAIL missing rule {rule} (got {sorted(got)})")
                failures += 1
        good = root / "good"
        for rel, content in SELF_GOOD.items():
            p = good / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content)
        got = audit_paths([good])
        if got:
            print(f"SELF_TEST FAIL false positive on good snippet: {got}")
            failures += 1
    examples = Path(__file__).resolve().parent.parent / "examples"
    if examples.is_dir():
        got = audit_paths([examples])
        if got:
            print(f"SELF_TEST FAIL false positive on examples/: {got[:6]}")
            failures += 1
        else:
            print("SELF_TEST examples zero false positives")
    total = len(SELF_BAD) + 1
    print(f"blood_audit self-test: {'PASS' if failures == 0 else 'FAIL'} caught={total - failures - (1 if failures else 0)}/{total} failures={failures}")
    return 0 if failures == 0 else 1


def main(argv: list[str]) -> int:
    if "--self-test" in argv:
        return self_test()
    args = [a for a in argv if not a.startswith("-")]
    if not args:
        args = ["."]
    paths = [Path(a) for a in args]
    for p in paths:
        if not p.exists():
            print(f"blood_audit: path not found: {p}", file=sys.stderr)
            return 2
    violations = audit_paths(paths)
    for f, line, rule in violations:
        print(f"{f}:{line} [{rule}] -> {FIXES[rule]}")
    print(f"blood_audit: violations={len(violations)} paths={len(paths)}")
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
