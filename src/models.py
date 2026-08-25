"""
ORM models for the URL Shortener service (docs/architecture-plan.md, Task 2).

Mirrors specs/diagrams/er-diagram.mmd. Field-level comments cite the exact
requirement ID(s) each column exists to satisfy, per CLAUDE.md's
traceability rule.
"""

from __future__ import annotations

import enum
from datetime import datetime, timezone

from sqlalchemy import DateTime, Enum, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database import Base


def utcnow() -> datetime:
    # NOTE: stored as a NAIVE datetime, deliberately. SQLite has no native
    # timezone-aware column type; an earlier version of this model used
    # DateTime(timezone=True), but the Module 1 smoke test proved tzinfo
    # does not survive a round-trip through SQLite (it silently comes back
    # naive on reload). The convention across this codebase is therefore
    # "naive datetime, always UTC" rather than a tz-aware type that quietly
    # degrades. Every comparison against "now" elsewhere (validators.py,
    # routers/urls.py) MUST use this same helper.
    return datetime.now(timezone.utc).replace(tzinfo=None)


class UrlStatus(str, enum.Enum):
    ACTIVE = "active"
    EXPIRED = "expired"
    DELETED = "deleted"


class RateLimitScope(str, enum.Enum):
    CREATE = "create"
    REDIRECT = "redirect"


class ShortUrl(Base):
    """REQ-SHORT-001: core entity representing one shortened URL."""

    __tablename__ = "short_urls"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    # REQ-SHORT-002: 6-8 alphanumeric characters.
    # REQ-SHORT-003: uniqueness enforced at the database level.
    short_code: Mapped[str] = mapped_column(String(8), unique=True, index=True, nullable=False)

    # REQ-SHORT-014: valid http/https URL.
    # REQ-SHORT-015: max 2048 chars. NOTE: SQLite does not enforce VARCHAR
    # length at the engine level (unlike Postgres/MySQL); the 2048 cap here
    # is documentation of intent only. The actual limit MUST be enforced in
    # validators.py (Task 4) before a row is ever created.
    original_url: Mapped[str] = mapped_column(String(2048), nullable=False)

    # REQ-SHORT-016 / VR-04: normalized form used for duplicate detection.
    normalized_url: Mapped[str] = mapped_column(String(2048), index=True, nullable=False)

    # REQ-SHORT-006 (expiry) / REQ-SHORT-018 (deletion) lifecycle state.
    # create_constraint=True adds a DB-level CHECK on SQLite (which has no
    # native ENUM type and, by default, would accept any string written
    # outside the ORM); validate_strings=True rejects invalid values on the
    # Python side too, so a corrupt row fails loudly on load rather than
    # silently misbehaving.
    status: Mapped[UrlStatus] = mapped_column(
        Enum(UrlStatus, create_constraint=True, validate_strings=True),
        nullable=False,
        default=UrlStatus.ACTIVE,
    )

    # REQ-SHORT-011 / REQ-SHORT-012 / REQ-SHORT-013: optional expiry, must
    # be strictly future at creation time; null means the URL never expires.
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(), nullable=True)

    # REQ-SHORT-007: cumulative click count.
    click_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # REQ-SHORT-008: timestamp of most recent successful redirect.
    last_accessed_at: Mapped[datetime | None] = mapped_column(
        DateTime(), nullable=True
    )

    # REQ-SHORT-009: Referer header of the most recent successful redirect.
    # Length enforcement (truncation) is a validators.py/handler concern,
    # same caveat as original_url above.
    last_referrer: Mapped[str | None] = mapped_column(String(2048), nullable=True)

    # REQ-SHORT-020: creation timestamp returned on the create response.
    created_at: Mapped[datetime] = mapped_column(
        DateTime(), nullable=False, default=utcnow
    )

    # REQ-SHORT-018: set when the record transitions to the deleted state.
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(), nullable=True)

    rate_limit_buckets: Mapped[list["RateLimitBucket"]] = relationship(
        back_populates="short_url"
    )


class RateLimitBucket(Base):
    """REQ-SHORT-025 / REQ-SHORT-026: per-client-IP request counters for rate limiting."""

    __tablename__ = "rate_limit_buckets"
    __table_args__ = (
        # NOTE: SQL treats NULL as distinct-from-NULL in unique indexes, so
        # this constraint does NOT guarantee at most one row per
        # (client_ip, scope, window) when short_code_id is NULL (the
        # create-scope case). rate_limit.py (Tasks 13/14) must not rely on
        # this constraint alone for that invariant — it queries-then-
        # increments defensively instead.
        UniqueConstraint(
            "client_ip", "scope", "short_code_id", "window_start", name="uq_rate_limit_window"
        ),
        # REQ-SHORT-025 / REQ-SHORT-026: rate_limit.py's actual lookup is "count/sum
        # requests for this client_ip + scope within the current window" —
        # a lone single-column index on client_ip forces a scan across that
        # IP's full row history. This composite index matches the real
        # query shape.
        Index("ix_rate_limit_lookup", "client_ip", "scope", "window_start"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    # REQ-SHORT-025 / REQ-SHORT-026: the identity the limit is enforced against.
    client_ip: Mapped[str] = mapped_column(String(64), nullable=False)

    # REQ-SHORT-025 (create) vs REQ-SHORT-026 (redirect) scope.
    # See status column above for why create_constraint/validate_strings
    # are set on every Enum column in this codebase.
    scope: Mapped[RateLimitScope] = mapped_column(
        Enum(RateLimitScope, create_constraint=True, validate_strings=True), nullable=False
    )

    # REQ-SHORT-026: redirect-scope buckets are tied to one short URL;
    # create-scope buckets leave this null (docs/architecture-plan.md, Sec. 2).
    short_code_id: Mapped[int | None] = mapped_column(
        ForeignKey("short_urls.id"), nullable=True
    )

    window_start: Mapped[datetime] = mapped_column(DateTime(), nullable=False)
    request_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    short_url: Mapped["ShortUrl | None"] = relationship(back_populates="rate_limit_buckets")
