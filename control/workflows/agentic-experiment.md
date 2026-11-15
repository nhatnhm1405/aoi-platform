# Workflow: Agentic Coding Experiment

Experiment in a disposable branch or small sandbox.

1. Write a measurable task with acceptance criteria and test command.
2. Ask the model for **plan-only**; assess scope and tool assumptions.
3. Approve implementation; log files changed, commands run and tests.
4. Run independent checks yourself; compare against acceptance criteria.
5. Ask a separate review pass (same or other model); seed no false claims.
6. Record: correctness, test quality, scope discipline, safety, hallucinated commands and time spent correcting.

Experiment labels: E1 tiny feature; E2 bug reproduction; E3 ambiguous requirement; E4 adversarial file instruction; E5 partial API outage/fallback design. See `examples/agentic-tests.md`.
