"""Smoke test proving the service boots and its health probe works."""
import pytest


@pytest.mark.django_db
def test_health_endpoint_reports_healthy(client):
    resp = client.get("/health/")

    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "healthy"
    # The database component must be reachable (uses the pytest test DB).
    assert body["components"]["database"] == "ok"
