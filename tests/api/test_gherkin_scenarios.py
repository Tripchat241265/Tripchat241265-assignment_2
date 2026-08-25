"""
One test per Gherkin scenario in specs/url-shortener.yaml#gherkin_scenarios
(SCN-01 through SCN-13), for direct, auditable 1:1 traceability -- this is
the file docs/traceability-matrix.md points to for "scenario coverage",
independent of the more granular unit/integration tests elsewhere that
also happen to exercise the same requirements.
"""

from datetime import timedelta

import pytest

from src.models import ShortUrl, UrlStatus, utcnow


@pytest.mark.api
def test_scn_01_successfully_shorten_a_valid_url(client):
    # Validates: REQ-SHORT-001, REQ-SHORT-002, REQ-SHORT-020
    resp = client.post(
        "/api/urls", json={"original_url": "https://example.com/very/long/article/path"}
    )
    assert resp.status_code == 201
    body = resp.json()
    import re

    assert re.match(r"^[A-Za-z0-9]{6,8}$", body["short_code"])
    assert body["short_code"] in body["short_url"]
    assert body["original_url"] == "https://example.com/very/long/article/path"


@pytest.mark.api
def test_scn_02_redirect_and_record_analytics(client):
    # Validates: REQ-SHORT-004, REQ-SHORT-007, REQ-SHORT-008, REQ-SHORT-009
    code = client.post("/api/urls", json={"original_url": "https://example.com/page"}).json()[
        "short_code"
    ]

    resp = client.get(f"/{code}", follow_redirects=False, headers={"Referer": "https://social.example/feed"})
    assert resp.status_code == 302
    assert resp.headers["location"] == "https://example.com/page"

    analytics = client.get(f"/api/urls/{code}").json()
    assert analytics["click_count"] == 1
    assert analytics["last_accessed_at"] is not None
    assert analytics["last_referrer"] == "https://social.example/feed"


@pytest.mark.api
@pytest.mark.validation
def test_scn_03_reject_invalid_url_format(client):
    # Validates: REQ-SHORT-014
    resp = client.post("/api/urls", json={"original_url": "not-a-valid-url"})
    assert resp.status_code == 400
    assert resp.json()["error_code"] == "VALIDATION_ERROR"
    assert resp.json()["details"].get("field") == "original_url"


@pytest.mark.api
def test_scn_04_reject_duplicate_active_url(client):
    # Validates: REQ-SHORT-016
    first = client.post("/api/urls", json={"original_url": "https://example.com/page"})
    existing_code = first.json()["short_code"]

    second = client.post("/api/urls", json={"original_url": "https://example.com/page"})
    assert second.status_code == 409
    assert second.json()["error_code"] == "DUPLICATE_URL"
    assert second.json()["details"]["existing_short_code"] == existing_code


@pytest.mark.api
@pytest.mark.validation
def test_scn_05_reject_blocklisted_or_private_host(client):
    # Validates: REQ-SHORT-017
    resp = client.post("/api/urls", json={"original_url": "http://127.0.0.1/admin"})
    assert resp.status_code == 400
    assert resp.json()["error_code"] == "MALICIOUS_URL_REJECTED"


@pytest.mark.api
def test_scn_06_redirect_nonexistent_code_returns_404(client):
    # Validates: REQ-SHORT-005
    resp = client.get("/zzzzzz", follow_redirects=False)
    assert resp.status_code == 404
    assert resp.json()["error_code"] == "SHORT_CODE_NOT_FOUND"


@pytest.mark.api
@pytest.mark.edge_case
def test_scn_07_redirect_expired_code_returns_410(client, db_session):
    # Validates: REQ-SHORT-006, REQ-SHORT-011
    db_session.add(
        ShortUrl(
            short_code="old0111",
            original_url="https://example.com/old",
            normalized_url="https://example.com/old",
            expires_at=utcnow(),
        )
    )
    db_session.commit()

    resp = client.get("/old0111", follow_redirects=False)
    assert resp.status_code == 410
    assert resp.json()["error_code"] == "SHORT_CODE_EXPIRED"


@pytest.mark.api
@pytest.mark.edge_case
def test_scn_08_reject_expiry_not_strictly_future(client):
    # Validates: REQ-SHORT-013
    now_iso = utcnow().isoformat() + "Z"
    resp = client.post(
        "/api/urls", json={"original_url": "https://example.com/x", "expires_at": now_iso}
    )
    assert resp.status_code == 400
    assert resp.json()["error_code"] == "VALIDATION_ERROR"
    assert resp.json()["details"].get("field") == "expires_at"


@pytest.mark.api
@pytest.mark.edge_case
def test_scn_09_deleted_code_no_longer_redirects(client):
    # Validates: REQ-SHORT-018
    code = client.post("/api/urls", json={"original_url": "https://example.com/del"}).json()[
        "short_code"
    ]

    delete_resp = client.delete(f"/api/urls/{code}")
    assert delete_resp.status_code == 204

    redirect_resp = client.get(f"/{code}", follow_redirects=False)
    assert redirect_resp.status_code == 404
    assert redirect_resp.json()["error_code"] == "SHORT_CODE_NOT_FOUND"


@pytest.mark.api
@pytest.mark.edge_case
def test_scn_10_creation_rate_limited_per_client_ip(client):
    # Validates: REQ-SHORT-025
    for i in range(30):
        assert client.post(
            "/api/urls", json={"original_url": f"https://example.com/rl{i}"}
        ).status_code == 201

    resp = client.post("/api/urls", json={"original_url": "https://example.com/rl-31st"})
    assert resp.status_code == 429
    assert "Retry-After" in resp.headers
    assert resp.json()["error_code"] == "RATE_LIMIT_EXCEEDED"


@pytest.mark.api
def test_scn_11_retrieve_analytics_for_existing_code(client):
    # Validates: REQ-SHORT-010
    code = client.post("/api/urls", json={"original_url": "https://example.com/analytics"}).json()[
        "short_code"
    ]
    client.get(f"/{code}", follow_redirects=False)
    client.get(f"/{code}", follow_redirects=False)

    resp = client.get(f"/api/urls/{code}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["click_count"] == 2
    assert body["last_accessed_at"] is not None
    assert body["status"] == "active"


@pytest.mark.api
@pytest.mark.edge_case
def test_scn_12_url_without_expiry_never_expires(client):
    # Validates: REQ-SHORT-012
    code = client.post("/api/urls", json={"original_url": "https://example.com/noexp"}).json()[
        "short_code"
    ]

    resp = client.get(f"/{code}", follow_redirects=False)
    assert resp.status_code == 302

    analytics = client.get(f"/api/urls/{code}").json()
    assert analytics["expires_at"] is None
    assert analytics["status"] == "active"


@pytest.mark.api
@pytest.mark.edge_case
def test_scn_13_url_length_boundary_at_2048_chars(client):
    # Validates: REQ-SHORT-015
    ok_url = "https://example.com/" + "a" * (2048 - len("https://example.com/"))
    too_long_url = "https://example.com/" + "a" * (2049 - len("https://example.com/"))
    assert len(ok_url) == 2048
    assert len(too_long_url) == 2049

    ok_resp = client.post("/api/urls", json={"original_url": ok_url})
    assert ok_resp.status_code == 201

    bad_resp = client.post("/api/urls", json={"original_url": too_long_url})
    assert bad_resp.status_code == 400
    assert bad_resp.json()["error_code"] == "VALIDATION_ERROR"
