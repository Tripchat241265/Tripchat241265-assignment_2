# docs/

Process artifacts produced during spec-driven development, beyond the spec
itself.

Planned contents:

- `architecture-plan.md` — implementation plan generated via
  `prompts/architect.yaml` (Phase 3), broken into numbered tasks with
  acceptance criteria, each referencing requirement IDs.
- `self-critique-log.md` — log of the generate → review (via
  `prompts/code-reviewer.yaml`) → fix → validate loop applied per task
  (Phase 3).
- `traceability-matrix.md` — requirement ID → code file → test file →
  pass/fail table (Phase 4).
