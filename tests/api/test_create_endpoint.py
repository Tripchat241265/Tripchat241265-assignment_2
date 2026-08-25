"""API tests for POST /api/urls. REQ-SHORT-001/011/014/015/016/017/019/020/025."""

import re
from datetime import timedelta

import pytest

from src.models import utcnow


@pytest.mark.api
def test_create_returns_201_with_expected_fields(client):
    resp = client.post("/api/urls", json={"original_url": "https://example.com/very/long/path"})
    assert resp.status_code == 201
    body = resp.json()
    assert re.match(r"^[A-Za-z0-9]{6,8}$", body["short_code"])
    assert body["short_code"] in body["short_url"]
    assert body["original_url"] == "https://example.com/very/long/path"
    assert body["expires_at"] is None


@pytest.mark.api
def test_create_accepts_optional_expires_at(client):
    future = (utcnow() + timedelta(days=1)).isoformat() + "Z"
    resp = client.post(
        "/api/urls", json={"original_url": "https://example.com/x", "expires_at": future}
    )
    assert resp.status_code == 201
    assert resp.json()["expires_at"] is not None


@pytest.mark.api
@pytest.mark.validation
def test_create_rejects_invalid_url_format(client):
    resp = client.post("/api/urls", json={"original_url": "not-a-valid-url"})
    assert resp.status_code == 400
    body = resp.json()
    assert body["error_code"] == "VALIDATION_ERROR"
    assert set(body.keys()) == {"error_code", "message", "details"}  # REQ-SHORT-019 envelope


@pytest.mark.api
@pytest.mark.validation
def test_create_rejects_expires_at_not_strictly_future(client):
    now_iso = utcnow().isoformat() + "Z"
    resp = client.post(
        "/api/urls", json={"original_url": "https://example.com/x", "expires_at": now_iso}
    )
    assert resp.status_code == 400
    assert resp.json()["error_code"] == "VALIDATION_ERROR"


@pytest.mark.api
@pytest.mark.validation
def test_create_rejects_malicious_host(client):
    resp = client.post("/api/urls", json={"original_url": "http://127.0.0.1/admin"})
    assert resp.status_code == 400
    assert resp.json()["error_code"] == "MALICIOUS_URL_REJECTED"


@pytest.mark.api
def test_create_rejects_duplicate_active_url(client):
    first = client.post("/api/urls", json={"original_url": "https://example.com/dup"})
    assert first.status_code == 201
    existing_code = first.json()["short_code"]

    second = client.post("/api/urls", json={"original_url": "https://example.com/dup"})
    assert second.status_code == 409
    body = second.json()
    assert body["error_code"] == "DUPLICATE_URL"
    assert body["details"]["existing_short_code"] == existing_code


@pytest.mark.api
@pytest.mark.edge_case
def test_create_allows_resubmission_after_deletion(client):
    # BR-02: only ACTIVE mappings count as duplicates.
    first = client.post("/api/urls", json={"original_url": "https://example.com/again"})
    code = first.json()["short_code"]
    client.delete(f"/api/urls/{code}")

    second = client.post("/api/urls", json={"original_url": "https://example.com/again"})
    assert second.status_code == 201


@pytest.mark.api
@pytest.mark.edge_case
def test_create_rate_limited_after_30_requests_per_minute(client):
    # Validates: REQ-SHORT-025, SCN-10
    for i in range(30):
        resp = client.post("/api/urls", json={"original_url": f"https://example.com/rl{i}"})
        assert resp.status_code == 201

    resp = client.post("/api/urls", json={"original_url": "https://example.com/rl-over"})
    assert resp.status_code == 429
    assert "Retry-After" in resp.headers
    assert resp.json()["error_code"] == "RATE_LIMIT_EXCEEDED"


@pytest.mark.api
@pytest.mark.validation
def test_malformed_json_body_returns_structured_400(client):
    resp = client.post("/api/urls", json={})  # missing required original_url
    assert resp.status_code == 400
    body = resp.json()
    assert body["error_code"] == "VALIDATION_ERROR"
    assert set(body.keys()) == {"error_code", "message", "details"}
