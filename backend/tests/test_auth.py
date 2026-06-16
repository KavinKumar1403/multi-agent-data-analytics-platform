import pytest
from fastapi import status

def test_register_and_login(client):
    # Register user
    reg_response = client.post(
        "/api/auth/register",
        json={"username": "testuser", "password": "securepassword123"}
    )
    assert reg_response.status_code == status.HTTP_201_CREATED
    data = reg_response.json()
    assert data["username"] == "testuser"
    assert "id" in data

    # Register duplicate username
    dup_response = client.post(
        "/api/auth/register",
        json={"username": "testuser", "password": "anotherpassword"}
    )
    assert dup_response.status_code == status.HTTP_400_BAD_REQUEST

    # Login
    login_response = client.post(
        "/api/auth/login",
        data={"username": "testuser", "password": "securepassword123"}
    )
    assert login_response.status_code == status.HTTP_200_OK
    token_data = login_response.json()
    assert "access_token" in token_data
    assert token_data["token_type"] == "bearer"

    # Login fail
    login_fail_response = client.post(
        "/api/auth/login",
        data={"username": "testuser", "password": "wrongpassword"}
    )
    assert login_fail_response.status_code == status.HTTP_401_UNAUTHORIZED

    # Get profile
    token = token_data["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    me_response = client.get("/api/auth/me", headers=headers)
    assert me_response.status_code == status.HTTP_200_OK
    me_data = me_response.json()
    assert me_data["username"] == "testuser"
