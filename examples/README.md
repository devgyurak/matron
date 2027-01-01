# Examples

## Shop

`examples/shop` is a small product catalogue admin. It is a workspace member of its own and
registers `products` (with a custom cell and custom price input widget), `warehouses`, `orders`,
`stock_alerts` and `tickets`. `orders` registers an app enum `ProductStatus` with `matron.choices`, a
required direct product foreign key with `matron.foreign_key` and a nullable warehouse foreign key
with `matron.optional_foreign_key`. Sixty seeded warehouses make the warehouse choice searchable.
The order list and order detail show the product and warehouse labels as links to their registered
models, because the form foreign keys also apply to the list columns.
`stock_alerts` also has a nullable product choice. `order_notes` and `product_reviews` are
intentionally unregistered: deleting a product previews cascading orders, updated stock alerts and
blocking reviews. `tickets` demonstrates phase 4: `matron.Identity.Session` loads roles for
`matron.Policy.ByRole`, a wrapping `ShopPolicy` layer adds an extra `status <> 'archived'` scope for
the `east` role, and `shop_rules` grants `admin` every model action and grants `east` Read/Update on
`tickets` only when `branch = 'east'`. `tickets` registers an `escalate` custom action that updates
`priority` inside Matron's transaction, and `Site.pages()` registers the admin-only
`branch-summary` custom page. The smoke test signs in as both the admin and a second clerk account
and checks different rows, buttons, action and page access. The same binary uses SQLite by default
and PostgreSQL when `MATRON_PG_URL` is set.

### Configuration

| Variable | Purpose |
| --- | --- |
| `MATRON_CSRF_KEY` | Application secret for CSRF and row versions, at least 32 bytes. Required at startup |
| `MATRON_ADMIN_USER`, `MATRON_ADMIN_PASSWORD` | Creates the first admin account only when `matron_admin_accounts` is empty, and assigns that account the `admin` role. There is no web signup and no default password |
| `MATRON_CLERK_USER`, `MATRON_CLERK_PASSWORD` | Optional second account for the row-scoped `east` clerk; created when missing and assigned the `east` role. Set both or neither |
| `MATRON_COOKIE_SECURE` | Set to `0` only for local HTTP development on `127.0.0.1`. Production keeps the default, where the session cookie has `Secure` |
| `PORT`, `MATRON_SQLITE`, `MATRON_PG_URL` | Listen port (`8080`), SQLite file (`shop.db`) or PostgreSQL URL |

Build the example:

```bash
scripts/blood pkg fetch
scripts/blood build shop.main -o /tmp/matron-shop
```

### SQLite

```bash
PORT=8080 MATRON_SQLITE=/tmp/matron-shop.db \
  MATRON_CSRF_KEY=0123456789abcdef0123456789abcdef \
  MATRON_ADMIN_USER=admin MATRON_ADMIN_PASSWORD=smoke-test-pass \
  MATRON_CLERK_USER=eastclerk MATRON_CLERK_PASSWORD=clerk-test-pass \
  MATRON_COOKIE_SECURE=0 /tmp/matron-shop
```

Open `http://127.0.0.1:8080/` and sign in at `/~matron/login`. The start creates the Matron
tables with `matron.migrations(1i64)`, `matron.role_migrations(5i64)`,
`matron.role_fk_migration(6i64)` and `matron.log_index_migration(7i64)`, creates the first admin account and optional clerk account from
the environment, assigns their `admin` and `east` roles (only when an account is first created or the role table is
first created, so operator revocations persist across restarts), creates the shop tables if needed
and seeds five products, 60 warehouses, three tickets and related demo rows on a fresh database. The
admin sees all three tickets, the Branch summary page and the Escalate action; the clerk sees only
`East Open`, can edit that row but has no New/Delete/action/page buttons and receives `404`/`403`
for hidden rows, the page and the action.

The same flow is checked by a script that logs in, searches, creates, edits, hits a stale `409`,
searches a foreign key while keeping other entered values, rejects an invalid enum, checks the
order list and detail foreign-key labels and links, previews and deletes a product with cascade and
update effects, checks a blocked preview, exercises the admin action/page and the clerk's scoped
rows and buttons, and signs out:

```bash
BASE_URL=http://127.0.0.1:8080 ADMIN_USER=admin ADMIN_PASSWORD=smoke-test-pass \
  CLERK_USER=eastclerk CLERK_PASSWORD=clerk-test-pass scripts/smoke_example.sh
```

### PostgreSQL

Start a disposable PostgreSQL container and point the same binary at it:

```bash
docker run --rm --name matron-demo-pg \
  -e POSTGRES_USER=postgres -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=matron_test \
  -p 127.0.0.1:55432:5432 postgres:17

MATRON_PG_URL='postgres://postgres:postgres@127.0.0.1:55432/matron_test?sslmode=disable' \
  PORT=8080 \
  MATRON_CSRF_KEY=0123456789abcdef0123456789abcdef \
  MATRON_ADMIN_USER=admin MATRON_ADMIN_PASSWORD=smoke-test-pass \
  MATRON_CLERK_USER=eastclerk MATRON_CLERK_PASSWORD=clerk-test-pass \
  MATRON_COOKIE_SECURE=0 /tmp/matron-shop
```

Use the same smoke script against `http://127.0.0.1:8080`. Search ignores ASCII case on both
databases. The live PostgreSQL tests create and drop their own test tables and Matron tables, so do not
point them at a running demo database. Start a separate disposable container for them:

```bash
docker run --rm -d --name matron-live-pg \
  -e POSTGRES_USER=postgres -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=matron_live \
  -p 127.0.0.1:55433:5432 postgres:17

MATRON_TEST_PG_URL='postgres://postgres:postgres@127.0.0.1:55433/matron_live?sslmode=disable' \
  scripts/blood test --tag live_pg
docker rm -f matron-live-pg
```

The local gate skips tests tagged `live_pg`. CI runs them in the `postgres` job with a
PostgreSQL 17 service and runs `scripts/smoke_example.sh` against both database jobs.

### Upgrading a phase 3 database

An existing phase 3 shop database has the shop tables and four Matron tables (`migrations(1i64)`).
Run the new binary with the same variables plus `MATRON_CLERK_USER` and `MATRON_CLERK_PASSWORD`
when you want the demo clerk account. Startup runs `role_migrations(5i64)` to create
`matron_admin_roles`, `role_fk_migration(6i64)` to add its cascading account foreign key,
`log_index_migration(7i64)` to add the optional change-log timestamp index (which serves the page order while counts and same-timestamp ties can still scan or sort), `CREATE TABLE IF NOT EXISTS tickets`
and seeds three tickets only when `tickets` is empty. `ShopPolicy.allows_log` lets only the `admin`
role see the History link and Change log screen. The
existing admin account named by `MATRON_ADMIN_USER` gets the `admin` role; the optional clerk gets
the `east` role. Existing products, orders, alerts and accounts stay. `matron.migrations` itself
still returns four migrations, while the role table and its rebuild use the separate versions 5
and 6, and the optional log index uses `log_index_migration(7i64)`; another app with its own migrations should choose free versions for those calls and
call `Policy.ByRole`/`Policy` wrappers with `..` as in `examples/shop`. An app with its own
non-wrapping `Policy` layer must also add explicit `scope`, `scope_for`, `validate` and
`roles_required` methods (returning `.None`, `.None`, `.None` and `false` for unrestricted rows)
because those phase 4 hooks have no shared service defaults; built-in `Policy.ReadOnly` and
`Policy.Full` already implement them. A wrapping `Policy` layer over `Policy.Full` that narrows
permissions must override `allows_log` too, or forwarding `..` keeps `Policy.Full`'s log allow.

### Upgrading a phase 2 database

An existing phase 2 shop database has `products` and the Matron tables. Run the new binary with
the same variables: startup runs `CREATE TABLE IF NOT EXISTS` for `warehouses`, `orders`,
`order_notes`, `stock_alerts` and `product_reviews`, seeds the 60 warehouses when that table is
empty, and keeps existing products and admin accounts. The related demo orders/alerts/reviews are
only inserted when `products` is empty, so existing product rows are not touched. No new table is
needed by `matron.migrations` itself (it still returns four migrations) and the example also runs
`log_index_migration(7i64)` for the optional change-log index, and an app using the
built-in `Policy.ReadOnly`/`Policy.Full` that does not register choices or foreign keys keeps
compiling and working without registration changes; a custom non-wrapping `Policy` must add the
four required phase 4 hook methods listed above (or wrap a built-in policy with `..`). To
adopt phase 3 in another app, add the new tables/foreign keys through the app's own migrations and
use `matron.choices`/`matron.optional_choices` and
`matron.foreign_key`/`matron.optional_foreign_key` in model registration; the database catalog,
not registration, drives delete previews. The phase 4 example upgrade also runs
`role_migrations(5i64)`, `role_fk_migration(6i64)`, `log_index_migration(7i64)`, adds `tickets` and
assigns the `admin`/`east` roles as described above.

### Upgrading a phase 1 database

An existing phase 1 database already has the `products` table. Run the new binary with the
variables above: startup calls `matron.migrations(1i64)` to add `matron_admin_accounts`,
`matron_admin_sessions`, `matron_change_log` and `matron_row_versions`, then the role migrations,
`log_index_migration(7i64)` and the current example setup create the first accounts and assign their roles. Existing product rows stay. The old `products` table keeps its own
schema; a fresh database also adds the `UNIQUE` constraint on `products.name`. An app with its
own `sql.migrate` migrations passes the next free version to `matron.migrations(next_version)`
instead of `1i64`.

## Driver capabilities and grants

The app chooses the driver layer in `provide`: `sql.sqlite.Open` or `sql.pg.Open`. Matron itself
depends only on the `sql.Db` service, so the same screens run on both.

- `sql.sqlite` needs `.Clock`, `.Fs`, `.Random` and `.Stdio`; `sql.pg` needs `.Clock`, `.Fs`, `.Net` and
  `.Random` through its `pg` dependency.
- The dedicated example package lists the driver packages in `deps` with matching `caps`:
  `sql`, `sql.sqlite`, `sql.pg` and `pg` (for `pg.Config`), plus `matron`, `http` and `html`.
- `sql.pg.Open` also needs a `tls.Tls` and a `crypto.Crypto` layer, which the app chooses. The
  example provides `tls.Unaudited` and `crypto.Unaudited`, Blood's own implementations, and lists
  `tls` and `crypto` in `deps`. An app with SQLite only needs neither.
- Transitive dependencies need explicit workspace `grants` in `workspace.blood`. The ones this
  repository approves are:

  ```blood
  grants: [
      Grant { source: .Blood, via: ["http", "schedule"], caps: [.Clock] },
      Grant { source: .Blood, via: ["http", "tls.io"], caps: [.Fs, .Net] },
      Grant { source: .Blood, via: ["sql.sqlite", "bsqlite"], caps: [.Clock, .Fs, .Random, .Stdio] },
  ]
  ```

  An app that does not list `tls` in `deps` also needs
  `Grant { source: .Blood, via: ["http", "tls"], caps: [.Fs] }`.

- An app using these packages copies the relevant grants into its own `workspace.blood` (or
  standalone `package.blood`) and runs `scripts/blood pkg lock` after changing dependencies.
  `blood pkg lock` prints any missing grant line.
- `std.sys.Host` in the example `provide` supplies the host layers (`Net`, `Dns`, `Poll`,
  `Clock`, `Random`, `TlsRoots`, `Fs`, `Env`, `Stdio`) that the driver layers need.
- The default listen address is `127.0.0.1`; do not expose the demo to a public network.
