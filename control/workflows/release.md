# Workflow: Release (GitFlow Exercise)

1. Select validated commit on `develop`; branch `release/x.y.z` (if using GitFlow).
2. Freeze new features on release branch; allow fixes, tests, docs and version changes.
3. Deploy release commit to **staging environment**, test smoke/integration/e2e; capture evidence.
4. Review migrations, version/tag, changelog, backup/rollback.
5. Explicit human go/no-go decision.
6. Merge release into `main`, tag, deploy per authorized process.
7. Merge release fixes back into `develop`; verify parity. Do not assume staging requires a branch.
