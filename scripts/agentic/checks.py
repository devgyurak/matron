#!/usr/bin/env python3
"""The gate. The Stop hook, pre-commit, CI and people all run this file.

    python3 scripts/agentic/checks.py                     # everything
    python3 scripts/agentic/checks.py static blood        # some groups: static, blood, selftest

static    generated agents and skills, doc links, English, and the source rules the compiler does not know
blood     compiler check, lint, tests, and the code that must not compile (refusals/)
selftest  tests of the hooks and of these checks
"""

import os
import re
import shutil
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import layers
from common import ROOT, SECRET, clean_env, doc_map, files, git, run

# Which files each group depends on. The Stop hook reruns a group only when one of them changed.
GROUPS = {
    "static": ["**"],
    "blood": ["**/*.blood", "package.lock", "scripts/blood", "scripts/agentic/checks.py", "scripts/agentic/common.py"],
    "selftest": ["scripts/**", ".agents/**", ".claude/**", ".codex/**", ".opencode/**", "opencode.jsonc", "package.blood", "workspace.blood"],
}
# Tests that need a server. The gate leaves them out (docs/agentic-workflow.md#tests-that-need-postgresql).
LIVE_TAG = "live_pg"

TEST = re.compile(r'((?:^[ \t]*@[^\n]*\n)*)^[ \t]*test\s+"((?:[^"\\]|\\.)*)"\s*(?:\([^)]*\)\s*)?\{', re.M)
HANGUL = re.compile(r"[\u1100-\u11ff\u3130-\u318f\ua960-\ua97f\uac00-\ud7ff]")
OFFICIAL_CALL = re.compile(r"(?<![@\w.])((?:sql|http)\.(?:\w+\.)*\w+)\s*(?:<[^;(){}]*>)?\s*\(")


def lint_source(name, text):
    """The rules of .agents/rules/ that a text search can decide."""
    if name.startswith("refusals/"):
        return []
    problems = []
    is_test = name.endswith("_tests.blood")
    for n, raw in enumerate(text.splitlines(), 1):
        line = layers.strip_comments(raw)
        if "raw_trusted" in raw and not raw.lstrip().startswith("//") and not is_test:
            problems.append(f"{name}:{n}: raw_trusted skips HTML escaping; build the value with html\"...\" (.agents/rules/security.md)")
        if re.match(r"\s*@skip\b", line):
            problems.append(f"{name}:{n}: @skip hides a test; fix or delete it (.agents/rules/testing.md)")
    if not name.startswith(("src/official/", "examples/")) and not is_test:
        code = layers.code_only(text)
        for m in OFFICIAL_CALL.finditer(code):
            n = code.count("\n", 0, m.start()) + 1
            problems.append(f"{name}:{n}: call {m.group(1)} from src/official/ only (.agents/rules/blood.md)")
    tests = list(TEST.finditer(text))
    for i, m in enumerate(tests):
        n = text.count("\n", 0, m.start(2)) + 1
        if not is_test:
            problems.append(f"{name}:{n}: tests live in *_tests.blood")
        if not re.fullmatch(r"given .+, when .+, then .+", m.group(2)):
            problems.append(f'{name}:{n}: name the test "given ..., when ..., then ..."')
        body = text[m.end():tests[i + 1].start() if i + 1 < len(tests) else len(text)]
        steps = [s for c in re.findall(r"^\s*// (Given|When / Then|When|Then)\b", body, re.M) for s in c.split(" / ")]
        if steps != ["Given", "When", "Then"]:
            problems.append(f"{name}:{n}: mark the parts // Given, // When, // Then once each, in that order (or // When / Then)")
    return problems


def check_links(root, names):
    problems = []
    for name in (n for n in names if n.endswith(".md") and not Path(root, n).is_symlink()):
        text = re.sub(r"```.*?```", "", Path(root, name).read_text(encoding="utf-8"), flags=re.S)
        for target in re.findall(r"\]\(([^)\s]+)\)", text):
            path = target.split("#")[0]
            if path and not re.match(r"[a-z]+:", path) and not Path(root, name).parent.joinpath(path).exists():
                problems.append(f"{name}: broken link {target}")
    return problems


def check_language(root, names):
    """English is the default. Exempt: translations (`*.ko.md`), string literals in Blood tests, `description:` lines (trigger phrases), `lang-ok` lines."""
    problems = []
    for name in (n for n in names if not Path(root, n).is_symlink() and not n.endswith(".ko.md")):
        try:
            lines = Path(root, name).read_text(encoding="utf-8").splitlines()
        except UnicodeDecodeError:
            continue
        for n, line in enumerate(lines, 1):
            text = re.sub(r'"(?:[^"\\]|\\.)*"', "", line) if name.endswith("_tests.blood") else line
            if HANGUL.search(text) and "lang-ok" not in line and not (name.endswith(".md") and line.startswith("description:")):
                problems.append(f"{name}:{n}: write this in English (.agents/rules/docs.md)")
    return problems


def static(root=ROOT):
    names = files(root)
    problems = check_links(root, names) + check_language(root, names)
    problems += [f"{n} may hold secrets; add it to .gitignore" for n in names if SECRET.search(n)]
    for name in (n for n in names if n.endswith(".blood")):
        problems += lint_source(name, Path(root, name).read_text(encoding="utf-8"))
    links = {n for n in names if Path(root, n).is_symlink()}  # Git may also check one out as a plain file (core.symlinks).
    links |= {e.split("\t", 1)[1] for e in git("ls-files", "-sz", cwd=root).split("\0") if e.startswith("120000 ")} & set(names)
    problems += [f"{n} is a symbolic link; Blood cannot fetch a package that contains one" for n in sorted(links)]
    problems += layers.check(root, names)
    for entry in doc_map(root):
        if not Path(root, entry["doc"]).is_file():
            problems.append(f"docs/doc-map.toml: {entry['doc']} does not exist")
    code, out = run([sys.executable, Path(root, "scripts/agentic/gen_agents.py"), "--check"], cwd=root)
    return problems + ([out.strip()] if code else [])


def blood_tests(root):
    """Fails when the compiler ran fewer tests than the files hold: `ok` must not mean "found nothing"."""
    texts = [Path(root, n).read_text(encoding="utf-8") for n in files(root) if n.endswith("_tests.blood")]
    found = [f'"{LIVE_TAG}"' not in m.group(1) for text in texts for m in TEST.finditer(text)]
    expected = sum(found)
    if not texts or (found and not expected):  # Nothing, or only live tests.
        return []
    code, out = run([Path(root, "scripts/blood"), "test", "--skip-tag", LIVE_TAG], cwd=root)
    if code:
        return [f"blood test:\n{tail(out)}"]
    passed = re.search(r"\bpassed=(\d+)", out)
    if not passed or int(passed.group(1)) != expected:
        return [f"blood test: the files hold {expected} tests but the run reports otherwise. Is a file outside the package?\n{tail(out)}"]
    return []


def refusal(root, stage, fixture):
    """The fixture must be refused, for the reason its first line names. Any other error would prove nothing."""
    text = fixture.read_text(encoding="utf-8")
    name = fixture.as_posix()[fixture.as_posix().rindex("refusals/"):]
    head = re.match(r"/// .+: (\w+)\.\n", text)
    if not head:
        return [f"{name}: the first line must be `/// <what is refused>: <error_kind>.`"]
    probe = stage / "src" / "zz_refusal.blood"
    probe.write_text(text, encoding="utf-8")
    code, out = run([stage / "scripts/blood", "--color", "never", "check", "src/zz_refusal.blood"], cwd=stage)
    probe.unlink()
    if code == 0:
        return [f"{name}: compiled, but it must be refused with {head.group(1)}"]
    expected = re.findall(r"^/// expect: (.+)$", text, re.M)
    if not expected:
        return [f"{name}: add a line `/// expect: <text of the message>`, so that another cause cannot pass"]
    errors = re.findall(r"^\[check\] rejected (.*)$", out, re.M)
    if (len(errors) != 1 or not errors[0].startswith(head.group(1) + ":")
            or not all(re.search(rf"(?<!\w){re.escape(e)}(?!\w)", errors[0]) for e in expected)):
        return [f"{name}: must be refused with {head.group(1)} and {expected}, and nothing else:\n{tail(out)}"]
    return []


def refusals(root):
    fixtures = sorted(Path(root, "refusals").rglob("*.blood"))
    if not fixtures:
        return []
    with tempfile.TemporaryDirectory(prefix="matron-refusals-") as tmp:
        stage = Path(tmp).resolve()
        for name in files(root):
            if name.endswith(".blood") or name in ("package.lock", "scripts/blood"):
                (stage / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(Path(root, name), stage / name)
        return [p for f in fixtures for p in refusal(root, stage, f)]


def blood(root=ROOT):
    tool = Path(root, "scripts/blood")
    code, out = run([tool, "check"], cwd=root)
    if code:
        return [f"blood check:\n{tail(out)}"]

    def lint(root):
        code, out = run([tool, "lint"], cwd=root)
        return [f"blood lint:\n{tail(out)}"] if code else []

    with ThreadPoolExecutor() as pool:
        return [p for r in pool.map(lambda f: f(root), (lint, blood_tests, refusals)) for p in r]


def selftest(root=ROOT):
    problems = []
    tests = "scripts/agentic/tests/test_agentic.py"
    # One process per class: most of the time is waiting for git and the compiler.
    classes = re.findall(r"^class (\w+)\((?:unittest\.TestCase|Project)\)", Path(root, tests).read_text(encoding="utf-8"), re.M)
    commands = [[sys.executable, tests, name] for name in classes if name != "Project"]
    if not commands:
        problems.append(f"{tests} holds no tests")
    commands.append(["node", "--test", "scripts/agentic/tests/plugin.test.mjs"])
    with ThreadPoolExecutor() as pool:
        for command, (code, out) in zip(commands, pool.map(lambda c: run(c, cwd=root, env=clean_env(MATRON_SELFTEST="1")), commands)):
            if code:
                problems.append(f"{' '.join(command[1:])}:\n{tail(out)}")
    return problems


def tail(text, limit=4000):
    text = text.strip()
    return text if len(text) <= limit else "...\n" + text[-limit:]


def run_groups(names):
    """Problems per failing group. The groups share nothing, so they run side by side."""
    if os.environ.get("MATRON_SELFTEST"):  # The self-tests run the Stop hook, which must not run the self-tests again.
        names = [n for n in names if n != "selftest"]
    def group(name):
        try:
            return globals()[name]()
        except Exception as e:  # An unreadable file is a failed check, not a crash that lets the work through.
            return [f"{type(e).__name__}: {e}"]

    with ThreadPoolExecutor() as pool:
        results = pool.map(group, names)
        return {n: r for n, r in zip(names, results) if r}


def main(names):
    unknown = [n for n in names if n not in GROUPS]
    if unknown:
        print(__doc__)
        return 2
    names = names or list(GROUPS)
    failed = run_groups(names)
    for name in names:
        print(f"{name}: {'FAILED' if name in failed else 'ok'}")
        for problem in failed.get(name, []):
            print("  " + problem.replace("\n", "\n    "))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
