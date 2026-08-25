"""
Validation Service (docs/architecture-plan.md, Task 4/5/6/7). Implements
VR-01 through VR-04 from specs/url-shortener.yaml. No function in this
module makes a network call or resolves DNS -- REQ-SHORT-021 requires that
no outbound request ever be made against a submitted original_url during
validation.
"""

from __future__ import annotations

import ipaddress
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse, urlunparse

from sqlalchemy.orm import Session

from src.errors import MaliciousUrlError, ValidationError
from src.models import UrlStatus, utcnow

MAX_URL_LENGTH = 2048  # REQ-SHORT-015
_URL_PATTERN = re.compile(r"^https?://\S+$")

_BLOCKLIST_PATH = Path(__file__).parent / "data" / "blocklist.txt"
_DEFAULT_PORTS = {"http": 80, "https": 443}


def _load_blocklist() -> frozenset[str]:
    hosts = set()
    for line in _BLOCKLIST_PATH.read_text(encoding="utf-8").splitlines():
        line = line.strip().lower()
        if line and not line.startswith("#"):
            hosts.add(line)
    return frozenset(hosts)


_BLOCKLIST = _load_blocklist()


def validate_url_format_and_length(url: str) -> None:
    """REQ-SHORT-014 / REQ-SHORT-015 (VR-01): raises ValidationError on failure."""
    if len(url) > MAX_URL_LENGTH:
        raise ValidationError(
            "original_url exceeds the maximum allowed length",
            {"field": "original_url", "max_length": MAX_URL_LENGTH},
        )
    if not _URL_PATTERN.match(url):
        raise ValidationError(
            "original_url is not a valid http/https URL",
            {"field": "original_url"},
        )
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValidationError(
            "original_url is not a valid http/https URL",
            {"field": "original_url"},
        )


def validate_expires_at(expires_at: datetime | None) -> None:
    """REQ-SHORT-011 / REQ-SHORT-012 / REQ-SHORT-013 (VR-02): raises ValidationError on failure."""
    if expires_at is None:
        return
    # Incoming datetimes may be tz-aware (from JSON with a "Z"/offset) or
    # naive; normalize to the codebase's naive-UTC convention (see
    # src/models.py) before comparing. NOTE: astimezone(tz=None) converts
    # to the *system's local* timezone, not UTC -- an earlier version of
    # this line used that by mistake, which silently shifted "now" forward
    # by the server's UTC offset and let already-past timestamps pass
    # validation. Caught only by running test_scn_08 (see
    # docs/self-critique-log.md).
    compare_at = expires_at
    if compare_at.tzinfo is not None:
        compare_at = compare_at.astimezone(timezone.utc).replace(tzinfo=None)
    if compare_at <= utcnow():
        raise ValidationError(
            "expires_at must be strictly in the future",
            {"field": "expires_at"},
        )


def normalize_url(url: str) -> str:
    """REQ-SHORT-016 (VR-04): scheme+host lowercased, default port and
    bare trailing slash stripped, for duplicate-detection comparisons."""
    parsed = urlparse(url)
    scheme = parsed.scheme.lower()
    hostname = (parsed.hostname or "").lower()
    port = parsed.port
    if port is not None and port != _DEFAULT_PORTS.get(scheme):
        netloc = f"{hostname}:{port}"
    else:
        netloc = hostname
    path = parsed.path
    if path == "/":
        path = ""
    return urlunparse((scheme, netloc, path, parsed.params, parsed.query, ""))


def is_malicious_or_private_host(url: str) -> bool:
    """REQ-SHORT-017 / REQ-SHORT-021 (VR-03): static blocklist + literal private/loopback/
    link-local IP check. Never resolves DNS (see module docstring)."""
    hostname = (urlparse(url).hostname or "").lower()
    if not hostname:
        return True
    if hostname in _BLOCKLIST:
        return True
    try:
        ip = ipaddress.ip_address(hostname)
    except ValueError:
        # Not a literal IP -- it's a domain name. Per REQ-SHORT-021 we do
        # not resolve it, so DNS-rebinding-style attacks against a
        # blocklisted domain name are out of scope (documented limitation,
        # AS-01/CON-02).
        return False
    return ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved


def validate_not_malicious(url: str) -> None:
    if is_malicious_or_private_host(url):
        raise MaliciousUrlError(
            "original_url targets a disallowed host",
            {"field": "original_url"},
        )


def find_active_duplicate(db: Session, normalized_url: str):
    """REQ-SHORT-016 (VR-04): returns the active ShortUrl for this
    normalized URL, or None."""
    from src.models import ShortUrl  # local import avoids a circular import

    return (
        db.query(ShortUrl)
        .filter(
            ShortUrl.normalized_url == normalized_url,
            ShortUrl.status == UrlStatus.ACTIVE,
        )
        .first()
    )


def validate_create_payload(original_url: str, expires_at: datetime | None) -> None:
    """Orchestrates the two db-independent checks, in spec order (see
    specs/diagrams/sequence.mmd). Malicious-host and duplicate checks are
    called separately by the router since they need the db session / are
    logically distinct steps in the sequence diagram."""
    validate_url_format_and_length(original_url)
    validate_expires_at(expires_at)
