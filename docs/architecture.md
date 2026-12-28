# Architecture

Matron is a library package and the workspace member `"."`. Its phase 1 read screens are
implemented in `src/`; the shop app in `examples/shop` is a separate workspace member. See
[spec.md](spec.md) for the product scope and [decisions.md](decisions.md) for choices made
along the way.

## Layout

| Path | Content |
| --- | --- |
| `workspace.blood` | Compiler version, members and approved transitive `grants` |
| `package.blood` | The package `matron`: dependencies, capabilities and `refusals/` |
| `src/` | The package, `namespace matron` |
| `src/official/` | Every call to the official `sql` and `http` packages |
| `examples/shop/` | The example app, its own workspace member |
| `examples/README.md` | How to run the example on SQLite and PostgreSQL, and the grant lines |
| `refusals/` | Code that must not compile, one promise per file |

A folder does not create a namespace in Blood; each file declares its own.

## Request flow

`Identity` → `Policy` → screen → `sql.Db`. The spec has the [flow and the
principles](spec.md#request-flow-and-security-principles), the [security
rule](../.agents/rules/security.md) the consequences for code.

- No identity: `302` redirect to `Site.login_url()` (default `/login`). Startup requires
  `login_url` to start with one `/` or be an absolute `http://`/`https://` URL. If the request
  already points at that login page on the same origin (path and, for absolute URLs, host and
  port match), Matron returns `401` instead of redirecting to itself; an app serves its login page
  outside Matron or wraps `http.App`.
- Identity or Policy fails to decide: `503`.
- Policy denies: `403`.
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
| `GET /` | Index of models allowed by Policy |
| `GET /{table}` | List with `q` search and `page` pagination |
| `GET /{table}/{id}` | Detail of one row by a path-safe primary key |
| `GET /{table}/row?id=...` | Detail for any key, including `%`, `/`, trailing dots or non-ASCII |

- Table names and column names come from registered models, never from the request. An unknown
  table is `404`; a column from another table stops startup with a `http.RouteConflict` naming the
  column.
- List values are rendered through `html"..."`; a custom cell is called with the decoded typed
  value and its returned `html.Html` is inserted. `NULL` is visible as `NULL`. A default
  primary-key cell links to detail; if the key is not listed or uses a custom cell, a final
  `Open` link column is added so links never nest inside custom markup.
- Detail shows only the columns registered in `list`, in that order, so unreferenced table
  columns are never exposed. A model with an empty `list` is refused at startup. A detail query
  that matches more than one row is an error (`500`), never a silent first row. `sql.Table`
  supports one primary key; composite database keys are not representable.
- Lists order by the primary key only, so hidden columns never affect order and only the key must
  be sortable. Tables without a unique key, and ties inside a composite key, have no tiebreaker
  and may change order between pages; Matron does not promise stable pagination for them.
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
  `pk_column()`; its list still renders, without detail links, and detail is `404`.

## Public app surface

- `Site`: `models() -> Vec<Model>`, `theme() -> Theme`, `login_url() -> str`; only the needed
  methods are overridden.
- `Model`, `ModelOptions`, `Column`, `Align`, `col(c)`, `cell(c, f)`, `DEFAULT_PAGE_SIZE`,
  `MAX_PAGE_SIZE`.
- Cell functions support `bool`, `i8`..`i64`, `u8`..`u64`, `f32`, `f64`, `str`, and each of those
  wrapped in `Option<T>`. Unsupported column types use default rendering only.
- `Theme`: `name`, `logo` (local URL starting with `/`), `accent` (hex CSS color) and
  `extra_css: Option<html.Css>`. Additional CSS uses the official safe `html.Css` builders;
  `raw_trusted` is not needed or used.
- `Views` areas: `top_banner()`, `above_list(table)`, `beside_detail(table)`. `matron.App` is a
  bundle containing the HTTP app layer and `Views.Default`; a custom layer wraps it with
  `needs { matron.Views }` and `..` and is listed beside `matron.App` in `provide`.
- CSS variables for apps: `--matron-accent`, `--matron-bg`, `--matron-surface`, `--matron-fg`,
  `--matron-muted`, `--matron-border`, `--matron-radius`, `--matron-font` and
  `--matron-content-max`. Only area names and these variables are public; the internal HTML
  structure may change.
- `Identity` and `Policy` are app-provided services; `Policy.ReadOnly` is built in. No default
  `Identity` or `Policy` provider exists. `matron.App` needs the `sql.Db` provided by the app.

## Official calls

`src/official/sql.blood` owns table metadata, bound list/count/detail queries and value
conversion; `src/official/http.blood` owns routes, query parsing, HTML responses, redirects and
security headers. The rest of `src/` uses those wrappers, so a Blood update touches one folder.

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
- `sql.sqlite` and `sql.pg` are packages of their own. The app chooses one and approves its capabilities with `grants` in its `package.blood`; `blood pkg lock` prints the lines. Matron needs both for tests only; the example app uses both as workspace dependencies.
