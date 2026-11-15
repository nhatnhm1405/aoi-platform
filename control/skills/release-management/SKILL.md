---
name: release-management
description: Prepare a cautious release with rollback readiness
---

# Release Management

## When to use
When a user explicitly asks for release management or the plan requires it.

## Steps
Verify branch/commit/tag; inspect change log, migrations and staging tests; prepare release notes and rollback instructions; request go/no-go before merge/tag/push/deploy.

## Output
Return findings/artifacts, changed files if any, validation evidence, risks and next action.

## Restrictions
Respect the repository rules, user approval checkpoints, and actual tool permissions.
