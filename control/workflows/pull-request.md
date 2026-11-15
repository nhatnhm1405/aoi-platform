# Workflow: Pull Request Review

1. Obtain the actual diff / changed files and issue acceptance criteria.
2. Inspect correctness and important failure paths, API contracts and data migration.
3. Check changed tests and CI results; never invent CI status.
4. Return actionable findings with severity and file/line references.
5. Complete `templates/pull-request.md` with what changed, verification and rollback concerns.
6. Merge is always a separate user-authorized action.
