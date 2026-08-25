# URL Shortener Service — Spec-Driven Feature Factory

A URL shortener service built using **spec-driven development (SDD)**: formal
specification first, then AI-generated implementation, then auto-generated
tests, with full requirement → code → test traceability.

This repository is the completed deliverable for *Week 2 — The Spec-Driven
Feature Factory* (Claude Code: AI-Augmented Software Engineering). The goal
was not just a working URL shortener, but a demonstrable process: YAML
prompt library → structured spec → implementation plan → traceable code →
auto-generated tests → validation → traceability matrix → report.

**For the full write-up (architecture, testing results, all 12 assignment
questions answered with evidence), see [`REPORT.md`](REPORT.md).**

## Feature Scope

| Capability | Description |
|---|---|
| Core | Shorten long URLs into unique short codes (e.g. `abc123`) |
| Redirect | Visiting a short URL redirects to the original URL |
| Analytics | Tracks click count, last-accessed timestamp, referrer |
| Expiry | URLs may have an optional expiration date |
| Validation | Rejects invalid URLs, duplicates, and malicious links |
| API | RESTful API with structured, proper error responses |

## Tech Stack

- **Language/Framework:** Python 3 + FastAPI
- **Persistence:** SQLite via SQLAlchemy (naive-UTC datetime convention — see `src/models.py`)
- **Validation/Schemas:** Pydantic (also used for JSON Schema enforcement, see `docs/json-schema-validation.md`)
- **Testing:** pytest + FastAPI `TestClient`, 85 tests, 100% line coverage on `src/`

Rationale documented in `docs/architecture-plan.md`.

## Running the Service

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt
uvicorn src.main:app --reload
```

The API is served at `http://127.0.0.1:8000`; interactive docs at `/docs`.

## Running the Tests

```bash
pytest                                    # full suite
pytest -m validation                      # only validation-focused tests
pytest -m edge_case                       # only edge-case tests
pytest --cov=src --cov-report=term-missing  # with coverage
pytest tests/api/test_gherkin_scenarios.py  # one test per Gherkin scenario, SCN-01..SCN-13
```

## API Summary

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/urls` | Create a short URL |
| `GET` | `/{code}` | Redirect to the original URL |
| `GET` | `/api/urls/{code}` | Retrieve analytics/metadata |
| `DELETE` | `/api/urls/{code}` | Soft-delete a short URL |

Full contract with request/response schemas and examples: `specs/url-shortener.yaml#api_contract`.

## Process (Spec-Driven Development)

1. **YAML Prompt Library** (`prompts/`) — 4 reusable, versioned prompt
   templates for each role in the pipeline (product analyst, architect,
   security reviewer, QA engineer).
2. **Structured Specification** (`specs/url-shortener.yaml`) — 26
   SHALL/MUST requirements, 13 Gherkin scenarios, an OpenAPI-style
   contract, validation/business rules, assumptions, constraints, and NFRs.
   Visualized with 3 Mermaid diagrams (`specs/diagrams/`).
3. **Spec-Driven Implementation** (`src/`) — 8 components implemented
   task-by-task per `docs/architecture-plan.md`, every file traceable to a
   requirement ID (`# REQ-SHORT-0XX`), refined through a generate → review
   → fix → validate self-critique loop (`docs/self-critique-log.md`) that
   caught two genuine runtime bugs.
4. **Test Generation & Validation** (`tests/`) — 85 tests across
   unit/integration/API/validation/edge-case categories, covering all 13
   Gherkin scenarios, with results tracked in a requirement → code → test
   traceability matrix (`docs/traceability-matrix.md`).

## Repository Structure

```
url-shortener/
├── prompts/                    4 YAML prompt templates
│   ├── spec-writer.yaml
│   ├── architect.yaml
│   ├── code-reviewer.yaml
│   └── test-generator.yaml
├── specs/
│   ├── url-shortener.yaml      Full structured specification
│   └── diagrams/                Mermaid sequence / ER / state diagrams
├── src/                         FastAPI implementation (8 components)
│   ├── main.py, database.py, models.py, schemas.py
│   ├── validators.py, shortener.py, rate_limit.py, errors.py
│   ├── routers/urls.py
│   └── data/blocklist.txt
├── tests/                       85 tests: unit/, integration/, api/
├── docs/
│   ├── architecture-plan.md         Implementation plan, task breakdown
│   ├── self-critique-log.md         Generate→Review→Fix→Validate cycles
│   ├── json-schema-validation.md    Schema-enforcement deliverable
│   └── traceability-matrix.md       Requirement→code→test→status
├── REPORT.md                    Full report + Q1-Q12 answers
├── README.md                    This file
├── CLAUDE.md                    Conventions and guidance for AI-assisted work
├── requirements.txt
├── pytest.ini
└── .gitignore
```

## Status

- [x] Phase 1 — Repository bootstrap
- [x] Phase 2 — YAML prompt library
- [x] Phase 3 — Structured specification (spec + diagrams)
- [x] Phase 4 — Implementation plan (`docs/architecture-plan.md`)
- [x] Phase 5-8 — Spec-driven implementation + self-critique loop + full test suite
- [x] Phase 9 — Traceability matrix
- [x] Phase 10 — Final documentation (`REPORT.md`, this file)

## Reference Implementations (studied, not copied)

- [YOURLS](https://github.com/YOURLS/YOURLS) — mature PHP URL shortener
- [kutt](https://github.com/thedevs-network/kutt) — Node.js/TypeScript URL shortener
- [tiny-url](https://github.com/chhpt/tiny-url) — minimal Go URL shortener
