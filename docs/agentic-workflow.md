# Agentic workflow

Claude Code, Codex and opencode follow the same instructions, the same hook program and the same gate. The structure comes from killerwhale, reduced to what this repository needs.

## Where things are

| Content | Source | Claude Code | Codex | opencode |
| --- | --- | --- | --- | --- |
| Instructions | `AGENTS.md` | through `CLAUDE.md` | directly | directly |
| Skills | `.agents/skills/` | `.claude/skills/` (generated) | directly | directly |
| Rules by path | `.agents/rules/` | edit hook | edit hook | edit hook |
| Subagents | `.agents/subagents/` | `.claude/agents/` (generated) | `.codex/agents/` (generated) | `.opencode/agents/` (generated) |
| Hooks | `scripts/agentic/hook.py` | `.claude/settings.json` | `.codex/hooks.json` | `.opencode/plugins/matron.js` |
| Subagent limits | `scripts/agentic/guard.py` | asks the user | refuses; threads limited in `.codex/config.toml` | `opencode.jsonc` asks the user |

Two things are generated: the subagents, because each tool wants its own format, and the skills of Claude Code, because it reads them only from `.claude/skills/`. `gen_agents.py` writes them and the gate compares them. A symbolic link will not do: `blood pkg lock` refuses a repository that contains one, so nobody could use Matron as a package.

## First use

1. `scripts/setup_blood.sh`. Needs Python 3.11 or later, git, curl, clang, and Node for the tests of the opencode plugin.
2. `scripts/blood pkg fetch` to download the packages pinned in `package.lock`.
3. `pre-commit install`
4. Claude Code: accept the trust question for the folder. Codex: trust the project, then review and trust the hooks with `/hooks`; Codex asks again whenever `.codex/hooks.json` changes. opencode: nothing; it loads the plugin by itself.

Without the trust in Codex no hook runs there. The commit hooks and CI still apply.

## Hooks

`hook.py <tool> <event>` reads and writes the JSON format of Claude Code and Codex. The opencode plugin translates.

| Event | What it does |
| --- | --- |
| `start` | Records the state of all files, so the gate later knows what this session changed. Says when the compiler or the commit hooks are missing |
| `guard` | Before a tool runs. Refuses secrets, destructive git commands, deleting the repository, bypassing commit hooks, and edits of generated files; limits subagents |
| `edit` | After an edit or a shell command that changed files. Delivers the rules for that path once per session, and reports what `blood check` and the source rules find |
| `stop` | The gate. Runs the groups of `checks.py` whose files this session changed and that have not passed in this state. On failure the agent continues with the output |

The gate gives up after the same failure three times in a row or eight failures in total, and asks the agent to tell the user. When it passes, it reminds once of documents that `docs/doc-map.toml` maps to changed files.

The guard catches accidents. It reads command lines, not what programs do, so it is not a security boundary. A hook that crashes reports itself and lets the tool continue; if the gate crashes, the agent is held once and told to report it.

State is in `.git/agentic/`. Deleting that folder is safe.

## Gate

`python3 scripts/agentic/checks.py` has three groups, which run side by side. The Stop hook, pre-commit and CI all use it.

| Group | Fails when |
| --- | --- |
| `static` | A generated subagent or skill differs from its source, the repository contains a symbolic link, a link in a document is broken, text is not in English (except translations, `*.ko.md`), a file may hold secrets and is not ignored, or Blood source outside `refusals/` breaks a rule: `raw_trusted`, `sql` or `http` calls outside `src/official/`, a reference to a higher [layer](architecture.md#layers), test names and parts, `@skip`. This is a text search and can miss unusual code |
| `blood` | `blood check`, `lint` or `test` fails, fewer tests ran than the files hold, or a file in `refusals/` compiles or is refused for another or an additional reason |
| `selftest` | The tests of hooks, guard, checks or the opencode plugin fail |

### Tests that need PostgreSQL

They carry `@tag("live_pg")` and the gate leaves them out. The live tests in the
`src/tests/live_pg*_tests.blood` files run against
`MATRON_TEST_PG_URL` (default `postgres://postgres:postgres@127.0.0.1:5432/matron_test?sslmode=disable`).
The `postgres` job in `.github/workflows/ci.yml` starts a PostgreSQL 17 service, runs
`scripts/blood test --tag live_pg`, and runs `scripts/smoke_example.sh` against the example app;
the Ubuntu gate job also smokes the example on SQLite with the same script. Locally, start a
disposable container, point the variable at it, run the same command and remove the container
afterwards.

## Other workflows

| File in `.github/` | What it does |
| --- | --- |
| `workflows/blood-release.yml` | Looks once a day for a Blood release newer than the pinned one and keeps one open issue about it (`scripts/blood_release.sh`). Closing the issue of a version keeps it closed. The upgrade is the skill `blood-upgrade` |
| `workflows/release.yml` | Publishes the GitHub release for a tag `v*`. It fails when the tagged commit is not a release merge on `main` (`scripts/release_commit.sh`), when the tag does not match `package.blood` and the READMEs (`scripts/release_notes.sh`), or when the CI of `main` failed for that commit. The notes start with the supported Blood version |
| `workflows/trivy.yml` | Fails on secrets in the files, also in Markdown, tests and examples (`trivy-secret.yaml`). It also looks for vulnerable dependencies and bad configuration, but has nothing to read today: Trivy does not know the `package.lock` of Blood |
| `dependabot.yml` | Updates the pinned GitHub Actions weekly, a week after their release. It does not update the Trivy version, which is an input in `trivy.yml` |

GitHub runs schedules only from the default branch, `develop`.

## Subagents

The main session does the work. A subagent starts without the context, and its report drops details, so it is used only where that separation is the point:

- `adversarial-reviewer`: must not know what the author thinks.
- `blood-scout`: reads far more than its answer is worth in the main context.

Any other subagent is a question to the user in Claude Code and opencode, and is refused in Codex, whose hooks cannot ask. Without someone to answer, Claude Code (`-p`) refuses too, while `opencode run --auto` approves. `MATRON_ALLOW_SUBAGENTS=1` in the environment of Claude Code or Codex lifts the limit for one session.

## Reviews

`review.py <claude|codex|opencode> [BASE]` commits the working tree to a temporary object, without touching branch, index or files, clones it into a temporary folder, and runs the other CLI there. The reviewer gets the diff range and its instructions, nothing else. Reports are kept in `.git/agentic/reviews/`. Output without a verdict line is a failed review.

| Reviewer | Confinement |
| --- | --- |
| `claude` | Read, Grep, Glob and Bash in its own sandbox; only project settings |
| `codex` | `--sandbox workspace-write` on the copy |
| `opencode` | The copy only. opencode has no system sandbox, so its commands can reach other files |

`MATRON_REVIEW=1` marks the reviewer process, which switches the Stop hook off there.

The skill `adversarial-review` says when one reviewer is enough.
