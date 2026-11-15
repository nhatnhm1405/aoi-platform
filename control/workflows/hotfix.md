# Workflow: Hotfix (GitFlow Exercise)

1. Confirm user authorization and production symptom/impact.
2. Create `hotfix/x.y.z` from current production `main` commit/tag, not from moving `develop`.
3. Reproduce, implement minimum fix, write regression test.
4. Review, test and obtain deployment approval.
5. Merge to `main`, tag/ship patch; bring fix into `develop` (merge or appropriate cherry-pick), reconcile active release branches.
6. Monitor verified behavior and document rollback.

**No automatic production changes.**
