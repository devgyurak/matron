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
| Login redirect target comes from `Site.login_url()`, default `/login` | The app owns its login route; Matron must not hardcode one or know a User table |
| Cell functions support `bool`, `i8`..`i64`, `u8`..`u64`, `f32`, `f64`, `str`, and `Option` of each | These cover the `sql.Table` scalar column types with one stored-function variant per type; other column types still render by default |
| Page size defaults to `20`, is configurable per model with `page_size`, and is clamped to `1..=100` | Keeps screens bounded on every database without app-specific request tuning |
| Page zero or a malformed page is `400`; a page past the end is `404` | A bad request and a missing page are different failures, and neither should render wrong rows |
| Additional theme CSS is an `Option<html.Css>` built with the official `html` builders | `raw_trusted` stays banned without an exception; the type keeps arbitrary strings out of stylesheet context |
| Custom `Views` is a forwarding layer (`needs { matron.Views }`, `..`) listed beside `matron.App` | `matron.App` bundles `Views.Default` so apps with no views work; Blood stacks forwarding layers over that base and delegates omitted areas |
| `matron.App` validates columns in `routes()` and reports `http.RouteConflict.InvalidPattern` naming the column | `http.App.routes` already fails `RouteConflict`, so the app fails at start without a new error in `main` |
| Error pages and redirects carry the same security headers; `405` and `500` too | The browser must block scripts on every response, not only the happy path |
| Matron package `caps` include the capabilities its `http` dependency declares | `http` types and layers are part of the public surface; Matron itself calls no host service directly |
| The example app selects SQLite or PostgreSQL at startup from `MATRON_PG_URL` | One example binary demonstrates both drivers; `pg.Config.from_url` parses the same URL used by tests |
| Tests for SQLite and PostgreSQL share the same screens; only tagged `live_pg` tests open PostgreSQL | Keeps the local gate socket-free while CI verifies the real PostgreSQL driver |
| Detail shows only the columns registered in `list`, not every table column | A registration that lists `id` and `email` must not expose `password_hash` in detail; unregistered columns stay hidden |
| A detail query matching more than one row is a `500` error; lists order by the primary key only | `sql.Table` has one primary key, so a database table with a non-unique key or composite key must not silently open the first row; ordering by unregistered or non-sortable columns leaks or breaks lists. Tables without a unique key or with ties have no tiebreaker, so their page order is not guaranteed |
| Search ignores ASCII case through `LOWER(...) LIKE LOWER(?)` on both SQLite and PostgreSQL; non-ASCII case follows the database collation | SQLite `LIKE` folds only ASCII and PostgreSQL `LIKE` is case-sensitive; both now agree on ASCII while keeping exact Unicode matching |
| Path parameters are decoded once with segment decoding; only ASCII letters, digits, `_`, `-` and non-final `.` keys (except `row`) use `/{table}/{id}`, others use `/{table}/row?id=...` | Keys containing `%`, `/`, spaces, `+`, non-ASCII, trailing dots or `row` collide with router path rules or the reserved route, and decoding twice broke `%` |
| `Site.login_url()` must be origin-relative or absolute `http(s)`; a request already at its path and origin gets `401` | Prevents a redirect loop when Matron receives its own login page; other absolute URLs stay external redirects and apps can serve login outside Matron or wrap `http.App` |
| Only a default primary-key cell links to detail; otherwise an `Open` column is added | The key may be absent from `list` or use a custom cell that contains its own anchor; every list still needs a working detail link |
| Non-binary driver extension values decode as text when valid UTF-8, as a defensive path | Current drivers only produce binary extension values; the conversion still avoids a byte count if a text extension value appears |
| A model with an empty `list` is refused at startup | An empty list has no registered columns to show on either list or detail and must not fall back to exposing every table column |
| Numeric cells parse text values; non-finite floats, overflowing values and integers past exact float range are `invalid` | PostgreSQL `NUMERIC` arrives as text and SQLite may return integers; decimal text rounds to the nearest `f64`/`f32`, while values that cannot be shown faithfully stay visible as invalid |
