from tests.conftest import ADMIN_EMAIL, ANALYST_EMAIL


async def test_login_and_upload_are_audited(client, admin_headers):
    # admin_headers fixture logged in -> auth.login entry exists
    await client.post(
        "/api/v1/datasets",
        headers=admin_headers,
        data={"name": "Audited upload"},
        files={"file": ("a.csv", b"x,y\n1,2\n", "text/csv")},
    )

    response = await client.get("/api/v1/audit?page=1&page_size=50", headers=admin_headers)
    assert response.status_code == 200
    actions = [e["action"] for e in response.json()["items"]]
    assert "auth.login" in actions
    assert "dataset.upload" in actions


async def test_audit_filter_by_action(client, admin_headers):
    response = await client.get(
        "/api/v1/audit?action=auth.login", headers=admin_headers
    )
    items = response.json()["items"]
    assert items, "expected at least the login entry"
    assert all(e["action"] == "auth.login" for e in items)
    assert items[0]["user_email"] == ADMIN_EMAIL


async def test_audit_requires_admin(client, analyst_headers):
    response = await client.get("/api/v1/audit", headers=analyst_headers)
    assert response.status_code == 403


async def test_user_role_change_is_audited(client, admin_headers):
    users = (await client.get("/api/v1/users", headers=admin_headers)).json()["items"]
    analyst = next(u for u in users if u["email"] == ANALYST_EMAIL)

    await client.patch(
        f"/api/v1/users/{analyst['id']}",
        headers=admin_headers,
        json={"role": "admin"},
    )

    response = await client.get(
        "/api/v1/audit?action=user.update", headers=admin_headers
    )
    items = response.json()["items"]
    assert items and items[0]["resource_id"] == analyst["id"]
    assert items[0]["detail"] == {"role": "admin"}
