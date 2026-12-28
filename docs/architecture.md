# Architecture

No product code exists yet. The [design check](#design-check) is done. This page describes the intended layout.

## Layout

| Path | Content |
| --- | --- |
| `workspace.blood` | Compiler version |
| `package.blood` | The package `matron`: dependencies and capabilities |
| `src/` | The package. `namespace matron` |
| `src/official/` | Every call to the official `sql` and `http` packages |
| `examples/` | Programs that use Matron, each its own workspace member |
| `refusals/` | Code that must not compile, one promise per file |

A folder does not create a namespace in Blood; each file declares its own.

## Request flow

`Identity` → `Policy` → `sql.Db` → screen. The spec has the [flow and the principles](spec.md#request-flow-and-security-principles), the [security rule](../.agents/rules/security.md) the consequences for code.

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
- `sql.sqlite` and `sql.pg` are packages of their own. The app chooses one and approves its capabilities with `grants` in its `package.blood`; `blood pkg lock` prints the lines. Matron needs both for tests only.
