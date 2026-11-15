---
name: security-review
description: Review security boundaries and privacy considerations
---

# Security Review

## When to use
When a user explicitly asks for security review or the plan requires it.

## Steps
Check authN/authZ, injection, secrets, PII, logging, dependencies and prompt-injection risks; produce evidence-based severity and mitigation. Do not do intrusive security testing without authorization.

## Output
Return findings/artifacts, changed files if any, validation evidence, risks and next action.

## Restrictions
Respect the repository rules, user approval checkpoints, and actual tool permissions.
