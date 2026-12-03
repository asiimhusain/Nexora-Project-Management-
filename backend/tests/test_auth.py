from datetime import datetime, timedelta, timezone

import jwt

from app.core.config import settings
from app.core.security import verify_password
from app.models import AuthSession, User


def test_registration_hashes_password_and_login_returns_token(client, db_session):
    response = client.post(
        "/api/auth/register",
        json={"name": "Ari", "email": "ARI@example.com", "password": "safe-password-123"},
    )
    assert response.status_code == 201
    user = db_session.query(User).filter_by(email="ari@example.com").one()
    assert user.password_hash != "safe-password-123"
    assert verify_password("safe-password-123", user.password_hash)

    login_response = client.post(
        "/api/auth/login",
        json={"email": "ari@example.com", "password": "safe-password-123"},
    )
    assert login_response.status_code == 200
    assert login_response.json()["token_type"] == "bearer"


def test_invalid_credentials_and_protected_endpoint(client, register_user):
    register_user("Ari", "ari@example.com")
    invalid = client.post(
        "/api/auth/login",
        json={"email": "ari@example.com", "password": "wrong-password"},
    )
    assert invalid.status_code == 401
    assert client.get("/api/auth/me").status_code == 401
    assert client.get(
        "/api/auth/me",
        headers={"Authorization": "Bearer not-a-valid-jwt"},
    ).status_code == 401


def test_logout_revokes_active_token(client, register_user, login):
    register_user("Ari", "ari@example.com")
    token = login("ari@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    assert client.get("/api/auth/me", headers=headers).status_code == 200
    assert client.post("/api/auth/logout", headers=headers).status_code == 204
    assert client.get("/api/auth/me", headers=headers).status_code == 401


def test_token_rejects_unconfigured_algorithm(client, register_user, login, db_session):
    register_user("Ari", "ari@example.com")
    login("ari@example.com")
    session = db_session.query(AuthSession).one()
    alternate_algorithm = "HS512" if settings.jwt_algorithm != "HS512" else "HS256"
    token = jwt.encode(
        {
            "sub": str(session.user_id),
            "jti": session.token_id,
            "exp": int(datetime.now(timezone.utc).timestamp()) + 60,
        },
        "test-key-for-unconfigured-algorithm-that-is-long-enough-for-hs512",
        algorithm=alternate_algorithm,
    )

    response = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401


def test_expired_token_is_rejected(client, register_user, login, db_session):
    register_user("Ari", "ari@example.com")
    login("ari@example.com")
    session = db_session.query(AuthSession).one()
    token = jwt.encode(
        {
            "sub": str(session.user_id),
            "jti": session.token_id,
            "exp": datetime.now(timezone.utc) - timedelta(seconds=1),
        },
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )

    response = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401


def test_login_rejects_sql_injection_shaped_email(client, register_user):
    register_user("Ari", "ari@example.com")

    response = client.post(
        "/api/auth/login",
        json={
            "email": "' OR '1'='1",
            "password": "safe-password-123",
        },
    )

    assert response.status_code in {401, 422}
