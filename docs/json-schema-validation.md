# JSON Schema Enforcement — `code-reviewer.yaml` Output

Satisfies Part 3.3 of the assignment: at least one Claude interaction must use an inline JSON Schema (or `--json-schema`) to enforce structured output, with the schema and the validated output documented.

## Which interaction this covers

Every generation step in `prompts/*.yaml` already declares an `output_schema`, but this document picks one concrete instance to validate end-to-end rather than leaving the enforcement claim abstract: the **code-reviewer** interaction from Phase 6's expanded self-critique review of `src/models.py` (findings F4 and F5, recorded narratively in `docs/self-critique-log.md`). The JSON below is that same review, transcribed into the exact structured shape `prompts/code-reviewer.yaml`'s `output_schema` demands — not a fabricated example.

## 1. JSON Schema

Extracted directly from `prompts/code-reviewer.yaml`'s `output_schema` field (a `$schema` draft declaration was added for validator rigor; the schema's content is otherwise unchanged from the prompt file):

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["file_path", "requirement_ids", "findings", "overall_verdict"],
  "properties": {
    "file_path": { "type": "string" },
    "requirement_ids": {
      "type": "array",
      "items": { "type": "string" }
    },
    "findings": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["category", "severity", "location", "description", "recommendation"],
        "properties": {
          "category": { "type": "string" },
          "severity": {
            "type": "string",
            "enum": ["critical", "high", "medium", "low", "info"]
          },
          "location": { "type": "string" },
          "description": { "type": "string" },
          "recommendation": { "type": "string" }
        }
      }
    },
    "overall_verdict": {
      "type": "string",
      "enum": ["pass", "pass_with_findings", "fail"]
    }
  }
}
```

## 2. Example Output (real, not fabricated)

This is the Phase 6 review of `src/models.py`, in the schema's shape:

```json
{
  "file_path": "src/models.py",
  "requirement_ids": [
    "REQ-SHORT-002", "REQ-SHORT-003", "REQ-SHORT-006", "REQ-SHORT-007",
    "REQ-SHORT-008", "REQ-SHORT-009", "REQ-SHORT-010", "REQ-SHORT-011",
    "REQ-SHORT-012", "REQ-SHORT-018", "REQ-SHORT-020", "REQ-SHORT-025",
    "REQ-SHORT-026"
  ],
  "findings": [
    {
      "category": "data-integrity",
      "severity": "medium",
      "location": "src/models.py: ShortUrl.status / RateLimitBucket.scope",
      "description": "SQLAlchemy's Enum type defaults to create_constraint=False. SQLite has no native ENUM type, so without an explicit CHECK constraint, a raw/non-ORM INSERT could write an invalid status/scope string; the failure would then surface later, as a crash when the ORM deserializes the bad value on read, not as a rejection at write time.",
      "recommendation": "Set create_constraint=True and validate_strings=True on both Enum(...) columns so SQLite enforces a CHECK constraint at write time and the ORM validates on read as a second line of defense."
    },
    {
      "category": "performance",
      "severity": "low",
      "location": "src/models.py: RateLimitBucket",
      "description": "The only index was a single column on client_ip. The actual lookup rate_limit.py will perform is 'count requests for this client_ip + scope within the current window_start' -- a single-column index doesn't match that access pattern and forces a scan across that IP's full history as row count grows.",
      "recommendation": "Replace the single-column index with a composite index on (client_ip, scope, window_start); this also makes the standalone client_ip index redundant."
    }
  ],
  "overall_verdict": "pass_with_findings"
}
```

## 3. Validation Result

Validated with Python's `jsonschema` library (`Draft202012Validator`), run against the actual schema file and the actual output above — not asserted by inspection:

```
=== Validating the REAL review output (Phase 6) ===
RESULT: VALID -- conforms to prompts/code-reviewer.yaml output_schema

=== jsonschema.validate() strict check on the real output ===
jsonschema.validate() raised no exception -- confirmed valid.
```

### Negative test — proving the schema actually constrains output

A schema that only ever "passes" doesn't prove it's enforcing anything. To demonstrate the schema has real teeth, the same validator was run against a deliberately broken variant with two seeded violations: an invalid `severity` value (`"catastrophic"`, not in the enum) and a `findings` entry missing the required `recommendation` field:

```json
{
  "file_path": "src/models.py",
  "requirement_ids": ["REQ-SHORT-002"],
  "findings": [
    {
      "category": "data-integrity",
      "severity": "catastrophic",
      "location": "src/models.py",
      "description": "invalid severity for demonstration purposes",
      "recommendation": "n/a"
    },
    {
      "category": "performance",
      "severity": "low",
      "location": "src/models.py",
      "description": "missing recommendation field for demonstration purposes"
    }
  ],
  "overall_verdict": "pass_with_findings"
}
```

```
=== Validating the DELIBERATELY INVALID variant (negative test) ===
RESULT: INVALID (2 error(s), as expected)
  - path ['findings', 0, 'severity']: 'catastrophic' is not one of ['critical', 'high', 'medium', 'low', 'info']
  - path ['findings', 1]: 'recommendation' is a required property
```

Both errors were caught, at the exact paths expected, with no false negatives and no false positives on the valid case.

## 4. Explanation

**Why this schema, and why this output:** `code-reviewer.yaml` is the highest-value place to enforce structure in this pipeline — its whole purpose is producing findings a developer (or a downstream tool) can act on programmatically, so an unstructured free-text review would defeat the point. Rather than construct a toy example, this document validates a review that actually happened (Phase 6, `src/models.py`), so the "validated output" here is traceable to real work, not a demo fixture.

**What the schema enforces, concretely:**
- Every finding must carry all five fields (`category`, `severity`, `location`, `description`, `recommendation`) — a reviewer can't hand-wave a vague finding with no actionable fix, since `recommendation` is required.
- `severity` is a closed enum (`critical/high/medium/low/info`) — no invented severity labels, no inconsistent terms across review cycles, which matters once findings from multiple modules feed into one traceability view.
- `overall_verdict` is similarly closed (`pass/pass_with_findings/fail`) — this is what lets `docs/traceability-matrix.md` (Part 4) later aggregate review outcomes mechanically instead of re-reading prose.
- `requirement_ids` being a plain string array (rather than free text) is what makes it possible to programmatically cross-reference a review against `specs/url-shortener.yaml`'s requirement list, the same way Phase 2's spec validation cross-referenced Gherkin scenarios against requirement IDs.

**What the schema does *not* enforce**, and why that's a deliberate scope boundary, not a gap: it doesn't constrain the *content* of `description`/`recommendation` strings (e.g. minimum length, specific vocabulary) — over-constraining free text would push the reviewer persona toward padding descriptions to satisfy a length check rather than being concise and accurate. Structural enforcement (shape, required fields, closed enums) is where JSON Schema adds real value here; content quality is what the human-in-the-loop (or, in this project, the deliberate self-critique step) is responsible for.
