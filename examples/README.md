# Examples

## Shop

`examples/shop` is a small product catalogue admin. It is a workspace member of its own and
registers `products` (with a custom cell and custom price input widget), `warehouses`, `orders`
and `stock_alerts`. `orders` registers an app enum `ProductStatus` with `matron.choices`, a
required direct product foreign key with `matron.foreign_key` and a nullable warehouse foreign key
with `matron.optional_foreign_key`. Sixty seeded warehouses make the warehouse choice searchable.
`stock_alerts` also has a nullable product choice. `order_notes` and `product_reviews` are
intentionally unregistered: deleting a product previews cascading orders, updated stock alerts and
blocking reviews. It uses the built-in `matron.Identity.Session` login and `matron.Policy.Full`, so
administrators can create, edit and delete rows. The same binary uses SQLite by default and
PostgreSQL when `MATRON_PG_URL` is set.

### Configuration

| Variable | Purpose |
| --- | --- |
| `MATRON_CSRF_KEY` | Application secret for CSRF and row versions, at least 32 bytes. Required at startup |
| `MATRON_ADMIN_USER`, `MATRON_ADMIN_PASSWORD` | Creates the first admin account only when `matron_admin_accounts` is empty. There is no web signup and no default password |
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
  MATRON_COOKIE_SECURE=0 /tmp/matron-shop
```

Open `http://127.0.0.1:8080/` and sign in at `/~matron/login`. The start creates the Matron
tables with `matron.migrations(1i64)`, creates the first admin account from the environment when
there are no accounts, creates the shop tables if needed and seeds five products, 60 warehouses
and related demo rows on a fresh database.

The same flow is checked by a script that logs in, searches, creates, edits, hits a stale `409`,
searches a foreign key while keeping other entered values, rejects an invalid enum, previews and
deletes a product with cascade and update effects, checks a blocked preview and signs out:

```bash
BASE_URL=http://127.0.0.1:8080 ADMIN_USER=admin ADMIN_PASSWORD=smoke-test-pass \
  scripts/smoke_example.sh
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

### Upgrading a phase 2 database

An existing phase 2 shop database has `products` and the Matron tables. Run the new binary with
the same variables: startup runs `CREATE TABLE IF NOT EXISTS` for `warehouses`, `orders`,
`order_notes`, `stock_alerts` and `product_reviews`, seeds the 60 warehouses when that table is
empty, and keeps existing products and admin accounts. The related demo orders/alerts/reviews are
only inserted when `products` is empty, so existing product rows are not touched. No new Matron
table or migration is added (`matron.migrations` still returns four migrations), and an app that
does not register choices or foreign keys keeps compiling and working without registration
changes. To adopt phase 3 in another app, add the new tables/foreign keys through the app's own
migrations and use `matron.choices`/`matron.optional_choices` and
`matron.foreign_key`/`matron.optional_foreign_key` in model registration; the database catalog,
not registration, drives delete previews.

### Upgrading a phase 1 database

An existing phase 1 database already has the `products` table. Run the new binary with the
variables above: startup calls `matron.migrations(1i64)` to add `matron_admin_accounts`,
`matron_admin_sessions`, `matron_change_log` and `matron_row_versions`, then creates the first admin account when the
accounts table is empty. Existing product rows stay. The old `products` table keeps its own
schema; a fresh database also adds the `UNIQUE` constraint on `products.name`. An app with its
own `sql.migrate` migrations passes the next free version to `matron.migrations(next_version)`
instead of `1i64`.

## Driver capabilities and grants

The app chooses the driver layer in `provide`: `sql.sqlite.Open` or `sql.pg.Open`. Matron itself
depends only on the `sql.Db` service, so the same screens run on both.

- `sql.sqlite` needs `.Clock`, `.Fs` and `.Stdio`; `sql.pg` needs `.Clock`, `.Fs`, `.Net` and
  `.Random` through its `pg` dependency.
- The dedicated example package lists the driver packages in `deps` with matching `caps`:
  `sql`, `sql.sqlite`, `sql.pg` and `pg` (for `pg.Config`), plus `matron`, `http` and `html`.
- Transitive dependencies need explicit workspace `grants` in `workspace.blood`. The ones this
  repository approves are:

  ```blood
  grants: [
      Grant { via: ["http", "schedule"], caps: [.Clock] },
      Grant { via: ["http", "tls"], caps: [.Fs] },
      Grant { via: ["http", "tls.io"], caps: [.Fs, .Net] },
      Grant { via: ["sql.sqlite", "bsqlite"], caps: [.Clock, .Fs, .Stdio] },
  ]
  ```

- An app using these packages copies the relevant grants into its own `workspace.blood` (or
  standalone `package.blood`) and runs `scripts/blood pkg lock` after changing dependencies.
  `blood pkg lock` prints any missing grant line.
- `std.sys.Host` in the example `provide` supplies the host layers (`Net`, `Dns`, `Poll`,
  `Clock`, `Random`, `TlsRoots`, `Fs`, `Env`, `Stdio`) that the driver layers need.
- The default listen address is `127.0.0.1`; do not expose the demo to a public network.
