---
paths:
  - "**/*_tests.blood"
  - "refusals/**"
---

# Tests

- Tests live in `src/tests/*_tests.blood`, `namespace matron`. Name: `test "given <state>, when <action>, then <result>"`. Body: `// Given`, `// When`, `// Then` once each, or `// Given` and `// When / Then`.
- One behavior per test. No loops or branches, no sleeping, no `@skip`.
- Test through the public API and check what the user of an app would notice: status, visible text, rows. Not internal HTML structure.
- Screens run without sockets on `sql.sqlite.Memory` and `http.Call.Loopback`.
- For each screen, test the refusals first: no identity, not allowed, a strategy that fails, and `<script>` in a value.
- Tests that need PostgreSQL carry `@tag("live_pg")`. The local gate leaves them out.
- The gate compares the number of tests that ran with the number in the files.

## Code that must not compile

"Leaving out a strategy fails the build" is a promise, so it has a test: one file per case in `refusals/`.

```blood
/// An app without a Policy: missing_provider.
/// expect: matron.Policy
namespace matron.refusals
```

- The first line names the error kind the compiler reports (`rejected <kind>:`). At least one `/// expect:` line names text of that message. It must be the only error. Get both from the compiler, not from memory.
- Add `unloaded: ["refusals/*.blood"]` to `package.blood` with the first file. Blood refuses the pattern while the folder is empty.
- Keep everything else in the file correct, so that the named reason is the only one.
