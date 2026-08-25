"""API tests for GET /api/urls/{code}. REQ-SHORT-010."""

import pytest

from src.models import ShortUrl, UrlStatus, utcnow


@pytest.mark.api
def test_analytics_returns_200_for_existing_code(client):
    create_resp = client.post("/api/urls", json={"original_url": "https://example.com/a"})
    code = create_resp.json()["short_code"]

    resp = client.get(f"/api/urls/{code}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["short_code"] == code
    assert body["status"] == "active"
    assert body["click_count"] == 0


@pytest.mark.api
def test_analytics_returns_404_for_nonexistent_code(client):
    resp = client.get("/api/urls/zzzzzz")
    assert resp.status_code == 404
    assert resp.json()["error_code"] == "SHORT_CODE_NOT_FOUND"


@pytest.mark.api
def test_analytics_reflects_accumulated_clicks(client):
    # Validates: REQ-SHORT-010, SCN-11
    code = client.post("/api/urls", json={"original_url": "https://example.com/b"}).json()[
        "short_code"
    ]
    client.get(f"/{code}", follow_redirects=False)
    client.get(f"/{code}", follow_redirects=False)

    body = client.get(f"/api/urls/{code}").json()
    assert body["click_count"] == 2
    assert body["last_accessed_at"] is not None


@pytest.mark.api
@pytest.mark.edge_case
def test_analytics_reports_deleted_status_not_404(client, db_session):
    # Validates: REQ-SHORT-018's acceptance criteria -- analytics still
    # resolves for a deleted code and reports status="deleted", unlike the
    # redirect endpoint which 404s.
    row = ShortUrl(
        short_code="del9999",
        original_url="https://example.com/d",
        normalized_url="https://example.com/d",
        status=UrlStatus.DELETED,
        deleted_at=utcnow(),
    )
    db_session.add(row)
    db_session.commit()

    resp = client.get("/api/urls/del9999")
    assert resp.status_code == 200
    assert resp.json()["status"] == "deleted"
