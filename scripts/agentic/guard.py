"""What an agent may not do in this repository. It catches accidents; it is not a security boundary.

`verdict(tool, name, input, cwd)` returns None or (decision, reason), where decision is "deny" or "ask".
"""

import os
import re
import shlex
from pathlib import Path

from common import ROOT, SECRET

SHELLS = ("bash", "shell")
PREFIXES = {"sudo", "env", "command", "exec", "time", "timeout", "nohup", "nice", "xargs", "if", "while", "until", "then", "else", "do", "{", "!"}
SUBAGENTS = {"adversarial-reviewer", "blood-scout"}
GENERATED = (".claude/agents/", ".claude/skills/", ".codex/agents/", ".opencode/agents/")
ASK_USER = " If it is needed, ask the user to run it."


def verdict(tool, name, data, cwd=ROOT):
    kind = name.lower()
    if kind in SHELLS:
        reason = shell(data.get("command") or "", Path(cwd))
    elif kind in ("agent", "task", "subagent") or kind.endswith("spawn_agent"):  # Codex 0.173: collaborationspawn_agent
        return subagent(tool, data)
    elif kind in ("read", "grep"):
        reason = secret([str(data[k]) for k in ("file_path", "path", "glob", "include") if data.get(k)])
    else:
        reason = edit(edited_paths(name, data), Path(cwd))
    return ("deny", reason) if reason else None


def edited_paths(name, data):
    """The files an edit tool of any of the three CLIs touches."""
    kind = name.lower()
    if kind in ("apply_patch", "patch"):
        patch = data.get("command") or data.get("patchText") or data.get("input") or ""
        return re.findall(r"^\*\*\* (?:(?:Add|Update|Delete) File|Move to): (.+?)\s*$", patch, re.M)
    if kind in ("edit", "write", "multiedit", "notebookedit"):
        return [p for p in [data.get("file_path") or data.get("path") or data.get("notebook_path")] if p]
    return []


def relative(path, cwd):
    """The path below the repository root, or None outside it."""
    full = os.path.normpath(os.path.join(cwd, os.path.expanduser(path)))
    for root in {str(ROOT), os.path.realpath(ROOT)}:
        if full == root or full.startswith(root + os.sep):
            return os.path.relpath(full, root)
    return None


def edit(paths, cwd):
    if reason := secret(paths):
        return reason
    for path in paths:
        name = relative(path, cwd) or ""
        if name.startswith(GENERATED):
            return f"{name} is generated. Edit its source in .agents/ and run python3 scripts/agentic/gen_agents.py."
        if name == "package.lock":
            return "package.lock is written by scripts/blood pkg lock."
        if name == ".git" or name.startswith(".git/"):
            return "Do not edit files in .git."
    return None


def secret(paths):
    for path in paths:
        if SECRET.search(path):
            return f"{path} may hold secrets, so agents do not read or write it. Ask the user for the one value you need."
    return None


def subagent(tool, data):
    kind = str(data.get("subagent_type") or data.get("agent_type") or data.get("agent") or "").replace("_", "-")
    if kind in SUBAGENTS or os.environ.get("MATRON_ALLOW_SUBAGENTS") == "1":
        return None
    # opencode asks through its own permissions in opencode.jsonc. Codex hooks cannot ask.
    decision = {"claude": "ask", "codex": "deny"}.get(tool)
    return decision and (decision, (
        f"Matron uses subagents only for adversarial review and Blood research ({', '.join(sorted(SUBAGENTS))}), "
        f"not {kind or 'a general agent'}. Do this work in the main session."))


def commands(text):
    """Splits a shell line into simple commands. Quoted text stays one word, here-document bodies are dropped."""
    text = re.sub(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n.*?^\s*\2\s*$", r"\3", text, flags=re.S | re.M)
    text = text.replace("\\\n", " ").replace("\n", " ; ")
    text = re.sub(r"\$\(pwd\)|`pwd`|\$\{PWD\}|\$PWD\b", ".", text)
    try:
        lexer = shlex.shlex(text, posix=True, punctuation_chars=";&|()<>")
        lexer.whitespace_split, lexer.commenters = True, ""
        words = list(lexer)
    except ValueError:
        words = [w for w in re.split(r"\s+|([;&|()]+)", text) if w]
    current = []
    for word in words:
        if re.fullmatch(r"[;&|()]+", word):
            if current:
                yield current
            current = []
        else:
            current.append(word)
    if current:
        yield current


def shell(text, cwd, depth=0):
    for words in commands(text):
        if reason := secret(words):
            return reason
        env = []
        while words and (re.match(r"\w+=", words[0]) or words[0] in PREFIXES or (env and re.match(r"-|\d", words[0]))):
            env.append(words[0])
            words = words[1:]
        if not words:
            continue
        program, args = os.path.basename(words[0]), words[1:]
        if program in ("bash", "sh", "zsh") and depth < 3:
            for flag, script in zip(args, args[1:]):
                if re.fullmatch(r"-\w*c", flag) and (reason := shell(script, cwd, depth + 1)):
                    return reason
        elif program == "cd" and args:
            cwd = Path(os.path.normpath(os.path.join(cwd, os.path.expanduser(args[0]))))
        elif program == "rm" and (reason := remove(args, cwd)):
            return reason
        elif program == "git" and (reason := git(args, env, cwd)):
            return reason
    return None


def remove(args, cwd):
    if not any(a == "--recursive" or re.fullmatch(r"-\w*[rR]\w*", a) for a in args):
        return None
    for path in (a for a in args if not a.startswith("-")):
        path = re.sub(r"^\$\{?HOME\}?", "~", path)
        full = os.path.normpath(os.path.join(cwd, os.path.expanduser(re.sub(r"/?\*$", "", path) or ".")))
        root, below = str(ROOT), full.rstrip("/") + "/"
        if any((keep + "/").startswith(below) for keep in (root, str(Path.home()))) or (full + "/").startswith(root + "/.git/"):
            return f"rm -r {path} would delete the repository, its history, the home folder or a folder above them." + ASK_USER
    return None


def short_flags(args, takes_value=""):
    """Letters of clustered short options, up to one that takes a value: -anm x gives a, n, m."""
    letters = set()
    for arg in args:
        if re.match(r"-[A-Za-z]", arg):
            for letter in arg[1:]:
                letters.add(letter)
                if letter in takes_value:
                    break
    return letters


def git(args, env, cwd):
    while args and args[0].startswith("-"):
        if args[0] in ("-c", "--config-env") and len(args) > 1 and args[1].lower().startswith("core.hookspath"):
            return "Do not turn off the commit hooks. Fix what they report."
        args = args[2:] if args[0] in ("-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env") else args[1:]
    if not args:
        return None
    sub, rest = args[0], args[1:]
    long = {a.split("=")[0] for a in rest if a.startswith("--")}
    if "--" in rest:
        long.add("--")
    short = short_flags(rest, "mFCctuS" if sub == "commit" else "")
    if (any(a.startswith("--no-v") and "--no-verify".startswith(a) for a in long) or (sub == "commit" and "n" in short) or any(e.startswith("SKIP=") for e in env)
            or (sub == "config" and any(a.lower() == "core.hookspath" for a in rest) and len(rest) > 1 and "--get" not in long)):
        return "Do not turn off the commit hooks. Fix what they report."
    destroys = {
        "push": long & {"--force", "--force-with-lease", "--mirror", "--delete", "--prune"} or short & set("fd")
                or any(a[:1] in "+:" for a in rest if a),
        "reset": "--hard" in long,
        "clean": ("f" in short or "--force" in long) and not ("n" in short or "--dry-run" in long),
        "checkout": long & {"--", "--force"} or "f" in short or (
            not short & set("bB") and any(Path(cwd, a).exists() for a in rest if not a.startswith("-"))),
        "restore": not ("--staged" in long or "S" in short) or "--worktree" in long or "W" in short,
        "switch": long & {"--force", "--discard-changes"} or "f" in short,
        "branch": short & set("DfMC") or "--force" in long or ("--delete" in long and "--force" in long),
        "stash": rest[:1] in (["drop"], ["clear"]),
        "worktree": rest[:1] == ["remove"] and ("--force" in long or "f" in short),
        "update-ref": "d" in short,
        "reflog": rest[:1] in (["expire"], ["delete"]),
        "filter-branch": True,
    }
    if destroys.get(sub):
        return f"git {sub} in this form can destroy work that cannot be recovered." + ASK_USER
    return None
