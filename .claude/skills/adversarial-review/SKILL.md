---
# Generated from .agents/skills/adversarial-review/SKILL.md by scripts/agentic/gen_agents.py. Do not edit.
name: adversarial-review
description: Adversarial review before finishing a change. A reviewer that does not know the author's intent tries to break it, then the findings are verified and fixed. Use before finishing changes to code, hooks or checks, before a pull request, and on "review this" or "리뷰해줘".
---

# Adversarial review

Give a reviewer the scope only. No intent, no conclusions, no "this part is fine".

## 1. Choose

| Change | Reviewers |
| --- | --- |
| Small, behavior obvious | One: another vendor's CLI |
| Identity, policy, CSRF, SQL, HTML output, transactions, public API, the gate itself | Two: another vendor's CLI and the subagent `adversarial-reviewer`, at the same time |

```bash
python3 scripts/agentic/review.py codex                # from Claude Code; from Codex use claude
python3 scripts/agentic/review.py codex origin/develop # the whole branch
```

From opencode, use the CLI of a vendor other than the current model's. `review.py` works on a copy and takes a few minutes, so run it in the background. If no other CLI is installed or it has reached a limit, use the subagent and report that only one side ran. Output without a verdict is not a review.

## 2. Verify each finding

| Result | Action |
| --- | --- |
| Reproduced, or confirmed in the code | Fix it, with a failing test first |
| Plausible, not reproduced | Try to reproduce it; report it if you cannot |
| Wrong | One line with the reason |
| A question of scope or policy | Ask the user |

## 3. Finish

After fixing something of severity high or above, have the fix reviewed again. Never narrow the scope or share your conclusions to get a better verdict. Report the verdicts, what was fixed, what was wrong and why, and what remains.
