---
name: code-review
description: Review actual changes for defects and regression risk
---

# Code Review

## When to use
When a user explicitly asks for code review or the plan requires it.

## Steps
Read diff and related context; compare with requirements; evaluate correctness, errors, auth, data integrity, concurrency and tests. Return findings with P0–P3 severity, file/line and remediation. State when CI is unknown.

## Output
Return findings/artifacts, changed files if any, validation evidence, risks and next action.

## Restrictions
Respect the repository rules, user approval checkpoints, and actual tool permissions.
