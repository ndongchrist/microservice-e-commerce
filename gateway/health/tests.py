"""Smoke test: the gateway boots and its health probe works (no DB component)."""


def test_health_endpoint_reports_healthy(client):
    resp = client.get("/health/")

    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "healthy"
    # The gateway owns no database, so no DB component is reported.
    assert "database" not in body["components"]
