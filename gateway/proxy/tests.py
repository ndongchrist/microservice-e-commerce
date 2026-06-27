"""
Gateway behaviour: routing, auth enforcement, identity forwarding, header
hygiene. Downstream services are mocked with requests-mock so these tests are
fast and hermetic.
"""


def test_unknown_path_is_404(api):
    assert api.get("/totally/unknown/").status_code == 404


def test_internal_paths_are_blocked(api):
    # /internal/* is service-to-service only and must never be proxied publicly.
    assert api.get("/internal/stock/check/").status_code == 404


def test_public_route_forwards_without_auth(api, requests_mock):
    requests_mock.get(
        "http://catalog:8000/api/catalog/products/",
        json={"count": 0, "results": []},
        status_code=200,
        headers={"Content-Type": "application/json"},
    )
    resp = api.get("/api/catalog/products/")
    assert resp.status_code == 200
    assert resp["Content-Type"] == "application/json"  # proxy forwards it
    assert resp.json()["count"] == 0


def test_protected_route_requires_valid_token(api):
    # No token -> 401 before anything is forwarded.
    assert api.get("/api/auth/me/").status_code == 401


def test_protected_route_forwards_verified_identity(api, requests_mock, make_token):
    m = requests_mock.get("http://auth:8000/api/auth/me/", json={"ok": True})
    token = make_token(user_id=7, email="seven@example.com", is_staff=False)

    resp = api.get("/api/auth/me/", HTTP_AUTHORIZATION=f"Bearer {token}")

    assert resp.status_code == 200
    sent = m.last_request.headers
    # The gateway injected the verified identity for downstream to trust.
    assert sent["X-User-Id"] == "7"
    assert sent["X-User-Email"] == "seven@example.com"
    assert sent["X-User-Staff"] == "false"
    assert "X-Request-Id" in sent  # correlation id propagated


def test_client_cannot_spoof_identity_headers(api, requests_mock, make_token):
    m = requests_mock.get("http://catalog:8000/api/catalog/products/", json={})
    # A public route + a client trying to inject identity / internal key.
    api.get(
        "/api/catalog/products/",
        HTTP_X_USER_ID="999",
        HTTP_X_USER_STAFF="true",
        HTTP_X_INTERNAL_KEY="guessed",
    )
    sent = m.last_request.headers
    assert "X-User-Id" not in sent          # client's value stripped
    assert "X-Internal-Key" not in sent     # never forwarded from a client


def test_staff_route_rejects_non_staff(api, make_token):
    token = make_token(user_id=1, is_staff=False)
    resp = api.get("/api/catalog/admin/products/", HTTP_AUTHORIZATION=f"Bearer {token}")
    assert resp.status_code == 403


def test_staff_route_allows_staff(api, requests_mock, make_token):
    m = requests_mock.get("http://catalog:8000/api/catalog/admin/products/", json=[])
    token = make_token(user_id=1, is_staff=True)
    resp = api.get("/api/catalog/admin/products/", HTTP_AUTHORIZATION=f"Bearer {token}")
    assert resp.status_code == 200
    assert m.last_request.headers["X-User-Staff"] == "true"


def test_bad_token_is_rejected(api):
    resp = api.get("/api/auth/me/", HTTP_AUTHORIZATION="Bearer not-a-real-token")
    assert resp.status_code == 401
