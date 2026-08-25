"""
Pydantic request/response schemas (docs/architecture-plan.md, Task 3).
Mirrors specs/url-shortener.yaml#api_contract. original_url is kept as a
plain str (not Pydantic's HttpUrl) deliberately -- HttpUrl silently
normalizes values (e.g. adds a trailing slash), which would break
REQ-SHORT-020's requirement that original_url be returned exactly as
submitted. Format/length validation is instead performed explicitly in
validators.py, per the architecture plan's separation of concerns.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ShortUrlCreateRequest(BaseModel):
    """REQ-SHORT-001 / REQ-SHORT-011: create-request body."""

    original_url: str = Field(..., max_length=4096)
    expires_at: datetime | None = None


class ShortUrlCreateResponse(BaseModel):
    """REQ-SHORT-020: successful create response."""

    model_config = ConfigDict(from_attributes=True)

    short_code: str
    short_url: str
    original_url: str
    expires_at: datetime | None
    created_at: datetime


class ShortUrlAnalyticsResponse(BaseModel):
    """REQ-SHORT-010: analytics/metadata response."""

    model_config = ConfigDict(from_attributes=True)

    short_code: str
    original_url: str
    status: str
    click_count: int
    last_accessed_at: datetime | None
    last_referrer: str | None
    expires_at: datetime | None
    created_at: datetime


class ErrorResponse(BaseModel):
    """REQ-SHORT-019: structured error envelope used by every endpoint."""

    error_code: str
    message: str
    details: dict
