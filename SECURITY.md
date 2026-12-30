# Security policy

> [!WARNING]
> **Matron is an early release for localhost and internal networks only.**
> It runs on Blood, which is early pre-alpha, and Blood's cryptography and TLS are unaudited.

## Report a vulnerability

[Report it privately on GitHub](https://github.com/devgyurak/matron/security/advisories/new). Please don't open a public issue or pull request for it. Include:

- The Matron version or commit, and the output of `blood --version`.
- The database, and the `Identity` and `Policy` layers in use.
- The smallest example that shows the problem, and what an attacker could do with it.

Leave out real passwords, keys and personal data.

Fixes go into `develop` and the next release. Older releases don't get them.

## What counts

Anything that breaks a promise Matron makes, for example:

- A request reaches a table, page or action that `Identity` or `Policy` did not allow, or a row outside the person's scope.
- A strategy that fails to decide lets the request through.
- A value reaches HTML without escaping, or SQL without a parameter.
- A write goes through without a valid CSRF token, or without its log entry.
- A forged session or proxy token is accepted.
- An error page or a log shows row values, SQL parameters or tokens.

## Known limits

- **Your own code is trusted.** Handlers of custom actions and pages must apply `Policy` themselves to any other rows they touch.
- **Constraint errors reveal that a row exists.** A failed unique or foreign-key constraint can hint at a row outside someone's scope, but never shows its values. [Architecture](docs/architecture.md#writes-csrf-and-the-change-log) explains why.

Report problems in the compiler or in the `sql`, `http` and `html` packages [to Blood](https://github.com/anomalyco/blood/security/policy). If you can't tell whose problem it is, report it here.
