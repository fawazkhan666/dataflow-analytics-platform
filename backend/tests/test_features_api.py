FEATURE = {
    "name": "customer_30d_order_count",
    "description": "Orders per customer over the trailing 30 days",
    "entity": "customer",
    "dtype": "numeric",
    "expression": "SELECT customer_key, count(*) FROM warehouse.fact_sales GROUP BY 1",
}


async def test_feature_crud(client, analyst_headers):
    created = await client.post(
        "/api/v1/features", headers=analyst_headers, json=FEATURE
    )
    assert created.status_code == 201, created.text
    feature = created.json()
    assert feature["owner_email"]

    listed = await client.get("/api/v1/features", headers=analyst_headers)
    assert listed.json()["total"] == 1

    duplicate = await client.post(
        "/api/v1/features", headers=analyst_headers, json=FEATURE
    )
    assert duplicate.status_code == 409

    deleted = await client.delete(
        f"/api/v1/features/{feature['id']}", headers=analyst_headers
    )
    assert deleted.status_code == 204
    assert (await client.get("/api/v1/features", headers=analyst_headers)).json()[
        "total"
    ] == 0


async def test_feature_name_validation(client, analyst_headers):
    bad = {**FEATURE, "name": "Not Snake Case!"}
    response = await client.post("/api/v1/features", headers=analyst_headers, json=bad)
    assert response.status_code == 422
