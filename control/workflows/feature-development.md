# Workflow: Feature Development

1. **Discover** (`planner`): inspect existing behavior; summarize objective and acceptance criteria.
2. **Design** (`architect` if needed): choose API/data contracts, alternatives, risks, ADR for durable decisions.
3. **Plan checkpoint**: show ordered steps, file scope, tests; obtain approval for significant/risky edits.
4. **Implement** (`implementer`): smallest change, tests, documentation; prefer incremental steps.
5. **Verify** (`qa-engineer`): run targeted tests, lint, build; report real outputs.
6. **Review** (`reviewer` + `security-reviewer` when relevant): examine diff and acceptance criteria; fix findings.
7. **Hand-off**: propose PR summary/checklist. Human controls merge and deployment.

**Definition of Done:** acceptance criteria met; relevant tests pass or blockers stated; no known high-severity unaddressed risk; diff reviewed; docs updated if necessary.
