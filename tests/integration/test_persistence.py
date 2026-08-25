"""Integration tests for the persistence layer (formalizes the Phase 5/6
ad-hoc smoke test into the permanent pytest suite)."""

from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from src.models import RateLimitBucket, RateLimitScope, ShortUrl, UrlStatus, utcnow


@pytest.mark.integration
def test_short_url_insert_has_correct_defaults(db_session):
    row = ShortUrl(
        short_code="abc123",
        original_url="https://example.com/page",
        normalized_url="https://example.com/page",
    )
    db_session.add(row)
    db_session.commit()

    assert row.status == UrlStatus.ACTIVE
    assert row.click_count == 0
    assert row.created_at.tzinfo is None  # naive-UTC convention


@pytest.mark.integration
def test_duplicate_short_code_raises_integrity_error(db_session):
    # Validates: REQ-SHORT-003
    db_session.add(
        ShortUrl(short_code="abc123", original_url="https://a.com", normalized_url="https://a.com")
    )
    db_session.commit()

    db_session.add(
        ShortUrl(short_code="abc123", original_url="https://b.com", normalized_url="https://b.com")
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


@pytest.mark.integration
def test_invalid_status_rejected_by_check_constraint(db_session):
    # Validates: correctness fix F4 from docs/self-critique-log.md
    with pytest.raises(IntegrityError):
        db_session.execute(
            text(
                "INSERT INTO short_urls (short_code, original_url, normalized_url, status, "
                "click_count, created_at) VALUES ('bogus01', 'https://x.com', 'https://x.com', "
                "'not_a_real_status', 0, '2026-01-01 00:00:00')"
            )
        )
        db_session.commit()
    db_session.rollback()


@pytest.mark.integration
def test_composite_rate_limit_index_exists(db_session):
    # Validates: correctness fix F5 from docs/self-critique-log.md
    rows = db_session.execute(text("PRAGMA index_list('rate_limit_buckets')")).fetchall()
    index_names = {r[1] for r in rows}
    assert "ix_rate_limit_lookup" in index_names


@pytest.mark.integration
def test_rate_limit_bucket_relationship_to_short_url(db_session):
    # Validates: REQ-SHORT-026
    row = ShortUrl(
        short_code="rel0001", original_url="https://example.com", normalized_url="https://example.com"
    )
    db_session.add(row)
    db_session.commit()

    bucket = RateLimitBucket(
        client_ip="127.0.0.1",
        scope=RateLimitScope.REDIRECT,
        short_code_id=row.id,
        window_start=utcnow(),
        request_count=1,
    )
    db_session.add(bucket)
    db_session.commit()
    db_session.refresh(row)

    assert len(row.rate_limit_buckets) == 1


@pytest.mark.integration
@pytest.mark.edge_case
def test_create_scope_bucket_allows_null_short_code_id(db_session):
    # Validates: REQ-SHORT-025 (creation-scope buckets have no short code)
    bucket = RateLimitBucket(
        client_ip="127.0.0.1",
        scope=RateLimitScope.CREATE,
        short_code_id=None,
        window_start=utcnow(),
        request_count=1,
    )
    db_session.add(bucket)
    db_session.commit()  # no error expected


@pytest.mark.integration
@pytest.mark.edge_case
def test_expires_at_persists_as_naive_utc(db_session):
    future = utcnow() + timedelta(days=1)
    row = ShortUrl(
        short_code="exp0001",
        original_url="https://example.com/exp",
        normalized_url="https://example.com/exp",
        expires_at=future,
    )
    db_session.add(row)
    db_session.commit()
    db_session.refresh(row)

    assert row.expires_at is not None
    assert row.expires_at.tzinfo is None
