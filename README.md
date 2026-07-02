# DataFlow Analytics Platform

A portfolio-grade, enterprise-style data engineering platform: file ingestion into an
S3-compatible raw zone, Airflow-orchestrated PySpark ETL, a Postgres star-schema
warehouse, data-quality scoring, lineage, audit trails, ML-powered insights, and a
modern React dashboard — all runnable with a single `docker compose up`.

Think of it as a scaled-down Databricks / Azure Data Factory clone built to
demonstrate real-world data engineering practices end to end.

---

## Architecture

```mermaid
flowchart LR
    subgraph UI["Frontend (React + TS + Tailwind)"]
        A[Dashboard / Datasets / Runs / Users]
    end

    subgraph API["Backend (FastAPI)"]
        B[REST API v1<br/>JWT auth · RBAC · pagination]
    end

    subgraph Storage["Object Storage (MinIO, S3-compatible)"]
        C[(raw zone)]
        D[(staged zone<br/>parquet)]
    end

    subgraph Orchestration["Airflow"]
        E[dataset_ingestion DAG<br/>every 2 min]
    end

    subgraph Spark["PySpark ETL"]
        F[clean · dedup · type cast · validate]
    end

    subgraph PG["PostgreSQL"]
        G[(app metadata<br/>users · datasets · pipeline_runs)]
        H[(staging schema)]
        I[(warehouse schema<br/>star: fact_sales + dims)]
    end

    A -->|REST| B
    B -->|upload| C
    B --> G
    E -->|finds pending datasets| G
    E --> F
    F -->|reads| C
    F -->|writes parquet| D
    F -->|loads| H
    H -->|SQL set-based load| I
    B -->|dashboard queries| I
```

Beyond the core flow, the platform includes (Phase 2/3 features):

- **Pipeline monitoring** — live Airflow DAG state, per-task logs, retries, and manual
  triggers surfaced in the app UI via a backend proxy to the Airflow REST API; a
  webhook alert stub fires on run failure (`ALERT_WEBHOOK_URL`).
- **Data-quality framework** — every run computes per-column null stats and a 0–100
  score (completeness 50% · uniqueness 25% · validity 25%), stored per dataset and
  rendered with a schema explorer in the UI.
- **Metadata catalog & lineage** — dataset registry with schema, row counts, and a
  source → Spark → staging → warehouse lineage view per dataset.
- **Audit log** — sign-ins, uploads, deletions, role changes, and pipeline triggers,
  filterable in an admin-only UI.
- **ML insights** — z-score anomaly detection on daily revenue, Holt-Winters
  forecasting (statsmodels, with a linear-trend fallback), and a lightweight
  Postgres-backed feature registry.

**Data flow:** a file uploaded through the UI lands in the MinIO **raw zone** and is
registered in the dataset catalog (`uploaded`). Every 2 minutes the Airflow DAG picks
up pending datasets and runs the PySpark job: normalize → trim → dedup → drop empty
rows → type-cast → validate (invalid rows counted as *rejected*). Clean data is
written as **staged parquet** and loaded into a Postgres **staging** table; datasets
matching the sales contract flow onward into the **star schema** — `fact_sales` plus
`dim_date`, `dim_product` (Type 1), and `dim_customer` (**SCD Type 2**, full history
via `valid_from`/`valid_to`/`is_current`). Every run writes status + row metrics back
to `pipeline_runs`, so the dashboard always shows real data.

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, TanStack Query, Recharts |
| API | FastAPI, Pydantic v2, SQLAlchemy 2.0 (async), Alembic, JWT (admin/analyst RBAC) |
| Orchestration | Apache Airflow 2.9 (LocalExecutor, TaskFlow API, dynamic task mapping) |
| Transformation | PySpark 3.5 |
| Warehouse | PostgreSQL 16 (staging + star schema, SCD2) |
| Object storage | MinIO (S3-compatible; swappable to AWS S3 via env config) |
| Cache / broker | Redis 7 (reserved for Phase 2 caching/alerts) |
| Infra | Docker Compose, GitHub Actions CI |

## Quick start

Prereqs: Docker Desktop (8 GB RAM recommended) and Python 3.11+ (only for the demo
script). No other local tooling needed.

```bash
git clone <repo-url> && cd dataflow-analytics-platform
cp .env.example .env          # defaults work out of the box for local dev
docker compose up -d --build  # first build takes a few minutes
```

Wait until `docker compose ps` shows everything healthy (first boot ~2 min), then:

| Service | URL | Credentials |
|---|---|---|
| **Web app** | http://localhost:3000 | `admin@dataflow.local` / `admin123!` (or analyst: `analyst@dataflow.local` / `analyst123!`) |
| API docs (OpenAPI) | http://localhost:8000/docs | — |
| Airflow | http://localhost:8080 | `airflow` / `airflow123!` |
| MinIO console | http://localhost:9001 | `dataflow` / `dataflow_dev_password` |

### End-to-end demo (one command)

```bash
python scripts/run_demo.py
```

This logs in, uploads the sample sales files (`data/samples/`), waits for the Airflow
DAG to process them, and prints warehouse stats. Then open the dashboard at
http://localhost:3000 — every chart reflects the ingestion you just ran.

Or do it manually: sign in → **Datasets → Upload dataset** → pick
`data/samples/sales_2026_q1.csv` → watch it go `uploaded → processing → ready` →
check **Pipeline Runs** and the **Dashboard**.

> The Q1 sample intentionally contains 12 duplicate rows and 3 invalid rows
> (impossible date, negative quantity, missing key). The pipeline dedups/rejects
> them — visible in the run's *rejected* count.

## Repository layout

```
├── backend/            FastAPI app (clean architecture)
│   ├── app/api/        routers + dependency wiring (auth guards, services)
│   ├── app/services/   domain logic (auth, datasets, storage, dashboard)
│   ├── app/repositories/  data access (SQLAlchemy async)
│   ├── app/models/     ORM models · app/schemas/  Pydantic DTOs
│   ├── alembic/        migrations (app tables + warehouse star schema)
│   └── tests/          pytest unit + API smoke tests
├── frontend/           React + TS + Tailwind + Recharts SPA
├── airflow/            Airflow image + dataset_ingestion DAG
├── spark-jobs/         dataflow_etl package (PySpark) + run_etl.py + tests
├── docker/             Postgres init scripts
├── data/samples/       demo sales data (CSV + JSON)
├── scripts/            sample-data generator, end-to-end demo script
└── docker-compose.yml  full local stack
```

## Design decisions & tradeoffs

- **Clean architecture in one deployable.** API / service / repository layers are
  strictly separated; ingestion, auth, catalog, and dashboard modules share nothing
  but the DB session, so they can later split into microservices.
- **Spark runs `local[*]` inside the Airflow worker by default.** Zero-config and
  reliable for a laptop demo while keeping real PySpark code. A standalone Spark
  cluster ships behind a compose profile
  (`docker compose --profile spark-cluster up -d` +
  `SPARK_MASTER_URL=spark://spark-master:7077`).
- **Raw files move via the MinIO SDK, not S3A.** Avoids Hadoop-AWS jar management
  locally; at production scale you'd mount the S3A connector and read `s3a://`
  paths directly. Swapping MinIO for AWS S3 is an env-var change
  (`S3_ENDPOINT_URL`, credentials).
- **Warehouse load is set-based SQL from staging.** Spark handles cleaning and
  validation; dimension/fact upserts (including SCD2) are idempotent SQL — re-running
  a dataset never duplicates facts (`ON CONFLICT DO NOTHING` on the order/product key).
- **Run bookkeeping lives in the app DB**, so the UI shows pipeline state without
  coupling to Airflow's internals (Airflow REST integration is a Phase 2 item).

## Configuration

All config is environment-based (`.env`, see `.env.example`) — no hardcoded secrets.
Key toggles:

| Variable | Purpose |
|---|---|
| `SPARK_MASTER_URL` | `local[*]` (default) or `spark://spark-master:7077` |
| `S3_ENDPOINT_URL` / `S3_*` | Point at MinIO (default) or real AWS S3 |
| `SEED_DEMO_USERS` | Auto-create demo admin/analyst on first boot (disable in prod) |
| `JWT_SECRET` | **Change for anything non-local** |

## Running tests

```bash
# Backend (unit + API smoke tests, in-memory SQLite + fake storage)
cd backend && pip install -r requirements-dev.txt && pytest

# ETL (PySpark transformations, local Spark session — needs Java 11+)
cd spark-jobs && pip install -r requirements.txt pytest && pytest

# Frontend (typecheck + production build)
cd frontend && npm install && npm run build
```

CI (GitHub Actions) runs all three plus a `docker compose config` check on every
push/PR — see `.github/workflows/ci.yml`.

## What this demonstrates (portfolio notes)

- **Data engineering:** medallion-style zones (raw → staged → warehouse), star schema
  modeling, SCD Type 2 dimension, idempotent loads, schema-contract-driven routing,
  data validation with reject metrics.
- **Orchestration:** Airflow TaskFlow DAG with dynamic task mapping, retries, run
  bookkeeping surfaced in a product UI, and live monitoring/trigger/log access via
  the Airflow REST API.
- **Data governance:** per-run quality scoring with column-level stats, dataset
  lineage, and a complete audit trail of user actions.
- **ML engineering:** anomaly detection and time-series forecasting served through
  the API with graceful fallbacks, plus a feature registry pattern.
- **Backend engineering:** async FastAPI with clean architecture, JWT + role-based
  authorization, pagination, structured logging (structlog), Alembic migrations,
  testable service layer (fake storage, in-memory DB).
- **Frontend engineering:** typed API client, server-state management with TanStack
  Query, role-aware routing, responsive SaaS-style dashboard with live-refreshing
  charts.
- **DevOps:** one-command containerized stack with healthcheck-ordered startup,
  environment-based config, CI for lint/test/build.

## Roadmap (bonus ideas)

Phases 1–3 are implemented. Remaining stretch goals: Kafka streaming ingestion,
incremental/CDC-style ETL, dataset versioning/snapshots, and a pipeline
cost/performance dashboard.
# Dataflow-Analytics-Platform
