"""Authentication flow integration tests."""

from tests.conftest import API, register_test_user


def test_auth_refresh_flow(client):
    headers, email = register_test_user(client)
    login = client.post(
        f"{API}/auth/login",
        json={"email": email, "password": "securepass123"},
    )
    tokens = login.json()
    refresh = client.post(
        f"{API}/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert refresh.status_code == 200
    new_tokens = refresh.json()
    assert "access_token" in new_tokens
    assert "refresh_token" in new_tokens

    profile = client.get(
        f"{API}/users/me",
        headers={"Authorization": f"Bearer {new_tokens['access_token']}"},
    )
    assert profile.status_code == 200


def test_logout_revokes_refresh_token(client):
    headers, email = register_test_user(client)
    login = client.post(
        f"{API}/auth/login",
        json={"email": email, "password": "securepass123"},
    )
    tokens = login.json()

    logout = client.post(
        f"{API}/auth/logout",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert logout.status_code == 204

    refresh = client.post(
        f"{API}/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert refresh.status_code == 401


def test_expired_or_invalid_token_rejected(client):
    response = client.get(
        f"{API}/users/me",
        headers={"Authorization": "Bearer invalid.token.value"},
    )
    assert response.status_code == 401
