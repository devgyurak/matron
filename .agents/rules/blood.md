---
paths:
  - "**/*.blood"
---

# Blood code

- Establish every construct you are not sure of with the skill `blood`. Do not fill gaps with Rust, Go or TypeScript habits: `.` not `::`, `let` is mutable, comments are only `//` and `///`.
- Calls to `sql` and `http` go into `src/official/`, so a Blood release breaks one folder. Their types may appear anywhere, for example `http.Request` in a public signature, and so may `html"..."`. `checks.py static` searches for it; tests and `examples/` are exempt.
- A column is a value of `T.c()`, never a string that a user of the package types. A typo must stay a compile error. A column of another table must stop the app at start.
- Public names are a promise. Export only what the app needs; `priv` for the rest. In screens, only area names and CSS variables are public.
- Give a new capability in `caps` a reason in the commit message.
- There is no formatter. Match the surrounding code: 4 spaces, trailing commas in multi-line lists.
- `scripts/blood pkg lock` writes `package.lock`. The compiler version is in `workspace.blood` only (skill `blood-upgrade`).
- Example programs are workspace members under `examples/`, so that apps depending on Matron do not build them. Add `"examples/*"` to `members` together with the first one.
