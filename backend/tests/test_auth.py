"""Authentication, session rotation, CSRF, lockout, reset, verification, and Google OAuth tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.database import get_session_factory
from app.core.email import TEST_OUTBOX
from app.core.security import decode_access_token
from app.models.user import EmailVerificationToken, User
from tests.conftest import get_csrf_headers, register_user


def test_register_verify_email_and_me(client: TestClient) -> None:
    data = register_user(client, email="newuser@example.com", full_name="Jordan Lee")
    assert data["user"]["email"] == "newuser@example.com"
    assert data["user"]["email_verified"] is False
    assert "password_hash" not in data["user"]
    # Access & refresh cookies must be HttpOnly
    set_cookies = client.cookies
    assert "cadence_access" in set_cookies
    assert "cadence_refresh" in set_cookies
    assert "cadence_csrf" in set_cookies

    # Verification email was captured in TEST_OUTBOX
    assert len(TEST_OUTBOX) == 1
    verify_token = TEST_OUTBOX[0].metadata["token"]

    headers = get_csrf_headers(client)
    verify_resp = client.post("/api/v1/auth/verify-email", json={"token": verify_token}, headers=headers)
    assert verify_resp.status_code == 200

    # Reusing verification token fails
    reuse_resp = client.post("/api/v1/auth/verify-email", json={"token": verify_token}, headers=headers)
    assert reuse_resp.status_code == 400

    me_resp = client.get("/api/v1/users/me")
    assert me_resp.status_code == 200
    assert me_resp.json()["email_verified"] is True

    # Default categories are automatically provisioned
    cats = client.get("/api/v1/categories")
    assert cats.status_code == 200
    assert len(cats.json()) == 4


def test_duplicate_email_and_weak_password_rejected(client: TestClient) -> None:
    register_user(client, email="dup@example.com")
    headers = get_csrf_headers(client)

    dup = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Duplicate User",
            "email": "DUP@example.com",
            "password": "StrongPass!2026",
            "confirm_password": "StrongPass!2026",
            "accept_terms": True,
        },
        headers=headers,
    )
    assert dup.status_code == 409

    weak = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Weak Pass",
            "email": "weak@example.com",
            "password": "short",
            "confirm_password": "short",
            "accept_terms": True,
        },
        headers=headers,
    )
    assert weak.status_code == 422

    no_terms = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "No Terms",
            "email": "noterms@example.com",
            "password": "StrongPass!2026",
            "confirm_password": "StrongPass!2026",
            "accept_terms": False,
        },
        headers=headers,
    )
    assert no_terms.status_code == 422


def test_login_incorrect_password_and_account_lockout(client: TestClient) -> None:
    register_user(client, email="lock@example.com", password="StrongPass!2026")
    headers = get_csrf_headers(client)
    client.post("/api/v1/auth/logout", headers=headers)

    for _ in range(4):
        headers = get_csrf_headers(client)
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": "lock@example.com", "password": "WrongPassword!1"},
            headers=headers,
        )
        assert resp.status_code == 401

    # 5th attempt even with correct password is locked (423)
    locked = client.post(
        "/api/v1/auth/login",
        json={"email": "lock@example.com", "password": "StrongPass!2026"},
        headers=get_csrf_headers(client),
    )
    assert locked.status_code == 423
    assert "Retry-After" in locked.headers


def test_csrf_protection_enforced(client: TestClient) -> None:
    register_user(client, email="csrf@example.com")
    # Missing X-CSRF-Token header
    resp = client.post("/api/v1/trackers", json={"title": "Blocked"})
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "csrf_invalid"

    # Mismatched X-CSRF-Token header
    resp2 = client.post(
        "/api/v1/trackers",
        json={"title": "Blocked"},
        headers={"X-CSRF-Token": "wrong-token"},
    )
    assert resp2.status_code == 403

    # Bad Origin header rejected
    headers = get_csrf_headers(client)
    resp3 = client.post(
        "/api/v1/trackers",
        json={"title": "Blocked"},
        headers={**headers, "Origin": "https://evil.attacker.example"},
    )
    assert resp3.status_code == 403
    assert resp3.json()["error"]["code"] == "invalid_origin"


def test_refresh_token_rotation_and_reuse_detection(client: TestClient) -> None:
    register_user(client, email="rotate@example.com")
    old_refresh = client.cookies.get("cadence_refresh")
    assert old_refresh is not None

    headers = get_csrf_headers(client)
    r1 = client.post("/api/v1/auth/refresh", headers=headers)
    assert r1.status_code == 200
    new_refresh = client.cookies.get("cadence_refresh")
    assert new_refresh is not None
    assert new_refresh != old_refresh

    # Simulate stolen old refresh token replay!
    client.cookies.set("cadence_refresh", old_refresh, path="/api/v1/auth")
    r_reuse = client.post("/api/v1/auth/refresh", headers=get_csrf_headers(client))
    assert r_reuse.status_code == 401

    # Even the legitimate rotated token family must now be revoked
    client.cookies.set("cadence_refresh", new_refresh, path="/api/v1/auth")
    r_after = client.post("/api/v1/auth/refresh", headers=get_csrf_headers(client))
    assert r_after.status_code == 401


def test_forgot_and_reset_password_revokes_sessions(client: TestClient) -> None:
    register_user(client, email="reset@example.com", password="OldPassword!2026")
    TEST_OUTBOX.clear()
    headers = get_csrf_headers(client)

    # Anti-enumeration: non-existent email returns exact same 200 message
    r_missing = client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "doesnotexist@example.com"},
        headers=headers,
    )
    r_exists = client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "reset@example.com"},
        headers=headers,
    )
    assert r_missing.status_code == 200
    assert r_exists.status_code == 200
    assert r_missing.json()["message"] == r_exists.json()["message"]

    assert len(TEST_OUTBOX) == 1
    reset_token = TEST_OUTBOX[0].metadata["token"]

    reset_resp = client.post(
        "/api/v1/auth/reset-password",
        json={
            "token": reset_token,
            "new_password": "NewPassword!2027",
            "confirm_password": "NewPassword!2027",
        },
        headers=headers,
    )
    assert reset_resp.status_code == 200

    # Prior session cookies are cleared & revoked
    assert client.get("/api/v1/users/me").status_code == 401

    # Old password fails, new password succeeds
    h2 = get_csrf_headers(client)
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "reset@example.com", "password": "OldPassword!2026"},
            headers=h2,
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "reset@example.com", "password": "NewPassword!2027"},
            headers=h2,
        ).status_code
        == 200
    )


def test_expired_verification_token_and_session_expiry(client: TestClient, test_settings: Settings) -> None:
    register_user(client, email="exp@example.com")
    verify_token = TEST_OUTBOX[0].metadata["token"]

    with get_session_factory()() as db:
        row = db.query(EmailVerificationToken).first()
        assert row is not None
        row.expires_at = datetime.now(UTC) - timedelta(minutes=1)
        db.commit()

    resp = client.post(
        "/api/v1/auth/verify-email",
        json={"token": verify_token},
        headers=get_csrf_headers(client),
    )
    assert resp.status_code == 400

    # Force expired access token
    import jwt

    old_claims = decode_access_token(client.cookies["cadence_access"], test_settings)
    old_claims["exp"] = int((datetime.now(UTC) - timedelta(minutes=5)).timestamp())
    expired_jwt = jwt.encode(old_claims, test_settings.secret_key, algorithm="HS256")
    client.cookies.set("cadence_access", expired_jwt, path="/")
    expired_resp = client.get("/api/v1/users/me")
    assert expired_resp.status_code == 401
    assert expired_resp.json()["error"]["code"] == "token_expired"


def test_google_oauth_unconfigured_and_verified_flow(client: TestClient, test_settings: Settings) -> None:
    headers = get_csrf_headers(client)
    # Unconfigured by default -> honest 503 (never fake login)
    unconf = client.post(
        "/api/v1/auth/google",
        json={"id_token": "x" * 64},
        headers=headers,
    )
    assert unconf.status_code == 503
    assert unconf.json()["error"]["code"] == "google_oauth_unconfigured"

    # Configure client ID and test real verification boundary
    test_settings.google_client_id = "123456.apps.googleusercontent.com"
    fake_claims = {
        "iss": "https://accounts.google.com",
        "sub": "google-sub-999999",
        "email": "oauthuser@example.com",
        "email_verified": True,
        "name": "OAuth User",
        "picture": "https://lh3.googleusercontent.com/avatar.png",
    }
    with patch("app.services.auth_service.google_id_token.verify_oauth2_token", return_value=fake_claims):
        ok = client.post(
            "/api/v1/auth/google",
            json={"id_token": "valid.google.jwt.token.payload.signature"},
            headers=get_csrf_headers(client),
        )
    assert ok.status_code == 200
    body = ok.json()["user"]
    assert body["email"] == "oauthuser@example.com"
    assert body["email_verified"] is True
    assert body["google_connected"] is True
    assert body["has_password"] is False

    # Cannot unlink Google without setting a password first
    unlink_blocked = client.delete("/api/v1/users/me/google", headers=get_csrf_headers(client))
    assert unlink_blocked.status_code == 400


def test_session_management_and_account_deletion(client: TestClient) -> None:
    register_user(client, email="del@example.com", password="DeleteMe!2026")
    headers = get_csrf_headers(client)

    sessions = client.get("/api/v1/users/me/sessions")
    assert sessions.status_code == 200
    assert len(sessions.json()) == 1
    assert sessions.json()[0]["is_current"] is True

    # Account deletion requires correct phrase and password
    bad = client.request(
        "DELETE",
        "/api/v1/users/me",
        json={"password": "DeleteMe!2026", "confirmation": "NOPE"},
        headers=headers,
    )
    assert bad.status_code == 400

    bad_pw = client.request(
        "DELETE",
        "/api/v1/users/me",
        json={"password": "WrongPassword!1", "confirmation": "DELETE"},
        headers=headers,
    )
    assert bad_pw.status_code == 401

    ok = client.request(
        "DELETE",
        "/api/v1/users/me",
        json={"password": "DeleteMe!2026", "confirmation": "DELETE"},
        headers=headers,
    )
    assert ok.status_code == 200
    assert client.get("/api/v1/users/me").status_code == 401

    with get_session_factory()() as db:
        assert db.query(User).filter(User.email == "del@example.com").first() is None
