"""
Rate Limiter (docs/architecture-plan.md, Tasks 13/14/16). Fixed-window
(per-minute) counting, backed by RateLimitBucket. Per the caveat documented
on RateLimitBucket in src/models.py, this module queries-then-increments
defensively rather than relying on the DB unique constraint to prevent
duplicate windows.
"""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy.orm import Session

from src.errors import RateLimitExceededError
from src.models import RateLimitBucket, RateLimitScope, utcnow

CREATE_LIMIT_PER_MINUTE = 30  # REQ-SHORT-025
REDIRECT_LIMIT_PER_MINUTE = 300  # REQ-SHORT-026


def _current_window_start():
    now = utcnow()
    return now.replace(second=0, microsecond=0)


def check_and_increment(
    db: Session,
    client_ip: str,
    scope: RateLimitScope,
    limit: int,
    short_code_id: int | None = None,
) -> None:
    """Raises RateLimitExceededError if the client has exceeded `limit`
    requests in the current one-minute window for this scope (+ code, for
    redirect scope)."""
    window_start = _current_window_start()

    bucket = (
        db.query(RateLimitBucket)
        .filter(
            RateLimitBucket.client_ip == client_ip,
            RateLimitBucket.scope == scope,
            RateLimitBucket.short_code_id == short_code_id,
            RateLimitBucket.window_start == window_start,
        )
        .first()
    )

    if bucket is None:
        bucket = RateLimitBucket(
            client_ip=client_ip,
            scope=scope,
            short_code_id=short_code_id,
            window_start=window_start,
            request_count=0,
        )
        db.add(bucket)

    if bucket.request_count >= limit:
        retry_after = int((window_start + timedelta(minutes=1) - utcnow()).total_seconds())
        raise RateLimitExceededError(
            "Rate limit exceeded",
            {"retry_after_seconds": max(retry_after, 1)},
        )

    bucket.request_count += 1
    db.commit()


def purge_old_buckets(db: Session, older_than_minutes: int = 5) -> int:
    """Task 16 (supporting work): housekeeping to keep the table bounded.
    Not wired to a scheduler in this assignment's scope -- callable
    on-demand or from an external cron."""
    cutoff = utcnow() - timedelta(minutes=older_than_minutes)
    deleted = (
        db.query(RateLimitBucket).filter(RateLimitBucket.window_start < cutoff).delete()
    )
    db.commit()
    return deleted
