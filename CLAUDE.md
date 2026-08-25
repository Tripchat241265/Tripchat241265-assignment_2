# CLAUDE.md

Guidance for Claude Code (and any AI assistant) working in this repository.

## Project

Spec-driven URL Shortener service. See `README.md` for feature scope and
process overview. This is a Week 2 assignment artifact — the deliverable is
the **process** (prompt library → spec → plan → code → tests → traceability),
not just the running service.

## Tech Stack (fixed for this project)

- Python 3 + FastAPI
- SQLAlchemy + SQLite
- Pydantic for request/response schemas and JSON Schema enforcement
- pytest for testing

Do not introduce a different language/framework without updating `README.md`
and `docs/architecture-plan.md` accordingly.

## Directory Conventions

| Path | Purpose | Populated in |
|---|---|---|
| `prompts/` | Versioned YAML prompt templates (`name`, `version`, `role`, `task`, `output_schema`, `tags`) | Phase 2 |
| `specs/url-shortener.yaml` | Formal spec: SHALL/MUST requirements, Gherkin scenarios, OpenAPI contract, NFRs | Phase 2 |
| `specs/diagrams/` | Mermaid sequence, ER, and state diagrams | Phase 2 |
| `src/` | FastAPI implementation | Phase 3 |
| `tests/` | Auto-generated pytest suite | Phase 4 |
| `docs/architecture-plan.md` | Implementation plan from `architect.yaml`, requirement-ID-tagged tasks | Phase 3 |
| `docs/self-critique-log.md` | Generate → review → fix → validate log per task | Phase 3 |
| `docs/traceability-matrix.md` | Requirement → code file → test file → pass/fail | Phase 4 |
| `REPORT.md` | Written answers to the assignment's thinking/tactical questions | Final |

## Traceability Rules

- Every requirement in `specs/url-shortener.yaml` has a unique ID, format
  `REQ-SHORT-0XX`.
- Every implementation file that fulfills a requirement carries a comment
  referencing it, e.g. `# REQ-SHORT-001`.
- Every test must map back to at least one requirement ID; the mapping is
  recorded in `docs/traceability-matrix.md`.

## Workflow Order (do not skip steps)

1. Write/update the YAML prompt templates in `prompts/` before generating
   any spec or code with them.
2. Generate the spec from the feature request using `prompts/spec-writer.yaml`
   before writing an implementation plan or any code.
3. Generate the implementation plan using `prompts/architect.yaml` before
   implementing.
4. Implement task-by-task; after each task, run a self-critique pass using
   `prompts/code-reviewer.yaml`, fix findings, then validate.
5. Generate tests from the spec using `prompts/test-generator.yaml` only
   after the corresponding implementation exists.

## Style

- No commented-out code, no speculative abstractions beyond what the current
  spec task requires.
- Keep error responses structured and consistent across all endpoints.
- Prefer explicit, minimal implementations over premature generalization.
