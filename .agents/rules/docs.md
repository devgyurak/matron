---
paths:
  - "**/*.md"
---

# Docs

- English, short sentences, conclusion first, no emoji. Say each thing in one place and link to it.
- `checks.py static` rejects Hangul. Exceptions: string literals in Blood tests, `description:` lines of skills, and lines with `lang-ok`.
- `docs/doc-map.toml` says which document describes which files. The Stop hook reminds you once when you changed the files but not the document.
- `docs/decisions.md` gets a row for every decision that the spec does not make. Do not settle an open decision silently.
- `docs/spec.md` follows the user's original. Change it only when the user changed or approved the content.
