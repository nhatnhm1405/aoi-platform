# Control — Reusable Agentic Coding Kit

A practical, **tool-agnostic** control repository to experiment with AI-assisted software engineering. Supports a solo developer learning team-style workflows without pretending to be an autonomous production system.

## What's inside

- `AGENTS.md`: entry point for agents that support the convention
- `agents/`: role playbooks (architect, planner, implementer, reviewer, QA, security, release)
- `skills/*/SKILL.md`: task-specific procedures, each with a name and description
- `rules/`: common engineering guardrails
- `workflows/`: end-to-end feature, bugfix, PR, release and hotfix flows
- `templates/`: copyable docs for task plans, ADRs and PRs
- `examples/`: realistic exercises and ready-to-paste prompts
- `tools/validate_control.py`: structural validator
- `.github/`: sample CI checking the control bundle

## Quick start: test immediately

1. Copy the **contents** of `control/` into a test project, or place `control/` within your project and tell your agent to read `control/AGENTS.md` first.
2. Ask: `Read control/AGENTS.md. Plan and implement a tiny health-check endpoint using the feature-development workflow. First present a plan; wait for my approval before editing.`
3. Review the plan, then let the agent implement, run tests and self-review.
4. Try the scenarios in `examples/agentic-tests.md` to compare behavior between agents or models.

## Connecting agent tools (important)

AI tools do **not** automatically discover arbitrary nested folders or files. Configure their supported instruction paths explicitly. `AGENTS.md` is commonly supported by Codex-compatible tools; other tools may use their own native instruction/skill paths. Example integrations:

- **Codex**: put `AGENTS.md` at the working repository root. For discoverable skills, copy or link `skills/<name>` into `.agents/skills/<name>` as supported by your setup.
- **Claude Code**: create a project `CLAUDE.md` referring to this kit, or use `tools/install.py --target <project> --tool claude` to copy native instruction/skill files into that project.
- **Generic/other IDEs**: manually instruct the agent to read `control/AGENTS.md` and any needed role/skill; automatic discovery is not guaranteed.

Run `python tools/install.py --target /path/to/another-project --tool codex|claude` from inside this kit. This *copies* instruction files; rerun to update. It will **not** overwrite existing files unless you use `--force`.

## Working agreement

This kit is **guidance, not executable permissions**. Agents must never assume terminal, Git, deployment, secrets, or network privileges. Humans approve risky changes. Never auto-deploy or merge without explicit user authorization. Stay small: do not create unnecessary abstractions, agents, or microservices.

## Evolving it

Start with feature workflow, code-review skill and testing skill. Add project-specific context to the project's own `AGENTS.md`/`CLAUDE.md`; keep reusable guidance here. Pin versions/tags when distributing to multiple projects. Review agent output against actual tests rather than trusting 'review passed' text.
