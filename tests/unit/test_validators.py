"""Unit tests for src/validators.py. Pure function tests where possible;
db_session is only used for find_active_duplicate, which needs a session."""

from datetime import timedelta

import pytest

from src.errors import ValidationError
from src.models import ShortUrl, UrlStatus, utcnow
from src.validators import (
    find_active_duplicate,
    is_malicious_or_private_host,
    normalize_url,
    validate_expires_at,
    validate_url_format_and_length,
)


# --- validate_url_format_and_length: REQ-SHORT-014/015 -----------------


@pytest.mark.unit
@pytest.mark.validation
def test_accepts_valid_https_url():
    validate_url_format_and_length("https://example.com/very/long/path")  # no raise


@pytest.mark.unit
@pytest.mark.validation
def test_accepts_valid_http_url():
    validate_url_format_and_length("http://example.com")  # no raise


@pytest.mark.unit
@pytest.mark.validation
@pytest.mark.parametrize(
    "bad_url",
    ["not-a-valid-url", "ftp://example.com/file", "javascript:alert(1)", "example.com"],
)
def test_rejects_invalid_format(bad_url):
    # Validates: REQ-SHORT-014
    with pytest.raises(ValidationError):
        validate_url_format_and_length(bad_url)


@pytest.mark.unit
@pytest.mark.edge_case
def test_rejects_url_with_empty_netloc():
    # A URL like "https:///path" passes the ^https?://\S+$ regex (the
    # "\S+" after "://" is satisfied by "/path") but urlparse() reports an
    # empty netloc -- the second, structural check must catch what the
    # regex alone misses.
    with pytest.raises(ValidationError):
        validate_url_format_and_length("https:///path")


@pytest.mark.unit
@pytest.mark.edge_case
def test_accepts_url_at_exactly_2048_chars():
    # Validates: REQ-SHORT-015, SCN-13 boundary (lower bound)
    url = "https://example.com/" + "a" * (2048 - len("https://example.com/"))
    assert len(url) == 2048
    validate_url_format_and_length(url)  # no raise


@pytest.mark.unit
@pytest.mark.edge_case
def test_rejects_url_at_2049_chars():
    # Validates: REQ-SHORT-015, SCN-13 boundary (just over)
    url = "https://example.com/" + "a" * (2049 - len("https://example.com/"))
    assert len(url) == 2049
    with pytest.raises(ValidationError):
        validate_url_format_and_length(url)


# --- validate_expires_at: REQ-SHORT-011/012/013 -------------------------


@pytest.mark.unit
@pytest.mark.validation
def test_accepts_none_expires_at():
    validate_expires_at(None)  # no raise -- REQ-SHORT-012


@pytest.mark.unit
@pytest.mark.validation
def test_accepts_future_expires_at():
    validate_expires_at(utcnow() + timedelta(days=1))  # no raise


@pytest.mark.unit
@pytest.mark.edge_case
def test_rejects_expires_at_exactly_now():
    # Validates: REQ-SHORT-013, SCN-08
    with pytest.raises(ValidationError):
        validate_expires_at(utcnow())


@pytest.mark.unit
@pytest.mark.validation
def test_rejects_past_expires_at():
    with pytest.raises(ValidationError):
        validate_expires_at(utcnow() - timedelta(days=1))


# --- normalize_url: REQ-SHORT-016 / VR-04 -------------------------------


@pytest.mark.unit
def test_normalize_lowercases_scheme_and_host():
    assert normalize_url("HTTPS://Example.COM/Path") == "https://example.com/Path"


@pytest.mark.unit
def test_normalize_strips_default_https_port():
    assert normalize_url("https://example.com:443/page") == "https://example.com/page"


@pytest.mark.unit
def test_normalize_keeps_non_default_port():
    assert normalize_url("https://example.com:8443/page") == "https://example.com:8443/page"


@pytest.mark.unit
def test_normalize_strips_bare_trailing_slash():
    assert normalize_url("https://example.com/") == normalize_url("https://example.com")


# --- is_malicious_or_private_host: REQ-SHORT-017/021 / VR-03 ------------


@pytest.mark.unit
@pytest.mark.validation
def test_rejects_blocklisted_domain():
    assert is_malicious_or_private_host("https://malicious-example.test/x") is True


@pytest.mark.unit
@pytest.mark.validation
def test_rejects_loopback_ip():
    # Validates: REQ-SHORT-017, SCN-05
    assert is_malicious_or_private_host("http://127.0.0.1/admin") is True


@pytest.mark.unit
@pytest.mark.edge_case
def test_rejects_private_ip_range():
    assert is_malicious_or_private_host("http://10.0.0.5/") is True


@pytest.mark.unit
@pytest.mark.edge_case
def test_rejects_link_local_ip():
    assert is_malicious_or_private_host("http://169.254.1.1/") is True


@pytest.mark.unit
def test_accepts_public_host():
    assert is_malicious_or_private_host("https://example.com/page") is False


@pytest.mark.unit
def test_rejects_localhost_hostname():
    assert is_malicious_or_private_host("http://localhost/x") is True


@pytest.mark.unit
@pytest.mark.edge_case
def test_rejects_url_with_no_hostname_at_all():
    # Defense-in-depth: even though validate_url_format_and_length would
    # already reject "https:///path" before this function is ever called
    # in the real request flow, is_malicious_or_private_host must fail
    # closed (reject) rather than fail open if ever called directly with a
    # hostless URL.
    assert is_malicious_or_private_host("https:///path") is True


# --- find_active_duplicate: REQ-SHORT-016 -------------------------------


@pytest.mark.integration
def test_find_active_duplicate_none_when_no_match(db_session):
    assert find_active_duplicate(db_session, "https://example.com/nope") is None


@pytest.mark.integration
def test_find_active_duplicate_finds_active_match(db_session):
    row = ShortUrl(
        short_code="dup0001",
        original_url="https://example.com/page",
        normalized_url="https://example.com/page",
    )
    db_session.add(row)
    db_session.commit()

    found = find_active_duplicate(db_session, "https://example.com/page")
    assert found is not None
    assert found.short_code == "dup0001"


@pytest.mark.integration
@pytest.mark.edge_case
def test_find_active_duplicate_ignores_deleted(db_session):
    row = ShortUrl(
        short_code="del0001",
        original_url="https://example.com/page",
        normalized_url="https://example.com/page",
        status=UrlStatus.DELETED,
    )
    db_session.add(row)
    db_session.commit()

    assert find_active_duplicate(db_session, "https://example.com/page") is None


@pytest.mark.integration
@pytest.mark.edge_case
def test_find_active_duplicate_ignores_expired(db_session):
    row = ShortUrl(
        short_code="exp0002",
        original_url="https://example.com/page",
        normalized_url="https://example.com/page",
        status=UrlStatus.EXPIRED,
    )
    db_session.add(row)
    db_session.commit()

    assert find_active_duplicate(db_session, "https://example.com/page") is None
