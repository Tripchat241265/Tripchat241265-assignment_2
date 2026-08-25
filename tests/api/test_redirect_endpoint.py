"""API tests for GET /{code}. REQ-SHORT-004/005/006/007/008/009/026."""

import pytest

from src.models import RateLimitBucket, ShortUrl, UrlStatus, utcnow


def _create(client, url="https://example.com/page"):
    resp = client.post("/api/urls", json={"original_url": url})
    return resp.json()["short_code"]


@pytest.mark.api
def test_redirect_returns_302_to_original_url(client):
    code = _create(client)
    resp = client.get(f"/{code}", follow_redirects=False)
    assert resp.status_code == 302
    assert resp.headers["location"] == "https://example.com/page"


@pytest.mark.api
def test_redirect_increments_click_count_and_records_referrer(client):
    code = _create(client)
    client.get(f"/{code}", follow_redirects=False, headers={"Referer": "https://social.example/feed"})

    analytics = client.get(f"/api/urls/{code}").json()
    assert analytics["click_count"] == 1
    assert analytics["last_referrer"] == "https://social.example/feed"
    assert analytics["last_accessed_at"] is not None


@pytest.mark.api
def test_redirect_nonexistent_code_returns_404(client):
    resp = client.get("/zzzzzz", follow_redirects=False)
    assert resp.status_code == 404
    assert resp.json()["error_code"] == "SHORT_CODE_NOT_FOUND"


@pytest.mark.api
@pytest.mark.edge_case
def test_redirect_expired_code_returns_410(client, db_session):
    # Validates: REQ-SHORT-006, SCN-07
    row = ShortUrl(
        short_code="old1111",
        original_url="https://example.com/x",
        normalized_url="https://example.com/x",
        expires_at=utcnow(),  # already in the past relative to the check
    )
    db_session.add(row)
    db_session.commit()

    resp = client.get("/old1111", follow_redirects=False)
    assert resp.status_code == 410
    assert resp.json()["error_code"] == "SHORT_CODE_EXPIRED"


@pytest.mark.api
@pytest.mark.edge_case
def test_redirect_deleted_code_returns_404(client):
    # Validates: REQ-SHORT-018, SCN-09
    code = _create(client)
    assert client.delete(f"/api/urls/{code}").status_code == 204

    resp = client.get(f"/{code}", follow_redirects=False)
    assert resp.status_code == 404
    assert resp.json()["error_code"] == "SHORT_CODE_NOT_FOUND"


@pytest.mark.api
@pytest.mark.edge_case
def test_malformed_code_returns_404_not_400(client):
    # Validates: VR-05 -- malformed code indistinguishable from nonexistent
    resp = client.get("/a", follow_redirects=False)  # too short to be valid
    assert resp.status_code == 404


@pytest.mark.api
@pytest.mark.edge_case
def test_redirect_rate_limited_after_300_per_minute_does_not_increment_clicks(client, db_session):
    # Validates: REQ-SHORT-026
    code = _create(client)
    row = db_session.query(ShortUrl).filter_by(short_code=code).first()

    for _ in range(300):
        assert client.get(f"/{code}", follow_redirects=False).status_code == 302

    resp = client.get(f"/{code}", follow_redirects=False)
    assert resp.status_code == 429

    db_session.refresh(row)
    assert row.click_count == 300  # the 301st request must not increment


@pytest.mark.api
@pytest.mark.edge_case
def test_url_created_without_expiry_never_expires(client):
    # Validates: REQ-SHORT-012, SCN-12
    code = _create(client, "https://example.com/noexp")
    resp = client.get(f"/{code}", follow_redirects=False)
    assert resp.status_code == 302
    analytics = client.get(f"/api/urls/{code}").json()
    assert analytics["expires_at"] is None
    assert analytics["status"] == "active"
