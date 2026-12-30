# AGENTS.md — Matron

Matron is a standalone admin package for [Blood](https://github.com/anomalyco/blood) apps. An app registers its `@derive(sql.Table)` structs and gets admin screens. It injects who is asking (`Identity`) and what they may do (`Policy`). This file is the canonical instruction file for Claude Code, Codex and opencode.

## Read first

- What to build, in which phase, and why: `docs/spec.md`
- Structure of the code: `docs/architecture.md`
- Decisions made on the way, and those still open: `docs/decisions.md`
- How hooks, gate and reviews work in each tool: `docs/agentic-workflow.md`

The user owns the spec. Ask before departing from it. When something smaller needs deciding, take the option you recommend, record it with its reason in `docs/decisions.md`, and report it at the end.

## Commands

```bash
scripts/setup_blood.sh                       # install the pinned compiler (once, about 250 MB)
scripts/blood check | lint | test            # always this wrapper, never a `blood` from PATH
scripts/blood test -k "<part of a name>"     # only these tests while fixing
scripts/blood guide <topic>                  # language and library reference
python3 scripts/agentic/checks.py            # the whole gate; add static, blood or selftest for one group
python3 scripts/agentic/review.py codex      # adversarial review by another CLI: claude, codex or opencode
python3 scripts/agentic/gen_agents.py        # after editing .agents/subagents/ or .agents/skills/
```

## Branches and pull requests

Work on a feature branch and open its pull request against `develop`. Never push directly to `develop` or `main`. Merging, version tags and releases wait for the user.

A release collects what is on `develop`:

1. A pull request to `develop` raises `version` in `package.blood` and the tag in both READMEs.
2. A pull request `release: X.Y.Z` merges `develop` into `main`. It is the only kind of pull request against `main`.
3. The merge commit on `main` gets the tag `vX.Y.Z`. Tag nowhere else, and never move a published tag. Tag soon after step 1, because the READMEs already name the tag. The tag publishes the GitHub release, whose notes start with the supported Blood version.

## Absolute rules

1. **Fail closed.** No request reaches the database or a custom area before `Identity` and `Policy` have both allowed it. A strategy that fails to decide blocks the request.
2. **No default strategy, no User table.** Leaving out `Identity` or `Policy` must fail the build. Store people as the strings of `Principal`, never as a foreign key.
3. **HTML only through the escaping of the official `html` package.** `raw_trusted` is banned.
4. **A change and its log entry share one transaction.**
5. **Dependencies are `sql`, `http` and `html`, nothing else.** Calls to `sql` and `http` live in `src/official/`.
6. **Do not guess Blood.** It is younger than your training data and changes almost daily. Look it up (skill `blood`) and let the compiler confirm it.
7. **Do not bypass verification**: no `--no-verify`, no `@skip`, no weakened test or refusal.
8. **English by default**: code, comments, docs, commit messages, log and error messages, default screen text. Talk to the user in the language the user uses.
9. **Secrets**: do not read or print `.env`, keys or credentials.

## Rules by path

Read the rule before you edit. In all three tools the edit hook also puts it into the context after the first matching edit.

| Editing | Rule |
| --- | --- |
| `**/*.blood` | `.agents/rules/blood.md` |
| `src/**` | `.agents/rules/security.md` |
| `**/*_tests.blood`, `refusals/**` | `.agents/rules/testing.md` |
| `**/*.md` | `.agents/rules/docs.md` |

## Workflow

| Skill | When |
| --- | --- |
| `feature` | Any feature, bug fix or refactoring |
| `blood` | Any doubt about Blood syntax, types or the official packages |
| `adversarial-review` | Before finishing a change to code, hooks or checks |
| `blood-upgrade` | Moving to another compiler version |

**Work in the main session.** It has the context, so it explores, implements, writes tests and updates docs itself, also when a task has several parts. Only two subagents exist:

| Subagent | Why it is separate |
| --- | --- |
| `adversarial-reviewer` | Needs a fresh context that does not know the author's conclusions |
| `blood-scout` | Reads megabytes of Blood signatures and source; only the verified answer comes back. For a single lookup, use the skill `blood` instead |

The guard hook stops or questions any other subagent.

## Definition of done

- The gate passes. It runs when you stop; nobody has to start it.
- Code changes have had an adversarial review. Confirmed findings are fixed, or you report why not.
- The report says what you ran and what came out, and names what was not checked.
- Commit and push only when the user asks. Use Conventional Commits.
