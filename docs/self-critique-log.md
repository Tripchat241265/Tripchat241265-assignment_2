# Self-Critique Log

Records the Generate → Review → Fix → Validate loop (`prompts/code-reviewer.yaml`) applied per implementation task, per `docs/architecture-plan.md`. Written as the work happens, including cycles where the "fix" itself introduced a new bug — that's the honest record, not a cleaned-up retelling.

---

## Task 1 + 2 — Project scaffolding & Persistence Layer

**Files:** `requirements.txt`, `src/__init__.py`, `src/database.py`, `src/models.py`
**Requirement IDs:** REQ-SHORT-002, 003, 006, 007, 008, 009, 010, 011, 012, 018, 020, 025, 026 (+ CON-01, CON-03)

### Generate
Wrote `database.py` (engine/session/`get_db`) and `models.py` (`ShortUrl`, `RateLimitBucket`), initially using `DateTime(timezone=True)` columns and `datetime.now(timezone.utc)` defaults.

### Review (self-applied via `prompts/code-reviewer.yaml` persona)

| # | Category | Severity | Finding |
|---|---|---|---|
| F1 | correctness | medium | SQLite does not enforce `VARCHAR`/`String(n)` length at the engine level. `original_url`/`normalized_url`/`last_referrer` columns declared as `String(2048)` will silently accept longer values on SQLite — the 2048 cap is documentation of intent only, not enforcement. |
| F2 | correctness | medium | Naive vs. aware datetime handling was not yet decided as a convention; risk of comparison bugs later when expiry logic (Task 5) compares against "now". |
| F3 | correctness | low | `UniqueConstraint("client_ip", "scope", "short_code_id", "window_start")` on `RateLimitBucket` does not reliably deduplicate create-scope rows, because SQL unique indexes treat `NULL` as distinct from `NULL` — two create-scope buckets for the same IP/window could both insert. |

**Verdict:** `pass_with_findings` — no security vulnerability (no user input reaches this layer yet), three real correctness findings.

### Fix
- F1: left the `String(2048)` declaration (it's still useful documentation and works on Postgres/MySQL if ever migrated) but added an explicit comment stating enforcement is `validators.py`'s (Task 4) responsibility, not the column's.
- F2: **initially "fixed" by switching to `DateTime(timezone=True)` + `datetime.now(timezone.utc)`.** This introduced a new bug — see below.
- F3: added a comment documenting the caveat and stating `rate_limit.py` (Tasks 13/14) must query-then-increment defensively rather than rely on the DB constraint.

### Validate
Ran an executable smoke test (not part of `tests/` — that's Part 4) against an in-memory SQLite DB: insert with defaults, duplicate `short_code` → `IntegrityError`, expiry round-trip, `RateLimitBucket` relationship in both scopes.

**First run failed:** `AssertionError: created_at must be timezone-aware`. Investigation showed SQLAlchemy's `DateTime(timezone=True)` does not survive a round-trip on SQLite — SQLite has no native timezone-aware storage, so `tzinfo` is silently dropped on reload. My F2 fix was itself subtly wrong.

**Real fix:** switched the entire datetime convention to **naive-UTC** (`datetime.now(timezone.utc).replace(tzinfo=None)`), documented as a deliberate, explicit convention in `models.py` rather than a tz-aware type that quietly degrades. All `DateTime(timezone=True)` columns changed to `DateTime()`.

**Second run:** all 5 checks passed.

### What this cycle demonstrates (relevant to report Q3)
The self-critique loop caught real issues (F1, F3) on static review, but it did **not** catch the SQLite timezone round-trip bug — that only surfaced by actually *running* the code. Static review alone is not sufficient; execution-based validation caught a defect that a correctness-focused read-through missed, including in my own attempted fix. This is logged verbatim rather than presented as if the first attempt were correct.

---

## Task 1 + 2 — Expanded Review Cycle (full 9-category pass, `prompts/code-reviewer.yaml`)

**Files:** `src/database.py`, `src/models.py`
**Trigger:** explicit request to re-run the reviewer persona against the full checklist — specification compliance, security, OWASP, performance, error handling, code quality, maintainability, architecture, API consistency — not just the narrower correctness pass done above.

### Review, by category

| Category | Result |
|---|---|
| Specification compliance | Clean. All fields map to a requirement ID (see file comments); no deviation found. |
| Security | Clean. No secrets, no string-built SQL, `DATABASE_URL` is operator-controlled (env var), not user input. |
| OWASP | 1 new finding (F4, below). Injection: N/A (ORM-parameterized, no raw SQL in application code). SSRF/open-redirect: N/A — this module makes no network calls and holds no redirect logic. |
| Performance | 1 new finding (F5, below). |
| Error handling | N/A for this module — no exception types or handlers exist yet; that's Task 3 (`errors.py`), not yet built. `get_db()`'s bare `finally: db.close()` is correct as-is: SQLAlchemy's `Session.close()` already rolls back any pending transaction, so no explicit `except`/`rollback()` is needed — verified by check #6 below rather than assumed. |
| Code quality | Clean. Consistent type hints, docstrings present, traceability comments on every field. One cosmetic formatting inconsistency (`last_accessed_at`'s line wrap) noted but **not** reported as a finding, per this reviewer's own rule against style nitpicks. |
| Maintainability | Clean. No duplication; enums replace magic strings; `_utcnow()` centralizes the naive-UTC convention for reuse by not-yet-built modules. |
| Architecture | Clean. Strict separation held: `database.py` has zero model/business logic; `models.py` has zero validation logic (explicitly deferred via comment to `validators.py`). |
| API consistency | N/A — no HTTP-facing surface exists yet (no router, no schemas). Reported as not-applicable rather than inventing a finding, since nothing exists to be inconsistent. |

### Findings

| # | Category | Severity | Location | Description | Recommendation |
|---|---|---|---|---|---|
| F4 | data-integrity (OWASP A08-adjacent) | medium | `src/models.py`, `ShortUrl.status` / `RateLimitBucket.scope` | SQLAlchemy's `Enum` type defaults to `create_constraint=False`. SQLite has no native ENUM type, so without an explicit CHECK constraint, a raw/non-ORM `INSERT` (or a bug bypassing the ORM) could write an invalid status/scope string; the failure would then surface later, as a crash when the ORM tries to deserialize the bad value on read, not as a rejection at write time. | Set `create_constraint=True, validate_strings=True` on both `Enum(...)` columns so SQLite enforces a `CHECK` constraint at write time and the ORM validates on read as a second line of defense. |
| F5 | performance | low | `src/models.py`, `RateLimitBucket` | The only index was a single column on `client_ip`. The actual lookup `rate_limit.py` (Tasks 13/14) will perform is "count requests for this `client_ip` + `scope` within the current `window_start`" — a single-column index doesn't match that access pattern and forces a scan across that IP's full history as row count grows. | Replace the single-column index with a composite index on `(client_ip, scope, window_start)`, which also makes the standalone `client_ip` index redundant (removed to avoid maintaining two overlapping indexes). |

**Overall verdict:** `pass_with_findings` (2 findings, both medium/low, neither security-critical — no `critical` or `high` severity findings were present in this pass).

### Fix
- F4: added `create_constraint=True, validate_strings=True` to both `Enum(UrlStatus, ...)` and `Enum(RateLimitScope, ...)`.
- F5: replaced `client_ip`'s standalone `index=True` with a composite `Index("ix_rate_limit_lookup", "client_ip", "scope", "window_start")` in `__table_args__`.

### Validate
Extended the Module 1 smoke test with two new checks and re-ran the full suite against a live in-memory SQLite DB:

```
[PASS] ShortUrl insert with correct defaults (status=active, click_count=0, naive-UTC created_at)
[PASS] duplicate short_code raises IntegrityError (REQ-SHORT-003)
[PASS] expires_at persists as naive-UTC datetime, matching the documented convention
[PASS] RateLimitBucket <-> ShortUrl relationship works (REQ-SHORT-026)
[PASS] create-scope RateLimitBucket with null short_code_id persists (REQ-SHORT-025)
[PASS] invalid status value rejected by DB-level CHECK constraint (F4 fix)
[PASS] composite index ix_rate_limit_lookup exists on rate_limit_buckets (F5 fix)

=== MODULE 1 (Persistence Layer) VALIDATION: ALL CHECKS PASSED ===
```

F4 was validated adversarially: the test deliberately bypasses the ORM with a raw `INSERT ... VALUES (..., 'not_a_real_status', ...)` via `sqlalchemy.text()`, confirming the CHECK constraint actually rejects it — not just that the code compiles.

### Repeat check
No critical or high-severity findings were present in this pass, and re-reading the diff introduced by the F4/F5 fixes themselves surfaced no new issues (unlike the earlier F2 cycle, where the fix itself was buggy). **Loop terminates — no further review cycle required for this module.**

---

## Modules 2-8 — Full implementation (schemas, errors, validators, shortener, rate limiter, API layer) + full test suite

**Files:** `src/errors.py`, `src/schemas.py`, `src/validators.py`, `src/data/blocklist.txt`, `src/shortener.py`, `src/rate_limit.py`, `src/routers/urls.py`, `src/main.py`, all of `tests/`
**Trigger:** user chose to build all remaining modules in one pass rather than pause for per-module approval, specifically so the full test suite (Part 4) would have real code to run against.
**Requirement IDs:** all remaining REQ-SHORT-001 through REQ-SHORT-026.

### Generate
Implemented every remaining component from `docs/architecture-plan.md` in dependency order (schemas/errors → validators → shortener → rate limiter → API routes), then wrote 85 pytest tests across `tests/unit/`, `tests/integration/`, and `tests/api/` (including a dedicated `test_gherkin_scenarios.py` with one test per SCN-01…SCN-13 for direct traceability).

### Validate — run 1 (79 passed, 2 failed)

```
FAILED tests/api/test_create_endpoint.py::test_create_rejects_expires_at_not_strictly_future
FAILED tests/api/test_gherkin_scenarios.py::test_scn_08_reject_expiry_not_strictly_future
79 passed, 2 failed
```

Both failures were the same root cause: submitting `expires_at` equal to "now" was **accepted** (201) instead of rejected (400), violating REQ-SHORT-013.

### Root cause investigation
`validators.validate_expires_at()` normalized incoming tz-aware datetimes with `expires_at.astimezone(tz=None).replace(tzinfo=None)`, intending to convert to UTC before comparing against the naive-UTC `utcnow()` convention (see Task 1+2 entry above). **`astimezone(tz=None)` converts to the system's *local* timezone, not UTC** — the opposite of the comment above it. On this machine, that silently shifted an incoming UTC "now" timestamp forward by the local UTC offset, making an already-expired/current timestamp appear to be safely in the future.

### Fix
Changed `expires_at.astimezone(tz=None)` to `expires_at.astimezone(timezone.utc)` in `src/validators.py::validate_expires_at`, and added `timezone` to the module's imports.

### Validate — run 2 (81 passed, 0 failed)
Re-ran the full suite: both previously-failing tests passed, nothing else regressed.

### Coverage gap review and closure
An initial `pytest-cov` run showed 98% line coverage on `src/`, with three gaps:

| File:lines | What's there | Why it was uncovered |
|---|---|---|
| `validators.py:55` | second structural check (`parsed.netloc` empty) after the format regex | no test supplied a URL that passes the regex but has an empty host (e.g. `https:///path`) |
| `validators.py:105` | `is_malicious_or_private_host`'s "no hostname at all" branch | same class of input, never called directly with it |
| `errors.py:117` | the catch-all `Exception` handler (generic 500 response) | no test had ever triggered an unhandled exception |

The `errors.py` gap mattered most: it's the handler responsible for the security NFR "never leak stack traces/internal details in a 500 response" — an untested security control is an unverified claim, not a met requirement. Added three tests (`test_rejects_url_with_empty_netloc`, `test_rejects_url_with_no_hostname_at_all`, and `test_unexpected_exception_returns_structured_500_without_leaking_details`, the last one forcing a `RuntimeError` via monkeypatching and asserting the response body contains no exception type name or the word "Traceback"). A fourth, unrelated gap in `database.py` (the real `get_db()` generator, invisible to every other test because they all override it via `dependency_overrides`) was closed with a direct test of the dependency itself.

### Final validation
```
85 passed, 1 warning in 8.25s
TOTAL coverage: 100% (328/328 statements)
All 13 Gherkin scenarios (SCN-01..SCN-13) have a dedicated, passing test.
```

### What this cycle demonstrates (relevant to report Q3/Q10)
Two genuine, non-cosmetic bugs were caught in this phase, and both were caught only by *executing* the code, not by reading it:
1. The `sqlite:///:memory:` connection-pooling bug (documented inline in `src/database.py`'s comments) — surfaced as "no such table" on the second request in a manual sanity check, before the formal test suite even existed.
2. The `astimezone(tz=None)` timezone bug — surfaced only when `test_scn_08` actually ran with a real "now" timestamp; a static read of the code, or even the first (self-authored) code review, did not catch it, because the mistake reads as correct at a glance ("normalize to UTC... astimezone(tz=None)") unless you already know Python's specific semantics for that argument.
This reinforces the same conclusion as the Task 1+2 cycle: static self-review catches real issues, but execution-based validation caught defects that review did not, including on code written specifically to fix an earlier review finding.
