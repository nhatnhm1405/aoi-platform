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

**Parallel work (user decision, 2026-11-30):**
- Each agent, whatever the tool (Claude Code, Codex), works in its own worktree at `aoi-worktrees/issue-<number>`, next to `aoi-platform`, on a branch created from the latest `origin/develop`: `git worktree add -b feature/<number>-<name> ../aoi-worktrees/issue-<number> origin/develop`. A new worktree has no `.env`, `frontend/.env` or `node_modules`; copy or install them only when the task needs them.
- The main checkout `aoi-platform` stays on `develop`, so the user can run and test the stack there.
- When the issue is merged, remove its worktree with `git worktree remove` and keep the branch.
- An agent that runs Docker uses its own Compose project (`-p aoi<number>`), publishes no ports and removes its containers, networks and volumes when done, so agents do not share a database or ports.
- Merge pull requests one at a time. Before merging a PR whose branch is behind `develop`, update it from `develop`, then:
  - resolve conflicts in hand-written files by keeping the changes of both sides;
  - regenerate the frontend client (`scripts/generate-client.sh`) instead of merging generated files by hand;
  - if both sides added an Alembic migration, regenerate the migration of the later branch so there is one head;
  - run the tests again and wait for CI to pass.
- A PR changes only the generated client files its API change needs. If the generator rewrites other files (another generator version, CRLF line endings), find the cause before committing.
- Results of each issue (what was verified, what was not) go in its PR description. `control/entries/handoff.md` holds the overall status and is updated by one session only, after a batch of PRs is merged, so parallel PRs do not edit it.

**Issue titles (user decision, 2026-12-18):**
- Start with the field of the work in brackets, then a short title in English: `[<Field>] <what is done>`, e.g. `[Frontend] Replace template branding with AOI`, `[DevOps] Manual deploy workflow to AWS`.
- Fields: `Frontend`, `Backend`, `AI`, `DB`, `DevOps`, `QA`, `Docs`. Pick the field that holds most of the work; when one issue needs frontend and backend together, use `[Fullstack]`. A spike keeps its field and adds `Spike:`, e.g. `[AI] Spike: local speech to text`.
- The field in the title does not replace the labels (`type:*`, `area:*`), milestone and Priority.
- Issues created before this rule keep their titles unless the user asks to rename them.

**General rules:**
- Never force-push shared/protected branches without explicit permission.
- Do not cherry-pick broadly to simulate synchronization: cherry-pick **selects particular commits**; merge integrates branch history.
- Keep PRs narrowly scoped; use descriptive branches and Conventional Commit style when practical.
- Never auto-merge or create tags without user request.
