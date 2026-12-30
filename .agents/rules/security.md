---
paths:
  - "src/**"
---

# Security

- Order of every request: `Identity`, then `Policy`, then `sql.Db`. This includes extra areas, assets that reveal data, and error pages.
- Ask `Policy` about a table through `matron.internal.access` only. A query on an app table goes into `matron.internal.rows`, takes an `Access`, uses its table name and condition, and refuses an `Access` for an action it does not serve. A read of one row may serve several.
- No identity: redirect to login. Not allowed: 403. A strategy that fails: 503. Never read a failure as "allowed" or as "nobody".
- Do not provide `Identity` or `Policy` inside Matron, not even for tests or examples in `src/`. A refusal in `refusals/` proves that leaving one out does not compile.
- Values reach HTML through `html"..."` and SQL through parameters. Table and column names come from `sql.Table`, never from the request; look up what the request names in the registered models.
- `raw_trusted` is banned in `src/` and `examples/`. If the theme's additional CSS needs an exception, ask the user and record it in `docs/decisions.md`.
- Default bind address is `127.0.0.1`.
- From phase 2: every write checks a CSRF token before anything else reads the body, and writes the change and its log entry in one transaction. A failed log write rolls the change back.
- Error pages and logs do not contain row values, SQL parameters or tokens.
- A unique or foreign-key constraint failure may return `400` on create/update even when the conflicting row is outside the caller's row scope; the message must not include row values, and this inference channel is documented in `docs/architecture.md`.
- Custom page/action handlers are trusted app code. Matron checks entry permission and the action target row; handlers must apply `Policy.scope` and `Policy.allows` themselves to any other rows or tables they read or change.
