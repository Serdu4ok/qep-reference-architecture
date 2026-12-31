from demo_backend.tests.conftest import login


def test_login_returns_tokens_that_authenticate(make_client):
    client = make_client()
    tokens = login(client)

    me = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )

    assert me.json() == {"username": "qa_user"}


def test_wrong_password_is_rejected(make_client):
    response = make_client().post(
        "/auth/login", json={"username": "qa_user", "password": "nope"}
    )

    assert response.status_code == 401
    assert response.json() == {"message": "Invalid credentials"}


def test_protected_routes_require_a_token(make_client):
    response = make_client().get("/catalog/products")

    assert response.status_code == 401
    assert response.json()["message"] == "Missing bearer token"


def test_token_expires(make_client, clock):
    client = make_client()
    token = login(client, expires_in_mins=1)["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    assert client.get("/auth/me", headers=headers).status_code == 200
    clock.advance(61)
    response = client.get("/auth/me", headers=headers)

    assert response.status_code == 401
    assert response.json()["message"] == "Invalid or expired token"


def test_refresh_rotates_the_refresh_token(make_client):
    client = make_client()
    first = login(client)

    second = client.post(
        "/auth/refresh", json={"refresh_token": first["refresh_token"]}
    )
    reused = client.post(
        "/auth/refresh", json={"refresh_token": first["refresh_token"]}
    )

    assert second.status_code == 200
    assert second.json()["access_token"] != first["access_token"]
    assert reused.status_code == 401


def test_logout_revokes_the_access_token(make_client):
    client = make_client()
    token = login(client)["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    assert client.post("/auth/logout", headers=headers).status_code == 204
    assert client.get("/auth/me", headers=headers).status_code == 401
