"""User profile endpoint tests."""

from fastapi.testclient import TestClient

from tests.conftest import register_and_login


def test_get_user_profile(client: TestClient) -> None:
    user, token = register_and_login(
        client, full_name="Jordan Lee", email="jordan@example.com"
    )
    response = client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["id"] == user["id"]
    assert body["full_name"] == "Jordan Lee"
    assert body["email"] == "jordan@example.com"
    assert "hashed_password" not in body


def test_update_user_profile(client: TestClient) -> None:
    _, token = register_and_login(
        client, full_name="Jordan Lee", email="update@example.com"
    )
    response = client.patch(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token}"},
        json={"full_name": "Jordan M. Lee"},
    )
    assert response.status_code == 200
    assert response.json()["full_name"] == "Jordan M. Lee"


def test_update_profile_blocks_mass_assignment(client: TestClient) -> None:
    _, token = register_and_login(client, email="mass@example.com")
    response = client.patch(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token}"},
        json={"full_name": "Valid Name", "is_active": False, "role": "admin"},
    )
    assert response.status_code == 422


def test_users_me_unauthorized(client: TestClient) -> None:
    get_resp = client.get("/api/v1/users/me")
    patch_resp = client.patch("/api/v1/users/me", json={"full_name": "No Auth"})
    assert get_resp.status_code == 401
    assert patch_resp.status_code == 401
