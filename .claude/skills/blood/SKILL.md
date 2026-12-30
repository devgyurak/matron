---
# Generated from .agents/skills/blood/SKILL.md by scripts/agentic/gen_agents.py. Do not edit.
name: blood
description: How to establish facts about the Blood language, its standard library and the official sql, http and html packages at the pinned version. Use before writing a construct you have not seen working in this repository, and on a compiler error you do not understand.
---

# Blood facts

Model knowledge of Blood is missing or outdated. The installed toolchain carries the matching documentation, offline.

## Where to look, cheapest first

```bash
scripts/blood guide <topic>                       # `guide list` shows the topics
scripts/blood show --sig sql.Table http.serve     # signatures; --callers, --expanded
D="$(scripts/blood --toolchain-dir)/share/skill"
grep -n 'sql.Table' "$D/pkg.sig" | head           # official packages; std.sig for the standard library
cat "$D/references/traps.md"                      # also language.md and errors.md
command ls "$D/examples"
```

`pkg.sig` and `std.sig` are megabytes. Search them; never read them whole.

For behavior that signatures do not show, read the source at the pinned version: `https://github.com/anomalyco/blood/tree/v<version>/pkg`. Not `HEAD`, which is ahead of the pin.

## Confirm

A fact counts once the compiler accepted it. For a construct that carries a design, compile a minimal package in a temporary folder:

```bash
d="$(mktemp -d)" && mkdir "$d/src" && cp workspace.blood "$d/"
cat > "$d/package.blood" <<'END'
Package {
    name: "probe"
    caps: [.Clock]
    deps: [Dep { name: "sql", source: .Blood, caps: [.Clock] }, Dep { name: "html", source: .Blood }]
}
END
# write "$d/src/probe.blood" (`namespace probe`), then:
(cd "$d" && b="$OLDPWD/scripts/blood" && "$b" pkg lock && "$b" check && "$b" test)
```

`ok: check` proves nothing about a file outside the package, and `test` exits with 2 when it finds no test.

## When to send the scout

Use the subagent `blood-scout` only when the answer needs reading across many files, for example "how do the official packages build a list of values of different types". Ask one precise question and say what you already ruled out. For a lookup of a name or a signature, look yourself.

Keep what is not obvious and will be needed again in `docs/architecture.md`.
