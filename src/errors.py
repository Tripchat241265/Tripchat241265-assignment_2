"""
Domain exceptions and FastAPI exception handlers (docs/architecture-plan.md,
Task 3 / Task 15). Every error response returned by the API SHALL be a JSON
object with error_code, message, and details -- REQ-SHORT-019.
"""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class DomainError(Exception):
    """Base class for all domain-level errors carrying a structured body."""

    status_code: int = 400
    error_code: str = "DOMAIN_ERROR"

    def __init__(self, message: str, details: dict | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class ValidationError(DomainError):
    """REQ-SHORT-013 / REQ-SHORT-014 / REQ-SHORT-015: original_url or expires_at failed validation."""

    status_code = 400
    error_code = "VALIDATION_ERROR"


class MaliciousUrlError(DomainError):
    """REQ-SHORT-017: original_url targets a blocklisted/private/loopback host."""

    status_code = 400
    error_code = "MALICIOUS_URL_REJECTED"


class DuplicateUrlError(DomainError):
    """REQ-SHORT-016: original_url already has an active short code."""

    status_code = 409
    error_code = "DUPLICATE_URL"


class ShortCodeNotFoundError(DomainError):
    """REQ-SHORT-005: short code does not exist (or is malformed, VR-05)."""

    status_code = 404
    error_code = "SHORT_CODE_NOT_FOUND"


class ShortCodeExpiredError(DomainError):
    """REQ-SHORT-006: short code's expiration date has passed."""

    status_code = 410
    error_code = "SHORT_CODE_EXPIRED"


class RateLimitExceededError(DomainError):
    """REQ-SHORT-025 / REQ-SHORT-026: client exceeded the request rate limit."""

    status_code = 429
    error_code = "RATE_LIMIT_EXCEEDED"


class CodeGenerationExhaustedError(DomainError):
    """REQ-SHORT-003: could not find a unique short code after max retries."""

    status_code = 500
    error_code = "CODE_GENERATION_EXHAUSTED"


def _error_body(error_code: str, message: str, details: dict) -> dict:
    return {"error_code": error_code, "message": message, "details": details}


def register_exception_handlers(app: FastAPI) -> None:
    """REQ-SHORT-019: wire every error path to the same structured envelope."""

    @app.exception_handler(DomainError)
    async def handle_domain_error(request: Request, exc: DomainError) -> JSONResponse:
        response = JSONResponse(
            status_code=exc.status_code,
            content=_error_body(exc.error_code, exc.message, exc.details),
        )
        if isinstance(exc, RateLimitExceededError):
            retry_after = exc.details.get("retry_after_seconds")
            if retry_after is not None:
                response.headers["Retry-After"] = str(retry_after)
        return response

    @app.exception_handler(RequestValidationError)
    async def handle_request_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        # Pydantic/FastAPI's own validation errors (malformed JSON, wrong
        # types) must still conform to the REQ-SHORT-019 envelope rather
        # than FastAPI's default {"detail": [...]} shape.
        first_error = exc.errors()[0] if exc.errors() else {}
        field = ".".join(str(p) for p in first_error.get("loc", []) if p != "body")
        return JSONResponse(
            status_code=400,
            content=_error_body(
                "VALIDATION_ERROR",
                first_error.get("msg", "Invalid request body"),
                {"field": field or "unknown"},
            ),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        # Security NFR: never leak stack traces, file paths, or SQL in the
        # response body -- log server-side (left to the ASGI server's own
        # logging in this assignment's scope) and return a generic body.
        return JSONResponse(
            status_code=500,
            content=_error_body("INTERNAL_ERROR", "An unexpected error occurred", {}),
        )
