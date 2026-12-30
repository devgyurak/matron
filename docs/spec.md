# Matron specification

> English version, made on 2026-12-29, of the [original spec](https://claude.ai/artifact/NhkPQhvjG5jX276NSehL8s) (Korean, rev 19), for agents and contributors who cannot open it. Where the two differ, the original is right, except for what the user has decided since: those points carry a date here. Update this file when the original changes.

## Summary

Matron is a standalone admin package that attaches to any Blood app. Register a struct that has `@derive(sql.Table)` and you get list, search and edit screens.

It keeps the productivity of Django admin but cuts the tie between the admin and the User table. The app injects, as strategies, who is an administrator and what they may do.

The first public release covers read-only screens and basic customization. Writing opens in the next phase, once the authentication structure has proved itself.

## Background

Blood already has several ORMs, routers and migration tools, but we found no admin that is independent of a framework. This is the result of a GitHub search and a look at about 20 community repositories on 2026-12-29; we may have missed some.

| Project | State of its admin | Difference from Matron |
| --- | --- | --- |
| [Youngblood](https://github.com/withyoungblood/youngblood/blob/HEAD/docs/admin.md) | List, search, edit, change log | Only for apps built with Youngblood |
| [Kardio](https://github.com/dzmitrys-dev/kardio/blob/HEAD/ROADMAP.md) | Planned as step 10 of the roadmap | Not implemented yet, only for Kardio |

The official [`sql` package](https://github.com/anomalyco/blood/blob/HEAD/pkg/sql/table.blood) already supplies the material: `column_defs()` returns column names, types, nullability, primary key, uniqueness and defaults.

The problem to solve in Django is the User table. `is_staff` and `is_superuser` tie identity and permission to one model, and the admin change log refers to User by foreign key. Changing the User model therefore affects the admin.

## Goals and non-goals

Success means attaching an admin to an existing Blood app without writing screen code.

**Goals**

- Registering a struct that has `sql.Table` is enough to get screens.
- A misspelt column name is a compile error.
- It works in apps without a User table.
- Leaving out an authentication strategy fails the build.
- It depends only on the official `sql`, `http` and `html` packages.
- The app can change the brand, how columns are shown, and some areas.

**Later** (decided on 2026-12-30)

- First-class support for the one or two ORMs that establish themselves in Blood. Matron works without one today and will keep doing so.
- Production use as a full admin for real users, on public networks too, once Blood's cryptography and TLS have been audited. Until then: localhost and internal networks only.

**Outside the scope for now**

- Being an ORM, a router or a migration tool itself. Matron works with what the app uses.
- A CMS, and dashboards or charts. Custom pages cover single cases.

## How it is used

The app writes two things: model registration and the choice of strategies. The code below is an API draft and has not been compiled yet.

Register the models.

```blood
@derive(sql.Table)
@sql.Table(name: "users")
pub struct User {
    pub id: i64,
    @sql.Table(unique: true) pub email: str,
    pub role: str,
}

layer MySite: matron.Site {
    fn models() -> Vec<matron.Model> {
        let u = User.c()
        [
            matron.model<User>(.{
                list: [matron.col(u.id), matron.col(u.email)],
                search: [matron.col(u.email)],
            }),
        ]
    }
}
```

Choose the strategies and run.

```blood
pub fn main() fails { std.sys.IoError, http.RouteConflict, sql.Error } {
    provide {
        std.sys.Host,
        sql.sqlite.Open("app.db", .{}),
        MySite,
        MyStaff,                  // who is asking: written by the app
        matron.Policy.ReadOnly,   // what they may do: built in
        matron.App,
    } {
        http.serve(8080)?
    }
}
```

Django's `list_display` is a list of strings, so a typo shows up at server start or in the check step. Matron takes the column values of `User.c()`, so the compiler catches it.

The compiler cannot see that a column belongs to another table than the model. Matron checks this when the app starts, and refuses to start with a message that names the column (decided on 2026-12-29).

## Customization

From phase 1 on, the app can change the brand, how columns are shown, and extra areas. With nothing configured, the default screens appear as they are.

| What | How | What can change |
| --- | --- | --- |
| Brand | `matron.Theme` value | Site name, logo, accent color, additional CSS |
| Columns | `matron.col` options, `matron.cell` | Label, alignment; a cell function of your own |
| Extra areas | `matron.Views` layer | HTML for the top banner, above the list, beside the detail screen |

The brand goes into `MySite`, column display into the model registration.

```blood
layer MySite: matron.Site {
    fn theme() -> matron.Theme {
        matron.Theme { name: "Our Shop Admin", accent: "#c52b30" }
    }

    fn models() -> Vec<matron.Model> {
        let u = User.c()
        [
            matron.model<User>(.{
                list: [
                    matron.col(u.email).label("Email"),
                    matron.cell(u.role, { role => html"<b>$role</b>" }),
                ],
            }),
        ]
    }
}
```

`matron.cell` takes the column together with its function, so the compiler checks that the function fits the column's type (decided on 2026-12-29, after the [design check](architecture.md#design-check)).

For extra areas, override only the functions you need. The others use the default implementation of the `service`.

```blood
layer MyViews: matron.Views {
    fn above_list(table: str) -> html.Html {
        if table == "orders" {
            html"<p>Ask the support team about refunds.</p>"
        } else {
            html.Html.empty()
        }
    }
}
```

**Boundaries to keep**

- Custom functions return `html.Html`, not strings. Inserted values are escaped automatically.
- Extra areas, too, are drawn only for requests that passed `Policy`.
- An app may rely only on area names and CSS variables. The internal HTML structure can change at any time.
- Replacing input widgets comes in phase 2, custom pages in phase 4. Replacing whole templates is not offered.

## Authentication and permission strategies

Establishing identity and deciding permission are separate `service`s. In Blood, swapping a `layer` is swapping the strategy.

```blood
pub struct Principal { pub id: str, pub label: str }

pub service Identity {
    fn identify(req: http.Request) -> Option<Principal>
        fails { matron.AuthError }
}

pub service Policy {
    fn allows(who: Principal, action: Action, table: str) -> bool
        fails { matron.AuthError }
}
```

| Strategy | Kind | Used for | Available in |
| --- | --- | --- | --- |
| A layer the app writes | Identity | Reading `is_staff` or `role` of an existing User | Phase 1 |
| `Policy.ReadOnly` | Policy | Allowing reads only | Phase 1 |
| `Identity.Session` | Identity | A separate account table for the admin | Phase 2 |
| `Policy.Full` | Policy | Full permission for every administrator | Phase 2 |
| `Identity.ProxyHeader` | Identity | Running behind company SSO or an authenticating proxy | Phase 4 |
| `Policy.ByRole` | Policy | Tables and actions by role | Phase 4 |

Additional conditions, such as limiting access to company IP addresses, are stacked as layers that wrap an existing strategy.

`Policy.ByRole` reads the roles from `Principal`. Phase 4 adds `roles: Vec<str> = []` to it, and `Identity` fills it. The default is empty, so an existing `Identity` keeps compiling, and someone without a role is allowed nothing. `Identity.Session` stores the roles of an account, and app code or a command assigns them.

`allows` cannot express permission per row. A rule like "only orders of their own branch" has to add a condition to the list query, so phase 4 adds `scope(who, table)` to `Policy`. The condition holds for every access to a row, not only for reading:

- A row outside the scope appears in none of list, search, detail, foreign key choices and delete preview.
- It cannot be updated or deleted.
- A create or update that would leave the row outside the scope is refused.

Permission per column is not part of the first version. A column that some administrators must not see is left out of the registration.

## Request flow and security principles

A request reaches the database only after passing identity and then permission. When a decision fails, the request is blocked, not allowed.

```text
request -> Identity (who is it) -> Policy (what may they do) -> query and screen (reads from sql.Db)
           no identity: redirect to login    no permission: 403
           either strategy fails to decide: 503
```

**Design principles**

1. Matron does not know the User table. The change log, too, stores the `id` and `label` of `Principal` as strings instead of a foreign key.
2. There are no default strategies. Leaving out `Identity` or `Policy` is a `missing_provider` compile error.
3. A change and its log entry are written in the same transaction. It must never happen that only one of them remains.
4. The documentation recommends running a separate binary, because a runtime trap in a handler ends the whole server process.
5. The default bind address is `127.0.0.1`, the default of the official `http.serve`.
6. HTML is produced only through the escaping of the official `html` package.

## Scope by phase

Phase 1 is useful on its own, so it is the first public release. A phase must meet all its completion criteria before the next one starts.

| Phase | Scope | Done when |
| --- | --- | --- |
| 1. Read | List, search, pagination, detail screen; customization of brand, columns and extra areas | The example app works on SQLite and PostgreSQL, leaving out a strategy fails the build, and a script put into a custom cell does not run |
| 2. Write | Create, update, delete, input widget replacement, CSRF protection, change log, admin accounts | A failed log write rolls the change back, and a request without a CSRF token is refused |
| 3. Relations | Foreign key selection, enum choices, preview of what a delete affects | Before a delete, it shows the rows that would go with it and the rows that prevent it |
| 4. Extension | Custom actions, custom pages, permission by role, permission per row, proxy authentication | Rows outside the permission appear in none of list, search, detail, foreign key choices and delete preview, and cannot be created, updated or deleted |

Screen tests run without sockets, on `sql.sqlite.Memory` and `http.Call.Loopback`.

## Risks and responses

The largest risk is that Blood itself is an early pre-alpha. It promises no backward compatibility before 1.0.

| Risk | Effect | Response |
| --- | --- | --- |
| Frequent changes in the language and official packages | Any release can break the build | Pin the compiler version and keep the calls to official APIs in one folder |
| Unaudited cryptography and TLS | Cannot be used on public networks | State that it is for localhost and internal networks only |
| `sql.Table` has no foreign key information | Relation screens cannot be generated | In phase 3, read the database catalog or take configuration |
| A custom enum looks like plain `TEXT` | A text input appears instead of choices | Take the choices at model registration |
| The official `http` seems to have no CSRF protection | Writes are exposed to forged requests | Implement it in phase 2, with refusal tests required |
| Forged `ProxyHeader` | Anyone who bypasses the proxy becomes an administrator | Require a signed token on every request, including on localhost (decided on 2026-12-29); reject unsigned, duplicated or invalid headers; support only HMAC-SHA256 and Ed25519 verification available in the official packages |
| The early customization API sets hard | Fixing default screens breaks an app's customization | Promise only area names and CSS variables as public API |
| Similar tools appear | Nothing sets Matron apart | Keep phase 1 small and release it early |

The official repository takes no outside pull requests. Matron is released under Apache-2.0 from its own Git repository, and problems found on the way are reported as official issues.

## To be decided

The design check had to be finished before implementation starts. It is.

- [x] Design check: `matron.model<User>`, `matron.col` and cell functions compile in Blood's type system ([result](architecture.md#design-check), 2026-12-29)
- [x] Screens: server rendering only, no scripts (decided on 2026-12-29; look at foreign key selection again in phase 3)
- [x] Database: PostgreSQL is required from phase 1, together with SQLite (decided on 2026-12-29)
- [ ] Name: check the trademark and domain of Matron

## References

- [Blood README and contribution policy](https://github.com/anomalyco/blood)
- [Blood security policy](https://github.com/anomalyco/blood/blob/HEAD/.github/SECURITY.md)
- [Official http package](https://github.com/anomalyco/blood/tree/HEAD/pkg/http)
- [Official sql.Table source](https://github.com/anomalyco/blood/blob/HEAD/pkg/sql/table.blood)
- [Youngblood admin documentation](https://github.com/withyoungblood/youngblood/blob/HEAD/docs/admin.md)
- [Kardio roadmap](https://github.com/dzmitrys-dev/kardio/blob/HEAD/ROADMAP.md)
