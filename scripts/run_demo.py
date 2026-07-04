"""End-to-end demo: login -> upload sample data -> wait for the Airflow DAG
to process it -> print dashboard stats. Uses only the Python stdlib.

Prereq: `docker compose up -d` and all services healthy (~2 min first boot).
Run:    python scripts/run_demo.py
"""
import json
import mimetypes
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

API = "http://localhost:8000/api/v1"
ADMIN_EMAIL = "admin@dataflow.local"
ADMIN_PASSWORD = "admin123!"
SAMPLES = Path(__file__).resolve().parent.parent / "data" / "samples"


def request(method: str, path: str, token: str | None = None, body: dict | None = None):
    req = urllib.request.Request(f"{API}{path}", method=method)
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    data = None
    if body is not None:
        req.add_header("Content-Type", "application/json")
        data = json.dumps(body).encode()
    with urllib.request.urlopen(req, data=data) as resp:
        return json.loads(resp.read() or "{}")


def upload(path: Path, name: str, token: str) -> dict:
    boundary = uuid.uuid4().hex
    content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    parts = [
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"name\"\r\n\r\n{name}\r\n".encode(),
        (
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; "
            f"filename=\"{path.name}\"\r\nContent-Type: {content_type}\r\n\r\n"
        ).encode() + path.read_bytes() + b"\r\n",
        f"--{boundary}--\r\n".encode(),
    ]
    req = urllib.request.Request(f"{API}/datasets", method="POST", data=b"".join(parts))
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read())


def main() -> int:
    print("1) Logging in as admin...")
    try:
        token = request("POST", "/auth/login",
                        body={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})["access_token"]
    except urllib.error.URLError as exc:
        print(f"   Cannot reach the API ({exc}). Is `docker compose up` running?")
        return 1
    print("   OK")

    print("2) Uploading sample datasets to the raw zone (MinIO)...")
    uploads = [
        ("sales_2026_q1.csv", "Sales Q1 2026"),
        ("sales_2026_april.json", "Sales April 2026"),
        ("customers.csv", "Customer master"),
        ("web_events.csv", "Web events (June)"),
    ]
    datasets = []
    for filename, name in uploads:
        dataset = upload(SAMPLES / filename, name, token)
        datasets.append(dataset)
        print(f"   uploaded: {dataset['name']} ({dataset['id']})")

    print("   pulling a batch from the simulated Sales Orders API...")
    api_ds = request("POST", "/datasets/ingest-api", token,
                     body={"source": "sales_api", "records": 400})
    datasets.append(api_ds)
    print(f"   ingested: {api_ds['name']} ({api_ds['id']})")

    print("3) Waiting for the Airflow DAG to process them (runs every 2 min)...")
    deadline = time.time() + 480
    pending = {d["id"]: d["name"] for d in datasets}
    while pending and time.time() < deadline:
        time.sleep(10)
        for dataset_id in list(pending):
            dataset = request("GET", f"/datasets/{dataset_id}", token)
            if dataset["status"] in ("ready", "failed"):
                print(f"   {pending.pop(dataset_id)}: {dataset['status']} "
                      f"({dataset.get('row_count')} rows)")
    if pending:
        print("   Timed out. Check Airflow at http://localhost:8080 (airflow/airflow123!)")
        return 1

    print("4) Dashboard stats:")
    stats = request("GET", "/dashboard/stats", token)
    for key, value in stats.items():
        print(f"   {key}: {value}")

    warehouse = request("GET", "/dashboard/warehouse-summary", token)
    print(f"5) Warehouse: {warehouse['fact_rows']} sales lines, "
          f"{warehouse['order_count']} orders "
          f"(avg ${warehouse['avg_order_value']:,.2f})")
    for row in warehouse["revenue_by_category"]:
        print(f"   {row['category']}: ${row['revenue']:,.2f}")
    for row in warehouse["revenue_by_region"]:
        print(f"   [{row['region']}] ${row['revenue']:,.2f}")

    sales_id = datasets[0]["id"]
    insights = request("GET", f"/datasets/{sales_id}/ml-insights", token)
    print(f"6) ML insights for '{datasets[0]['name']}':")
    print(f"   {insights['summary']}")
    for rec in insights["recommendations"][:3]:
        print(f"   [{rec['severity']}] {rec['message']}")

    print("\nDone. Open http://localhost:3000 (admin@dataflow.local / admin123!)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
