"""Tests of the guard, the checks and the hook. Each hook test works on a copy of the repository's files."""

import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.pop("MATRON_REVIEW", None)  # A reviewer may run the gate; its marker would switch off what is tested here.
os.environ["MATRON_SELFTEST"] = "1"  # Also when this file runs without checks.py: no self-tests inside self-tests.
import checks  # noqa: E402
import guard  # noqa: E402
import layers  # noqa: E402
from common import ROOT, clean_env, files, git, glob_match, run  # noqa: E402

HAS_BLOOD = run([ROOT / "scripts/blood", "--toolchain-dir"])[0] == 0


class Guard(unittest.TestCase):
    def shell(self, command):
        return guard.verdict("codex", "Bash", {"command": command})

    def test_refused_commands(self):
        for command in [
            "git commit --no-verify -m x", "git commit -nm x", "git commit -anm x", "SKIP=blood git commit -m x",
            "git -c core.hooksPath=/dev/null commit -m x", "git config core.hooksPath /dev/null",
            "git push --force", "git push -f origin main", "git push origin +main", "git push origin :old", "git push --force-with-lease",
            "git reset --hard HEAD~1", "git clean -fdx", "git checkout -- src", "git checkout .", "git restore src/a.blood",
            "git restore --staged --worktree a", "git branch -D x", "git stash drop", "git -C sub reset --hard", "git worktree remove --force x",
            "cd /tmp && git reset --hard", "true\ngit reset --hard", "bash -c 'git reset --hard'", "(git reset --hard)", "echo a;git reset --hard",
            "timeout 5 git reset --hard", "env -i git reset --hard", "if git reset --hard; then true; fi", "echo hi;git reset --hard # don't",
            "git commit --no-verif -m x", "git branch -f main HEAD~3",
            "rm -rf .", "rm -rf .git", "rm -rf ./*", "rm -rf ~", "rm -fr $HOME", "rm -r ..", f"rm -rf {ROOT}", 'rm -rf "$PWD"', "rm -rf $(pwd)", "rm -rf ${PWD}", "rm -rf `pwd`", "git checkout README.md docs", "git checkout HEAD src", "sudo rm -rf /",
            "cat .env", "cat config/.env.production", "cp ~/.ssh/config x", "source .env", "cat server.pem", "cat <.env",
        ]:
            with self.subTest(command):
                self.assertEqual((self.shell(command) or [None])[0], "deny")

    def test_allowed_commands(self):
        for command in [
            "git status", "git commit -m 'never use git reset --hard'", "git commit -am 'n'", "git commit -mn", "git commit -uno -m x", "timeout 5 git status", "git push", "git push -u origin main",
            "git reset HEAD a", "git clean -nd", "git checkout -b x", "git checkout -b docs", "git checkout main", "rm -rf $PWD/build", "git restore --staged a", "git branch -d x", "git stash", "git config --get core.hooksPath",
            "git diff --name-only", "rm -rf build", "rm -rf /tmp/x", "rm src/a.blood", "cat .env.example", "cat environment.md", "ls -la",
            "cat > a.md <<'EOF'\ngit reset --hard\nrm -rf .\nEOF", "scripts/blood check && git add -A", "echo 'unbalanced", "",
        ]:
            with self.subTest(command):
                self.assertIsNone(self.shell(command))

    def test_edits_in_the_format_of_each_tool(self):
        generated = ".codex/agents/blood-scout.toml"
        cases = [("Edit", {"file_path": str(ROOT / generated)}), ("write", {"path": generated}),
                 ("apply_patch", {"command": f"*** Begin Patch\n*** Update File: {generated}\n@@\n*** End Patch"}),
                 ("patch", {"patchText": f"*** Begin Patch\n*** Add File: a.md\n+x\n*** Delete File: {generated}\n*** End Patch"}),
                 ("Edit", {"file_path": ".claude/skills/blood/SKILL.md"}), ("Edit", {"file_path": "package.lock"}), ("Write", {"file_path": ".env"}), ("Read", {"file_path": "/x/.env"}), ("read", {"path": ".env"}),
                 ("Grep", {"pattern": ".", "path": ".env"}), ("Grep", {"pattern": ".", "glob": "*.pem"})]
        for name, data in cases:
            with self.subTest(name=name, data=data):
                self.assertEqual((guard.verdict("codex", name, data) or [None])[0], "deny")
        for name, data in [("Edit", {"file_path": "src/a.blood"}), ("Grep", {"pattern": ".env", "path": "docs"}), ("Read", {"file_path": generated}), ("Write", {"file_path": "/tmp/package.lock"})]:
            with self.subTest(name=name, data=data):
                self.assertIsNone(guard.verdict("codex", name, data))

    def test_subagents(self):
        os.environ.pop("MATRON_ALLOW_SUBAGENTS", None)
        self.assertIsNone(guard.verdict("claude", "Agent", {"subagent_type": "blood-scout"}))
        self.assertIsNone(guard.verdict("codex", "spawn_agent", {"agent_type": "adversarial_reviewer"}))
        self.assertEqual(guard.verdict("claude", "Agent", {"subagent_type": "Explore"})[0], "ask")
        self.assertEqual(guard.verdict("claude", "Agent", {})[0], "ask")
        self.assertEqual(guard.verdict("codex", "spawn_agent", {"message": "x"})[0], "deny")
        self.assertEqual(guard.verdict("codex", "collaborationspawn_agent", {"message": "x"})[0], "deny")
        self.assertIsNone(guard.verdict("codex", "collaborationspawn_agent", {"agent_type": "blood_scout"}))
        self.assertIsNone(guard.verdict("codex", "collaborationwait_agent", {"timeout_ms": 1}))
        self.assertIsNone(guard.verdict("opencode", "subagent", {"agent": "general"}))
        os.environ["MATRON_ALLOW_SUBAGENTS"] = "1"
        self.addCleanup(os.environ.pop, "MATRON_ALLOW_SUBAGENTS")
        self.assertIsNone(guard.verdict("codex", "spawn_agent", {}))


GOOD_TEST = """namespace matron
test "given one, when added to one, then it is two" {
    // Given
    let n = 1u64
    // When / Then
    assert n + 1u64 == 2u64
}
"""


class SourceRules(unittest.TestCase):
    def problems(self, name, text):
        return "\n".join(checks.lint_source(name, text))

    def test_official_calls(self):
        for call in ["sql.query_as<User>(q, [])", "http.serve(8080)?", "let x = sql.sqlite.Open(p, .{})", "sql.query_as<Vec<User>>(q)", "sql.query_as<\n  User,\n>(q)",
                     'html"${sql.scalar(q)}"']:
            self.assertIn("src/official/", self.problems("src/list.blood", call), call)
            self.assertEqual("", self.problems("src/official/db.blood", call))
            self.assertEqual("", self.problems("src/list_tests.blood", call))
        for fine in ["fn f(r: http.Request) -> html.Html {", "// sql.query(x)", 'let s = "http.serve(1)"', "@derive(sql.Table)", '@sql.Table(name: "users")', "html.Html.empty()", "my_sql.go()"]:
            self.assertEqual("", self.problems("src/list.blood", fine), fine)

    def test_raw_trusted_and_skip(self):
        self.assertIn("raw_trusted", self.problems("src/a.blood", "html.Html.raw_trusted(move s)"))
        self.assertIn("raw_trusted", self.problems("lib/a.blood", '<a href=//cdn>${html.Html.raw_trusted(s)}</a>'))
        self.assertEqual("", self.problems("src/a.blood", "// raw_trusted is banned"))
        self.assertIn("@skip", self.problems("src/a_tests.blood", '@skip("later")\n' + GOOD_TEST))

    def test_test_convention(self):
        self.assertEqual("", self.problems("src/a_tests.blood", GOOD_TEST))
        self.assertEqual("", self.problems("src/a_tests.blood", GOOD_TEST.replace('two" {', 'two" (seed: u64)\n{')))
        self.assertIn("name the test", self.problems("src/a_tests.blood", GOOD_TEST.replace("given one", "one")))
        self.assertIn("mark the parts", self.problems("src/a_tests.blood", GOOD_TEST.replace("// Given", "")))
        self.assertIn("tests live in", self.problems("src/a.blood", GOOD_TEST))

    def layers(self, **sources):
        """What the layer check says about src/: `api_x="..."` is src/api/x.blood."""
        with tempfile.TemporaryDirectory(prefix="matron-layers-") as root:
            names = [f"src/{key.replace('_', '/', 1)}.blood" for key in sources]
            for name, text in zip(names, sources.values()):
                Path(root, name).parent.mkdir(parents=True, exist_ok=True)
                Path(root, name).write_text(text, encoding="utf-8")
            return "\n".join(layers.check(root, names))

    def test_references_go_to_a_lower_layer(self):
        records, screens = "namespace matron.internal.records\n", "namespace matron.internal.screens\n"
        for up in ["let x = matron.internal.screens.page()", 'html"${matron.internal.screens.page()}"', "fn f(x: matron.internal.screens.Page) {}",
                   "matron.internal.unknown.f()", "matron.internal\n    .screens.page()", "matron.open_session(who)", "matron\n    .open_session(who)", "provide { matron.Identity.Session } {}", "for i in 0u64..matron.LOGIN_LIMIT {}"]:
            found = self.layers(records_a=records + up, app_a="namespace matron\npub fn open_session() {}\npub layer Identity.Session: X {}\npub const LOGIN_LIMIT: u64 = 1u64\n")
            self.assertRegex(found, r"src/records/a.blood:2: .* is in a higher layer", up)
        for fine in ["matron.internal.relations.f()", "matron.internal.records.f()", "matron.Principal { }", "// matron.internal.screens.f()",
                     'let s = "matron.internal.screens.f()"', "let open_session = 1u64"]:
            self.assertEqual("", self.layers(records_a=records + fine, app_a="namespace matron\npub fn open_session() {}\n"), fine)
        self.assertEqual("", self.layers(screens_a=screens + "matron.internal.records.f()"))

    def test_the_two_layers_of_the_public_namespace(self):
        app = "namespace matron\npub fn open_session() {}\npub const LOGIN_LIMIT: u64 = 1u64\n"
        for up in ["open_session(who)", "matron.open_session(who)", "for i in 0u64..LOGIN_LIMIT {}", 'let s = "$LOGIN_LIMIT"']:
            self.assertIn("src/api/a.blood:2: ", self.layers(api_a="namespace matron\n" + up, app_a=app), up)
        self.assertEqual("", self.layers(api_a="namespace matron\npub fn page() {}\n", app_a=app + "page()"))
        for folder, namespace in (("base", "base"), ("official", "db")):
            found = self.layers(api_a="namespace matron\npub const PAGE_SIZE: u64 = 1u64\n", **{f"{folder}_a": f"namespace matron.internal.{namespace}\nlet x = matron.PAGE_SIZE"})
            self.assertIn(f"src/{folder}/a.blood:2: matron.PAGE_SIZE is in a higher layer", found)

    def test_rows_need_an_access(self):
        above = "matron.internal.access.f()"
        self.assertEqual("", self.layers(official_rows="namespace matron.internal.rows\n" + above))
        self.assertIn("higher layer", self.layers(official_sql="namespace matron.internal.db\n" + above))
        self.assertIn("higher layer", self.layers(access_a="namespace matron.internal.access\nmatron.internal.rows.f()"))

    def test_every_source_file_has_a_layer(self):
        for sources in ({"list": "namespace matron\n"}, {"base_a": "namespace matron\n"}, {"records_a": "namespace matron.internal.screens\n"}, {"screens_a": "\n"}):
            self.assertIn("no layer has", self.layers(**sources), sources)

    def test_only_screens_write_html(self):
        literal = 'let h = html"<p></p>"'
        self.assertIn("writes HTML", self.layers(records_a="namespace matron.internal.records\n" + literal))
        self.assertEqual("", self.layers(records_a="namespace matron.internal.records\n// " + literal))
        self.assertEqual("", self.layers(screens_a="namespace matron.internal.screens\n" + literal, api_a="namespace matron\n" + literal))

    def test_only_access_asks_policy_about_tables(self):
        for call in ["matron.Policy.allows(who, action, table)?", "matron.Policy\n    .allows(who, action, table)?", "matron.Policy.scope_for(who, action, table)?", "matron.Policy.allows_action(who, name, table)?", "matron.Policy.allows_log(who, table)?"]:
            self.assertIn("ask Policy", self.layers(screens_a="namespace matron.internal.screens\n" + call), call)
            self.assertEqual("", self.layers(access_a="namespace matron.internal.access\n" + call), call)
        self.assertEqual("", self.layers(screens_a="namespace matron.internal.screens\nmatron.Policy.allows_page(who, page)?"))

    def test_globs(self):
        self.assertTrue(glob_match("**/*.blood", "a.blood") and glob_match("**/*.blood", "src/x/a.blood") and glob_match("src/**", "src/a/b"))
        self.assertFalse(glob_match(".codex/*", ".codex/agents/a") or glob_match("**/*.md", "a.mdx"))


class Project(unittest.TestCase):
    """A copy of the repository's files with its own git history.

    It leaves out the tests of the package and all refusals but one. The Stop hook would run them once more in every
    copy, which says nothing about the hook and takes longer than the time limit on a small computer."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="matron-test-")).resolve()
        self.addCleanup(shutil.rmtree, self.root)
        refusals = sorted(n for n in files() if n.startswith("refusals/"))
        for name in files():
            if name.startswith("src/tests/") or name in refusals[1:]:
                continue
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, self.root / name, follow_symlinks=False)
        git("init", "-q", cwd=self.root)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def hook(self, event, tool="claude", session="s", env=None, **data):
        code, out = run([sys.executable, self.root / "scripts/agentic/hook.py", tool, event], cwd=self.root,
                        stdin=json.dumps({"session_id": session, "cwd": str(self.root), **data}), env=env or clean_env())
        self.assertEqual(code, 0, out)
        result = json.loads(out or "{}")
        self.assertNotIn("systemMessage", result)
        return result


class Hook(Project):
    def test_stop_without_changes_is_silent(self):
        self.write("notes.md", "[x](missing.md)")
        self.hook("start")
        self.assertEqual(self.hook("stop"), {})

    def test_stop_blocks_then_gives_up_then_passes(self):
        self.hook("start")
        self.write("notes.md", "[x](missing.md)")
        reasons = [self.hook("stop")["reason"] for _ in range(3)]
        self.assertTrue(all("broken link missing.md" in r for r in reasons))
        self.assertEqual(["last automatic attempt" in r for r in reasons], [False, False, True])
        self.assertEqual(self.hook("stop"), {})
        self.write("notes.md", "[x](still-missing.md)")
        self.assertIn("still-missing.md", self.hook("stop")["reason"])
        self.write("notes.md", "[x](AGENTS.md)")
        self.assertEqual(self.hook("stop"), {})

    def test_stop_checks_changes_without_a_recorded_start(self):
        self.write("notes.md", "\ud55c\uad6d\uc5b4")
        self.write("scripts/agentic/tests/test_agentic.py", "")
        self.assertIn("English", self.hook("stop")["reason"])

    def test_unreadable_files_fail_the_gate_and_a_crash_holds_once(self):
        self.hook("start")
        self.write("docs/doc-map.toml", "[[map")
        self.assertIn("TOMLDecodeError", self.hook("stop")["reason"])
        for name, broken in (("checks", "GROUPS = None"), ("checks", "("), ("guard", "("), ("common", "(")):
            self.write(f"scripts/agentic/{name}.py", broken)
            self.assertIn("The gate did not run", self.hook("stop")["reason"])
        code, out = run([sys.executable, "scripts/agentic/hook.py", "claude", "stop"], cwd=self.root, stdin='{"session_id": "s", "stop_hook_active": true}')
        self.assertIn("systemMessage", json.loads(out))

    def test_no_success_message_while_a_released_failure_remains(self):
        self.hook("start")
        self.write("notes.md", "[x](missing.md)")
        self.write("examples/readme.txt", "x")
        for _ in range(3):
            self.hook("stop")
        self.assertEqual(self.hook("stop"), {})

    def test_files_with_secrets_fail_static_and_stop_a_review(self):
        self.write("config/.pgpass.example", "x")
        self.write("db.key", "x")
        git("add", "-f", "db.key", cwd=self.root)
        self.assertIn("db.key may hold secrets", "\n".join(checks.static(self.root)))
        self.write("bin/opencode", "#!/bin/sh\n")
        (self.root / "bin/opencode").chmod(0o755)
        code, out = run([sys.executable, "scripts/agentic/review.py", "opencode"], cwd=self.root, env=clean_env(PATH=f"{self.root}/bin:{os.environ['PATH']}"))
        self.assertEqual((code, "db.key" in out), (2, True), out)

    def test_stop_is_off_for_reviewers(self):
        self.write("notes.md", "[x](missing.md)")
        self.assertEqual(self.hook("stop", env=clean_env(MATRON_REVIEW="1")), {})

    def test_stop_reminds_of_documents_once(self):
        self.hook("start")
        self.write("examples/readme.txt", "x")
        self.assertIn("docs/architecture.md", self.hook("stop")["reason"])
        self.assertEqual(self.hook("stop"), {})

    def test_edit_delivers_a_rule_once_per_session(self):
        def text(**kw):
            return self.hook("edit", **kw).get("hookSpecificOutput", {}).get("additionalContext", "")
        claude = {"tool_name": "Write", "tool_input": {"file_path": str(self.root / "docs/new.md")}}
        self.assertIn(".agents/rules/docs.md", text(**claude))
        self.assertEqual("", text(**claude))
        codex = {"tool_name": "apply_patch", "tool_input": {"command": "*** Begin Patch\n*** Add File: docs/new.md\n+x\n*** End Patch"}}
        self.assertIn(".agents/rules/docs.md", text(tool="codex", session="other", **codex))
        self.hook("start", source="compact")
        self.assertIn(".agents/rules/docs.md", text(**claude))

    def test_files_written_by_a_shell_command_count_as_edited(self):
        self.hook("start")
        call = {"tool_name": "Bash", "tool_input": {"command": "some script"}}
        self.assertEqual(self.hook("edit", **call), {})
        self.write("src/list.blood", "namespace matron\npub fn f() { http.serve(8080)? }\n")
        text = self.hook("edit", **call)["hookSpecificOutput"]["additionalContext"]
        for expected in (".agents/rules/blood.md", ".agents/rules/security.md", "src/list.blood:2: call http.serve"):
            self.assertIn(expected, text)
        self.assertEqual(self.hook("edit", **call), {})

    def test_codex_matchers_cover_the_tool_names_it_uses(self):
        matchers = {e: h[0].get("matcher", "") for e, h in json.loads((ROOT / ".codex/hooks.json").read_text())["hooks"].items()}
        for name in ("Bash", "apply_patch", "collaborationspawn_agent"):
            self.assertRegex(name, matchers["PreToolUse"])

    def test_guard_answers_in_the_hook_format(self):
        out = self.hook("guard", tool_name="Bash", tool_input={"command": "git reset --hard"})["hookSpecificOutput"]
        self.assertEqual((out["hookEventName"], out["permissionDecision"]), ("PreToolUse", "deny"))

    def test_generated_agents_are_compared(self):
        self.write(".codex/agents/blood-scout.toml", "changed")
        self.write(".claude/agents/extra.md", "no source")
        problems = "\n".join(checks.static(self.root))
        self.assertIn("blood-scout.toml", problems)
        self.assertIn("extra.md", problems)

    def test_skill_copies_are_compared(self):
        self.write(".claude/skills/blood/SKILL.md", "changed")
        self.write(".claude/skills/extra/SKILL.md", "no source")
        self.write(".agents/skills/blood/references/new.md", "no copy")
        problems = "\n".join(checks.static(self.root))
        for name in ("blood/SKILL.md", "extra/SKILL.md", "blood/references/new.md"):
            self.assertIn(f".claude/skills/{name}", problems)

    def test_the_generator_replaces_links_and_keeps_the_sources(self):
        source = self.root / ".agents/skills/blood/SKILL.md"
        before = source.read_text(encoding="utf-8")
        for name in (".claude/skills", ".claude/skills/blood", ".claude/skills/blood/SKILL.md"):
            with self.subTest(name):
                link = self.root / name
                shutil.rmtree(link) if link.is_dir() else link.unlink()
                link.symlink_to(self.root / name.replace(".claude", ".agents"))
                self.assertIn(f"{name} is a symbolic link", "\n".join(checks.static(self.root)))
                code, out = run([sys.executable, "scripts/agentic/gen_agents.py"], cwd=self.root)
                self.assertEqual(code, 0, out)
                self.assertFalse(link.is_symlink())
                self.assertEqual(source.read_text(encoding="utf-8"), before)
                self.assertEqual(checks.static(self.root), [])

    def test_a_link_that_git_wrote_as_a_plain_file_is_found(self):
        (self.root / "docs/link").symlink_to("spec.md")
        git("add", "docs/link", cwd=self.root)
        (self.root / "docs/link").unlink()
        self.write("docs/link", "spec.md")
        self.assertIn("docs/link is a symbolic link", "\n".join(checks.static(self.root)))

    def test_the_generator_fails_while_a_copy_has_no_source(self):
        (self.root / ".agents/skills/blood").rename(self.root / ".agents/skills/facts")
        code, out = run([sys.executable, "scripts/agentic/gen_agents.py"], cwd=self.root)
        self.assertEqual((code, ".claude/skills/blood/SKILL.md: has no source" in out), (1, True), out)

    def test_korean_belongs_in_translations_only(self):
        self.write("docs/new.md", "\ud55c\uad6d\uc5b4")
        self.write("docs/new.ko.md", "\ud55c\uad6d\uc5b4")
        problems = "\n".join(checks.static(self.root))
        self.assertIn("docs/new.md:1: write this in English", problems)
        self.assertNotIn("docs/new.ko.md", problems)


class Releases(Project):
    """The scripts behind blood-release.yml and release.yml, with a `gh` that answers from files and logs its calls."""

    def watch(self, latest, issues=""):
        self.write("latest", f"v{latest}\n")
        self.write("issues", issues)
        self.write("bin/gh", '#!/bin/sh\ncase "$1 $2" in\n"api "*) cat latest ;;\n"issue list") cat issues ;;\n*) echo "$@" >> calls ;;\nesac\n')
        (self.root / "bin/gh").chmod(0o755)
        (self.root / "calls").unlink(missing_ok=True)
        code, out = run(["scripts/blood_release.sh"], cwd=self.root, env=clean_env(PATH=f"{self.root}/bin:{os.environ['PATH']}"))
        calls = self.root / "calls"
        return code, out, calls.read_text(encoding="utf-8") if calls.exists() else ""

    def pinned(self):
        return re.search(r'toolchain:\s*"([\d.]+)"', (self.root / "workspace.blood").read_text(encoding="utf-8")).group(1)

    def test_a_newer_blood_opens_one_issue(self):
        title = "Blood 99.0.10 is out"
        self.assertIn(f"issue create --title {title}", self.watch("99.0.10")[2])
        self.assertIn(f"issue edit 7 --title {title}", self.watch("99.0.10", "7\tOPEN\tBlood 99.0.9 is out\n")[2])
        for state in ("OPEN", "CLOSED"):
            self.assertEqual(self.watch("99.0.10", f"7\t{state}\t{title}\n")[::2], (0, ""))

    def test_the_pinned_or_an_older_blood_opens_none(self):
        for version in (self.pinned(), "0.0.9"):
            self.assertEqual(self.watch(version)[::2], (0, ""))
        self.assertEqual(self.watch("1.0.0; echo x")[::2], (1, ""))

    def test_release_notes_name_the_blood_version_and_refuse_a_wrong_tag(self):
        version = re.search(r'version:\s*"([\d.]+)"', (self.root / "package.blood").read_text(encoding="utf-8")).group(1)
        code, out = run(["scripts/release_notes.sh", f"v{version}"], cwd=self.root)
        self.assertEqual((code, f"Supported Blood version: {self.pinned()}." in out), (0, True), out)
        self.assertEqual(run(["scripts/release_notes.sh", "v99.0.0"], cwd=self.root)[0], 1)
        korean = (self.root / "README.ko.md").read_text(encoding="utf-8")
        for stale in ("", korean.replace(f'tag: "v{version}"', 'tag: "v0.0.0"') + f'<!-- tag: "v{version}" -->',
                      korean.replace(f"--branch v{version}", "--branch develop")):
            self.write("README.ko.md", stale)
            self.assertEqual(run(["scripts/release_notes.sh", f"v{version}"], cwd=self.root)[0], 1)

    def test_only_a_release_merge_on_main_may_be_tagged(self):
        def commit(*args):
            git("-c", "user.name=t", "-c", "user.email=t@t.invalid", *args, cwd=self.root)
            return git("rev-parse", "HEAD", cwd=self.root)
        git("checkout", "-q", "-b", "main", cwd=self.root)
        first = commit("commit", "-q", "--allow-empty", "-m", "first")
        git("checkout", "-q", "-b", "develop", cwd=self.root)
        bump = commit("commit", "-q", "--allow-empty", "-m", "bump")
        git("checkout", "-q", "main", cwd=self.root)
        merge = commit("merge", "-q", "--no-ff", "-m", "release", "develop")
        for sha, expected in ((merge, 0), (bump, 1), (first, 1)):
            self.assertEqual(run(["scripts/release_commit.sh", sha, "main"], cwd=self.root)[0], expected)


class Review(Project):
    def test_snapshot_holds_new_files_and_leaves_the_repository_alone(self):
        script = "import sys; sys.path.insert(0, 'scripts/agentic'); import review; print(*review.snapshot(None))"
        for committed in (False, True):
            if committed:
                git("add", "AGENTS.md", cwd=self.root)
                git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x", "--no-verify", cwd=self.root)
            before = git("status", "--porcelain", cwd=self.root)
            code, out = run([sys.executable, "-c", script], cwd=self.root)
            self.assertEqual(code, 0, out)
            base, commit = out.split()
            changed = git("diff", "--name-only", base, commit, cwd=self.root).splitlines()
            self.assertIn("docs/spec.md", changed)
            self.assertEqual("AGENTS.md" in changed, not committed)
            self.assertEqual(before, git("status", "--porcelain", cwd=self.root))

    def test_report_without_a_verdict_fails(self):
        for text, expected in (("### Verdict: SHIP", 0), ("### Verdict: BLOCK | FIX-THEN-SHIP | SHIP", 1), ("usage limit reached", 1)):
            self.write("bin/opencode", f"#!/bin/sh\ncat >/dev/null\necho noise; echo '{text}'\n")
            (self.root / "bin/opencode").chmod(0o755)
            env = clean_env(PATH=f"{self.root}/bin:{os.environ['PATH']}")
            code, out = run([sys.executable, "scripts/agentic/review.py", "opencode"], cwd=self.root, env=env)
            self.assertEqual(code, expected, out)
            self.assertEqual("noise" in out, bool(expected), out)


@unittest.skipUnless(HAS_BLOOD, "the pinned Blood compiler is not installed")
class Compiler(Project):
    def setUp(self):
        super().setUp()
        # These fixtures are a standalone package, not the repository's package with its dependencies.
        (self.root / "package.lock").unlink(missing_ok=True)
        for folder in ("src", "refusals"):
            shutil.rmtree(self.root / folder, ignore_errors=True)
        (self.root / "package.blood").write_text('Package {\n    name: "matron"\n    caps: []\n}\n', encoding="utf-8")
        version = re.search(r'toolchain:\s*"([^"]+)"', (ROOT / "workspace.blood").read_text(encoding="utf-8")).group(1)
        (self.root / "workspace.blood").write_text(
            f'Workspace {{\n    members: ["."]\n    toolchain: "{version}"\n}}\n', encoding="utf-8")

    SERVICE = """namespace matron
pub service Identity { fn who() -> str }
pub fn enter() -> str needs { Identity } { Identity.who() }
"""
    PACKAGE = 'Package {\n    name: "matron"\n    caps: []\n    unloaded: ["%s"]\n}\n'
    REFUSAL = """/// An app without an Identity: service_wiring.
/// expect: matron.Identity
namespace matron.refusals
pub fn main() { let _ = matron.enter() }
"""

    def test_tests_and_refusals(self):
        self.write("src/access.blood", self.SERVICE)
        self.write("src/access_tests.blood", GOOD_TEST)
        self.write("refusals/no_identity.blood", self.REFUSAL)
        self.write("package.blood", self.PACKAGE % "refusals/*.blood")
        self.assertEqual(checks.blood(self.root), [])

        self.write("refusals/wrong_reason.blood", self.REFUSAL.replace("service_wiring", "unknown_field"))
        self.write("refusals/other_name.blood", self.REFUSAL.replace("expect: matron.Identity", "expect: matron.Ident"))
        self.write("refusals/deep/no_expectation.blood", self.REFUSAL.replace("/// expect: matron.Identity\n", ""))
        self.write("refusals/compiles.blood", self.REFUSAL.replace("let _ = matron.enter()", ""))
        self.write("src/access_tests.blood", GOOD_TEST.replace("== 2u64", "== 3u64"))
        problems = "\n".join(checks.blood(self.root))
        for expected in ("wrong_reason.blood: must be refused with", "other_name.blood: must be refused with", "refusals/deep/no_expectation.blood: add a line", "compiles.blood: compiled, but", "blood test:"):
            self.assertIn(expected, problems)

    def test_a_failing_test_in_any_form_fails(self):
        self.write("src/access_tests.blood", GOOD_TEST.replace('two" {', 'two" (seed: u64)\n{'))
        self.assertEqual(checks.blood(self.root), [])
        self.write("src/access_tests.blood", GOOD_TEST.replace('two" {', 'two" (seed: u64)\n{').replace("== 2u64", "== 3u64"))
        self.assertIn("blood test:", "\n".join(checks.blood(self.root)))

    def test_a_test_file_outside_the_package_is_noticed(self):
        self.write("src/access_tests.blood", GOOD_TEST)
        self.write("elsewhere/lost_tests.blood", GOOD_TEST)
        self.write("package.blood", self.PACKAGE % "elsewhere/*.blood")
        self.assertIn("the files hold 2 tests", "\n".join(checks.blood(self.root)))


if __name__ == "__main__":
    unittest.main()
