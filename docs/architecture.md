# Architecture

Matron is a library package and the workspace member `"."`. Phase 1 read screens, phase 2 write
screens, CSRF protection, change log and built-in session accounts, phase 3 relations (enum
choices, foreign-key selection, labels and links, delete impact preview and execution), and phase 4 extensions
(custom actions, custom pages, role policies with row scope, and signed proxy-header identity)
are implemented in `src/`; the shop app in `examples/shop` is a separate workspace member. See [spec.md](spec.md) for the
product scope and [decisions.md](decisions.md) for choices made along the way.

## Layout

| Path | Content |
| --- | --- |
| `workspace.blood` | Compiler version, members and approved transitive `grants` |
| `package.blood` | The package `matron`: dependencies, capabilities and `refusals/` |
| `src/` | The package, one folder per layer; see below |
| `src/tests/` | All tests of the package, `namespace matron`, so that they reach the public names like an app |
| `examples/shop/` | The example app, its own workspace member |
| `examples/README.md` | How to run the example on SQLite and PostgreSQL, and the grant lines |
| `refusals/` | Code that must not compile, one promise per file |

A folder does not create a namespace in Blood; each file declares its own.

### Layers

A layer uses the same layer or lower ones, never a higher one. From the top:

| Folder | Namespace | Content |
| --- | --- | --- |
| `src/app/` | `matron` | The bundle `matron.App`: routes, start checks, the gates before every screen. Built-in `Identity` strategies and account functions |
| `src/screens/` | `matron.internal.screens` | One file per screen, layout, cells and widgets. The only layer that writes HTML |
| `src/records/` | `matron.internal.records` | Form values, list queries, keys, create and update |
| `src/relations/` | `matron.internal.relations` | Foreign-key targets; what a delete does to related rows |
| `src/session/` | `matron.internal.session` | CSRF tokens, passwords, login |
| `src/official/rows*.blood` | `matron.internal.rows` | Every query on an app table |
| `src/access/` | `matron.internal.access` | Asks `Policy` about tables and rows |
| `src/api/` | `matron`, `matron.internal.model` | Services, registration and types that apps use; validation of what they register |
| `src/official/` | `matron.internal.db`, `matron.internal.web` | Every other call to `sql` and `http` |
| `src/base/` | `matron.internal.base` | Values, text, parsing and cryptography that know nothing of the rest |

- `python3 scripts/agentic/checks.py static` refuses a reference to a higher layer, a file outside the
  layers, a question to `Policy` about a table outside `src/access/`, and `html"..."` outside `src/screens/` and `src/api/`. `api` holds the defaults of what an
  app may write itself: cells, widgets, pages and `Views`. The check is a text search
  (`scripts/agentic/layers.py`), so it can miss unusual code. It does not see an app table that is queried
  outside `matron.internal.rows`; that remains a matter of review.
- `matron` is the promise to apps. `matron.internal.*` may change in any release. Its functions are
  `pub` because Blood has no visibility between `priv`, which ends at the namespace, and `pub`.
- Rows of app tables stay in `src/official/` because they call `sql`, but form a layer of their own:
  they need an `Access`, so they are above `src/access/`.

### Permission before rows

Only `src/access/` asks `Policy` about tables, rows and custom actions; the static check refuses such a
call elsewhere. For rows there are two steps:

1. `decide(who, action, table)` asks `Policy.allows` and returns a `Permit`, a denial or a failure.
2. `open(permit)` asks for the row scope and returns an `Access`: the action, the table name and the
   row condition. `authorize` does both.

Between the steps a screen checks what must be answered first, such as the CSRF token. Every function
in `matron.internal.rows` takes an `Access` and reads the table name and the condition from it. A
write refuses an `Access` for another action, and lists, counts and foreign-key choices accept only one
for `Read`. Both structs have private fields, so the compiler
refuses to build one elsewhere (`refusals/access_forged.blood`, `access_widened.blood`,
`permit_forged.blood`). `matron.internal.rows.log_page` also accepts only `Read` accesses because its
scoped branches query the app table. Change log viewing has the separate table permission
`Policy.allows_log(who, table)`; only `matron.internal.access.decide_log` asks it, and both log
screens require `Read` and `allows_log`.

## Request flow

`Identity` → `Policy` → screen → `sql.Db`. The spec has the [flow and the
principles](spec.md#request-flow-and-security-principles), the [security
rule](../.agents/rules/security.md) the consequences for code.

All write routes run `Identity` and `Policy` for the action they perform before the screen reads
or changes rows. A write needs CSRF to pass before any other form value is used. A change and its
change-log row are written in one transaction; a failed log insert rolls the change back.

- No identity: `302` redirect to `Site.login_url()` (default `/login`). Startup requires
  `login_url` to start with one `/` or be an absolute `http://`/`https://` URL. If the request
  already points at that login page on the same origin (path and, for absolute URLs, host and
  port match), Matron returns `401` instead of redirecting to itself; an app serves its login page
  outside Matron or wraps `http.App`.
- Identity or Policy fails to decide: `503`.
- Policy denies: `403`.
- The menu asks `Policy.allows` with `Read` for every registered table and `Policy.allows_page` for
  every registered page. When any model has a form or action, it also asks `Policy.allows_log` for
  each readable table to decide whether the Change log menu link shows. This happens before list,
  detail, form, delete-preview, action, history, log and page renderer database queries, so a policy
  that fails for any of them answers `503` without touching application rows. When it denies the
  table of the request, the answer is `403`, although the route was allowed just before.
- Registered table screens and custom `Views` areas are reached only after both strategies
  allow the request. Unknown tables still run Policy before `404`.
- Every response Matron produces carries `Content-Security-Policy` with `default-src 'none'`
  and `script-src 'none'`, plus `X-Content-Type-Options: nosniff`,
  `Referrer-Policy: no-referrer`, `X-Frame-Options: DENY` and `Cache-Control: no-store`.
  HTML is server-rendered with no scripts; theme CSS is inline, so `style-src 'unsafe-inline'`
  is allowed while scripts and other active content are blocked.

## Routes and screens

| Route | Screen |
| --- | --- |
| `GET /` | Start screen: tables the principal may read, each with "New" where they may create |
| `GET /{table}` | List with `q` search, `sort` and `page` pagination |
| `GET /{table}/{id}` | Detail of one row by a path-safe primary key |
| `GET /{table}/row?id=...` | Detail for any key, including `%`, `/`, trailing dots or non-ASCII |
| `GET /~matron/{table}/new` | New-row form, or `403` when the model has no `form` columns |
| `POST /~matron/{table}/new` | Validate and create one row, then `303` to detail |
| `GET /~matron/{table}/edit?id=...` | Edit form with a version token |
| `POST /~matron/{table}/edit?id=...` | Optimistic update; a stale version is `409` |
| `GET /~matron/{table}/delete?id=...` | Delete confirmation with affected rows, changed rows and blocking rows |
| `POST /~matron/{table}/delete?id=...` | Recompute impact in one transaction, delete one row and its verified effects, then `303` to the list |
| `GET /~matron/action/{table}/{action}?id=...` | Confirmation screen for one registered row action |
| `POST /~matron/action/{table}/{action}?id=...` | CSRF/version/scope-checked action handler in one transaction with its log entry |
| `GET /~matron/page/{page}/show` | Custom page rendered inside the common layout and menu |
| `GET /~matron/{table}/history?id=...` | Change log history of one row, newest first, with paging |
| `GET /~matron/log` | Recent changes across readable tables with `table`, `actor_id`, `action` and `page` filters |
| `GET /~matron/login` | Built-in login form when `Identity.session_enabled()` is true |
| `POST /~matron/login` | Session login, then `303` |
| `POST /~matron/logout` | CSRF-protected logout that deletes the server session |

- Table names and column names come from registered models, never from the request. An unknown
  table is `404`; a column from another table stops startup with a `http.RouteConflict` naming the
  column.
- List values are rendered through `html"..."`; a custom cell is called with the decoded typed
  value and its returned `html.Html` is inserted. `NULL` is visible as `NULL`. A default
  primary-key cell links to detail; if the key is not listed or uses a custom cell, a final
  `Open` link column is added so links never nest inside custom markup. Registered foreign-key
  columns show their target label and detail link on list and detail screens; see
  [Foreign-key labels](#foreign-key-labels).
- Detail shows only the columns registered in `list`, in that order, so unreferenced table
  columns are never exposed. A model with an empty `list` is refused at startup. A detail query
  that matches more than one row is an error (`500`), never a silent first row. `sql.Table`
  supports one primary key; composite database keys are not representable. Edit, Delete and
  custom-action buttons appear on detail only when the row is also inside the corresponding
  Update/Delete row scope, so a visible row does not offer links that answer `404`.
- Lists sort only by columns registered in `list`. `matron.col` columns are sortable by default
  except binary columns; `matron.cell` columns are not sortable unless `.sortable(true)` is set,
  so a cell that hides part of a value cannot reveal it through order. Binary columns also need
  `.sortable(true)` because their default cell shows only a byte count. On SQLite a non-opted-in
  sort is also refused with `400` when any visible row stores a BLOB in the sorted column, because
  SQLite's dynamic storage classes let a declared TEXT column hold bytes. That check and the page
  query run in one read-only transaction, probe all checked sort terms in one scan, and skip the
  implicit primary-key tiebreaker; an opted-in sort (`.sortable(true)`) skips the check and its
  scan. On large SQLite tables a non-opted-in explicit or default sort pays that visible-row scan
  on every list visit, even when an index serves the page query. PostgreSQL reads the live
  column type (recursively following nested domains to their base type) and asks the catalog
  whether the base type has a default B-tree operator class, handling polymorphic enum, range
  and multirange classes, array element types and implicit binary-coercible casts such as `cidr`
  to `inet`, in that transaction. A non-opted-in live `bytea` or `bytea[]`
  column behind a `str` field is refused the same way. A live type without a B-tree operator
  class is ordered through `CAST(... AS TEXT)` regardless of its declared type, while numeric,
  enum, `citext` and arrays whose element type has a default B-tree class (or enum/range class)
  keep their native order instead of sorting as text. A
  requested `sort` whose column holds hidden bytes is `400`; a configured default order that
  hits one drops only the rejected terms, keeping the other terms and the primary key's position.
  A rejected primary key falls back to implicit key order; a model without a key uses no order
  when nothing remains. PostgreSQL acquires `ACCESS SHARE` with a zero-row read for the catalog
  check so concurrent DDL cannot change the type before the page query; this also works for
  views, materialized views, foreign tables and column-level grants. At startup, known declared
  unorderable base types
  (`json`, `xml`, `jsonpath`, `point`, `line`, `lseg`, `box`, `path`, `polygon`, `circle`, `xid`,
  `pg_snapshot`, `void`) are never sortable: their sort links are omitted and `.sortable(true)`
  or a default order on one is refused. SQLite sorts those declared types normally. A model's
  `order`
  list sets the default order (`matron.asc`, `matron.desc`) and may use only listed sortable
  columns; hidden columns are refused at startup, duplicate list columns with conflicting
  explicit `.sortable(...)` settings are refused, and placing the primary key before another term
  is refused because the key must be last. The request's `sort=column` or `sort=-column` overrides the default; an
  unknown or unsortable column and a repeated `sort` parameter are `400`. Every term except the
  primary key uses `NULLS LAST`, independent of the declared struct nullability; the primary key
  is always the last term. On PostgreSQL a descending `NULLS LAST` term can sort matching rows
  unless an index matches that order, which is accepted for stable null order on both databases.
  Tables without a unique key keep
  the same no-tiebreaker limit as before. On the list screen, header links toggle direction, the
  active header carries `aria-sort`, and search and page links preserve `q` and `sort`;
  delete-preview headers stay plain text. A sort link or a Clear link that keeps `sort` can still
  answer `400` when visible SQLite rows hold a BLOB or a PostgreSQL column is `bytea` without
  `.sortable(true)`; the link is rendered before those row values are checked.
- Path parameters are percent-decoded once in `src/official/http.blood`, using segment decoding
  that preserves `+`. Generated detail links use `/{table}/{id}` only when the key is ASCII
  letters, digits, `_`, `-` and non-final `.`, excluding the reserved word `row`. Every other
  key (including `/`, spaces, `+`, non-ASCII and `row`) uses `/{table}/row?id=...`. The path
  route still accepts encoded slashes for hand-written URLs.
- Search uses one bound `LIKE` pattern across the registered search columns with
  `LOWER(...) LIKE LOWER(?)`, escaping `%`, `_` and `!` with `ESCAPE '!'`. ASCII case is ignored
  on both databases; non-ASCII case folding follows each database's collation. A search term
  never becomes a wildcard and `NULL` never matches.
- Non-binary driver extension values decode as text when they are valid UTF-8, otherwise as
  bytes. This is defensive: current drivers produce binary extension values.
- Pagination defaults to `DEFAULT_PAGE_SIZE = 20` and clamps to `MAX_PAGE_SIZE = 100`, configured
  per model with `page_size`. A malformed or zero page is `400`; a page past the end is `404`.
- `sql.Table` requires a primary key. A manually implemented `sql.Table` may return an empty
  `pk_column()`; its list still renders, without detail links, and detail is `404`. A model with
  `form` columns must have a primary key.

## Writes, CSRF and the change log

- Only columns registered in `form` are writable. A model with empty `form` is read-only: no
  buttons render and every write route returns `403`. Form column names must belong to the
  table, be unique and avoid the reserved names `csrf_token`, `version` and the
  `__matron_empty` suffix.
- Matron routes live under `/~matron/...` so they do not collide with table names or row keys;
  custom actions use four-segment `/~matron/action/{table}/{action}` routes.
- Every form post has the exact `application/x-www-form-urlencoded` media type (optional `;`
  parameters allowed) and is capped at `Site.max_form_bytes()` (default `MAX_FORM_BODY_BYTES`,
  64 KiB) inside Matron, so oversize posts inside the server limit get Matron's `413` page with
  its headers. The HTTP server applies its own `http.Config.max_body` first (default 1 MiB);
  bodies beyond that server limit are refused before Matron sees them, without Matron headers.
  When an app raises `max_form_bytes`, it must also serve with an `http.Config.max_body` at least
  that high. Oversized bodies are
  `413`, wrong content types `415`, and malformed bodies including bad percent escapes or escapes
  that decode to invalid UTF-8 are `400`. Size and media type are checked, then the CSRF token is
  extracted and verified from the raw body, and only then are the remaining fields decoded.
- `Site.csrf_key()` must be at least 32 bytes when a model has form columns or sessions are
  enabled. CSRF tokens are stateless HMAC-SHA256 values bound to the principal id with a
  two-hour lifetime (`CSRF_TOKEN_TTL_NS`). Login forms bind their token to a short-lived nonce
  cookie instead of a principal.
- Default form widgets follow the column type: `textarea` for text (with one extra leading
  newline so text starting with a newline survives HTML parsing), number inputs, checkboxes, and
  optional variants. `Option<str>` adds an `empty string` checkbox so an empty string stays
  distinct from `NULL`; submitted CRLF newlines normalize to LF for new text, while unchanged
  values keep their exact stored text. `matron.widget(column, f)` replaces one input with a typed
  function `fn(str, T) -> html.Html`; a wrong function type is a compile error, like
  `matron.cell`. A field whose stored value cannot be decoded is rendered read-only and left out
  of the update instead of turning into `NULL` (including a stored `NULL` in a non-optional numeric
  column), and a missing non-boolean form field is invalid
  (an `Option<bool>` default select has a `NULL` option; an omitted custom checkbox on edit keeps stored `false`, changes stored `true` to `false`, and leaves `NULL` as `NULL`).
- A failed validation re-renders the form with `400`, keeps the entered values (escaped) and
  marks the field. Missing required fields and unknown or duplicate form fields are rejected.
- Row versions are HMAC fingerprints of all columns of the registered `sql.Table` struct plus a
  per-row `matron_row_versions` counter, keyed by the CSRF key. Forms read the row and its
  revision in one `TxMode.ReadOnly` transaction without locking (on PostgreSQL READ COMMITTED the
  two statements may see different commits, producing a conservative `409`), and create resolves
  the persisted key
  from the insert's `RETURNING` value, then verifies that row still exists by that key inside the
  transaction and rolls back otherwise. The key text comes from the stored row read inside the transaction, not the request
  spelling, so case-insensitive or collated keys log and version the stored key. Matron bumps that counter in the same transaction on every
  create, update and delete, so a stale delete form conflicts even when a row with the same key
  and values was recreated. Edit and delete forms send their version; a mismatched version
  returns `409` and never overwrites or deletes a changed row. Every data statement and audit
  insert must affect exactly one row, otherwise the transaction rolls back. Edit and delete
  screens require both their action and `Read` from `Policy`. An edit whose submitted text is
  identical to the rendered stored value, or parses to the same typed value a custom numeric
  widget was given and matches the rendered text, keeps the exact stored value, so unrelated
  saves do not rewrite numeric, boolean or CRLF data or log that column. For `f32`/`f64`, custom
  widget unchanged checks require the submitted text to match the rendered float; an `f32` or
  `f64` input whose decimal text differs from the canonical value of the parsed float is rejected
  instead of silently rounding.
- Successful create, update and delete return `303`. Unique and foreign-key violations are
  readable `400` responses on create/update; deleting a referenced row is `409`. Database
  failures are `500` without SQL or row values in the page. Constraint failures stay readable
  even when the conflicting row is outside the caller's row scope: the database constraint decides
  and no row values are shown, but a client can infer that a conflicting row exists.
- Delete impact is computed from the database catalog, checked against `Policy` for every
  affected table, logged row by row and verified in the same transaction as the delete. See
  [Relations, choices and delete impact](#relations-choices-and-delete-impact).
- Each write inserts one `matron_change_log` row in the same transaction with timestamp,
  `Principal.id`, `Principal.label`, action, table, row key and the comma-separated changed column
  names. Values are never logged. A failed log insert rolls the change back on SQLite and
  PostgreSQL.

## Change log screens

Both screens are read-only and run after `Identity` and `Policy`. Both require `Read` and
`allows_log` for the table; a missing identity redirects to login, either denial is `403`, and
either decision failure or row-scope failure is `503`. The detail screen shows a `History` link only
when the log is enabled, `allows_log` allows the table, and either the caller has no row condition
or the model key has a supported key type; the menu shows a `Change log` link when at least one
readable table allows it. After the gate authorizes selected tables, it checks the
later menu decisions against them before opening row scopes or validating the remaining query, and
the screen filters the table selector through the same menu set, so a revoked permission answers
`403` even with invalid filter input.

- `/~matron/log` lists entries from registered models where both `Read` and `allows_log` allow the
  table; when none remains it answers `403`. A `table` filter naming a registered denied table is
  `403`; an unregistered table is asked to `Policy` (Read, `allows_log` and its row scope), where
  a denial is `403`, a failure (including a scope failure) is `503`, and all allowed then answer
  `404`. Filter parsing runs after the
  table-permission loop, the table selector is resolved and authorized before the remaining
  filters, and selected row scopes are opened before the remaining filters are validated, so a
  policy failure, a scope failure, a denied table or an unknown table keeps its `503`/`403`/`404`
  answer instead of a `400` (except request-target bytes rejected by the `http` layer before
  Matron runs). `actor_id` matches the logged actor ID exactly and no list of people is shown.
  `action` accepts `create`, `update`, `delete` or `action:<name>`; an empty filter is ignored,
  a remaining filter such as `actor_id` containing a NUL byte, malformed action syntax and
  malformed or zero pages are `400`, while a NUL table selector follows the table-selector Policy
  path (`403`/`503`/`404`), and a well-formed `action:<name>` for a custom action name without
  entries returns no matches. The table selector shows only
  tables still allowed by the menu recheck.
- `/~matron/{table}/history?id=...` resolves the row under its Read scope. A row outside the scope
  or missing is `404`, except that a principal with no row condition sees a deleted row when the log
  has records for its key. A model key matching multiple rows is treated as an existing ambiguous
  row and continues to the log query (which hides it on a catalog key mismatch) instead of failing
  with `500`; its history breadcrumb shows the key without a detail link. An existing unique row
  shows its stored key even when the log is empty.
- Order is `at DESC` followed by `actor_id`, `actor_label`, `action`, `table_name`, `row_key` and
  `columns` ascending, so equal timestamps have a fixed order on both databases. Times are rendered
  in UTC with `std.time.format_rfc3339`. Changed column values are never shown; actor IDs and
  labels and row keys are displayed. Changed column names are shown only
  when registered in the model's `list`, `search` or `form`, matched exactly on PostgreSQL and
  ASCII case-insensitively on SQLite, and the registered spelling is printed; any other name is
  collapsed to `other columns`.
- Pages use `DEFAULT_PAGE_SIZE` (20), malformed or zero pages are `400`, and pages past the end are
  `404`; a page whose offset would not fit `i64` answers `404` before any multiplication. On
  PostgreSQL the total and page rows come from one statement with a count CTE and a page subquery
  guarded by that count, so they share one snapshot without a session isolation command and an
  out-of-range page skips the page scan. On SQLite the count and page rows run as separate
  statements inside one read-only transaction with the same table and scope filters. Totals, page
  counts and rows never include hidden records, and an out-of-range page answers `404` before
  executing any page query or offset.
- Whenever a writable model (one with form fields or actions) declares a primary key, the database
  catalog must show that it is the table's whole single-column primary key; PostgreSQL resolves
  the table through `search_path`. A missing, composite or mismatched catalog key hides that
  writable table's log records for every viewer, because Matron logs creates, updates and actions
  under the model key but deletes under the catalog key. A listed read-only table (no form fields
  and no actions) still uses the key check because cascade and `SET NULL` writes can log its rows;
  a read-only model whose table is absent from the catalog, such as a SQL view, is not hidden or
  announced; its scoped key CTE selects `DISTINCT` keys and SQLite filters with an `IN` key set,
  so a non-unique view key cannot multiply log rows. A shared `search_path` table resolves on
  PostgreSQL. The site-wide screen
  says "Some tables' changes cannot be shown." and history says "Some changes are hidden for this
  key." when the check hides a table.
- For a table with a row condition, a `Read` access adds a non-correlated app-table CTE
  `CAST(pk AS TEXT)` for variable-length text and integer primary keys (other key types, including
  fixed-length characters and floating point, hide their records from scoped principals). On
  SQLite the CTE also requires the expected `text` or `integer` storage class, so a BLOB key
  cannot match a text key with the same bytes. Generated CTE names avoid registered table names.
  The scope is combined with the latest logged `delete` timestamp per table and row key from a
  grouped derived table; only entries strictly after that delete are visible. Because the key CTE
  cannot correlate to the outer audit query and evaluates the scope in an inner subquery without
  output aliases, a missing app column fails the query instead of binding to an audit column or
  the CTE's `row_key` alias. Row history also adds the typed key predicate inside the key CTE and
  restricts the latest-delete lookup to that table and key. The derived table is joined only when
  at least one scope has a row condition. A table without a row condition skips the CTE cast and
  delete-cutoff checks, and when its catalog key matches keeps deleted rows and earlier records
  of a reused key. PostgreSQL evaluates the key CTE for both the count CTE and the page
  subquery of one statement; SQLite evaluates it in each of its count and page statements. On
  PostgreSQL the query left-joins each key CTE so a scoped key set uses a hash join instead of an
  `IN` subquery under an `OR`, while SQLite's indexed site-wide page checks the key once inside
  its derived table and the outer query keeps only the delete cutoff. A deleted row's history shows its key without a link to the
  missing detail row.
- When no model has a form or action, the log table may not exist: both routes still run `Policy`
  (Read, `allows_log` and row scopes), answer a decision failure `503`, a denial `403`, and an
  allowed request `404`; both links are omitted and no log query runs. The `table` filter is resolved
  and authorized even when no registered table is currently allowed.

Limitations of the change log screens:

- A scoped table query scans the app table's key CTE for both the count and page parts
  (PostgreSQL in both CTEs of one statement; SQLite in its count and page statements, with the
  indexed page query reading it once inside its derived table), which can be slow on a large
  table.
- A row moved from another scope still shows records from before it moved, because its key is now in
  the current scope.
- A row deleted outside Matron leaves no `delete` log entry, and a custom action handler that
  deletes another row logs only its target as `action:<name>` with no `delete` entry for the other
  row, so key reuse cannot be told apart and older records stay visible to a scoped principal.
- Ordering and key reuse depend on the server clock; equal timestamps are ordered by the secondary
  columns, and a delete with the same timestamp as a change hides that change for scoped readers.
- The optional timestamp index serves the site-wide page query's `at DESC` order when present and
  no row key filter is set (SQLite forces it with `INDEXED BY` only then and only when
  `sqlite_master` records a non-partial index on `matron_change_log`; PostgreSQL can choose it).
  Single-row history leaves index choice to the planner, but Matron creates no `(table_name,
  row_key)` index, so history can scan the log unless the app adds one. The count still reads all
  matching entries, and ties at the same timestamp still need a sort over the remaining columns.
  A large log can remain expensive for counts, tie-heavy timestamps or filters that skip most
  rows.

## Relations, choices and delete impact

### Enum choices

`matron.choices(c, items)` registers choices for a non-optional column and
`matron.optional_choices(c, items)` for `Option<T>`; `matron.choice(value, label)` describes one
value. The column and the choice values share the same Rust-like generic type `T`, so a wrong
column is an `unknown_field` compile error and a wrong value type is `type_mismatch`. An app custom
enum works when it implements `sql.ToVal` and `sql.FromVal`, as it must for `sql.Table`. Choice
keys are the `ToVal` scalar encoded as text; duplicate or empty keys and empty choice lists refuse
startup naming the column. Empty-string stored values use an internal option key so they stay
distinct from `NULL`. A submitted value not in the list is `400`; a value already stored
outside the list is rendered as an extra selected option and preserved exactly when another field
changes. The empty option of an optional select stores `NULL`. Form columns ending in
`__matron_empty` are reserved; foreign-key protocol names ending in `__matron_q` and
`__matron_search` are reserved too.

The design check compiled a custom `Status` enum with `sql.ToVal`/`sql.FromVal` in `sql.Table` and
`matron.choices`, and an `Option<i64>` foreign-key column against a non-optional `i64` target key.
Both wrong-type cases are refused in `refusals/choices_type_mismatch.blood`,
`refusals/foreign_key_type_mismatch.blood` and the misspelt-column cases in
`refusals/choices_column_typo.blood` and `refusals/foreign_key_column_typo.blood`.

### Foreign-key selection

`matron.foreign_key(c, target_key, target_label)` registers a required foreign key and
`matron.optional_foreign_key(c, target_key, target_label)` a nullable one whose target key is
non-optional. The child and target key column types must match; the target key and label must come
from the same table, which is checked at startup. Every target query asks `Policy.Read` on the
target table by name (whether or not the target is a registered model). Denial renders no target
names or rows and rejects a changed non-null key with `403`; an unchanged stored value and clearing
a nullable key remain possible. Before writing, a non-null key is parsed with the target key
column's scalar type (stored at registration) and looked up with a typed parameter, so SQLite and
PostgreSQL agree on numeric and float keys; the stored typed key value is used, a missing key is
`400`, and the database stays unchanged. An unchanged stored key whose target row is missing is
kept on unrelated edits, like an enum value outside its list.

A target with at most `FK_DIRECT_LIMIT` (50) rows renders a direct select. More rows render a
search input and submit button inside the same form; submitting it re-renders the form with the
raw entered values, the search term and up to `FK_SEARCH_LIMIT` (50) matches, without writing.
The current value stays selected even when it is outside the search results, including an empty
text key (encoded with an escaped internal key so it cannot collide with `NULL`), and target labels
are escaped through the official `html` package (`html.Buffer`, because interpolating an `Html`
fragment inside `<select>` is refused). All related-row reads for both choices and delete impact
live in `src/relations/`, and each reads through an `Access` that holds the row scope.

### Foreign-key labels

A foreign key registered in `form` with `matron.foreign_key` or
`matron.optional_foreign_key` automatically applies to the same column when it is shown in `list`.
A model without a form can register the same `FormField` values in
`ModelOptions.relations: Vec<FormField> = []`; the existing typed registration reuses its
compile-time column and key type checks, and `relations` alone does not make a model writable
(empty `form` still keeps create/edit/delete routes at `403`). Startup refuses a relation that is
not a foreign key, belongs to another table, names a missing column, repeats a column, or
duplicates a `form` column, naming the column.

Only visible list columns and detail columns with the default renderer and a registered foreign
key are processed. A custom `matron.cell` keeps precedence. `NULL` stays `NULL` without a link. On
the list, a primary-key column that is also a foreign key keeps its existing self-detail link and
raw key, so links never nest. List sorting and search keep using the raw column values, and delete
previews and action confirmation screens keep their previous raw rendering.

Before any application row is read, the screen authorizes `Policy.Read` on every visible target
table and opens its `Read` row scope through `matron.internal.access`. On SQLite all registered
models whose table name matches case-insensitively are considered first, even when the requested
spelling matches one exactly; multiple different registered spellings are ambiguous and skip the
lookup. When the resolved registered spelling differs from the declared spelling, `Policy` is asked
about both spellings; both decisions must allow `Read` and their row scopes are intersected. For an
unregistered SQLite target, the declared spelling is authorized first; only after that succeeds
does Matron read `sqlite_master` for the canonical main-schema table or view name, and if the name
differs it asks `Policy` again for the canonical name, again requiring both decisions and
intersecting the scopes. The target query uses the explicit `main` schema qualifier, so a temporary
relation with the same name cannot shadow the checked table; a missing main relation still queries
the missing main name and fails instead of reading a temporary relation. A canonical or declared
denial stays raw, a policy failure answers `503`, and a catalog or query failure answers `500`;
nothing is read before the first policy decision. PostgreSQL keeps exact table names. A denied target
is never queried and stays as a raw key with no link. Foreign-key choices and write validation use
the same target authorization helper, so they also ask `Policy` about both spellings.

Each visible foreign-key column and page (or detail row) is read in one query, split into further
key chunks only when the target scope's bindings plus the repeated page-key values leave no room
for all page keys in one statement. Without a target row scope, SQLite puts the page's distinct
stored keys and ordinals in a `VALUES` CTE and uses indexed scalar lookups on the target table for
the label, the registered model primary key when one exists, a second-row duplicate probe and a
duplicate probe for that primary key, each capped with `LIMIT 1`/`LIMIT 1 OFFSET 1`. PostgreSQL
instead compares every key parameter directly with the target key column in a single `UNION ALL`
statement of the same capped lookups, because a PostgreSQL `VALUES` or CTE parameter column has a
fixed text type while direct comparison lets the live key column type infer the parameter type for
`NUMERIC`, UUID, enum and temporal keys. With a target row scope, one CTE reads the target rows
that satisfy the scope and match a page key with direct parameter comparisons or share a primary
key with a page-key row (the nested key-only lookup that finds those primary keys repeats only the
direct key comparisons, not the scope). Window counts over that CTE give the number of rows per
page key and per matched primary key; the outer query filters to the page keys and maps each row to
its input key ordinal with direct equality comparisons, returning its label, primary key and
duplicate flags. SQLite joins the scoped CTE to a derived page-key table by key equality so every
input ordinal gets a result even when stored keys compare equal under a collation such as `NOCASE`;
PostgreSQL unions one direct key comparison per input key so every ordinal also gets a result for
collated equality and `NaN`. The scope predicate is therefore evaluated once per statement, regardless of how
many parameters, tokens or subqueries it contains (subject to the engine's own query budget), and
it never sees generated query aliases or a table shadowed by a CTE: SQLite CTE names start with the
reserved `sqlite_` prefix and PostgreSQL CTE names carry a fresh 128-bit random suffix. The scoped
query has no key CTE column that a policy predicate could bind.

Duplicate target rows for one key show the raw key without a link, and a key with no matched row
stays raw. The target key need not be its primary key; links use `detail_url` with the target
primary key text only when the target table is a registered model, its detail screen can parse that
primary key, the parsed route key matches the stored key without precision loss (integer-shaped
`NUMERIC` keys inside `i64` parse as exact integers, out-of-range values keep the existing float
parse for detail routes, and links require a round-trip match), and that model key matches
exactly one target row inside the target `Read` scope (SQLite integer storage for a `BOOLEAN`
primary key matches the parsed boolean route key); otherwise the label has no link. Source cells
map back to displays by their input key ordinal, so exact SQLite `f32` doubles, PostgreSQL `REAL`
(including `NaN`) and collated text such as SQLite `NOCASE` keep the rows the database matched. A
key with no matched row or a value that cannot be paired stays as the raw key.

The probe bound depends on database indexes: the target key column should be indexed (as a unique
or primary key normally is), and link uniqueness also probes the target primary key. An unindexed
key or primary-key column makes each probe scan the target table; the scoped path reads matching
page-key and matched-primary-key rows once, so it does not materialize the whole target scope, but
many duplicate rows for one page key are still scanned and counted in that one pass. A scope
predicate that filters out most rows sharing an index key can still make the database walk that
index's entries, because Matron adds no index on app scope predicates.

A target label that is `NULL`, an empty string or binary keeps the visible row but falls back to
the raw key text, and keeps the link when one is available. Denied targets, targets outside the
scope and missing targets all render exactly the same raw key without a link. Labels are escaped
through `html"..."`.

### Delete impact and execution

The delete preview reads the actual catalog, not registration metadata. SQLite loads
`sqlite_master` (ordinary tables; virtual tables cannot declare foreign keys and are skipped),
`PRAGMA table_xinfo` (including generated columns) and `PRAGMA foreign_key_list`;
PostgreSQL loads table columns with default expressions and collations from `pg_collation`,
primary keys and `pg_constraint` foreign
keys with `unnest(conkey, confkey) WITH ORDINALITY`, `confdeltype`/`confupdtype`/`confmatchtype`,
`confdelsetcols` (column-list `SET NULL`/`SET DEFAULT`), `pg_attribute`, `pg_class` and namespace
names. Constraints whose child or parent is outside the current schema are recorded as unresolved
facts: a child outside the schema referencing a current parent blocks that parent's delete, while a
current child referencing an external parent does not silently attach to a same-named local table.
SQLite FK names and model table names are matched case-insensitively; PostgreSQL catalog names
match exactly so two tables differing only by case are never merged. Each catalog table is mapped
to its registered model name for policy, logs, revisions and preview rendering. Catalog identifiers
are quoted as identifiers; request text is never used as a table name. Partition-inherited
constraints on the child side (a derived row whose `conrelid` differs from its parent constraint)
are skipped; referenced-side clones are kept only when their referenced partition is in the current
schema, so a delete through a local partition model still sees cascade effects without a
cross-schema clone blocking unrelated deletes. The design check confirmed on SQLite
3.50 (through the pinned driver) and PostgreSQL 17 that both catalog shapes work; on SQLite
`SELECT ... FROM pragma_foreign_key_list(...)` fails, so PRAGMA queries are used.

Impact is computed as a closure from the deleted row over every foreign key where the current
table is the parent. Child rows are matched with a join from the child FK columns to the parent key
columns restricted by the parent row's primary key, so each database's own collation and affinity
rules decide which rows are related. The impact closure proceeds: `CASCADE` adds child rows to the delete set recursively, `SET NULL`/`SET
DEFAULT` add rows to the update set, and `NO ACTION`/`RESTRICT` add blocking rows. Composite keys,
multi-hop chains, cycles, self-references, non-primary unique targets and multiple foreign keys to
the same table are followed; rows already scheduled for delete are not updated or blocked twice, except `RESTRICT` children,
which remain blocking even when another path would delete them because database action order can
reject the delete. Each per-FK read takes `DELETE_IMPACT_LIMIT + 1` rows, so overlapping foreign
keys cannot hide enough new rows to pass the limit. A table without a primary key blocks only if
the FK actually matches rows. An unresolvable foreign key blocks only when its parent or updated
child can touch the current delete closure, so one unrelated unusual table does not block every
delete in the app. Composite primary-key log and revision keys length-prefix each component so
different key tuples cannot collide.
Any catalog entry that cannot be interpreted (missing table or column, unknown action or match
kind, an affected row in a table without a primary key) or an `ON UPDATE` action that would react
to a `SET NULL`/`SET DEFAULT` column change blocks the delete instead of being ignored. A
`SET NULL`/`SET DEFAULT` update to a child table with generated columns is left unresolved when
the child's Update scope has a condition, because the planned row cannot recompute generated
values without evaluating their expressions; an unscoped update is unaffected. An unresolved
foreign key with `ON UPDATE NO ACTION` or `RESTRICT` does not block parent edits; an unresolved
modifying or unknown action still does. A `SET
NULL` on a non-nullable column, a `SET DEFAULT` on a non-nullable column without a default, or a
`SET DEFAULT` whose evaluated default tuple violates a non-nullable column, fails `MATCH FULL`, or
points at no remaining parent row are blocking rows; a column-list `SET NULL` that would leave a
partial-NULL `MATCH FULL` tuple and changing a child primary-key column are also blocking. `SET NULL`/`SET DEFAULT` column lists restrict the changed columns to the listed columns,
and a column-list `SET DEFAULT` tuple keeps the current value of unlisted columns. Foreign-key
target keys of type `f32` are formatted with `f32` text so the form key matches the `f32` parser. At most
`DELETE_IMPACT_LIMIT` (100) deleted and updated rows may be affected, counting the target row;
blocking rows do not count toward this limit and are still shown as blockers, up to a separate cap
of 100 collected blockers with a note when more may exist. More than the affected-row limit is
refused with a reason and no partial preview or deletion. Each table group shows at most
`DELETE_PREVIEW_ROWS` (20) rows, with a note when more exist.

Before any related table rows are read, `Policy` is asked for the action that table needs
(`Delete` for cascades, `Update` for value changes, `Read` for blockers and display); a denied or
failing gate stops that read and fails closed. A denied action blocks deletion even if no matching
rows exist (including an indirect table with no rows yet), and the preview shows "There is related
data you cannot view." instead of "None.". Delete execution runs the same policy preflight for
every reachable related table before taking locks; only `CASCADE` edges extend the deletion
closure, `SET NULL`/`SET DEFAULT` children are updated once and `NO ACTION`/`RESTRICT` children are
checked once with `Read`. Preflight also asks `Update` for children referencing columns
that `SET NULL`/`SET DEFAULT` may change. All denials are collected and a policy failure takes
precedence over a denial. A denial returns the blocked preview without locking or deleting, and an
allowed delete locks the target, cascade-reachable tables, direct updated children and children
referencing updated columns (ON UPDATE reactions). The preview separates rows that will be deleted,
rows whose values will change and rows that block deletion. A registered model's rows are shown through its list columns when `Policy.Read` allows
the table; an unregistered table shows only its name and row count; a table without `Read` shows
only "There is related data you cannot view." and never its name or values. For every cascaded
delete table `Policy.Delete` is asked by table name, and for every `SET NULL`/`SET DEFAULT` table
`Policy.Update` is asked; an unregistered table is still asked by name. Any denied action blocks
deletion and hides the denied table's rows; a strategy failure is `503`. A blocking row removes
the delete button, and a direct post is refused (`409`, or `403` for related policy denial).

The delete form's signed version token, still 64 hex characters, binds the parent row version to a
SHA-256 fingerprint of the whole preview. GET and POST use the same token helper, falling back to
the model row query when the impact snapshot cannot map every model column (generated columns are
loaded through `table_xinfo` and column names compare case-insensitively for SQLite): affected table names, row keys, every column value, and
changed column lists. `GET` computes it in one read-only transaction. `POST` opens one write
transaction, loads the catalog, preflights policy for every reachable related table (a denial
returns the blocked preview without locking or deleting), locks the target and every table the
allowed action can modify (`LOCK TABLE ... IN EXCLUSIVE MODE` in sorted order on PostgreSQL;
SQLite's immediate write transaction already serializes writers), recomputes the impact and
policies, and compares the fresh token. A different parent row or related row returns `409` with the fresh preview; a new or
removed child changes the token or blocking state. On success it inserts one change-log row per
cascaded delete (`action = delete`, `columns = ""`) and per changed row (`action = update`,
`columns` naming the changed foreign-key columns, never values), bumps every affected row's
revision, deletes the parent, verifies every planned cascade/update actually happened, and rolls
everything back if any log insert, revision bump, delete or verification fails (or affects the
wrong number of rows). Cascaded-delete verification probes by primary key with no row scope,
because it only checks row absence and a surviving trigger-modified row must not look deleted by
leaving the caller's scope. Database triggers and checks outside the catalog are not part of the
preview; a trigger that changes rows outside the planned impact is not logged by Matron.

No new Matron table or migration was added; `matron.migrations(start_version)` still returns four
migrations, so phase 2 apps keep their migration numbers. Phase 2 apps using the built-in
`Policy.ReadOnly`/`Policy.Full` and no choices or foreign keys keep compiling and running
unchanged. An app with its own non-wrapping `Policy` layer must add explicit `scope`, `scope_for`,
`validate` and `roles_required` methods returning `.None`, `.None`, `.None` and `false` when it
needs the previous unrestricted behavior; a wrapping `Policy` layer must end with `..` (or
implement those methods itself), and omitting them is a compile error instead of a row-scope
bypass.

## Query paths on app tables

Every query that reads or writes an application table is listed here. Each takes an `Access`
([Permission before rows](#permission-before-rows)); a new path must be added to this table.

| Path | Entry point | App-table query | Function in `matron.internal.rows` |
| --- | --- | --- | --- |
| List | `screen_list` | Count rows with optional search | `count_rows` |
| List | `screen_list` | One page with optional search, validated sort terms and the same-snapshot SQLite BLOB check | `list_rows` |
| List | `screen_list` | Zero-row `ACCESS SHARE` read before the PostgreSQL catalog type check | `list_rows` |
| Detail | `screen_detail` | One row by primary key | `detail_row` |
| Version read (edit GET/POST) | `screen_edit_get`, `screen_edit_post` | One row by primary key plus its revision | `detail_row_revision` |
| Update | `screen_edit_post` | Lock and read the old row, update columns, verify the stored key, bump revision and log | `write_update` |
| Create | `screen_new_post` | Insert with `RETURNING`, verify the stored key, bump revision and log | `write_create` |
| Delete (single row) | tests only; screens use delete execution | Lock and read, delete, verify, bump revision and log | `write_delete` |
| Foreign-key choices (direct list) | `target_rows` | Target key and label rows with optional search | `fk_target_rows` |
| Foreign-key choices (current label) | `target_lookup_value` / `target_lookup_text` | One target row by typed key (and `f32` widened retry) | `fk_target_lookup_value` |
| Foreign-key validation | `validate_fk_value` via `target_lookup_value` / `target_lookup_text` | One target row by typed key | `fk_target_lookup_value` |
| Foreign-key labels | `screen_list`, `screen_detail` | One statement with capped correlated probes per page key, or one scoped CTE with window duplicate counts, under the target `Read` scope | `fk_label_rows` |
| Delete impact (root) | `impact_load_root` | Root row by primary key inside the transaction | `tx_select_where` |
| Delete impact (related rows) | `fk_children` | Child rows joined to the parent row for cascade, update and blocking edges | `tx_select_fk_children` |
| Delete impact (SET DEFAULT check) | `check_default` | Remaining parent row matching the default tuple | `tx_select_where` |
| Delete impact (planned child scope) | `row_matches_scope_planned` | Synthetic final child row evaluated against its update scope | `tx_row_matches_scope` |
| Delete token fallback | `delete_token_for_impact` | Root row when the impact snapshot cannot map model columns | `tx_select_where` |
| Delete execution | `delete_impact_run` | Delete the root row by primary key | `tx_delete_where` |
| Delete verification (cascaded rows) | `verify_deleted` | Confirm that rows are gone, without the row condition | `tx_row_exists` |
| Delete verification (updated rows) | `verify_updated` | Confirm that the planned columns changed | `tx_select_where` |
| Detail action buttons | `detail_pk_in_action_scope` | Test one row against the Update/Delete scope before rendering a button | `detail_row` |
| Custom action confirmation | `screen_action_get` | One row and its revision under the Update scope | `detail_row_revision` |
| Custom action execution | `screen_action_post` | Lock/read target under Update scope, verify existence/scope after handler | `action_transaction` |
| Recent changes | `screen_log` | Per-table scoped `CAST(pk AS TEXT)` subquery inside the change log query | `log_page` |
| Row history | `screen_history` | One row's primary key under the Read scope | `detail_row` |
| Row history | `screen_history` | Existence of one ambiguous key under the Read scope | `any_row_by_key` |
| Row history | `screen_history` | Per-table scoped `CAST(pk AS TEXT)` subquery inside the change log query | `log_page` |

Schema and catalog reads (`table_exists`, `table_has_columns` and the catalog loaders in
`src/official/catalog*.blood`) read metadata, not application rows. `matron_*` tables are Matron internals
and are not subject to row scope, except that `rows_log.blood` reads `matron_change_log` while also
querying an app-table scope subquery, so its queries live in `matron.internal.rows`.

The condition of an `Access` combines `Policy.scope(who, table)`, `Policy.scope_for(who, Read,
table)` and the action-specific `scope_for` by AND. `None` allows every row, an empty or
invalid `Query` and an `AuthError` answer `503` before any query (delete preview and execution
resolve the root scope before opening a transaction or reading the catalog). Rows outside the
scope are indistinguishable from missing rows (`404`, hidden counts and pages, filtered
foreign-key choices); a list `q` with no registered search columns is ignored instead of forming
invalid SQL. Create and update verify the resulting row inside their transaction and roll back
with `403` when it falls outside the scope. An update that changes a column referenced by an
`ON UPDATE CASCADE`, `SET NULL` or `SET DEFAULT` foreign key (including a generated column or a
SQLite column whose catalog case differs) is refused with `403` and rolled back rather than
changing related rows without their own checks and audit entries. Related rows in delete impact
are read with the `Access` for the action on the child table, joined to the already-authorized
parent row; an out-of-scope related row blocks the delete and shows only "There is related data
you cannot view." without fetching or naming the row. `SET NULL`/`SET DEFAULT` previews merge all
planned changes per child and evaluate the final row against the child's update scope: unchanged
columns come from the real table row, changed SQLite columns are converted with SQLite's column
affinity rules (TEXT affinity uses `CAST(? AS TEXT)`, and parsed column collations are appended
from a comment/quote-aware scan of `sqlite_master.sql`), changed PostgreSQL columns use typed
casts plus the catalog column collation (quoted as an identifier, including names with `-` or
`.`), and the derived row is aliased with the real table name.
The preview blocks when that result would leave scope. SQLite affinity follows `INT`, `TEXT`,
`BLOB`/none, `REAL` and `NUMERIC` rules, including `NUMERIC` conversion for non-standard declared
types such as `UUID` or `DATE`, integers stored from text defaults and exact-integer REAL values.
A child table with generated columns is left unresolved for these updates when its Update scope
has a condition instead of assuming the original generated values remain.

## Custom actions

`matron.action(column, name, label)` registers one action on a model's primary key table; a
misspelt or foreign table name string or misspelt column does not compile, and startup also checks
that the column is the primary key, names are unique ASCII `[A-Za-z0-9_-]`, and the model has a key.
The detail screen shows a link only when `Policy.allows(who, Update, table)` and
`Policy.allows_action(who, name, table)` both allow it; unknown actions are `404` after policy,
denied actions are `403`. The confirmation `GET` uses the common
layout and page menu, shows the row using the list columns, a CSRF token and row version. The
`POST` checks CSRF before reading other fields, then runs one Matron transaction: schema/scope row
lookup with `FOR UPDATE` on PostgreSQL, version check (`409` on change), `Actions.run` on the row
key, a post-handler check that the target row still exists and remains inside the Update scope,
revision bump, and change-log insert with action `action:<name>` and empty columns. `Actions` is a
service whose default layer refuses; an app supplies a wrapping layer
(`needs { sql.Db, matron.Actions }`, `..`) that receives `mut tx: sql.Tx` and performs its writes
there. Any handler error rolls back the whole transaction and returns `400`; a handler that deletes
or rekeys its target row is rolled back with `400`; a handler that moves the row outside the Update
scope is rolled back with `403`; a failed log or database statement returns `500` and rolls back.
Action handlers are trusted application code: Matron checks the action permission, CSRF, version
and the target row's Update scope before and after the handler, but it cannot rewrite arbitrary
SQL inside `Actions.run`. Any other rows or tables a handler reads or writes are outside Matron's
row-scope enforcement unless the handler applies `Policy.scope` and `Policy.allows` itself.
Custom actions require `Policy.allows(who, Update, table)`, the Update row scope (which already
includes the Read scope) and `allows_action`; under `Policy.ByRole` this also requires an Update
rule granting the row (and an Update rule in `ByRole` also allows edit forms where the model has a
form), so `allows_action` alone does not open an action without Update permission and scope. Models with actions require the CSRF key and
change-log/version tables at startup even without form columns.
`Policy.Full` allows actions and `Policy.ReadOnly`/the default deny them.

## Custom pages

`matron.page(name, label)` registers a page from `Site.pages()`; names must be unique ASCII
`[A-Za-z0-9_-]` and are validated at startup. The route is GET-only at
`/~matron/page/{page}/show`. `Policy.allows_page(who, page)` defaults to deny (Full allows,
ReadOnly denies); denied direct requests are `403` before the page lookup, policy failure is `503`,
and an allowed unknown page is `404`. `Pages.render(page, who, mut tx: ReadOnlyTx)` runs in a Matron
read-only transaction and returns `html.Html`; the default layer has no content, and apps wrap it
with a layer (`needs { sql.Db, matron.Pages }`, `..`) to query with `tx`. `ReadOnlyTx` exposes only
`query_as`, `query_one`, `query_opt`, `scalar` and `scalar_opt`, and each rejects SQL whose first
keyword is not `SELECT` before execution. PostgreSQL also runs the transaction `READ ONLY`; the
wrapper is what prevents writes through the supplied handle on SQLite, whose driver starts a
`ReadOnly` transaction as `BEGIN DEFERRED`. An app that injects `sql.Db` directly remains
responsible for not writing outside the supplied handle. Page renderers are trusted application
code too: Matron enforces `Policy.allows_page` and a read-only handle, but does not rewrite the
page's SQL to add `Policy.scope`; a page that reads rows must apply `Policy.scope` itself for the
tables and principal it queries. Matron wraps the returned fragment in
`page_shell` with the theme, the top banner, a heading with the label of the page, security headers
and a menu containing only tables and pages allowed for the principal; the menu also appears on
list, detail, start, form, delete and action confirmation screens. Writes belong in custom actions, not pages.

## Proxy authentication

`Identity.ProxyHeader(ProxyConfig)` authenticates a signed JWT from one request header (default
`x-matron-proxy-token`, configurable). The app chooses the algorithm (`ProxyAlgorithm.Hs256` or
`.Ed25519`), key, issuer, audience, header and clock leeway (`PROXY_LEEWAY_SECS = 60`); the token's
`alg` header is checked against the configured algorithm and never selects the verifier. Only
HMAC-SHA256 (`HS256`) and Ed25519 (`EdDSA`) are supported because official verification provides
only those; RS256 and ES256 tokens are rejected. Tokens are three base64url-no-padding segments;
the signature covers the exact header and payload segments. Claims require `iss` equal to config,
`aud` equal as a string or member of an array, `exp` and optional `nbf` within leeway, and non-empty
`sub` (optional `name` becomes the label, otherwise `sub`). An optional `roles` claim is an array
of non-empty strings of at most 128 bytes and becomes `Principal.roles`; a missing claim gives no
roles and a wrongly typed claim rejects the token, so `Identity.ProxyHeader` works with
`Policy.ByRole` without a wrapper. A missing header is no identity (`None`, redirect to login); a
malformed, duplicated (checked on the raw request head because `http.Request.header` returns one
value), wrong-key, wrong-alg, expired, not-yet-valid, wrong issuer, wrong audience or wrong roles
token raises `AuthError` (`503`) and never echoes the token or key. Startup validates the
configuration, including an HMAC key of at least 32 bytes and a 64-hex-character Ed25519 public
key.

## Matron tables and session accounts

- Apps create Matron tables explicitly with `matron.migrations(start_version)`, passing the next
  free version in the app's own migration sequence. Matron returns four migrations starting at
  `start_version` (`matron_admin_accounts`, `matron_admin_sessions`, `matron_change_log`,
  `matron_row_versions`); the app owns the numbers, so `sql.migrate` never sees a pending Matron
  version below an already applied app migration. Matron never creates tables at request time.
  `matron_change_log` has no primary key. `matron.log_index_migration(version)` optionally creates
  one index on `at DESC` over existing rows with no required startup check; it indexes only the
  fixed-width timestamp so long logged text never exceeds PostgreSQL's B-tree entry limit.
  `matron.migrations` itself stays at four.
  Missing required tables or columns fail app startup with a `http.RouteConflict.InvalidPattern`
  reason naming the table (and startup also verifies the single-column username
  `ON DELETE CASCADE ON UPDATE CASCADE` account foreign key on `matron_admin_roles`; PostgreSQL
  table lookup uses `to_regclass` through the same `search_path` as role queries, while SQLite
  table lookup compares names case-insensitively and checks one-row FK groups). Apps combining `Identity.Session` and `Policy.ByRole` also run the
  separate `matron.role_migrations(start_version)` for `matron_admin_roles`; apps also run
  `matron.role_fk_migration(version)` with a free version from their own sequence (new apps and
  upgrades): it rebuilds the table with a foreign key to `matron_admin_accounts(username)`
  (`ON DELETE CASCADE ON UPDATE CASCADE`) while preserving grants that belong to existing
  accounts. That table is required only for that combination, so session-only and phase 1-3 apps
  keep their migration numbers and schema. `matron_admin_roles` stores one row per
  `(username, role)` pair; deleting an account removes its roles so a replacement with the same
  username inherits nothing, and `create_admin_account` also deletes any leftover role rows for
  that username in its creation transaction so an external delete with SQLite foreign keys off
  cannot pass grants to the replacement. `assign_admin_role` requires an existing
  account, locks it on PostgreSQL and upserts idempotently; `revoke_admin_role` removes one pair.
  Sessions load roles on every `identify` through the session lookup (skipping the query only when
  the catalog confirms the table is absent; catalog errors propagate as `503`), so a revocation or
  assignment applies on the next request without touching the session row; login also loads roles
  for the pre-session policy check.
- `matron_admin_accounts` stores `username` (primary key), `label`, random `password_salt` and
  `password_hash` (Argon2id, 19 MiB, two iterations, one lane, 32-byte output). `password_hash`
  is compared with `std.crypto.ct_eq`.
- `matron_admin_sessions` stores one row per username (`username` primary key, `token_hash`
  unique) with a SHA-256 hash of the random 32-byte session token, label, expiry and the account
  password hash (`credential_hash`). Session lookup joins the current admin account and requires
  the same password hash, so deleting an account, changing its password hash, or
  `revoke_admin_sessions(username)` invalidates its sessions. Login issues a new token and
  replaces the username's row with one atomic upsert, and sets `matron_session` as `HttpOnly`,
  `SameSite=Lax`, `Path=/`, with `Secure` unless `Site.session_cookie_secure()` returns false for
  explicit local HTTP development. Sessions live 12 hours; logout deletes the row and clears the
  cookie; expiry is checked on lookup. Logout redirects to the effective login target, including
  a custom `Site.login_url()`.
- Both the login GET and POST call `Identity.identify(req)` first, so a wrapping `Identity` layer
  that fails closed (`AuthError`) for outside requests also blocks the login screen and credential
  checks. A wrapper that returns `None` means only "no identity" and does not restrict login.
- Login failures for a missing account and a wrong password do the same Argon2id work and return
  the same `401` page. Failed-attempt counters exist only for existing account names, so
  made-up usernames never enter or fill the bounded map; attempts are reserved before hashing and
  limited per existing username to five inside a 15-minute window per process. Expired entries
  are purged; when the map is full of live entries, another existing username is refused until
  entries expire instead of evicting a blocked account. Five failures for a known username can
  lock that account out for the rest of the window, and missing usernames still run the dummy
  Argon2id hash; per-client throttling and a concurrent-hash cap are phase 3+ work. Credential
  verification
  (`Identity.authenticate`) returns a `LoginGrant` with the verified credential hash and is
  separate from session creation (`Identity.open_session`); after verification, login allows
  when `Policy` allows `Read` on any registered model, any registered page via `allows_page`, or
  `Read` on `""` when no models are registered, and creates no session when every check denies
  (`403`) or a policy decision fails (`503`). The index allows the same alternative, so a
  pages-only principal reaches its page menu. Session creation locks the account row inside its transaction, checks that the current
  password hash still equals the grant's credential hash, and only then upserts the session, so a
  concurrent password change invalidates a login in progress. Logout asks the same policy
  decision before deleting the token. There is no web signup and no default account:
  `matron.create_admin_account(username, password)` is run from app code or a command and
  `matron.change_admin_password(username, password)` replaces a password and revokes all sessions
  in one transaction; existing in-process failed-login counters are not cleared until their
  window expires or the process restarts. Every counter and revision update is conditional on its previous value, so
  a lost write fails and rolls back instead of overwriting.
- Login and logout ask the same any-readable-model/any-allowed-page/session-scope `Policy` check
  before creating or deleting a session row. Apps keep their own `Site.csrf_key()`, and override
  `Site.session_cookie_secure()` only for an explicit localhost HTTP development setup. When
  `login_url` is absolute, form posts that would redirect to it (logout, expired session) answer
  with a same-origin page linking to the login so CSP `form-action 'self'` does not block them.

## Public app surface

- `Site`: `models() -> Vec<Model>`, `pages() -> Vec<Page>`, `theme() -> Theme`, `login_url() -> str`,
  `csrf_key() -> str`, `session_cookie_secure() -> bool`, `max_form_bytes() -> u64`; only the
  needed methods are overridden.
- `ModelAction`, `action(column, name, label)`, `Actions` service/layer with `Actions.Default`,
  `ActionError`; `Policy.allows_action(who, action, table)` defaults to deny and `Policy.Full`
  allows it. `Page`, `page(name, label)`, `Pages` service/layer with `Pages.Default`;
  `Policy.allows_page(who, page)` defaults to deny and `Policy.Full` allows it.
  `ReadOnlyTx` with `query_as`, `query_one`, `query_opt`, `scalar`, `scalar_opt` are the page
  query surface.
- `Model`, `ModelOptions` (`list`, `search`, `form`, `relations`, `actions`, `page_size`, `order`), `Column`,
  `Column.sortable(allow)`, `Order`, `asc(c)`, `desc(c)`, `Align`, `col(c)`, `cell(c, f)`, `input(c)`,
  `widget(c, f)`, `FormField`, `DEFAULT_PAGE_SIZE`, `MAX_PAGE_SIZE`.
- `Choice<T>`, `choice(value, label)`, `choices(c, items)`, `optional_choices(c, items)`,
  `foreign_key(c, target_key, target_label)`, `optional_foreign_key(c, target_key, target_label)`,
  `FK_DIRECT_LIMIT`, `FK_SEARCH_LIMIT`, `DELETE_IMPACT_LIMIT`, `DELETE_PREVIEW_ROWS`.
- Cell functions and widget functions support `bool`, `i8`..`i64`, `u8`..`u64`, `f32`, `f64`,
  `str`, and each of those wrapped in `Option<T>`. Unsupported column types use default
  rendering only and cannot be registered as form fields or widgets.
- `Action` has `Read`, `Create`, `Update`, `Delete`. `Policy` requires `allows`, `scope`,
  action-specific `scope_for` (`None` allows every row / adds no condition), `validate` and
  `roles_required`; `allows_action`, `allows_page` and `allows_log` default to deny. `Policy.ReadOnly`
  allows `Read` only; `Policy.Full` allows every action and `allows_log`; `Policy.ByRole` leaves
  `allows_log` denied so an app wrapper enables it deliberately. A custom non-wrapping `Policy` implements all
  required methods; a wrapping `Policy` layer (`needs { Policy }`) must end with `..` so the
  required hooks delegate, and omitting a hook without forwarding fails compilation instead of
  silently allowing all rows. A wrapper around `Policy.Full` that narrows permissions must also
  override `allows_log`, because forwarding `..` otherwise keeps `Full`'s log allow.
  `Policy.ByRole(rules)` needs `sql.Db` and `Site`; it matches role-rule table names
  case-insensitively on SQLite only when the two spellings are not both registered model table
  names, and exactly on PostgreSQL; it takes typed rules built with
  `role_rule(role, column, actions)` or `role_rule_scoped(role, column, actions, condition)` where
  the condition comes from `role_eq`, `role_ne`, `role_lt`, `role_le`, `role_gt`, `role_ge`,
  `role_is_null`, `role_is_not_null`, `role_all` and `role_any`; a condition whose
  typed column belongs to another table is refused at startup. Missing or unknown roles allow
  nothing, multiple roles union actions and the row scopes of rules granting the requested action,
  and the table-wide scope, Read scope and action scope are combined by AND. Write routes require
  both Read and the write action, so a write rule must include Read or be combined with a role that
  grants Read. A wrapper can add another scope condition in `scope` with `sql.and_all`.
  `Principal` carries `roles: Vec<str> = []`. `Identity` has optional session operations with
  defaults that keep phase 1 strategies working: `authenticate`, `open_session`, `logout`,
  `session_enabled`, `required_tables`, `validate`.
- `Identity.Session`, `create_admin_account`, `change_admin_password`, `revoke_admin_sessions`,
  `assign_admin_role`, `revoke_admin_role`, `AccountError`,
  `LoginGrant { principal, credential }` and `SessionTicket { token, principal }` (public fields
  so app-written session strategies can return them), `migrations(start_version)`,
  `role_migrations(start_version)`, `role_fk_migration(version)`, `log_index_migration(version)`,
  `CHANGE_LOG_TABLE`, `ADMIN_ACCOUNTS_TABLE`,
  `ADMIN_SESSIONS_TABLE`, `ADMIN_ROLES_TABLE`, `ROW_VERSIONS_TABLE`,
  `CSRF_KEY_MIN_BYTES`, `CSRF_TOKEN_TTL_NS`, `MAX_FORM_BODY_BYTES`, `LOGIN_PATH`, `LOGOUT_PATH`,
  `SESSION_TTL_SECS`, `ARGON_MEM_KIB`, `ARGON_ITERATIONS`, `ARGON_PARALLELISM`,
  `LOGIN_MAX_ATTEMPTS`, `LOGIN_WINDOW_NS`.
- `ProxyConfig`, `ProxyAlgorithm` (`Hs256`, `Ed25519`), `Identity.ProxyHeader(config)`,
  `PROXY_HEADER`, `PROXY_LEEWAY_SECS`.
- `Theme`: `name`, `logo` (local URL starting with `/`), `accent` (hex CSS color, `#c52b30` by default) and
  `extra_css: Option<html.Css>`. Additional CSS uses the official safe `html.Css` builders;
  `raw_trusted` is not needed or used.
- `Views` areas: `top_banner()`, `above_list(table)`, `beside_detail(table)`. `matron.App` is a
  bundle containing the HTTP app layer, `Views.Default`, `Actions.Default` and `Pages.Default`;
  custom `Views`/`Actions`/`Pages` layers wrap them with their `needs` and `..` and are listed
  beside `matron.App` in `provide`.
- CSS variables for apps: `--matron-scheme`, `--matron-accent`, `--matron-bg`, `--matron-surface`, `--matron-fg`,
  `--matron-muted`, `--matron-border`, `--matron-radius`, `--matron-font` and
  `--matron-content-max`. Only area names and these variables are public; the internal HTML
  structure may change.
- The default theme (`src/screens/theme.blood`) has a light and a dark palette and follows the
  browser's setting. `--matron-scheme` set to the keyword `light` or `dark` fixes one of them. An app
  with its own `--matron-bg`, `--matron-surface`, `--matron-fg`, `--matron-muted` and
  `--matron-border` sets all five and fixes the scheme, because each has one value for both. The
  accent needs one value: the theme derives readable link and button text colours from it and
  ignores its transparency there.
- A table or column without a label is shown by its name with spaces for underscores and a capital
  first letter (`stock_alerts` becomes "Stock alerts"). Two registered tables, or two columns of
  one table, that would read the same keep their exact names, and the delete preview always shows the exact name too.
- Error pages use the default theme without the app's name, accent and extra CSS, because they must
  not depend on a service that may have failed.
- `Identity` and `Policy` are app-provided services; `Policy.ReadOnly` is built in. No default
  `Identity` or `Policy` provider exists. A wrapping `Identity` layer must end with `..` so
  `validate` and session hooks delegate; `Identity.ProxyHeader` also validates its key and header
  on every request so an omitted forwarding does not verify with an empty key. `matron.App` needs `sql.Db`, `std.sys.Clock` and
  `std.sys.Random` (usually provided together with `std.sys.Host`).

## Official calls

`src/official/` holds every call to `sql` and `http`, so a Blood update touches one folder:

| Files | Content |
| --- | --- |
| `sql.blood` | Transactions, table checks, value conversion |
| `catalog*.blood`, `sqlite_collation.blood` | Tables, columns and foreign keys from the database catalog |
| `accounts.blood`, `log.blood` | The `matron_*` tables: accounts, sessions, roles, change log, row revisions |
| `readonly.blood` | SELECT-only queries of custom pages |
| `rows*.blood` | Queries on app tables and the change log screens (`rows_log.blood`) |
| `http.blood` | Routes, bounded forms, query strings, responses, redirects, cookies and security headers |

## Design check

Done on 2026-12-29 with Blood 0.0.25, in a temporary package. The registration of the spec works, with one change: a cell function is given together with its column.

```blood
matron.model<User>(.{
    list: [
        matron.col(u.email).label("Email"),
        matron.cell(u.role, { role => html"<b>$role</b>" }).label("Role"),
    ],
    search: [matron.col(u.email)],
})
```

One generic function read the registered columns from SQLite in memory and from PostgreSQL 17, and a `<script>` in a custom cell came out escaped on both.

| Case | Result |
| --- | --- |
| Misspelt column, `u.emial` | Refused: `unknown_field` |
| Cell function that uses an `i64` column as text | Refused: `dot_call` |
| Cell function that returns a string | Refused: `type_mismatch` |
| No `Identity` or no `Policy` in `provide` | Refused: `missing_provider` |
| `matron.col(u.role).render({ role => ... })`, as first drafted | Refused: the type of `role` is unknown there |
| The same with a wrong type, `{ role: i64 => ... }` | **Compiles.** Hence `matron.cell` |
| A column of another table in `matron.model<User>` | **Compiles.** `sql.Col<T>` knows the table only as a value, so Matron checks it at start |

What follows for the implementation:

- Blood has no trait objects. Columns of different types fit into one list because a trait `Cell` puts each function into an enum with one variant per supported type. An app cannot add a variant, so a column type that Matron does not list has no cell function.
- A stored function cannot capture anything, so a cell function sees only its value, not the row or a setting.
- The result of a stored function that takes a `str` needs `.clone()` before it is returned.
- Phase 2 added the same design check for widgets: `matron.widget(column, { name, value => ... })`
  gives the stored function the column type and returns `html.Html`. A mismatched value type or
  return type is refused in `refusals/widget_type_mismatch.blood` and
  `refusals/widget_return_type.blood`.
- `sql.sqlite` and `sql.pg` are packages of their own. The app chooses one and approves its capabilities with `grants` in its `package.blood`; `blood pkg lock` prints the lines. Matron needs both for tests only; the example app uses both as workspace dependencies.

- Phase 3 added the choice and foreign-key registration checks above. The catalog query result:
  SQLite `PRAGMA table_info` and `PRAGMA foreign_key_list` return ordered rows and accept safely
  quoted catalog names; PostgreSQL `pg_constraint` joined with `pg_class`, `pg_attribute` and
  `unnest(conkey, confkey) WITH ORDINALITY` returns every foreign key with ordered child/parent
  columns and `confdeltype` codes `a` (no action), `r` (restrict), `c` (cascade), `n` (set null)
  and `d` (set default). The pinned `sql.sqlite` driver does not accept
  `SELECT ... FROM pragma_foreign_key_list(...)`, so Matron uses the PRAGMA statement form.
