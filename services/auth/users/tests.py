"""End-to-end tests for the auth flow: register -> login -> me/profile -> refresh."""
import pytest

pytestmark = pytest.mark.django_db

REGISTER = "/api/auth/register/"
LOGIN = "/api/auth/login/"
REFRESH = "/api/auth/refresh/"
ME = "/api/auth/me/"
PROFILE = "/api/auth/profile/"


def test_register_creates_user_with_profile(api, django_user_model):
    resp = api.post(
        REGISTER,
        {"email": "bob@example.com", "password": "g0od-passw0rd!", "full_name": "Bob"},
        format="json",
    )
    assert resp.status_code == 201
    assert resp.data["email"] == "bob@example.com"
    assert "password" not in resp.data  # never leak the password

    user = django_user_model.objects.get(email="bob@example.com")
    assert user.check_password("g0od-passw0rd!")  # stored hashed, verifiable
    assert user.profile.full_name == "Bob"  # signal created the profile


def test_register_rejects_weak_password_with_uniform_error(api):
    resp = api.post(
        REGISTER, {"email": "weak@example.com", "password": "123"}, format="json"
    )
    assert resp.status_code == 400
    # Uniform error envelope from core.exceptions.custom_exception_handler.
    assert resp.data["error"]["status_code"] == 400
    assert "password" in resp.data["error"]["details"]


def test_login_returns_access_and_refresh(api, user):
    resp = api.post(
        LOGIN, {"email": user.email, "password": "sup3r-secret-pw!"}, format="json"
    )
    assert resp.status_code == 200
    assert "access" in resp.data and "refresh" in resp.data


def test_me_requires_authentication(api):
    assert api.get(ME).status_code == 401


def test_me_returns_profile_when_authenticated(api, user):
    api.force_authenticate(user=user)
    resp = api.get(ME)
    assert resp.status_code == 200
    assert resp.data["email"] == user.email
    assert "profile" in resp.data


def test_update_profile(api, user):
    api.force_authenticate(user=user)
    resp = api.patch(PROFILE, {"full_name": "Alice A.", "phone": "+15550001"}, format="json")
    assert resp.status_code == 200
    user.profile.refresh_from_db()
    assert user.profile.full_name == "Alice A."


def test_refresh_rotates_token(api, user):
    pair = api.post(
        LOGIN, {"email": user.email, "password": "sup3r-secret-pw!"}, format="json"
    ).data
    resp = api.post(REFRESH, {"refresh": pair["refresh"]}, format="json")
    assert resp.status_code == 200
    assert "access" in resp.data
    # ROTATE_REFRESH_TOKENS is on, so a fresh refresh token is issued too.
    assert "refresh" in resp.data
    assert resp.data["refresh"] != pair["refresh"]
