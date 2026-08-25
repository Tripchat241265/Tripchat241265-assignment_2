"""API tests for cross-cutting error handling. REQ-SHORT-019 + the
security NFR that no response leaks stack traces/internal details."""

import pytest

from fastapi.testclient import TestClient

from src.database import get_db
from src.main import app


@pytest.mark.api
def test_unexpected_exception_returns_structured_500_without_leaking_details(
    client, db_session, monkeypatch
):
    def _boom(*args, **kwargs):
        raise RuntimeError("simulated unexpected failure with a fake /secret/path leak attempt")

    monkeypatch.setattr("src.shortener.generate_unique_code", _boom)

    # TestClient re-raises server exceptions by default unless told not to;
    # this test is specifically about what the generic Exception handler
    # sends over the wire, so disable that re-raising for this call.
    def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app, raise_server_exceptions=False) as raw_client:
        resp = raw_client.post("/api/urls", json={"original_url": "https://example.com/boom"})
    app.dependency_overrides.clear()

    assert resp.status_code == 500
    body = resp.json()
    assert body["error_code"] == "INTERNAL_ERROR"
    assert set(body.keys()) == {"error_code", "message", "details"}
    assert "secret" not in body["message"]
    assert "RuntimeError" not in body["message"]
    assert "Traceback" not in resp.text
