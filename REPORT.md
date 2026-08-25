# REPORT — URL Shortener Service (Spec-Driven Feature Factory)

## 1. Project Overview

This project builds a URL Shortener service (shorten, redirect, analytics,
expiry, validation, RESTful API) using spec-driven development end to end:
a reusable YAML prompt library drove the generation of a formal
specification, an implementation plan, the implementation itself, and the
test suite, with every artifact traceable back to a requirement ID. The
deliverable is the *process* as much as the running service — every phase
produced a durable artifact (`prompts/`, `specs/`, `docs/`, `tests/`) that
the next phase consumed, rather than a single unstructured coding session.

**Final state:** 26 requirements, 13 Gherkin scenarios, 4 API endpoints, 8
implementation components, 85 passing tests, 100% line coverage on `src/`,
and a validated requirement→code→test traceability matrix with 3 honestly
disclosed gaps (not silently claimed as covered).

## 2. Architecture

Python 3 + FastAPI + SQLAlchemy + SQLite + Pydantic, chosen in Phase 1
because FastAPI's automatic OpenAPI generation and Pydantic's schema
validation map directly onto two of the assignment's hardest requirements
(an OpenAPI-style contract, and schema-enforced structured output).

Eight components (full detail in `docs/architecture-plan.md`), in
dependency order: **Persistence** (`database.py`, `models.py`) →
**Schema/Error** (`schemas.py`, `errors.py`) → **Validation**
(`validators.py`, `data/blocklist.txt`) → **Short Code Generator**
(`shortener.py`) → **Rate Limiter** (`rate_limit.py`) → **API Layer**
(`routers/urls.py`, `main.py`). Strict separation was held throughout:
`models.py` has zero validation logic (explicitly deferred via code
comment to `validators.py`), and `database.py` has zero business logic —
confirmed, not just claimed, in the Phase 6 self-review.

One deliberate architectural decision worth surfacing: all persisted
datetimes use a **naive-UTC convention**, not Python's timezone-aware
type, documented in `src/models.py:utcnow()`. This was not the original
design — it's the direct result of a bug caught while validating Module 1
(see §9, Challenges).

## 3. Specifications

`specs/url-shortener.yaml` (generated via `prompts/spec-writer.yaml`)
contains 26 SHALL/MUST requirements, 5 validation rules, 5 business rules,
4 constraints, 7 explicit assumptions, 13 Gherkin scenarios, a 4-endpoint
OpenAPI-style contract, and non-functional requirements across
performance/security/rate-limiting. It validates against
`spec-writer.yaml`'s own JSON Schema (`jsonschema.validate()`, zero
errors — Phase 2). Three Mermaid diagrams (`specs/diagrams/`) visualize
the shortening sequence, the ER data model, and the lifecycle state
machine; all three were confirmed syntactically valid by actually running
them through `mermaid.parse()` in a jsdom-shimmed Node script, not by
visual inspection.

## 4. Prompt Library

Four reusable YAML templates in `prompts/`: `spec-writer.yaml` (product
analyst persona → formal spec), `architect.yaml` (senior architect →
implementation plan), `code-reviewer.yaml` (security reviewer → structured
findings), `test-generator.yaml` (QA engineer → test suite). Every
template declares `name`, `version`, `description`, `role`, `objective`,
`task`, `instructions`, `output_schema`, `tags`, `variables` and uses
`{{variable}}` parameterization so the same file drives every future run
without editing the template body. All four were actually exercised, not
just written: `spec-writer.yaml` produced `specs/url-shortener.yaml`,
`architect.yaml` produced `docs/architecture-plan.md`,
`code-reviewer.yaml` was run twice against real code (documented in
`docs/self-critique-log.md`), and `test-generator.yaml`'s
role/instructions directly shaped `tests/`.

## 5. Implementation

Built module-by-module per `docs/architecture-plan.md`'s 17-task
breakdown. Every source file carries `# REQ-SHORT-0XX` comments; a matrix
build in Phase 9 (§8) caught 11 comments that used ambiguous combined
shorthand (`REQ-SHORT-011/012/013`) instead of fully-spelled IDs and fixed
all of them, so the traceability claim is now literally grep-verifiable,
not just asserted. Two genuine runtime bugs were found and fixed during
implementation (full detail in §9 and `docs/self-critique-log.md`):
`sqlite:///:memory:` connection pooling silently losing all tables between
requests, and `astimezone(tz=None)` converting to the *local* system
timezone instead of UTC, which let `expires_at == now` pass validation
when it should have been rejected (REQ-SHORT-013).

## 6. Testing

85 tests across `tests/unit/` (35), `tests/integration/` (11), and
`tests/api/` (39; tags overlap since a test can be both `api` and
`edge_case`). `tests/api/test_gherkin_scenarios.py` maps one test to each
of the 13 Gherkin scenarios by ID (`SCN-01`…`SCN-13`) for direct,
independent traceability alongside the more granular unit/integration
tests. First full run: **79/81 passed (97.5%)** — see Q10 for the failure
analysis. Final run after fixes: **85/85 passed, 100% line coverage**
(328/328 statements in `src/`).

## 7. Validation

Validation happened at every layer, not just at the end: an executable
smoke test proved the persistence layer's constraints actually hold
(uniqueness, CHECK constraints, indexes) before any API code existed; a
`jsonschema`-based negative test proved `code-reviewer.yaml`'s output
schema actually rejects malformed output, not just accepts valid output
(`docs/json-schema-validation.md`); a completeness script cross-checked
the traceability matrix against `specs/url-shortener.yaml` programmatically
(26/26 requirement IDs match exactly, zero duplicates, zero orphaned test
references) rather than by manual inspection.

## 8. Traceability

`docs/traceability-matrix.md`: **26/26** requirements implemented,
**23/26** have an automated test, **21/26** pass with no caveat. Three
disclosed gaps: `REQ-SHORT-021` (no-outbound-request during validation —
verified by code review only, since testing an absence-of-behavior would
require socket-layer instrumentation disproportionate to the risk) and
`REQ-SHORT-023`/`REQ-SHORT-024` (performance NFRs — architecture-plan's
Task 17 verification harness was never built). No orphaned tests: every
`REQ-SHORT-` reference in `tests/` resolves to a real ID in 001–026.

## 9. Challenges

1. **YAML plain-scalar syntax breaking on colons and dashes.** Multiple
   rounds of `yaml.safe_load()` failures in Phases 1–2 (`mapping values
   are not allowed here`, `while scanning an alias`) from bullet text
   containing `: ` or `*` inside unquoted multi-line list items. Fixed by
   rewording rather than force-quoting, and by using block scalars (`|`,
   `>`) wherever prose needed punctuation freely.
2. **SQLite's `:memory:` connection pooling.** Every request after the
   first failed with "no such table" because each pooled connection saw
   its own empty in-memory database. Fixed with `StaticPool` in
   `src/database.py` — this only surfaced by *running* the app, not by
   reading the code.
3. **The `astimezone(tz=None)` timezone bug.** The single most instructive
   bug of the project: code that read as correct ("normalize to UTC...
   `astimezone(tz=None)`") was actually converting to the local system
   timezone. It passed a full structured self-review (Phase 6) and was
   caught only when `test_scn_08` actually executed with a real timestamp
   (Phase 8). See Q3 for what this implies about static review's limits.
4. **Deciding what "duplicate" and "malicious" mean.** The PM's request
   said "reject duplicates" and "reject malicious links" with no further
   detail. Rather than guess silently, both were recorded as explicit
   assumptions (`AS-01`, `AS-02` in `specs/url-shortener.yaml`) before any
   code was written, specifically so the decision would be visible and
   revisable.

## 10. Lessons Learned

- **A schema that never fails a negative test hasn't proven anything.**
  The JSON-schema deliverable was only convincing after deliberately
  feeding it a broken payload and watching it reject the exact two seeded
  violations at the exact expected paths.
- **Static self-review and execution-based validation catch different bug
  classes.** Every finding from the structured `code-reviewer.yaml` review
  (F1–F5) was a design/structural issue (missing constraints, wrong
  indexes). Both real runtime bugs (connection pooling, timezone) were
  invisible to that same review and were only caught by running the code
  against concrete inputs.
- **Traceability comments need machine-checkable exactness, not
  human-readable shorthand.** `REQ-SHORT-011/012/013` reads fine to a
  person; it is invisible to `grep -l "REQ-SHORT-012"`. If a matrix or any
  tool is going to trust the comments, the comments have to be exact.
- **Diagrams surface scope the text spec didn't ask for.** The state
  diagram's required `deleted` state produced a real requirement
  (`REQ-SHORT-018`) and a whole endpoint (`DELETE /api/urls/{code}`) that
  the PM's original feature request never explicitly mentioned.

## 11. Future Improvements

- Build the deferred `docs/architecture-plan.md` Task 17 (performance
  verification harness) to close the `REQ-SHORT-023`/`024` gap with real
  p95 latency measurements instead of architectural confidence alone.
- Replace the static malicious-host blocklist (`AS-01`) with a pluggable
  interface so a real threat-intelligence source could be swapped in
  without touching `validators.py`'s call sites.
- Add `X-Forwarded-For`-aware rate limiting for deployments behind a
  reverse proxy, where `request.client.host` would otherwise be the
  proxy's IP for every client (a limitation already flagged in
  `docs/architecture-plan.md`'s risk assessment).
- Add a lightweight DB migration tool (Alembic) before this ever needs a
  second environment — `Base.metadata.create_all()` in `main.py` is a
  greenfield-only shortcut, acceptable for this assignment's scope but not
  beyond it.

---

## Thinking Questions

### Q1. How did writing the spec BEFORE code change the quality of the generated implementation? Would the result be different if you had just said "build me a URL shortener"?

Concretely, yes — several things in the final implementation exist *only*
because they were forced out by the spec-first process, and would very
plausibly have been skipped or improvised inconsistently under an ad-hoc
"build me a URL shortener" prompt:

- **The active→expired→deleted lifecycle with independent transitions**
  (`BR-04` in `specs/url-shortener.yaml`) is a specific, non-obvious design
  decision — expiry is automatic/time-based, deletion is only explicit,
  and they compose independently. An ad-hoc build would very plausibly
  collapse this into a single `is_active: bool` flag, which cannot express
  "expired but not deleted, still shows analytics."
- **`REQ-SHORT-021`** (no outbound network request during URL validation)
  is an SSRF-prevention requirement that only exists because the spec
  process asked "what are the security NFRs" explicitly. A URL shortener
  built ad hoc very commonly *does* try to fetch/verify the target URL —
  that's the natural first instinct, and it's exactly the SSRF vector this
  requirement rules out.
- **The exact boundary in `REQ-SHORT-013`** ("strictly in the future," not
  "in the future or now") only exists because the spec used precise
  normative language and a dedicated Gherkin scenario (`SCN-08`) for
  exactly that boundary. That scenario is what caught the real
  `astimezone(tz=None)` bug in Phase 8 — an ad-hoc prompt would not have
  specified the boundary precisely enough to generate a test that could
  catch it.

The counterfactual isn't hypothetical for one part of this project: the
YAML prompt templates in `prompts/` are reusable specifically *because*
the spec-writing step is separated from generation — the same
`architect.yaml` produced a task list that cited exact requirement IDs
(`docs/architecture-plan.md`, §8), which is what made the later
traceability matrix (§8 above) buildable at all. An ad-hoc build has no
requirement IDs to trace back to.

### Q2. What was the value of using YAML prompt templates vs. typing prompts ad-hoc? Would you use this approach on your team?

Three concrete values, each demonstrated in this project, not asserted in
the abstract:

1. **Reuse across many invocations with a stable contract.**
   `code-reviewer.yaml` was run twice (Module 1's initial review, then the
   expanded 9-category review) and produced the same JSON shape both
   times — `file_path`, `requirement_ids`, `findings[]`, `overall_verdict`
   — which is exactly what let `docs/json-schema-validation.md` validate a
   real review output against the template's own schema.
2. **Version control on the prompt itself.** Every template has a
   `version: "1.0.0"` field tracked in git alongside the code it
   generates — if the review criteria need to change later, that's a
   diff on `code-reviewer.yaml`, reviewable the same way a code change is,
   not a lost ad-hoc chat message.
3. **Consistency that downstream tooling can rely on.** The traceability
   matrix (§8) and the JSON-schema validation (§7) both depend on outputs
   being *structurally* predictable. An ad-hoc prompt might produce a
   great one-off answer but a different shape next time; that would break
   every downstream artifact that assumes a fixed schema.

Yes, I'd use this on a team — specifically for the security-review and
test-generation roles, where consistency of output shape matters more
than creative phrasing per-call. I'd be more cautious applying it rigidly
to `spec-writer.yaml`, where the `instructions` list needs enough judgment
calls (recording assumptions instead of guessing, per `AS-01`–`AS-07`)
that a template can guide the process but shouldn't be treated as a
fill-in-the-blanks form.

### Q3. Describe your self-critique loop in action. Did Claude find real issues in its own code? What types of issues did it miss?

Yes — five real findings across two review cycles, all in
`docs/self-critique-log.md`:

- **F1** (medium): SQLite doesn't enforce `String(n)` length, so the 2048
  cap on `original_url` was decorative unless enforced elsewhere. Fixed by
  documenting that `validators.py` owns enforcement.
- **F2** (medium): undecided naive/aware datetime convention. The *fix*
  for this finding (switching to `DateTime(timezone=True)`) was itself
  wrong — see below.
- **F3** (low): a `UniqueConstraint` on `RateLimitBucket` that doesn't
  actually dedupe rows with a `NULL` foreign key, because SQL treats NULL
  as distinct from NULL.
- **F4** (medium): SQLAlchemy's `Enum` type defaults to no DB-level CHECK
  constraint on SQLite, so a raw INSERT could write an invalid
  `status`/`scope` string. Fixed with `create_constraint=True,
  validate_strings=True`, and verified adversarially with a raw SQL
  `INSERT ... 'not_a_real_status'` that the CHECK constraint actually
  rejects it.
- **F5** (low): a single-column index that didn't match the rate
  limiter's real query shape. Fixed with a composite index.

**What it missed, and why that matters more than what it caught:** the
review process did *not* catch either of the two genuine runtime bugs in
this project. Fixing F2 by switching to `DateTime(timezone=True)` was
itself buggy — SQLite silently drops `tzinfo` on reload — and that bug
was invisible to review; it was only caught because an executable smoke
test actually ran a round-trip and asserted on the result. The
`astimezone(tz=None)` bug (§9) is the sharper example: it is a single
line that *reads* correct to a reviewer who doesn't already know that
`tz=None` means "local system timezone" in Python, not "UTC." A structured
review checklist (OWASP categories, correctness-against-requirement) has
no line item for "does this specific stdlib call do what the comment
above it claims." Only running `test_scn_08` against a real clock caught
it. **Conclusion: self-critique via static review is real and worth
doing, but it is not a substitute for execution-based validation — they
catch different bug classes, and this project needed both to reach zero
known defects.**

### Q4. How complete was your traceability matrix? Were there requirements without tests? Tests without requirements? What does this tell you?

From `docs/traceability-matrix.md`: 26/26 requirements are implemented,
23/26 have an automated test, 21/26 pass with no caveat. **Requirements
without tests:** `REQ-SHORT-021` (no-outbound-request during validation)
and `REQ-SHORT-023`/`REQ-SHORT-024` (the two performance NFRs) — all three
disclosed with a stated reason rather than silently omitted. **Tests
without requirements:** none — a reverse scan of every `REQ-SHORT-`
reference in `tests/` confirmed every one resolves to a real ID in
001–026, with zero orphans.

What this tells me: the gaps aren't random, they cluster exactly where
"write a unit/integration/API test" is the wrong tool — proving an
*absence* of network calls, or a *performance* bound, needs a different
verification method (static/code review, or a load-test harness) than
proving a *behavior*. The traceability matrix earned its value here not
by showing 100% green, but by making the *shape* of the incompleteness
visible and categorized instead of an undifferentiated "some things
aren't tested." Building the matrix also caught a real defect before it
was even about test coverage: 11 source comments used ambiguous combined
shorthand (`REQ-SHORT-011/012/013`) that broke exact-string traceability
entirely, fixed as part of building this document (see `docs/
traceability-matrix.md`, "Correction made while building this matrix").

### Q5. What role did visual specs (Mermaid diagrams) play in your process? Did generating them reveal requirements you had missed?

Yes, concretely: the assignment required a state diagram for
"active → expired → deleted." Drawing that diagram meant deciding what
puts a URL into the `deleted` state — and the PM's original feature
request (Part 1 of the spec) never mentioned deletion at all. That gap
became `REQ-SHORT-018` and a whole `DELETE /api/urls/{code}` endpoint,
recorded honestly as an assumption-driven addition rather than a
PM-stated requirement (`AS-06` in `specs/url-shortener.yaml`) — the
diagram requirement drove a functional requirement, not the other way
around.

The ER diagram had a similar, smaller effect: modeling `RateLimitBucket`
as its own entity (rather than folding counters onto `ShortUrl`) surfaced
the nullable-`short_code_id` design up front, which is exactly the design
whose enforcement gap (`F3`/`F5` in the self-critique log) code review
caught later — the diagram had already made the right call; the code
initially didn't enforce it as strongly as the diagram implied.

The sequence diagram became the literal source of truth for
`create_short_url`'s branching order (rate limit → format/length →
expiry → malicious-host → duplicate → generate → persist) — that order is
not arbitrary in the code, it's the diagram, transcribed.

### Q6. If your PM changed a requirement mid-sprint (e.g., "add password protection for URLs"), how would your spec-driven process handle it vs. ad-hoc coding?

Spec-driven path, using the exact tools already built in this project:

1. **Delta-spec first.** Re-run `prompts/spec-writer.yaml` with the new
   feature request as `{{feature_request}}` and the *existing* spec as
   `{{project_context}}`, producing new requirement IDs (`REQ-SHORT-027`+)
   rather than editing existing ones — preserving the existing 26 rows in
   `docs/traceability-matrix.md` untouched. New Gherkin scenarios would
   need to cover: correct password → success, wrong password → 401,
   missing password on a protected URL → 401, and the interaction with
   existing scenarios (does a duplicate check still fire before or after
   password validation on redirect?).
2. **Impact analysis via `architect.yaml`.** Re-run it against the
   updated spec; because every existing task in `docs/architecture-plan.md`
   already cites the files/functions it touches, the new task list can
   be diffed against the old one to see exactly which existing files need
   changes (`models.py` gains a `password_hash` column, `schemas.py`
   gains an optional field, `routers/urls.py`'s redirect handler gains a
   check) versus what's net-new.
3. **Same self-critique loop per new/changed task**, specifically checking
   whether the analytics endpoint (`GET /api/urls/{code}`) would leak
   `password_hash` — a `code-reviewer.yaml` pass would flag that
   immediately given its OWASP-focused instructions, the same way it
   caught the CHECK-constraint gap (F4) on the existing code.
4. **`test-generator.yaml` re-run** to generate only the new scenarios'
   tests, then extend `docs/traceability-matrix.md` with the new rows
   using the same grep-based script already built in Phase 9 — the
   process for building the matrix doesn't change, it just runs again.

Ad-hoc coding would very likely start by editing `routers/urls.py`
directly, and the two most probable failure modes are exactly the ones
the spec-driven path forces attention to: forgetting the analytics
endpoint exposes `original_url`/would-be-`password_hash` (there's no
Gherkin scenario forcing that check), and having no explicit boundary
test for "password field present but empty string" the way `SCN-08`
forced the exact `expires_at == now` boundary that caught a real bug in
this project.

---

## Tactical Questions

### Q7. Show your best YAML prompt template. Explain each field and why you structured it that way.

`prompts/code-reviewer.yaml` — chosen because it's the most demonstrably
exercised template in this project (two full review cycles with real
findings, plus the dedicated JSON-schema-validation deliverable built
directly from its `output_schema`):

```yaml
# =============================================================================
# Prompt Template: code-reviewer
# -----------------------------------------------------------------------------
# Purpose : Reviews a unit of generated code for OWASP-class security
#           vulnerabilities and correctness against the requirement(s) it
#           claims to implement, returning a strictly-structured JSON report
#           with severity scores.
# Pipeline position : Runs after each implementation task, as the "Review"
#           step of the Generate -> Review -> Fix -> Validate self-critique
#           loop (Part 3.2 of the assignment). Repeats once per task.
# Reusability : Takes any file/diff + its requirement text as variables, so
#           the same template reviews every task in the implementation.
# =============================================================================

name: code-reviewer
version: "1.0.0"

description: >
  Performs a security- and correctness-focused review of a single code
  file or diff against the requirement(s) it claims to implement, returning
  a structured list of findings with OWASP category and severity. Run
  after every implementation task, before starting the next one.

role: |
  You are a senior application security reviewer specializing in the OWASP
  Top 10 and secure API design. You review code the way a thorough,
  skeptical security team would before a production release: nothing is
  assumed safe until demonstrated, and code is never rubber-stamped just
  because it "looks fine" at a glance.

objective: >
  Identify every genuine security vulnerability, correctness defect, and
  requirement deviation in {{code_under_review}}, and report them as
  structured findings a developer can act on immediately — with no false
  reassurance and no invented issues.

task: |
  Review the following code, written to satisfy the listed requirement(s).

  Requirement ID(s): {{requirement_ids}}
  Requirement text: {{requirement_text}}

  Code under review ({{file_path}}):
  {{code_under_review}}

instructions:
  - Check specifically for OWASP Top 10-class issues relevant to this kind
    of code, including injection (SQL/command/header), broken access control,
    insecure input validation, SSRF (particularly relevant here since the
    service resolves user-supplied URLs), open redirect, improper error
    handling/information leakage, and insecure randomness for identifiers.
  - Verify the code actually satisfies {{requirement_ids}} — report any gap
    between the requirement text and the implementation as a correctness
    finding, separate from security findings.
  - For every finding, provide category (an OWASP label or "correctness"),
    severity (critical/high/medium/low/info), the exact location (file,
    function, or line), a description of the concrete failure scenario,
    and a specific, actionable recommendation.
  - Do not report stylistic preferences (naming, formatting) — this review
    covers security and correctness only.
  - Never fabricate findings to look thorough. If a category is genuinely
    clean, do not list a finding for it.
  - If there are no issues at all, return an empty findings array rather
    than inventing minor nitpicks.

output_schema:
  type: object
  required: [file_path, requirement_ids, findings, overall_verdict]
  properties:
    file_path: { type: string }
    requirement_ids:
      type: array
      items: { type: string }
    findings:
      type: array
      items:
        type: object
        required: [category, severity, location, description, recommendation]
        properties:
          category: { type: string }
          severity:
            type: string
            enum: [critical, high, medium, low, info]
          location: { type: string }
          description: { type: string }
          recommendation: { type: string }
    overall_verdict:
      type: string
      enum: [pass, pass_with_findings, fail]

tags:
  - security-review
  - owasp
  - self-critique-loop
  - code-quality

variables:
  code_under_review:
    description: Full source of the file or diff to review.
    required: true
  file_path:
    description: Path of the file being reviewed, e.g. "src/shortener.py".
    required: true
  requirement_ids:
    description: List of requirement IDs this code claims to implement.
    required: true
  requirement_text:
    description: Full text of the requirement(s) being validated against.
    required: true
```

**Field-by-field rationale:**

- **`name`/`version`** — identity and change-tracking. `version` matters
  because if the review criteria change later, that's a reviewable git
  diff on the prompt, not a silent behavior change.
- **`description`** — a one-line summary used to decide relevance without
  reading the whole file (this is literally how the system's own
  skill-selection mechanism works, and it's the same reason to put it
  here).
- **`role`** — a concrete persona ("nothing is assumed safe until
  demonstrated... never rubber-stamped") measurably shapes rigor and tone
  more than a bare instruction would; it's what makes "return an empty
  findings array rather than inventing minor nitpicks" (in `instructions`)
  consistent with the persona's own stated skepticism rather than
  contradicting it.
- **`objective`** — the single sentence that disambiguates *what counts as
  done*: "no false reassurance and no invented issues" is the yardstick
  every instruction below serves.
- **`task`** — separates the reusable template body from the per-call
  *inputs*; only this block changes shape (interpolated variables) between
  runs, while `instructions` stays fixed.
- **`instructions`** — the actual rulebook: what to check (OWASP
  categories relevant to *this* domain, specifically calling out SSRF
  because the service resolves user-supplied URLs), what format every
  finding must have, and — critically — two explicit anti-fabrication
  rules, because a reviewer persona that always finds *something* is
  worthless as a signal.
- **`output_schema`** — this is what makes the review programmatically
  consumable: it's the exact schema validated end-to-end in
  `docs/json-schema-validation.md`, including a negative test proving it
  actually rejects a malformed report.
- **`tags`** — lets this template be found/filtered later among a larger
  prompt library by category, without reading every file.
- **`variables`** — declares every `{{placeholder}}` with a description
  and required/default status, which is what makes the template reusable
  across every future file review without editing the template body
  itself — demonstrated by using it twice on different code in this
  project alone.

### Q8. Show the JSON schema you used for enforcing structured output. What did the validated output look like?

Full detail, including a deliberately-broken negative-test case, is in
`docs/json-schema-validation.md`. Summary: the schema is
`code-reviewer.yaml`'s own `output_schema` (shown in Q7 above). The
validated output was the real Phase 6 review of `src/models.py`:

```json
{
  "file_path": "src/models.py",
  "requirement_ids": ["REQ-SHORT-002", "REQ-SHORT-003", "...", "REQ-SHORT-026"],
  "findings": [
    {
      "category": "data-integrity",
      "severity": "medium",
      "location": "src/models.py: ShortUrl.status / RateLimitBucket.scope",
      "description": "SQLAlchemy's Enum type defaults to create_constraint=False...",
      "recommendation": "Set create_constraint=True and validate_strings=True..."
    },
    {
      "category": "performance",
      "severity": "low",
      "location": "src/models.py: RateLimitBucket",
      "description": "The only index was a single column on client_ip...",
      "recommendation": "Replace the single-column index with a composite index..."
    }
  ],
  "overall_verdict": "pass_with_findings"
}
```

Validated with `jsonschema.validate()` — no exception raised, confirmed
valid — and cross-checked with a negative test (invalid `severity` enum
value, missing required `recommendation` field) that correctly failed at
both exact paths: `['findings', 0, 'severity']` and `['findings', 1]`.

### Q9. Show your traceability matrix. How many requirements had full coverage?

Full matrix: `docs/traceability-matrix.md`. Summary:

| Metric | Count |
|---|---|
| Total requirements | 26 |
| Implemented in code | 26 (100%) |
| With at least one automated test | 23 (88.5%) |
| Fully pass with no caveat | 21 (80.8%) |
| Gaps (disclosed, with reason) | 3 — `REQ-SHORT-021`, `023`, `024` |
| Orphaned tests (test referencing a non-existent requirement) | 0 |

**21/26 requirements had full, uncaveated coverage.** The remaining 5 are
not uniform: 2 (`REQ-SHORT-013`, `REQ-SHORT-022`) pass but with a
documented caveat about what the test can/can't prove; 3 are genuine gaps
disclosed with a specific reason each (§8 above), not averaged away into
a single "97% coverage" headline number.

### Q10. What percentage of auto-generated tests passed on the first run? What types of failures occurred?

**79 of 81 tests passed on the first full run of the generated suite —
97.5%.** Both failures shared one root cause:

```
FAILED tests/api/test_create_endpoint.py::test_create_rejects_expires_at_not_strictly_future
FAILED tests/api/test_gherkin_scenarios.py::test_scn_08_reject_expiry_not_strictly_future
```

Both tests submitted `expires_at` equal to "now" and expected a `400`;
both got a `201` instead. This was **one underlying defect surfacing
through two independent test entry points** (a hand-written API test and
the dedicated Gherkin-scenario test), not two unrelated failures — the
`astimezone(tz=None)` bug described throughout this report. After the fix,
a second full run passed 81/81, and a subsequent coverage pass added 4
more targeted tests (closing gaps in the generic-500-handler and two
validator defense-in-depth branches), bringing the final suite to 85/85
passing at 100% line coverage. No flaky or environment-dependent failures
occurred at any point — every failure was deterministic and reproduced
the same way every run.

### Q11. Show a Gherkin scenario and the test code generated from it. How faithful was the implementation to the spec?

From `specs/url-shortener.yaml`:

```yaml
  - id: SCN-08
    title: Reject an expiry date that is not strictly in the future
    type: edge_case
    requirement_ids: [REQ-SHORT-013]
    given: a client sets expires_at equal to the current server timestamp
    when: the client submits a create request with that expires_at
    then: >
      the response is HTTP 400 with error_code "VALIDATION_ERROR" naming
      expires_at.
```

The generated test, `tests/api/test_gherkin_scenarios.py`:

```python
@pytest.mark.api
@pytest.mark.edge_case
def test_scn_08_reject_expiry_not_strictly_future(client):
    # Validates: REQ-SHORT-013
    now_iso = utcnow().isoformat() + "Z"
    resp = client.post(
        "/api/urls", json={"original_url": "https://example.com/x", "expires_at": now_iso}
    )
    assert resp.status_code == 400
    assert resp.json()["error_code"] == "VALIDATION_ERROR"
```

**How faithful was the implementation to the spec — the honest answer is
nuanced, not a flat "yes":** the *test* was completely faithful to the
Gherkin scenario — Given/When/Then map directly onto the arrange/act/assert
structure, and it asserts exactly what SCN-08 specifies (status 400,
`error_code` = `VALIDATION_ERROR`). The *implementation under test* was
**not** faithful on the first attempt — it returned 201 instead of 400,
because of the `astimezone(tz=None)` bug. So the test-generation step
succeeded (it produced exactly the test the spec called for); the
implementation step is what failed the spec, and it was this specific
test — generated directly and only because the spec demanded a "strictly
future" boundary — that caught it. After the fix, the implementation
matches the spec exactly at this boundary, verified by this same
unmodified test passing.

### Q12. What was the total time breakdown across the 4 parts? Which part took longest and why?

This is an AI-paired session, not a stopwatch-timed one, so the honest
answer is a relative breakdown by iteration/complexity rather than
literal minutes:

| Part | Relative effort | Why |
|---|---|---|
| Part 1 — YAML Prompt Library | Smallest | Four templates, one syntax-fix pass (colon/dash issues in plain YAML scalars) |
| Part 2 — Spec + Diagrams | Small-medium | Large spec content (26 reqs, 13 scenarios) plus several more YAML syntax fixes (quoted-scalar-followed-by-text errors); diagrams validated on the first real parse, no iteration needed there |
| Part 3 — Implementation | **Largest, by a clear margin** | 8 components, 2 self-critique review cycles (5 findings), 2 genuine runtime bugs requiring root-cause investigation + fix + re-validation, plus an unplanned decision (build all remaining modules in one pass rather than pausing per module) that expanded this part's scope mid-stream |
| Part 4 — Tests + Traceability | Medium | 85 tests generated, one real failure-driven iteration (79→81→85 passing), a coverage-driven second iteration (98%→100%), and a matrix-build that caught and fixed a documentation defect (the combined-shorthand requirement-ID comments) |

**Part 3 took the longest, and the reason is structural, not incidental:**
Parts 1 and 2 mostly hit *syntax* errors (YAML parsing), which are
fast to diagnose and fix because the error message points at the exact
line. Part 3's two real bugs were *semantic* — code that parses fine,
looks correct on read, and passes a structured review, but behaves wrong
at runtime for a reason that requires understanding a specific library's
exact behavior (connection pooling semantics, `datetime.astimezone`
argument semantics). That class of bug costs meaningfully more
investigation time per instance, and this project had two of them
concentrated entirely in Part 3. For team SDD-adoption cost estimation:
the prompt-library and spec-writing overhead (Parts 1–2) is cheap and
front-loaded; the return on that investment shows up in Part 3–4, where
having explicit acceptance criteria and Gherkin boundaries (like SCN-08)
is what makes semantic bugs *findable* at all, rather than shipping
silently.
