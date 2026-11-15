# Git & Branching

**Default for solo development:** `main` + short-lived `feature/*`, `fix/*`, optional PR review. Use `develop` only when learning GitFlow or when you actually need integration separation.

**GitFlow exercise:** `main` (release), `develop` (integration), `feature/*` (from develop), `release/*` (from develop, merged to main AND back to develop), `hotfix/*` (from main, merged to main AND back to develop). A `staging` deployment environment does not require a `staging` branch.

- Never force-push shared/protected branches without explicit permission.
- Do not cherry-pick broadly to simulate synchronization: cherry-pick **selects particular commits**; merge integrates branch history.
- Keep PRs narrowly scoped; use descriptive branches and Conventional Commit style when practical.
- Never auto-merge or create tags without user request.
