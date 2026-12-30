---
# Generated from .agents/skills/feature/SKILL.md by scripts/agentic/gen_agents.py. Do not edit.
name: feature
description: The full sequence for a feature, bug fix or refactoring in Matron, from the spec to the report. Use for any change to src/, examples/, refusals/ or scripts/.
---

# Feature

Do every step in the main session.

1. **Scope.** Find the phase and its completion criteria in `docs/spec.md`, and the open decisions in `docs/decisions.md`. Work of a later phase needs the user's agreement. State in two or three lines what will be true afterwards.
2. **Facts.** List the Blood features and official APIs the change relies on. Confirm each one you have not already seen working in this repository (skill `blood`). If the design rests on an unconfirmed type system feature, compile a minimal example first.
3. **Failing check.** Write the test, or the file in `refusals/` when the promise is a compile error, and see it fail for the expected reason. For a bug, reproduce it first.
4. **Implement** the smallest change that passes. Use `scripts/blood check` and `scripts/blood test -k` while working.
5. **Docs.** Update the documents that `docs/doc-map.toml` maps to the files you changed. Record decisions.
6. **Review** with the skill `adversarial-review`. Skip it only when no code, hook or check changed.
7. **Report** in the user's language: what changed, commands and results, decisions taken, what was not checked.
