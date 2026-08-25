"""
API Layer (docs/architecture-plan.md, Tasks 9-12). Two routers:
`api_router` (prefix /api/urls: create, analytics, delete) and
`redirect_router` (root-level GET /{code}). Kept in one file because both
are the "urls" domain's HTTP surface; split into two routers only because
their path prefixes differ (see specs/url-shortener.yaml#api_contract).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse, Response
from sqlalchemy.orm import Session

from src import rate_limit, shortener, validators
from src.database import get_db
from src.errors import DuplicateUrlError, ShortCodeExpiredError, ShortCodeNotFoundError
from src.models import RateLimitScope, ShortUrl, UrlStatus, utcnow
from src.schemas import ShortUrlAnalyticsResponse, ShortUrlCreateRequest, ShortUrlCreateResponse

api_router = APIRouter(prefix="/api/urls", tags=["urls"])
redirect_router = APIRouter(tags=["redirect"])

_SHORT_CODE_PATTERN_LEN = (6, 8)


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _short_url_for(request: Request, code: str) -> str:
    return f"{request.base_url}{code}"


# REQ-SHORT-001 / REQ-SHORT-011 / REQ-SHORT-019 / REQ-SHORT-020: create a new short URL.
@api_router.post("", response_model=ShortUrlCreateResponse, status_code=201)
def create_short_url(
    payload: ShortUrlCreateRequest, request: Request, db: Session = Depends(get_db)
) -> ShortUrl:
    # Rate limiting checked first (cheap, protects against abuse before
    # spending validation effort) -- an ordering choice not dictated by
    # specs/diagrams/sequence.mmd, which focuses on the validation pipeline.
    rate_limit.check_and_increment(
        db, _client_ip(request), RateLimitScope.CREATE, rate_limit.CREATE_LIMIT_PER_MINUTE
    )

    validators.validate_create_payload(payload.original_url, payload.expires_at)
    validators.validate_not_malicious(payload.original_url)

    normalized = validators.normalize_url(payload.original_url)
    existing = validators.find_active_duplicate(db, normalized)
    if existing is not None:
        raise DuplicateUrlError(
            "This URL has already been shortened",
            {"existing_short_code": existing.short_code},
        )

    code = shortener.generate_unique_code(db)
    record = ShortUrl(
        short_code=code,
        original_url=payload.original_url,
        normalized_url=normalized,
        expires_at=payload.expires_at,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return ShortUrlCreateResponse(
        short_code=record.short_code,
        short_url=_short_url_for(request, record.short_code),
        original_url=record.original_url,
        expires_at=record.expires_at,
        created_at=record.created_at,
    )


# REQ-SHORT-004 / REQ-SHORT-005 / REQ-SHORT-006 / REQ-SHORT-007 / REQ-SHORT-008 / REQ-SHORT-009: redirect to the original URL.
@redirect_router.get("/{code}")
def redirect_short_url(code: str, request: Request, db: Session = Depends(get_db)):
    if not (
        _SHORT_CODE_PATTERN_LEN[0] <= len(code) <= _SHORT_CODE_PATTERN_LEN[1]
        and code.isalnum()
    ):
        # VR-05: malformed code is indistinguishable from nonexistent code.
        raise ShortCodeNotFoundError("No such short code", {})

    record = db.query(ShortUrl).filter(ShortUrl.short_code == code).first()
    if record is None or record.status == UrlStatus.DELETED:
        raise ShortCodeNotFoundError("No such short code", {})

    if record.status == UrlStatus.ACTIVE and record.expires_at is not None:
        if record.expires_at <= utcnow():
            record.status = UrlStatus.EXPIRED
            db.commit()

    if record.status == UrlStatus.EXPIRED:
        raise ShortCodeExpiredError(
            "This short URL has expired", {"expired_at": record.expires_at.isoformat()}
        )

    # BR-05: rate-limited requests must not increment analytics.
    rate_limit.check_and_increment(
        db,
        _client_ip(request),
        RateLimitScope.REDIRECT,
        rate_limit.REDIRECT_LIMIT_PER_MINUTE,
        short_code_id=record.id,
    )

    record.click_count += 1
    record.last_accessed_at = utcnow()
    record.last_referrer = request.headers.get("referer")
    db.commit()

    return RedirectResponse(url=record.original_url, status_code=302)


# REQ-SHORT-010: retrieve analytics/metadata for a short code.
@api_router.get("/{code}", response_model=ShortUrlAnalyticsResponse)
def get_url_analytics(code: str, db: Session = Depends(get_db)) -> ShortUrl:
    record = db.query(ShortUrl).filter(ShortUrl.short_code == code).first()
    if record is None:
        raise ShortCodeNotFoundError("No such short code", {})
    return record


# REQ-SHORT-018: delete a short URL (soft transition to the deleted state).
@api_router.delete("/{code}", status_code=204)
def delete_short_url(code: str, db: Session = Depends(get_db)) -> Response:
    record = db.query(ShortUrl).filter(ShortUrl.short_code == code).first()
    if record is None or record.status == UrlStatus.DELETED:
        raise ShortCodeNotFoundError("No such short code", {})

    record.status = UrlStatus.DELETED  # BR-03: soft delete, not a row purge.
    record.deleted_at = utcnow()
    db.commit()
    return Response(status_code=204)
