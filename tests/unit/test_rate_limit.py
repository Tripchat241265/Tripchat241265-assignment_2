"""Unit tests for src/rate_limit.py. REQ-SHORT-025/026."""

from datetime import timedelta

import pytest

from src.errors import RateLimitExceededError
from src.models import RateLimitBucket, RateLimitScope, utcnow
from src.rate_limit import check_and_increment, purge_old_buckets


@pytest.mark.unit
def test_allows_requests_under_the_limit(db_session):
    for _ in range(5):
        check_and_increment(db_session, "1.2.3.4", RateLimitScope.CREATE, limit=5)
    # no exception raised for the 5 calls within a limit of 5


@pytest.mark.unit
@pytest.mark.edge_case
def test_blocks_the_request_that_exceeds_the_limit(db_session):
    # Validates: REQ-SHORT-025, SCN-10
    for _ in range(30):
        check_and_increment(db_session, "1.2.3.4", RateLimitScope.CREATE, limit=30)

    with pytest.raises(RateLimitExceededError) as exc_info:
        check_and_increment(db_session, "1.2.3.4", RateLimitScope.CREATE, limit=30)

    assert "retry_after_seconds" in exc_info.value.details


@pytest.mark.unit
def test_create_and_redirect_scopes_are_independent(db_session):
    for _ in range(5):
        check_and_increment(db_session, "1.2.3.4", RateLimitScope.CREATE, limit=5)
    # Exhausting the CREATE scope must not affect the REDIRECT scope for
    # the same client_ip.
    check_and_increment(db_session, "1.2.3.4", RateLimitScope.REDIRECT, limit=5)


@pytest.mark.unit
def test_different_client_ips_have_independent_buckets(db_session):
    for _ in range(30):
        check_and_increment(db_session, "1.1.1.1", RateLimitScope.CREATE, limit=30)
    # A different IP must not be affected by 1.1.1.1's exhausted bucket.
    check_and_increment(db_session, "2.2.2.2", RateLimitScope.CREATE, limit=30)


@pytest.mark.unit
def test_redirect_scope_is_per_short_code(db_session):
    for _ in range(300):
        check_and_increment(
            db_session, "1.2.3.4", RateLimitScope.REDIRECT, limit=300, short_code_id=1
        )
    # A different short_code_id for the same IP must have its own bucket.
    check_and_increment(db_session, "1.2.3.4", RateLimitScope.REDIRECT, limit=300, short_code_id=2)


@pytest.mark.unit
def test_purge_old_buckets_removes_only_stale_rows(db_session):
    old = RateLimitBucket(
        client_ip="1.2.3.4",
        scope=RateLimitScope.CREATE,
        window_start=utcnow() - timedelta(minutes=10),
        request_count=1,
    )
    recent = RateLimitBucket(
        client_ip="1.2.3.4",
        scope=RateLimitScope.CREATE,
        window_start=utcnow(),
        request_count=1,
    )
    db_session.add_all([old, recent])
    db_session.commit()

    deleted_count = purge_old_buckets(db_session, older_than_minutes=5)

    assert deleted_count == 1
    remaining = db_session.query(RateLimitBucket).all()
    assert len(remaining) == 1
    assert remaining[0].window_start == recent.window_start
