import uuid
from datetime import UTC, datetime, timedelta

from app.models.quality_report import DataQualityReport

_BASE_TIME = datetime(2026, 7, 1, 12, 0, 0, tzinfo=UTC)
_report_counter = 0


async def _upload(client, headers) -> dict:
    response = await client.post(
        "/api/v1/datasets",
        headers=headers,
        data={"name": "Quality DS"},
        files={"file": ("q.csv", b"a,b\n1,2\n", "text/csv")},
    )
    return response.json()


async def _insert_report(db_session_factory, dataset_id: str, score: int) -> None:
    # Explicit, strictly increasing timestamps: SQLite's now() is second-granular,
    # which would make "latest report" ordering ambiguous within a test.
    global _report_counter
    _report_counter += 1
    async with db_session_factory() as session:
        session.add(
            DataQualityReport(
                dataset_id=uuid.UUID(dataset_id),
                run_id=uuid.uuid4(),
                created_at=_BASE_TIME + timedelta(seconds=_report_counter),
                score=score,
                total_rows=100,
                empty_rows=1,
                duplicate_rows=4,
                rejected_rows=2,
                column_stats=[
                    {"name": "a", "dtype": "string", "null_count": 0, "null_ratio": 0.0}
                ],
            )
        )
        await session.commit()


async def test_quality_report_endpoint(client, analyst_headers, db_session_factory):
    dataset = await _upload(client, analyst_headers)

    # No report yet -> 404 with a helpful message
    missing = await client.get(
        f"/api/v1/datasets/{dataset['id']}/quality", headers=analyst_headers
    )
    assert missing.status_code == 404

    await _insert_report(db_session_factory, dataset["id"], score=87)
    await _insert_report(db_session_factory, dataset["id"], score=93)

    response = await client.get(
        f"/api/v1/datasets/{dataset['id']}/quality", headers=analyst_headers
    )
    assert response.status_code == 200
    body = response.json()
    assert body["score"] == 93  # latest report wins
    assert body["column_stats"][0]["name"] == "a"

    history = await client.get(
        f"/api/v1/datasets/{dataset['id']}/quality/history", headers=analyst_headers
    )
    assert len(history.json()) == 2


async def test_lineage_endpoint(client, analyst_headers):
    dataset = await _upload(client, analyst_headers)
    response = await client.get(
        f"/api/v1/datasets/{dataset['id']}/lineage", headers=analyst_headers
    )
    assert response.status_code == 200
    graph = response.json()
    node_ids = {n["id"] for n in graph["nodes"]}
    # No warehouse rows in tests -> lineage stops at staging
    assert {"raw", "spark", "staged", "staging"} <= node_ids
    assert "warehouse" not in node_ids
    assert {"source": "raw", "target": "spark"} in graph["edges"]
