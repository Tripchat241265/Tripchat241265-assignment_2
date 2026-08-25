# Architecture & Implementation Plan — URL Shortener Service

Generated using `prompts/architect.yaml` (role: senior software architect).

**Inputs supplied to that prompt for this run:**

| Variable | Value |
|---|---|
| `spec_document` | `specs/url-shortener.yaml` (v1.0.0, 26 requirements) |
| `spec_reference` | `specs/url-shortener.yaml` |
| `tech_stack` | Python 3 + FastAPI + SQLAlchemy + SQLite + Pydantic + pytest |
| `constraints` | CON-01…CON-04 (fixed stack, no outbound calls during validation, single-instance/single-DB, no auth) |

No application code is produced in this document — only components, interfaces (signatures), data model, task breakdown, and sequencing, per the assignment's Part 3.1 scope.

---

## 1. Components / Modules

| Component | Module (planned path) | Responsibility |
|---|---|---|
| API Layer | `src/main.py`, `src/routers/urls.py` | Declares HTTP routes, parses requests via Pydantic schemas, invokes domain services, maps results/exceptions to HTTP status codes and JSON bodies. |
| Schema Layer | `src/schemas.py` | Pydantic request/response models for every endpoint; doubles as the JSON Schema source for schema-enforced generation (Part 3.3). |
| Validation Service | `src/validators.py` | Implements VR-01 through VR-05: URL format/length, expiry future-check, malicious/private-host check, duplicate-URL normalization and lookup. |
| Short Code Generator | `src/shortener.py` | Generates 6–8 char alphanumeric codes via a CSPRNG, retries on collision. |
| Rate Limiter | `src/rate_limit.py` | Per-client-IP request counting for creation and redirect endpoints, backed by `RATE_LIMIT_BUCKET`. |
| Persistence Layer | `src/models.py`, `src/database.py` | SQLAlchemy ORM models (`ShortUrl`, `RateLimitBucket`), engine/session management, indexes. |
| Error Handling | `src/errors.py` | Domain exception types and FastAPI exception handlers producing the structured `{error_code, message, details}` envelope. |
| Blocklist Data | `src/data/blocklist.txt` | Static list of malicious/disallowed hosts consulted by the Validation Service (CON-02: no live third-party lookups). |

These map 1:1 onto the entities and flow already visualized in `specs/diagrams/er-diagram.mmd` and `specs/diagrams/sequence.mmd`.

---

## 2. Data Model

Mirrors `specs/diagrams/er-diagram.mmd`, expressed at the implementation level (SQLAlchemy table design, no ORM code):

**`ShortUrl`**

| Field | Type | Constraints | Requirement(s) |
|---|---|---|---|
| `id` | UUID/int | PK | — |
| `short_code` | string(8) | unique, indexed | REQ-SHORT-002, 003 |
| `original_url` | string(2048) | not null | REQ-SHORT-014, 015 |
| `normalized_url` | string(2048) | indexed, used for duplicate lookup | REQ-SHORT-016, VR-04 |
| `status` | enum(active, expired, deleted) | not null, default active | REQ-SHORT-006, 018 |
| `expires_at` | datetime | nullable | REQ-SHORT-011, 012, 013 |
| `click_count` | integer | not null, default 0 | REQ-SHORT-007 |
| `last_accessed_at` | datetime | nullable | REQ-SHORT-008 |
| `last_referrer` | string | nullable | REQ-SHORT-009 |
| `created_at` | datetime | not null | REQ-SHORT-020 |
| `deleted_at` | datetime | nullable | REQ-SHORT-018 |

**`RateLimitBucket`**

| Field | Type | Constraints | Requirement(s) |
|---|---|---|---|
| `id` | UUID/int | PK | — |
| `client_ip` | string | indexed | REQ-SHORT-025, 026 |
| `scope` | enum(create, redirect) | not null | REQ-SHORT-025, 026 |
| `short_code_id` | FK -> ShortUrl.id | nullable (set only for redirect scope) | REQ-SHORT-026 |
| `window_start` | datetime | not null | REQ-SHORT-025, 026 |
| `request_count` | integer | not null, default 0 | REQ-SHORT-025, 026 |

---

## 3. Interfaces (signatures only — no implementation)

| Module | Signature |
|---|---|
| `validators.py` | `validate_create_payload(payload: ShortUrlCreateRequest) -> None` — raises `ValidationError` |
| `validators.py` | `is_malicious_or_private_host(url: str) -> bool` |
| `validators.py` | `normalize_url(url: str) -> str` |
| `validators.py` | `find_active_duplicate(db: Session, normalized_url: str) -> ShortUrl \| None` |
| `shortener.py` | `generate_unique_code(db: Session) -> str` — raises `CodeGenerationExhausted` after max retries |
| `rate_limit.py` | `check_and_increment(db: Session, client_ip: str, scope: str, short_code_id: str \| None) -> None` — raises `RateLimitExceeded` |
| `routers/urls.py` | `create_short_url(payload: ShortUrlCreateRequest, request: Request, db: Session) -> ShortUrlCreateResponse` |
| `routers/urls.py` | `redirect_short_url(code: str, request: Request, db: Session) -> RedirectResponse` |
| `routers/urls.py` | `get_url_analytics(code: str, db: Session) -> ShortUrlAnalyticsResponse` |
| `routers/urls.py` | `delete_short_url(code: str, db: Session) -> Response` |
| `errors.py` | `register_exception_handlers(app: FastAPI) -> None` |

---

## 4. API Surface (implementation-level summary)

Full request/response schemas and examples already live in `specs/url-shortener.yaml#api_contract`; this table only maps each contract endpoint to its handler:

| Method | Path | Handler | Module | Requirement(s) |
|---|---|---|---|---|
| POST | `/api/urls` | `create_short_url` | `routers/urls.py` | REQ-SHORT-001, 011, 019, 020 |
| GET | `/{code}` | `redirect_short_url` | `routers/urls.py` | REQ-SHORT-004, 005, 006, 007, 008, 009 |
| GET | `/api/urls/{code}` | `get_url_analytics` | `routers/urls.py` | REQ-SHORT-010 |
| DELETE | `/api/urls/{code}` | `delete_short_url` | `routers/urls.py` | REQ-SHORT-018 |

---

## 5. Module Dependency Graph

```
main.py
  └── routers/urls.py
        ├── schemas.py
        ├── validators.py
        │     └── data/blocklist.txt
        ├── shortener.py
        ├── rate_limit.py
        │     └── models.py
        ├── models.py
        ├── database.py
        └── errors.py
```

`models.py` and `database.py` have no dependency on any other project module (persistence is the foundation layer). `errors.py` is depended on by every handler but depends on nothing else, so it can be built independently and early.

---

## 6. External Package Dependencies

| Package | Purpose |
|---|---|
| `fastapi` | Web framework, routing, dependency injection |
| `uvicorn` | ASGI server to run the app |
| `sqlalchemy` | ORM / persistence layer |
| `pydantic` | Request/response validation, JSON Schema generation |
| `pytest` | Test runner (Part 4) |
| `httpx` | Required by FastAPI's `TestClient` for test requests |

No HTTP client library is added for outbound calls, deliberately — REQ-SHORT-021 requires that no request ever be made to a submitted `original_url`.

---

## 7. Data Flow

**Create flow** (`POST /api/urls`): `main.py` routes the request to `create_short_url`, which calls `validators.py` (format/length -> expiry -> blocklist/private-IP -> duplicate lookup, in that order, short-circuiting on first failure) via `models.py`/`database.py`, then `rate_limit.check_and_increment` (scope=create), then `shortener.generate_unique_code` (retrying against `models.py` until a free code is found), then persists the new `ShortUrl` row and returns `201`. Any raised domain exception is caught by the handlers registered in `errors.py` and converted to the appropriate `4xx` structured body. This exactly mirrors `specs/diagrams/sequence.mmd`.

**Redirect flow** (`GET /{code}`): `redirect_short_url` loads the `ShortUrl` row by `short_code`; if absent, `404`; if `status == expired` (or `expires_at` has just passed), transitions status and returns `410` without touching analytics fields (BR-05); if `status == deleted`, `404`; otherwise increments `click_count`, sets `last_accessed_at`/`last_referrer`, checks `rate_limit.check_and_increment` (scope=redirect), and issues a `302` to `original_url`. This mirrors the `Active`/`Expired` self-loops in `specs/diagrams/state-diagram.mmd`.

**Analytics flow** (`GET /api/urls/{code}`): pure read from `ShortUrl`, no side effects.

**Delete flow** (`DELETE /api/urls/{code}`): sets `status = deleted`, `deleted_at = now()`, returns `204`. No physical row deletion (BR-03).

---

## 8. Numbered Implementation Tasks

| # | Task | Module | Requirement IDs | Depends On | Acceptance Criteria | Est. Effort |
|---|---|---|---|---|---|---|
| 1 | Project & environment scaffolding: FastAPI app skeleton, SQLAlchemy engine/session bootstrap, pytest + `TestClient` config, `requirements.txt` | `main.py`, `database.py` | *(supporting work — no direct requirement ID)* | — | `uvicorn` boots the app; an empty pytest run collects with no errors. | 0.5h |
| 2 | Define `ShortUrl` and `RateLimitBucket` ORM models with the fields/constraints in Section 2, including a unique index on `short_code` | `models.py` | REQ-SHORT-002, 003, 007, 008, 009, 010, 011, 012, 018 | 1 | Tables create successfully; a uniqueness violation on `short_code` raises an integrity error. | 1.0h |
| 3 | Define Pydantic request/response schemas and the shared error envelope | `schemas.py`, `errors.py` | REQ-SHORT-019, 020 | 2 | Every schema's `.model_json_schema()` output is valid JSON Schema; a malformed request body triggers FastAPI's validation error, mapped to the `{error_code, message, details}` shape. | 0.5h |
| 4 | Implement `original_url` format and max-length validation (VR-01) | `validators.py` | REQ-SHORT-014, 015 | 3 | Non-http(s), malformed, or >2048-char URLs raise `ValidationError`; a 2048-char URL passes. | 0.5h |
| 5 | Implement `expires_at` future-check and null-default handling (VR-02) | `validators.py` | REQ-SHORT-011, 012, 013 | 3 | `expires_at` omitted defaults to null/never-expiring; a non-future `expires_at` raises `ValidationError`. | 0.5h |
| 6 | Implement malicious-host / private-IP / loopback / link-local rejection (VR-03), backed by the static blocklist | `validators.py`, `data/blocklist.txt` | REQ-SHORT-017, 021 | 3 | Blocklisted hosts and RFC1918/loopback/link-local literal IPs are rejected; no network call is made during the check. | 0.5h |
| 7 | Implement URL normalization and active-duplicate lookup (VR-04) | `validators.py` | REQ-SHORT-016 | 2, 3 | Submitting the same normalized URL twice while the first is active returns a conflict with the existing code; submitting after deletion/expiry does not conflict. | 0.5h |
| 8 | Implement CSPRNG short-code generation with DB-backed uniqueness retry | `shortener.py` | REQ-SHORT-002, 003, 022 | 2 | Generated codes match `^[A-Za-z0-9]{6,8}$`; forcing a collision (test double) triggers exactly one retry before success. | 0.5h |
| 9 | Implement `POST /api/urls`, wiring validators (4,5,6,7 in order) -> generator (8) -> persistence -> `201` response | `routers/urls.py`, `main.py` | REQ-SHORT-001, 011, 019, 020 | 4, 5, 6, 7, 8 | All Part 2 create-related Gherkin scenarios (SCN-01, 03, 04, 05, 08, 13) pass. | 1.0h |
| 10 | Implement `GET /{code}`: lookup, status branching (active/expired/deleted), analytics update, redirect | `routers/urls.py` | REQ-SHORT-004, 005, 006, 007, 008, 009 | 2 | SCN-02, 06, 07, 12 pass. | 1.0h |
| 11 | Implement `GET /api/urls/{code}` analytics retrieval | `routers/urls.py` | REQ-SHORT-010 | 2 | SCN-11 passes. | 0.5h |
| 12 | Implement `DELETE /api/urls/{code}` soft-delete transition | `routers/urls.py` | REQ-SHORT-018 | 2 | SCN-09 passes; a second DELETE on the same code returns 404. | 0.5h |
| 13 | Implement creation rate limiting (scope=create) | `rate_limit.py` | REQ-SHORT-025 | 2, 9 | SCN-10 passes; the 31st request in a 60s window returns 429 with `Retry-After`. | 0.75h |
| 14 | Implement redirect rate limiting (scope=redirect, per code) | `rate_limit.py` | REQ-SHORT-026 | 2, 10 | The 301st redirect for one code within 60s returns 429 and does not increment `click_count`. | 0.75h |
| 15 | Wire global FastAPI exception handlers so every endpoint (9–14) returns the structured error envelope consistently | `errors.py`, `main.py` | REQ-SHORT-019 | 9, 10, 11, 12, 13, 14 | Every non-2xx response across all endpoints, including unhandled 500s, contains `error_code`, `message`, `details`. | 0.5h |
| 16 | Rate-limit bucket housekeeping (purge/reset windows older than the limiting interval) | `rate_limit.py` | *(supporting work — prevents unbounded table growth)* | 13, 14 | `RATE_LIMIT_BUCKET` row count stays bounded over a simulated multi-window run. | 0.25h |
| 17 | Performance verification harness: sample p95 latency for create and redirect under nominal load | test/verification script | REQ-SHORT-023, 024 | 9, 10 | Measured p95 for redirect <= 100ms and for create <= 300ms under the stated load, or the gap is documented if not met. | 0.5h |

---

## 9. Requirement Coverage Matrix

Every requirement ID in `specs/url-shortener.yaml` is addressed by at least one task above:

| Requirement | Task(s) | Requirement | Task(s) |
|---|---|---|---|
| REQ-SHORT-001 | 9 | REQ-SHORT-014 | 4 |
| REQ-SHORT-002 | 2, 8 | REQ-SHORT-015 | 4 |
| REQ-SHORT-003 | 2, 8 | REQ-SHORT-016 | 7 |
| REQ-SHORT-004 | 10 | REQ-SHORT-017 | 6 |
| REQ-SHORT-005 | 10 | REQ-SHORT-018 | 2, 12 |
| REQ-SHORT-006 | 10 | REQ-SHORT-019 | 3, 9, 15 |
| REQ-SHORT-007 | 2, 10 | REQ-SHORT-020 | 3, 9 |
| REQ-SHORT-008 | 2, 10 | REQ-SHORT-021 | 6 |
| REQ-SHORT-009 | 2, 10 | REQ-SHORT-022 | 8 |
| REQ-SHORT-010 | 2, 11 | REQ-SHORT-023 | 17 |
| REQ-SHORT-011 | 2, 5, 9 | REQ-SHORT-024 | 17 |
| REQ-SHORT-012 | 2, 5 | REQ-SHORT-025 | 13 |
| REQ-SHORT-013 | 5 | REQ-SHORT-026 | 14 |

No requirement is orphaned; no task exists without either a requirement ID or an explicit "supporting work" label (per `architect.yaml`'s instruction not to mix untraceable work into requirement-driven tasks).

---

## 10. Implementation Order

Respecting the `Depends On` column above, tasks execute in this order (parallelizable tasks grouped on the same line):

1. Task 1 — scaffolding
2. Task 2 — data model
3. Task 3 — schemas & error envelope
4. Tasks 4, 5, 6, 7 — validators (independent of each other, can be built in any order or in parallel)
5. Task 8 — short code generator
6. Task 9 — create endpoint
7. Tasks 10, 11, 12 — redirect, analytics, delete endpoints (independent of each other)
8. Tasks 13, 14 — rate limiting (create, redirect)
9. Task 15 — global error-handler wiring (last, so it can catch every endpoint built so far)
10. Task 16 — rate-limit housekeeping
11. Task 17 — performance verification

This order matches the task-by-task, self-critique-per-task workflow mandated in `CLAUDE.md`: each task is implemented, reviewed with `prompts/code-reviewer.yaml`, fixed, and validated before the next begins.

---

## 11. Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| SQLite single-writer contention under concurrent create + rate-limit increments could violate the 100ms/300ms p95 targets (REQ-SHORT-023/024) at higher load. | Medium | Medium | Enable WAL mode, keep transactions short and single-statement where possible; explicitly bounded by CON-03 (single-instance) rather than solved for scale. |
| The static blocklist (VR-03) cannot catch newly-registered malicious domains — it gives partial, not comprehensive, protection. | High | Low–Medium | Documented as AS-01/CON-02; out of scope for this assignment by design, not an oversight. |
| Per-client-IP rate limiting is unreliable behind a shared NAT/proxy (false positives for co-located clients) since no `X-Forwarded-For` handling is specified. | Medium | Low | Documented as a known limitation; trusted-proxy header support is a candidate follow-up, not required by the current spec. |
| CSPRNG-generated 6-char codes have a non-zero birthday-collision rate as the table grows; an unbounded retry loop (Task 8) could stall under pathological exhaustion. | Low | Medium | Cap retries (e.g. 10 attempts) and escalate to 8-char codes on repeated collision, per REQ-SHORT-002's 6–8 char range. |
| `RATE_LIMIT_BUCKET` rows accumulate indefinitely without cleanup, degrading lookup performance over time. | Medium | Low | Task 16 adds housekeeping; flagged explicitly rather than left implicit. |
| Inconsistent URL normalization between the duplicate-check path (Task 7) and any future comparison logic could let a semantically-duplicate URL slip through. | Low | Medium | `normalize_url()` is a single shared function used by every code path that needs to compare URLs — no duplicated normalization logic. |

---

## 12. Effort Summary

| Phase | Tasks | Estimated Effort |
|---|---|---|
| Scaffolding & persistence | 1–2 | 1.5h |
| Schemas, errors, validators, generator | 3–8 | 3.0h |
| Endpoints | 9–12 | 3.0h |
| Rate limiting & hardening | 13–15 | 2.0h |
| Housekeeping & verification | 16–17 | 0.75h |
| **Total** | **1–17** | **~10.25h** |

This is a human-engineer-equivalent estimate for building the plan as specified from scratch; it is not a prediction of the AI-assisted wall-clock time for this assignment, which will be reported separately in `REPORT.md` (Q11).

---

## 13. Unresolved Requirements

None. All 26 requirements in `specs/url-shortener.yaml` are satisfiable within the fixed stack (Python 3 + FastAPI + SQLAlchemy + SQLite) and the stated constraints (CON-01…04). The only requirements carrying residual risk rather than an outright resolution gap are the performance targets (REQ-SHORT-023/024), which are architecturally supported (indexed lookups, short transactions) but only empirically confirmed by Task 17, not guaranteed by design alone — this is called out in Section 11, not hidden.
