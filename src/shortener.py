"""Short Code Generator (docs/architecture-plan.md, Task 8)."""

from __future__ import annotations

import secrets
import string

from sqlalchemy.orm import Session

from src.errors import CodeGenerationExhaustedError

_ALPHABET = string.ascii_letters + string.digits  # REQ-SHORT-002
_SHORT_LEN = 6
_LONG_LEN = 8
_MAX_RETRIES = 10
_ESCALATE_AFTER = 5  # switch from 6 to 8 chars after this many collisions


def _random_code(length: int) -> str:
    # REQ-SHORT-022: cryptographically secure random source, not a
    # predictable sequence such as an incrementing counter.
    return "".join(secrets.choice(_ALPHABET) for _ in range(length))


def generate_unique_code(db: Session) -> str:
    """REQ-SHORT-002 / REQ-SHORT-003: generate a 6-8 char alphanumeric code guaranteed
    unique against the current table contents, retrying on collision."""
    from src.models import ShortUrl  # local import avoids a circular import

    for attempt in range(_MAX_RETRIES):
        length = _SHORT_LEN if attempt < _ESCALATE_AFTER else _LONG_LEN
        candidate = _random_code(length)
        exists = db.query(ShortUrl.id).filter(ShortUrl.short_code == candidate).first()
        if exists is None:
            return candidate
    raise CodeGenerationExhaustedError(
        "Could not generate a unique short code after maximum retries",
        {"max_retries": _MAX_RETRIES},
    )
