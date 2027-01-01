<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/logo-dark.svg">
  <img src="docs/assets/logo.svg" alt="Matron" width="320">
</picture>

**An admin for any [Blood](https://github.com/anomalyco/blood) app. Needs no ORM and no web framework. Bring your own users.**

[Try it](#try-it) · [Use it in your app](#use-it-in-your-app) · [Who may do what](#who-may-do-what) · [Shop demo](examples/README.md) · [Architecture](docs/architecture.md)

[![CI](https://github.com/devgyurak/matron/actions/workflows/ci.yml/badge.svg?branch=develop)](https://github.com/devgyurak/matron/actions/workflows/ci.yml)
[![Blood 0.0.28](https://img.shields.io/badge/Blood-0.0.28-c52b30)](workspace.blood)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)

</div>

<p align="center">
  <a href="README.md">English</a> |
  <a href="README.ko.md">한국어</a> <!-- lang-ok -->
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/list-dark.png">
    <img src="docs/assets/list-light.png" alt="A Matron list screen with search, a table of records and a menu of the registered tables" width="800">
  </picture>
</p>

> [!WARNING]
> **Matron 0.0.2 is an early release, and its API will change.**
> Blood is early pre-alpha, and its cryptography and TLS are unaudited. Use Matron on localhost and internal networks only.

Register a struct that has `@derive(sql.Table)`, and Matron serves screens to list, search, create, edit and delete its rows.
It doesn't need a User table: your app says who is asking and what they may do.

- **Mistakes stop the build.** A misspelt column or a missing permission strategy is a compile error.
- **Closed by default.** No request reaches your tables before identity and permission have both allowed it. If either can't decide, the answer is `503`.
- **Every change is logged.** A change and its log entry share one transaction, so neither exists without the other. Open a row's `History` or the site-wide `Change log` when `Policy.allows_log` permits it.
- **Deletes show their effect first.** The preview lists the rows that go too, the rows that change and the rows that block the delete.
- **SQLite and PostgreSQL.** The same screens run on both.
- **No ORM or web framework needed.** Matron depends only on Blood's own `sql`, `http` and `html` packages, so it ties your app to nothing else.
- **No JavaScript.** Pages are rendered on the server, in light and dark.

## Try it

You need Git and a [platform that Blood supports](https://github.com/anomalyco/blood#get-started), with its C toolchain.
The setup script installs the Blood version that the release pins (about 250 MB) into `~/.blood` and leaves your `PATH` alone.

```sh
git clone --branch v0.0.2 https://github.com/devgyurak/matron.git
cd matron
scripts/setup_blood.sh
scripts/blood pkg fetch
scripts/blood build shop.main -o /tmp/matron-shop
```

Start the demo shop with an SQLite file:

```sh
MATRON_SQLITE=/tmp/matron-shop.db \
MATRON_CSRF_KEY=0123456789abcdef0123456789abcdef \
MATRON_ADMIN_USER=admin MATRON_ADMIN_PASSWORD=try-matron \
MATRON_COOKIE_SECURE=0 \
/tmp/matron-shop
```

Open <http://127.0.0.1:8080> and sign in as `admin` with `try-matron`. These values are for local use only.
[Examples](examples/README.md) covers PostgreSQL, a second account that sees only its own branch, and all settings.

## Use it in your app

This is a whole app: one table, its admin, and accounts to sign in with. Save it as `main.blood`.

```rust
namespace library

@derive(sql.Table)
@sql.Table(name: "books")
struct Book {
    pub id: i64,
    pub title: str,
    pub author: str,
    pub pages: Option<i64>,
}

layer LibrarySite: matron.Site needs { std.sys.Env } {
    fn models() -> Vec<matron.Model> {
        let b = Book.c()
        [
            matron.model<Book>(.{
                list: [matron.col(b.id), matron.col(b.title), matron.col(b.author)],
                search: [matron.col(b.title), matron.col(b.author)],
                form: [matron.input(b.title), matron.input(b.author), matron.input(b.pages)],
            }),
        ]
    }
    fn theme() -> matron.Theme { matron.Theme { name: "Library" } }
    fn login_url() -> str { matron.LOGIN_PATH }
    fn csrf_key() -> str { std.sys.Env.var("MATRON_CSRF_KEY") ?? "" } // At least 32 bytes.
    fn session_cookie_secure() -> bool { false } // Only for http on 127.0.0.1.
}

pub fn main() fails { std.sys.IoError, http.RouteConflict, sql.Error, matron.AccountError } {
    provide {
        std.sys.Host,
        sql.sqlite.Open("library.db", .{}),
        LibrarySite,
        matron.Identity.Session, // Who is asking: Matron's own accounts.
        matron.Policy.Full,      // What they may do: everything.
        matron.App,
    } {
        let _ = sql.migrate(matron.migrations(1))?
        sql.exec_script("CREATE TABLE IF NOT EXISTS books (id INTEGER PRIMARY KEY, title TEXT NOT NULL, author TEXT NOT NULL, pages INTEGER)")?
        if sql.scalar<i64>("SELECT COUNT(*) FROM matron_admin_accounts", [])? == 0 {
            matron.create_admin_account("admin", std.sys.Env.var("ADMIN_PASSWORD") ?? "")?
        }
        http.serve(8080)?
    }
}
```

Save this next to it as `package.blood`. For a newer version, change `tag` and run `blood pkg lock` again.

```rust
Package {
    name: "library"
    entry: "library.main"
    toolchain: "0.0.28"
    caps: [.Clock, .Env, .Fs, .Net, .Process, .Random, .Scheduler, .Stdio]
    deps: [
        Dep {
            name: "matron"
            source: .Git { url: "https://github.com/devgyurak/matron.git", tag: "v0.0.2" }
            caps: [.Clock, .Env, .Fs, .Net, .Process, .Random, .Scheduler, .Stdio]
        }
        Dep { name: "http", source: .Blood, caps: [.Clock, .Fs, .Net, .Process, .Random, .Scheduler] }
        Dep { name: "sql", source: .Blood, caps: [.Clock] }
        Dep { name: "sql.sqlite", source: .Blood, caps: [.Clock, .Fs, .Random, .Stdio] }
    ]
    grants: [
        Grant { source: .Blood, via: ["http", "schedule"], caps: [.Clock] }
        Grant { source: .Blood, via: ["http", "tls"], caps: [.Fs] }
        Grant { source: .Blood, via: ["http", "tls.io"], caps: [.Fs, .Net] }
        Grant { source: .Blood, via: ["sql.sqlite", "bsqlite"], caps: [.Clock, .Fs, .Random, .Stdio] }
    ]
}
```

You need the `blood` command on your `PATH`: [install Blood](https://github.com/anomalyco/blood#get-started). It downloads the pinned 0.0.28 by itself.

Then run the app, and sign in at <http://127.0.0.1:8080> as `admin` with `try-matron`. The first run compiles everything, which can take a minute:

```sh
blood pkg lock
MATRON_CSRF_KEY=0123456789abcdef0123456789abcdef ADMIN_PASSWORD=try-matron blood run
```

### What the compiler catches

Write `b.autor`, and `blood check` answers:

```text
unknown_field: no `autor` field on library.Book.Cols: did you mean `author`?
```

Leave out `matron.Policy.Full`, and there is no app to start:

```text
missing_provider: layer `matron.AppLayer` needs `matron.Policy`, which nothing provides here
```

## Who may do what

Two services decide about every request to a table, page or action. You choose a layer for each, or write your own.

| Service | Layer | Use it for |
|---|---|---|
| `Identity` | `matron.Identity.Session` | Accounts and a login page of Matron's own |
| | `matron.Identity.ProxyHeader` | A signed token from your company's sign-on proxy |
| | Your own | The users your app already has |
| `Policy` | `matron.Policy.ReadOnly` | Looking, not touching |
| | `matron.Policy.Full` | Everything, for everyone who is signed in |
| | `matron.Policy.ByRole` | Tables, actions and single rows by role |
| | Your own | Any other rule, alone or around one of these |

A row outside someone's scope is missing from lists, search, detail pages, choices and delete previews, and can't be changed.

The change log uses the separate table permission `Policy.allows_log`, which defaults to deny. `Policy.Full` allows it; a policy wrapper around `Policy.Full` must override `allows_log` if the log should stay closed, because forwarding with `..` keeps that allow.

## Make it yours

| Change | With |
|---|---|
| Name, logo, accent colour, extra CSS | `matron.Theme` |
| Column labels, alignment and cells | `matron.col`, `matron.cell` |
| List sorting, default order and sortable cells | `matron.col(...).sortable(...)`, `matron.asc`, `matron.desc`, `order` in `matron.model` |
| Form fields | `matron.input`, `matron.widget`, `matron.choices`, `matron.foreign_key` |
| Foreign-key labels and links | `matron.foreign_key`, `matron.optional_foreign_key`, and `relations` in `matron.model` |
| Extra areas around the screens | `matron.Views` |
| Buttons that run your code on a row | `matron.action`, `matron.Actions` |
| Pages of your own | `matron.page`, `matron.Pages` |

Functions that draw something return `html.Html`, so values are escaped. [The public API](docs/architecture.md#public-app-surface) has the details, and the [shop](examples/shop/src/shop.blood) uses most of it.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/delete-dark.png">
    <img src="docs/assets/delete-light.png" alt="A delete preview that lists the rows deleted too, the rows changed and the rows that block the delete" width="800">
  </picture>
</p>

## Where it's going

- **ORMs:** once one or two establish themselves in Blood, Matron will support them first-class. It will keep working without one.
- **Production:** once Blood's cryptography and TLS have been audited, Matron is meant to serve real users on public networks.

The [specification](docs/spec.md#goals-and-non-goals) has the goals and the current scope.

## Working on Matron

```sh
scripts/blood test                   # the test suite
python3 scripts/agentic/checks.py    # the whole gate: checks, lint, tests, refusals
```

Pull requests go to `develop`. [`AGENTS.md`](AGENTS.md) has the rules for people and coding agents, [Architecture](docs/architecture.md) explains the code, and [Decisions](docs/decisions.md) records why it is so.

## License

[Apache-2.0](LICENSE)
