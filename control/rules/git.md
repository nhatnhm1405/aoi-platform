# Git & Branching

**AOI branch model (decided by the user on 2026-11-15):**

| Branch | Purpose | Created from | Merges into |
|---|---|---|---|
| `main` | Production releases | | |
| `staging` | Pre-release testing | `main` | `main` |
| `develop` | Integration | `main` | `staging` |
| `feature/<name>` | One feature or change | `develop` | `develop` |
| `hotfix/<name>` | Urgent production fix | `main` | `main`, then `develop` (and `staging` if a release is in progress) |

- Never commit directly to `main`, `staging` or `develop`; work on `feature/*` or `hotfix/*` unless the user says otherwise.
- Promotion order: `develop` -> `staging` -> `main`, each step through a pull request (user decision, 2026-11-30): base `staging` with head `develop`, then base `main` with head `staging`. The user reviews and merges on GitHub.
- Proposed, not yet confirmed: merge promotion PRs with a merge commit, not squash, so the three branches keep the same history.
- Check the current branch before every commit.
- Creating branches, merging and pushing each need the user's approval.
- Never delete branches, local or remote, even after they are merged (user decision, 2026-11-16).

**General rules:**
- Never force-push shared/protected branches without explicit permission.
- Do not cherry-pick broadly to simulate synchronization: cherry-pick **selects particular commits**; merge integrates branch history.
- Keep PRs narrowly scoped; use descriptive branches and Conventional Commit style when practical.
- Never auto-merge or create tags without user request.
