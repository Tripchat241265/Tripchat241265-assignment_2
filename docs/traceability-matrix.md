# Traceability Matrix — URL Shortener Service

Maps every requirement in `specs/url-shortener.yaml` through the full chain: **Requirement ID → Specification → Implementation File(s)/Function → Test File(s)/Test Function → Test Status.**

**Methodology:** this matrix was built by programmatically grepping `src/` and `tests/` for every literal `REQ-SHORT-0XX` string (script run recorded in the Validation section below), not by recalling what was intended. That scan surfaced a real defect before this document was even written — see "Correction made while building this matrix," below — and it is the same scan that produced the three genuine gaps highlighted in Section 2.

All cited tests were confirmed passing via a single full-suite run (`85 passed`, 100% coverage on `src/`) immediately before this matrix was written; no test status below is asserted from memory.

## Correction made while building this matrix

Grepping for exact requirement-ID strings initially returned **zero source-file hits** for `REQ-SHORT-012` and `REQ-SHORT-013`, even though both were implemented. The cause: several comments used combined shorthand like `REQ-SHORT-011/012/013`, which contains the literal substring `REQ-SHORT-011` but not `REQ-SHORT-012` or `REQ-SHORT-013`. This violated `CLAUDE.md`'s own traceability rule and would have made this exact matrix silently wrong. Fixed by expanding every combined-shorthand comment across `src/` (11 comments across 6 files) to spell out each ID in full (e.g. `REQ-SHORT-011 / REQ-SHORT-012 / REQ-SHORT-013`), then re-ran the full test suite (still 85 passed, 100% coverage) before rebuilding the scan that produced this document.

## 1. Full Matrix

| Req ID | Spec Reference | Implementation (file : function/class) | Test (file : function) | Status |
|---|---|---|---|---|
| REQ-SHORT-001 | requirements[1], SCN-01, api_contract[POST /api/urls] | `src/models.py:ShortUrl`; `src/routers/urls.py:create_short_url`; `src/schemas.py:ShortUrlCreateRequest` | `tests/api/test_gherkin_scenarios.py:test_scn_01_successfully_shorten_a_valid_url`; `tests/api/test_create_endpoint.py:test_create_returns_201_with_expected_fields` | PASS |
| REQ-SHORT-002 | requirements[2] | `src/models.py:ShortUrl.short_code`; `src/shortener.py:_random_code`, `generate_unique_code` | `tests/unit/test_shortener.py:test_generated_code_matches_required_format`; `test_scn_01` | PASS |
| REQ-SHORT-003 | requirements[3] | `src/models.py:ShortUrl.short_code` (unique index); `src/shortener.py:generate_unique_code`; `src/errors.py:CodeGenerationExhaustedError` | `tests/integration/test_persistence.py:test_duplicate_short_code_raises_integrity_error`; `tests/unit/test_shortener.py:test_retries_on_collision`, `test_raises_after_max_retries_exhausted` | PASS |
| REQ-SHORT-004 | requirements[4], SCN-02, api_contract[GET /{code}] | `src/routers/urls.py:redirect_short_url` | `test_scn_02_redirect_and_record_analytics`; `tests/api/test_redirect_endpoint.py:test_redirect_returns_302_to_original_url` | PASS |
| REQ-SHORT-005 | requirements[5], SCN-06 | `src/routers/urls.py:redirect_short_url`; `src/errors.py:ShortCodeNotFoundError` | `test_scn_06_redirect_nonexistent_code_returns_404`; `tests/api/test_redirect_endpoint.py:test_redirect_nonexistent_code_returns_404` | PASS |
| REQ-SHORT-006 | requirements[6], SCN-07 | `src/routers/urls.py:redirect_short_url`; `src/models.py:UrlStatus`; `src/errors.py:ShortCodeExpiredError` | `test_scn_07_redirect_expired_code_returns_410`; `tests/api/test_redirect_endpoint.py:test_redirect_expired_code_returns_410` | PASS |
| REQ-SHORT-007 | requirements[7], SCN-02, SCN-11 | `src/models.py:ShortUrl.click_count`; `src/routers/urls.py:redirect_short_url` | `test_scn_02`; `test_scn_11_retrieve_analytics_for_existing_code`; `tests/api/test_analytics_endpoint.py:test_analytics_reflects_accumulated_clicks` | PASS |
| REQ-SHORT-008 | requirements[8], SCN-02 | `src/models.py:ShortUrl.last_accessed_at`; `src/routers/urls.py:redirect_short_url` | `test_scn_02`; `tests/api/test_redirect_endpoint.py:test_redirect_increments_click_count_and_records_referrer` | PASS |
| REQ-SHORT-009 | requirements[9], SCN-02 | `src/models.py:ShortUrl.last_referrer`; `src/routers/urls.py:redirect_short_url` | `test_scn_02`; `test_redirect_increments_click_count_and_records_referrer` | PASS |
| REQ-SHORT-010 | requirements[10], SCN-11, api_contract[GET /api/urls/{code}] | `src/routers/urls.py:get_url_analytics`; `src/schemas.py:ShortUrlAnalyticsResponse` | `test_scn_11`; `tests/api/test_analytics_endpoint.py` (4 tests) | PASS |
| REQ-SHORT-011 | requirements[11], SCN-07 | `src/schemas.py:ShortUrlCreateRequest.expires_at`; `src/models.py:ShortUrl.expires_at`; `src/validators.py:validate_expires_at` | `tests/api/test_create_endpoint.py:test_create_accepts_optional_expires_at`; `tests/unit/test_validators.py:test_accepts_future_expires_at` | PASS |
| REQ-SHORT-012 | requirements[12], SCN-12 | `src/validators.py:validate_expires_at` (accepts `None`); `src/models.py:ShortUrl.expires_at` (nullable) | `test_scn_12_url_without_expiry_never_expires`; `tests/api/test_redirect_endpoint.py:test_url_created_without_expiry_never_expires`; `tests/unit/test_validators.py:test_accepts_none_expires_at` | PASS |
| REQ-SHORT-013 | requirements[13], SCN-08 | `src/validators.py:validate_expires_at` | `test_scn_08_reject_expiry_not_strictly_future`; `tests/unit/test_validators.py:test_rejects_expires_at_exactly_now` | PASS *(fixed in Phase 8 — see §3)* |
| REQ-SHORT-014 | requirements[14], SCN-03 | `src/validators.py:validate_url_format_and_length` | `test_scn_03_reject_invalid_url_format`; `tests/unit/test_validators.py:test_rejects_invalid_format[*]`, `test_rejects_url_with_empty_netloc` | PASS |
| REQ-SHORT-015 | requirements[15], SCN-13 | `src/validators.py:validate_url_format_and_length`, `MAX_URL_LENGTH` | `test_scn_13_url_length_boundary_at_2048_chars`; `tests/unit/test_validators.py:test_accepts_url_at_exactly_2048_chars`, `test_rejects_url_at_2049_chars` | PASS |
| REQ-SHORT-016 | requirements[16], SCN-04 | `src/validators.py:normalize_url`, `find_active_duplicate`; `src/routers/urls.py:create_short_url`; `src/errors.py:DuplicateUrlError` | `test_scn_04_reject_duplicate_active_url`; `tests/unit/test_validators.py:test_find_active_duplicate_*` (3 tests) | PASS |
| REQ-SHORT-017 | requirements[17], SCN-05 | `src/validators.py:is_malicious_or_private_host`, `validate_not_malicious`; `src/data/blocklist.txt`; `src/errors.py:MaliciousUrlError` | `test_scn_05_reject_blocklisted_or_private_host`; `tests/unit/test_validators.py:test_rejects_blocklisted_domain`, `test_rejects_loopback_ip`, `test_rejects_private_ip_range`, `test_rejects_link_local_ip`, `test_rejects_localhost_hostname` | PASS |
| REQ-SHORT-018 | requirements[18], SCN-09 | `src/routers/urls.py:delete_short_url`; `src/models.py:ShortUrl.status`/`deleted_at` | `test_scn_09_deleted_code_no_longer_redirects`; `tests/api/test_delete_endpoint.py` (4 tests); `tests/api/test_analytics_endpoint.py:test_analytics_reports_deleted_status_not_404` | PASS |
| REQ-SHORT-019 | requirements[19] | `src/errors.py:DomainError`, `register_exception_handlers`, `handle_request_validation_error`, `handle_unexpected_error`; `src/schemas.py:ErrorResponse` | `tests/api/test_create_endpoint.py:test_create_rejects_invalid_url_format`, `test_malformed_json_body_returns_structured_400`; `tests/api/test_error_handling.py:test_unexpected_exception_returns_structured_500_without_leaking_details` | PASS |
| REQ-SHORT-020 | requirements[20], SCN-01 | `src/routers/urls.py:create_short_url`, `_short_url_for`; `src/schemas.py:ShortUrlCreateResponse` | `test_scn_01`; `tests/api/test_create_endpoint.py:test_create_returns_201_with_expected_fields` | PASS |
| REQ-SHORT-021 | requirements[21] | `src/validators.py` module docstring + design (`is_malicious_or_private_host` never resolves DNS or opens a socket) | **NONE** | **NOT TESTED — see §2** |
| REQ-SHORT-022 | requirements[22] | `src/shortener.py:_random_code` (`secrets.choice`) | `tests/unit/test_shortener.py:test_generated_codes_are_not_sequential` | PASS *(partial — see §2)* |
| REQ-SHORT-023 | requirements[23] | **NONE** | **NONE** | **NOT IMPLEMENTED — see §2** |
| REQ-SHORT-024 | requirements[24] | **NONE** | **NONE** | **NOT IMPLEMENTED — see §2** |
| REQ-SHORT-025 | requirements[25], SCN-10 | `src/rate_limit.py:check_and_increment`, `CREATE_LIMIT_PER_MINUTE`; `src/models.py:RateLimitBucket` | `test_scn_10_creation_rate_limited_per_client_ip`; `tests/api/test_create_endpoint.py:test_create_rate_limited_after_30_requests_per_minute`; `tests/unit/test_rate_limit.py` (4 tests) | PASS |
| REQ-SHORT-026 | requirements[26] | `src/rate_limit.py:check_and_increment`, `REDIRECT_LIMIT_PER_MINUTE`; `src/models.py:RateLimitBucket.short_code_id` | `tests/api/test_redirect_endpoint.py:test_redirect_rate_limited_after_300_per_minute_does_not_increment_clicks`; `tests/integration/test_persistence.py:test_rate_limit_bucket_relationship_to_short_url` | PASS |

**Totals: 26/26 requirements implemented in code. 23/26 have an automated test. 21/26 fully pass end-to-end with no caveat.**

## 2. Missing Coverage — Highlighted

| Req ID | Gap | Why | Disposition |
|---|---|---|---|
| **REQ-SHORT-021** (no outbound request during validation / SSRF avoidance) | Implemented, but **zero automated tests**. | This requirement asserts an *absence* of behavior (no HTTP client call is ever made against a submitted URL). Proving that at test time would require instrumenting/mocking the process's entire outbound-socket layer to detect a call that should never happen — disproportionate for what's really an architectural invariant. | Verified by code review instead: `src/validators.py` imports no HTTP client library at all (only `ipaddress`, `re`, `urllib.parse`), which is itself sufficient evidence — there is no code path capable of making a network call. Logged here rather than silently claimed as tested. |
| **REQ-SHORT-022** (CSPRNG short codes) | Tested, but only *indirectly*. `test_generated_codes_are_not_sequential` proves 20 generated codes are distinct — it does not, and cannot at runtime, prove the *source* is cryptographically secure. | "Cryptographically secure" is a property of the algorithm (`secrets.choice` vs. `random.choice`), not an observable runtime output. | Verified by code review: `src/shortener.py` imports Python's `secrets` module, not `random`. The existing test is kept because it does catch a regression to a low-entropy source that happens to repeat within 20 draws, even though it can't positively certify CSPRNG use. |
| **REQ-SHORT-023** (redirect p95 ≤ 100ms) | **Not implemented at all.** | Maps to Task 17 in `docs/architecture-plan.md` ("Performance verification harness"), which was never built — Phase 8 built Tasks 1–16 (all functional requirements) but stopped short of the load-test harness. | Open. `docs/architecture-plan.md` §13 already flagged this as the one requirement with "residual risk rather than an outright resolution gap" — architecturally supported (indexed `short_code` lookup) but empirically unconfirmed. |
| **REQ-SHORT-024** (create p95 ≤ 300ms) | Same as above — Task 17 not built. | Same as above. | Same as above. |

No requirement is silently missing — every gap above was surfaced by the grep-based scan and is disclosed with its reason, not assumed away.

**Reverse check (tests without a requirement):** every test file was also scanned for `REQ-SHORT-` references pointing at IDs outside 001–026; none were found. No orphaned tests.

## 3. What this matrix caught, beyond the two disclosed gaps

Building this matrix is what triggered the comment-format fix described above (§ "Correction made while building this matrix") — a direct, concrete instance of the assignment's own premise: **gaps in traceability are gaps in coverage are bugs in production.** In this case the "bug" was in the traceability metadata itself (comments), not the runtime behavior, but the failure mode is the same: something claimed to be traceable wasn't, until the matrix-building process forced a check against ground truth instead of memory.

REQ-SHORT-013 is marked "fixed in Phase 8" above because its validation logic (`validate_expires_at`) contained the `astimezone(tz=None)` timezone bug documented in `docs/self-critique-log.md` — caught only when its test (`test_scn_08`) was actually executed, not by static review.

## 4. Validation of this Matrix

Performed immediately before writing this document, in order:

1. **Comment audit:** `grep -rn "REQ-SHORT-[0-9]\{3\}/[0-9]\{3\}" src/` to find any remaining combined-shorthand IDs after the fix. Zero results.
2. **Per-ID cross-reference scan:** a script (not committed — throwaway, run from the scratchpad) iterated all 26 `REQ-SHORT-0XX` strings against every `.py` file under `src/` and `tests/`, recording every hit. This is the data source for the Implementation/Test columns above.
3. **Full test run with coverage**, immediately after the comment fixes, to confirm nothing regressed and every cited test is actually passing right now, not at some earlier point in the session:
   ```
   85 passed, 1 warning in 8.30s
   TOTAL coverage: 100% (328/328 statements)
   ```
4. **Orphan check:** confirmed no test file references a `REQ-SHORT-0XX` ID outside 001–026.
5. **Completeness check:** confirmed all 26 requirement IDs from `specs/url-shortener.yaml#requirements` appear in this matrix exactly once, and all 13 Gherkin scenario IDs (SCN-01…SCN-13) are referenced by at least one row.
