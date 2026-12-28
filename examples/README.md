# Examples

## Shop

`examples/shop` is a small product catalogue admin. It is a workspace member of its own and
registers one `products` model with a custom cell, a theme and custom views. The same binary
uses SQLite by default and PostgreSQL when `MATRON_PG_URL` is set.

The demo identity reads the `X-Admin-User` header. Without it every request redirects to
`/login`, where the example's small `http.App` wrapper shows a sign-in instruction page. Send the
header with every API request:

```bash
scripts/blood pkg fetch
scripts/blood build shop.main -o /tmp/matron-shop
```

### SQLite

```bash
PORT=8080 MATRON_SQLITE=/tmp/matron-shop.db /tmp/matron-shop
curl -H 'X-Admin-User: admin' http://127.0.0.1:8080/
curl -H 'X-Admin-User: admin' http://127.0.0.1:8080/products
curl -H 'X-Admin-User: admin' 'http://127.0.0.1:8080/products?q=Tea'
curl -H 'X-Admin-User: admin' 'http://127.0.0.1:8080/products?page=2'
curl -H 'X-Admin-User: admin' http://127.0.0.1:8080/products/3
```

The app creates the table and seeds five sample rows on first start.

### PostgreSQL

Start a disposable PostgreSQL container and point the same binary at it:

```bash
docker run --rm --name matron-demo-pg \
  -e POSTGRES_USER=postgres -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=matron_test \
  -p 127.0.0.1:55432:5432 postgres:17

MATRON_PG_URL='postgres://postgres:postgres@127.0.0.1:55432/matron_test?sslmode=disable' \
  PORT=8080 /tmp/matron-shop
```

Use the same `curl` commands as above. `MATRON_PG_URL` is parsed by `pg.Config.from_url`.
Search ignores ASCII case on both databases. An app can serve its real login page outside
Matron or wrap `http.App` the way `ShopLoginApp` does in `examples/shop/src/shop.blood`.

The live PostgreSQL test uses the same connection string:

```bash
MATRON_TEST_PG_URL='postgres://postgres:postgres@127.0.0.1:55432/matron_test?sslmode=disable' \
  scripts/blood test --tag live_pg
```

The local gate skips tests tagged `live_pg`. CI runs them in the `postgres` job with a
PostgreSQL 17 service.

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
