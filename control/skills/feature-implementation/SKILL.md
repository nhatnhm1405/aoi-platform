---
name: feature-implementation
description: Implement a feature safely from acceptance criteria to verified code
---

# Feature Implementation

## When to use
When a user explicitly asks for feature implementation or the plan requires it.

## Steps
Read acceptance criteria and current structure. Plan the smallest diff. Add/adjust behavior-focused tests. Implement incrementally. Run targeted then broader checks. Inspect diff, report actual outputs and unresolved risks. Do not merge/deploy autonomously.

## Output
Return findings/artifacts, changed files if any, validation evidence, risks and next action.

## Restrictions
Respect the repository rules, user approval checkpoints, and actual tool permissions.
