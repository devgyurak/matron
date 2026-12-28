#!/usr/bin/env python3
"""Writes the two subagents for Claude Code, Codex and opencode from .agents/subagents/. `--check` only compares.

Each tool wants its own file format, so these are the only generated files in the repository.
"""

import json
import sys

from common import ROOT, frontmatter

NOTE = "Generated from .agents/subagents/{name}.md by scripts/agentic/gen_agents.py. Do not edit."


def render():
    out = {}
    for source in sorted((ROOT / ".agents/subagents").glob("*.md")):
        meta, body = frontmatter(source)
        name, description, note = meta["name"], json.dumps(meta["description"], ensure_ascii=False), NOTE.format(name=source.stem)
        if "'''" in body:
            raise ValueError(f"{source}: ''' would end the TOML string")
        out[f".claude/agents/{name}.md"] = (
            f"---\n# {note}\nname: {name}\ndescription: {description}\ntools: Read, Grep, Glob, Bash\n---\n\n{body}")
        out[f".codex/agents/{name}.toml"] = (
            f"# {note}\nname = {json.dumps(name.replace('-', '_'))}\ndescription = {description}\n"
            f"developer_instructions = '''\n{body}'''\n")
        out[f".opencode/agents/{name}.md"] = (
            f"---\n# {note}\ndescription: {description}\nmode: subagent\npermissions:\n"
            + "".join(f'  - action: {a}\n    resource: "*"\n    effect: deny\n' for a in ("edit", "subagent"))
            + f"---\n\n{body}")
    return out


def main(check):
    want, problems = render(), []
    have = {str(p.relative_to(ROOT)) for d in (".claude", ".codex", ".opencode") for p in (ROOT / d / "agents").glob("*")}
    for name in sorted(have | set(want)):
        path = ROOT / name
        if name in want and path.is_file() and path.read_text(encoding="utf-8") == want[name]:
            continue
        problems.append(name)
        if check:
            continue
        if name not in want:
            print(f"{name}: has no source in .agents/subagents/; delete it or add one", file=sys.stderr)
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(want[name], encoding="utf-8")
        print(f"wrote {name}")
    if check and problems:
        print("Out of date: " + ", ".join(problems) + ". Run python3 scripts/agentic/gen_agents.py")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main("--check" in sys.argv[1:]))
