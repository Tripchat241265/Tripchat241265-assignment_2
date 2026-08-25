# prompts/

YAML prompt library — reusable, versioned prompt templates that drive every
generation step in this project's spec-driven workflow. Populated in Phase 2.

Planned templates:

| File | Role | Purpose |
|---|---|---|
| `spec-writer.yaml` | Product analyst | Converts the raw feature request into a structured spec (SHALL/MUST language, Gherkin scenarios, acceptance criteria) |
| `architect.yaml` | Senior architect | Generates an implementation plan from the spec (component breakdown, interfaces, data models) |
| `code-reviewer.yaml` | Security reviewer | Reviews generated code for OWASP-class vulnerabilities, returns structured JSON with severity scores |
| `test-generator.yaml` | QA engineer | Generates comprehensive tests (including edge cases) from the spec |

Each template will declare: `name`, `version`, `role`, `task`,
`output_schema`, `tags`, and use `{{ variable }}` placeholders for
parameterization.
