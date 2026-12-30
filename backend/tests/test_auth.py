"""Authentication endpoint tests."""

from fastapi.testclient import TestClient

from tests.conftest import register_and_login


def test_register_success(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Alex Morgan",
            "email": "Alex@Example.com",
            "password": "StrongPass1!",
            "confirm_password": "StrongPass1!",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["email"] == "alex@example.com"
    assert data["full_name"] == "Alex Morgan"
    assert data["is_active"] is True
    assert "id" in data
    assert "hashed_password" not in data
    assert "password" not in data


def test_register_duplicate_email(client: TestClient) -> None:
    payload = {
        "full_name": "Alex Morgan",
        "email": "dup@example.com",
        "password": "StrongPass1!",
        "confirm_password": "StrongPass1!",
    }
    first = client.post("/api/v1/auth/register", json=payload)
    assert first.status_code == 201

    second = client.post("/api/v1/auth/register", json=payload)
    assert second.status_code == 409
    assert second.json()["status"] == "error"


def test_register_invalid_email(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Alex Morgan",
            "email": "not-an-email",
            "password": "StrongPass1!",
            "confirm_password": "StrongPass1!",
        },
    )
    assert response.status_code == 422


def test_register_weak_password(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Alex Morgan",
            "email": "weak@example.com",
            "password": "password",
            "confirm_password": "password",
        },
    )
    assert response.status_code == 422


def test_register_password_mismatch(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Alex Morgan",
            "email": "mismatch@example.com",
            "password": "StrongPass1!",
            "confirm_password": "DifferentPass1!",
        },
    )
    assert response.status_code == 422


def test_login_success_and_me(client: TestClient) -> None:
    user, token = register_and_login(client)
    me_resp = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["id"] == user["id"]
    assert me_resp.json()["email"] == user["email"]
    assert "hashed_password" not in me_resp.json()


def test_login_incorrect_password(client: TestClient) -> None:
    register_and_login(client, email="wrongpw@example.com")
    response = client.post(
        "/api/v1/auth/login",
        data={"username": "wrongpw@example.com", "password": "WrongPassword1!"},
    )
    assert response.status_code == 401
    assert response.json()["status"] == "error"


def test_auth_me_missing_token(client: TestClient) -> None:
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401


def test_auth_me_invalid_token(client: TestClient) -> None:
    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer not-a-real-jwt"},
    )
    assert response.status_code == 401


def test_logout_revokes_token_server_side(client: TestClient) -> None:
    _, token = register_and_login(client, email="logout@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    logout_resp = client.post("/api/v1/auth/logout", headers=headers)
    assert logout_resp.status_code == 200
    assert logout_resp.json()["status"] == "success"

    # Reusing the revoked JWT must fail with 401 Unauthorized.
    after_resp = client.get("/api/v1/auth/me", headers=headers)
    assert after_resp.status_code == 401
