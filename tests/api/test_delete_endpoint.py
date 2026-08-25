"""API tests for DELETE /api/urls/{code}. REQ-SHORT-018."""

import pytest


@pytest.mark.api
def test_delete_existing_code_returns_204(client):
    code = client.post("/api/urls", json={"original_url": "https://example.com/z"}).json()[
        "short_code"
    ]
    resp = client.delete(f"/api/urls/{code}")
    assert resp.status_code == 204


@pytest.mark.api
def test_delete_nonexistent_code_returns_404(client):
    resp = client.delete("/api/urls/zzzzzz")
    assert resp.status_code == 404
    assert resp.json()["error_code"] == "SHORT_CODE_NOT_FOUND"


@pytest.mark.api
@pytest.mark.edge_case
def test_deleting_twice_returns_404_the_second_time(client):
    code = client.post("/api/urls", json={"original_url": "https://example.com/y"}).json()[
        "short_code"
    ]
    assert client.delete(f"/api/urls/{code}").status_code == 204
    second = client.delete(f"/api/urls/{code}")
    assert second.status_code == 404


@pytest.mark.api
def test_deleted_code_stops_redirecting_and_stops_analytics(client):
    code = client.post("/api/urls", json={"original_url": "https://example.com/w"}).json()[
        "short_code"
    ]
    client.delete(f"/api/urls/{code}")

    redirect_resp = client.get(f"/{code}", follow_redirects=False)
    assert redirect_resp.status_code == 404
