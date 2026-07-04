from tests.conftest import ADMIN_EMAIL, ANALYST_EMAIL, PASSWORD


async def test_login_success(client):
    response = await client.post(
        "/api/v1/auth/login", json={"email": ADMIN_EMAIL, "password": PASSWORD}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]


async def test_login_wrong_password(client):
    response = await client.post(
        "/api/v1/auth/login", json={"email": ADMIN_EMAIL, "password": "nope-nope"}
    )
    assert response.status_code == 401


async def test_me_returns_current_user(client, analyst_headers):
    response = await client.get("/api/v1/auth/me", headers=analyst_headers)
    assert response.status_code == 200
    assert response.json()["email"] == ANALYST_EMAIL
    assert response.json()["role"] == "analyst"


async def test_protected_route_requires_token(client):
    response = await client.get("/api/v1/datasets")
    assert response.status_code == 401


async def test_analyst_cannot_manage_users(client, analyst_headers):
    response = await client.get("/api/v1/users", headers=analyst_headers)
    assert response.status_code == 403


async def test_admin_can_list_users(client, admin_headers):
    response = await client.get("/api/v1/users", headers=admin_headers)
    assert response.status_code == 200
    emails = {u["email"] for u in response.json()["items"]}
    assert {ADMIN_EMAIL, ANALYST_EMAIL} <= emails
