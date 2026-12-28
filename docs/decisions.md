# Decisions

What the [spec](spec.md) does not decide. The user can overturn any row.

## Open, for the user

| Question | Matters from |
| --- | --- |
| Trademark and domain of the name | First public release |

## Made

| Decision | Reason |
| --- | --- |
| A cell function is given with its column, `matron.cell(u.role, { role => ... })` | The user agreed on 2026-12-29. The drafted `matron.col(u.role).render(...)` lets a function of the wrong type through ([design check](architecture.md#design-check)) |
| A column of another table in a model stops the app at start, with a message that names the column | The user agreed on 2026-12-29. The compiler cannot catch it |
| Screens are rendered on the server only, without JavaScript | The user decided it on 2026-12-29. Links and forms cover phase 1, and the browser can be told to block every script. Scripts in an app's extra areas do not run either. Look at it again in phase 3, for choosing a foreign key among many rows |
| PostgreSQL is required for the first release, together with SQLite | The user decided it on 2026-12-29. Phase 1 is not done until the example app works on both |
| The library is the root package and also the workspace member `"."` | Apps depend on the repository without naming a folder. Without the member entry, Blood 0.0.25 reported `ok: check` for a root package it had not loaded |
| Compiler 0.0.25, pinned in `workspace.blood`, run through `scripts/blood` | Blood releases almost daily. A `blood` on PATH may be another version |
| Calls to `sql` and `http` only in `src/official/`; `html"..."` and types anywhere | The spec wants official API calls in one folder. HTML literals and public signatures cannot be moved there |
| "Must not compile" is tested by `refusals/`, like in the official packages | Two goals of the spec are compile errors. Nothing else would notice when they stop being errors |
| Test names `given ..., when ..., then ...` with marked parts | The convention of killerwhale |
| `raw_trusted` banned without exception | It is the only way around escaping. Additional CSS of the theme may need one; decide then |
| Two subagents, everything else in the main session | The user's requirement. See [agentic-workflow.md](agentic-workflow.md#subagents) |
| One hook program for three CLIs | Three implementations would drift apart |
| Rules are delivered by the edit hook, not by `.claude/rules` | Claude Code 2.1.354 did not load a rule through a linked folder, and Codex and opencode have no such feature |
