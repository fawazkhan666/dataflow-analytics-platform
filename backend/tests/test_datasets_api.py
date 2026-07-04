CSV_CONTENT = b"order_id,quantity\nSO-1,2\nSO-2,5\n"


async def upload_csv(client, headers, name="Test Dataset"):
    return await client.post(
        "/api/v1/datasets",
        headers=headers,
        data={"name": name, "description": "unit-test upload"},
        files={"file": ("orders.csv", CSV_CONTENT, "text/csv")},
    )


async def test_upload_dataset(client, analyst_headers, fake_storage):
    response = await upload_csv(client, analyst_headers)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "uploaded"
    assert body["source_format"] == "csv"
    assert body["size_bytes"] == len(CSV_CONTENT)
    # the raw file actually landed in object storage
    assert body["object_key"] in fake_storage.objects


async def test_upload_rejects_unsupported_format(client, analyst_headers):
    response = await client.post(
        "/api/v1/datasets",
        headers=analyst_headers,
        data={"name": "Bad file"},
        files={"file": ("malware.exe", b"MZ", "application/octet-stream")},
    )
    assert response.status_code == 422


async def test_upload_rejects_empty_file(client, analyst_headers):
    response = await client.post(
        "/api/v1/datasets",
        headers=analyst_headers,
        data={"name": "Empty"},
        files={"file": ("empty.csv", b"", "text/csv")},
    )
    assert response.status_code == 422


async def test_list_datasets_paginated(client, analyst_headers):
    for i in range(3):
        assert (await upload_csv(client, analyst_headers, name=f"DS {i}")).status_code == 201

    response = await client.get(
        "/api/v1/datasets?page=1&page_size=2", headers=analyst_headers
    )
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 3
    assert len(body["items"]) == 2
    assert body["page"] == 1


async def test_search_datasets(client, analyst_headers):
    await upload_csv(client, analyst_headers, name="January Sales")
    await upload_csv(client, analyst_headers, name="Inventory Snapshot")

    response = await client.get(
        "/api/v1/datasets?search=sales", headers=analyst_headers
    )
    names = [d["name"] for d in response.json()["items"]]
    assert names == ["January Sales"]


async def test_delete_requires_admin(client, admin_headers, analyst_headers, fake_storage):
    dataset = (await upload_csv(client, analyst_headers)).json()

    forbidden = await client.delete(
        f"/api/v1/datasets/{dataset['id']}", headers=analyst_headers
    )
    assert forbidden.status_code == 403

    deleted = await client.delete(
        f"/api/v1/datasets/{dataset['id']}", headers=admin_headers
    )
    assert deleted.status_code == 204
    assert dataset["object_key"] not in fake_storage.objects

    missing = await client.get(
        f"/api/v1/datasets/{dataset['id']}", headers=analyst_headers
    )
    assert missing.status_code == 404


async def test_dashboard_stats_reflect_uploads(client, analyst_headers):
    await upload_csv(client, analyst_headers)
    response = await client.get("/api/v1/dashboard/stats", headers=analyst_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total_datasets"] == 1
    assert body["storage_bytes"] == len(CSV_CONTENT)
