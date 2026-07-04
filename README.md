# DataFlow Analytics Platform

A portfolio-grade, enterprise-style **data engineering platform** that shows the
complete journey of data end to end:

**Source data → Ingestion → Raw zone → Validation → Transformation → Warehouse →
Analytics & ML insights → Monitoring → Documentation** — all runnable with a single
`docker compose up`.

Think of it as a scaled-down Databricks / Azure Data Factory clone built to
demonstrate real-world data engineering practices.

---

## Architecture

```mermaid
flowchart LR
    subgraph Sources["Data Sources"]
        S1[CSV / JSON / XLSX uploads]
        S2[Simulated API sources<br/>sales · payments · web events]
    end

    subgraph UI["Frontend (React + TS + Tailwind)"]
        A[Overview · Catalog · Runs · Quality<br/>Warehouse · Lineage · Logs · ML]
    end

    subgraph API["Backend (FastAPI)"]
        B[REST API v1<br/>JWT auth · RBAC · pagination]
        P[Profiling + ML insights<br/>pandas · z-score/IQR · forecasts]
    end

    subgraph Storage["Object Storage (MinIO, S3-compatible)"]
        C[(raw zone<br/>raw/yyyy/mm/dd/…)]
        D[(staged zone<br/>parquet)]
    end

    subgraph Orchestration["Airflow"]
        E[dataset_ingestion · every 2 min]
        E2[reporting_refresh · hourly]
        E3[data_quality_monitor · daily]
    end

    subgraph Spark["PySpark ETL"]
        F[clean · dedup · type cast · validate]
    end

    subgraph PG["PostgreSQL"]
        G[(app metadata<br/>datasets · pipeline_runs · quality)]
        H[(staging schema)]
        I[(warehouse star schema<br/>fact_sales · fact_orders<br/>dim_date · dim_product<br/>dim_customer SCD2 · dim_region)]
        J[(reporting matviews<br/>rpt_daily/category/region_revenue)]
    end

    S1 -->|upload| B
    S2 -->|pull| B
    A -->|REST| B
    B -->|raw files| C
    B --> G
    B --> P
    P -->|reads raw| C
    E -->|finds pending datasets| G
    E --> F
    F -->|reads| C
    F -->|writes parquet| D
    F -->|loads| H
    H -->|SQL set-based load| I
    E2 -->|refresh| J
    E3 -->|alerts| G
    B -->|dashboard queries| I
```

**Data flow:** a file uploaded through the UI (or pulled from a simulated API
source) lands in the MinIO **raw zone** under a timestamped path
(`raw/yyyy/mm/dd/<dataset-id>/<file>`) and is registered in the dataset catalog.
Every 2 minutes the Airflow ingestion DAG picks up pending datasets and runs the
PySpark job: normalize → trim → dedup → drop empty rows → type-cast → validate
(invalid rows counted as *rejected*). Clean data is written as **staged parquet**
and loaded into a Postgres **staging** table; datasets matching the sales contract
flow onward into the **star schema** — `fact_sales` (line grain) and `fact_orders`
(order grain) plus `dim_date`, `dim_product` (Type 1), `dim_customer` (**SCD
Type 2**), and `dim_region`. Every run writes status + row metrics back to
`pipeline_runs` and a **data-quality report**, so the dashboards always show real
data. An hourly DAG refreshes the reporting materialized views; a daily DAG checks
for failed runs and low quality scores and pushes webhook alerts.

## Big-picture modules

| # | Module | What's implemented |
|---|---|---|
| 1 | **Data sources** | Sample datasets (sales, customers, products, orders, payments, web events) + CSV/JSON/XLSX upload + simulated API ingestion (`POST /datasets/ingest-api`) |
| 2 | **Ingestion layer** | Raw-zone loading with timestamped folder structure; every run tracked in `pipeline_runs` metadata |
| 3 | **Raw storage** | MinIO raw + staged buckets; originals kept immutable; sample files in `data/samples/` |
| 4 | **Validation** | Schema contract, nulls, duplicates, invalid dates, negative amounts, missing keys; per-run quality report with 0–100 score → Passed / Warning / Failed |
| 5 | **Transformation** | PySpark cleaning, column/type standardization, curated staged parquet, idempotent re-runs |
| 6 | **Warehouse** | Star schema (`fact_sales`, `fact_orders`, `dim_customer` SCD2, `dim_product`, `dim_date`, `dim_region`), Alembic migrations, seeded regions, reporting matviews |
| 7 | **Orchestration** | 3 Airflow DAGs (ingestion, reporting refresh, quality monitor) with retries, logging, failure alerts |
| 8 | **Backend APIs** | Pipeline runs, dataset catalog, quality results, dashboard KPIs, warehouse explorer, logs, profiling + ML insights per dataset |
| 9 | **Frontend** | Overview, Dataset Catalog, Dataset Detail (7 tabs), Pipeline Runs, Data Quality, Warehouse Explorer, Lineage, Logs, Monitoring, ML Insights, Audit, Users |
| 10 | **Monitoring** | Structured logs (structlog), run history + durations, Airflow task logs in UI, retry counts, webhook alerts |
| 11 | **Documentation** | This README: architecture, setup, folder structure, pipeline flow |
| 12 | **Docker** | Compose stack: frontend, backend, PostgreSQL, Airflow (init/webserver/scheduler), Redis, MinIO, optional Spark cluster |

## Dataset analytics & ML insights

Selecting any dataset in the catalog opens a **dataset detail dashboard** computed
from the *actual ingested data* (pandas over the raw-zone file, cached in-process —
no mocked numbers):

- **Overview** — rows/columns/missing/duplicates, auto-generated natural-language
  summary, metadata, latest quality score
- **Statistics** — histograms per numeric column, top-value frequencies per
  categorical column, daily-volume trends per date column
- **ML Insights** — explainable by design:
  - anomaly detection: z-score + IQR fences per numeric column, plus daily-volume
    anomalies on the time axis
  - forecasting: moving average + linear trend over a daily aggregate
  - Pearson correlation matrix with strong-pair highlights
  - feature importance vs. a selected target column (|Pearson r|)
  - **data drift** between the two most recent ingestions (schema, dtype,
    null-ratio shifts, row-count change)
  - recommended cleaning actions (severity-ranked)
- **Data Quality** — ETL-produced score, score trend across runs, column completeness
- **Schema** — column kinds (numeric/datetime/categorical/id), distinct counts, samples
- **Preview** — first 50 records
- **Lineage** — raw file → Spark → staged parquet + staging table → star schema

Endpoints: `/api/v1/datasets/{id}/profile · /statistics · /preview · /quality ·
/ml-insights · /anomalies · /forecast · /lineage`.

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, TanStack Query, Recharts |
| API | FastAPI, Pydantic v2, SQLAlchemy 2.0 (async), Alembic, JWT (admin/analyst RBAC) |
| Profiling / ML | pandas + numpy (z-score, IQR, moving-average forecast, Pearson), statsmodels (Holt-Winters on warehouse series) |
| Orchestration | Apache Airflow 2.9 (LocalExecutor, TaskFlow API, dynamic task mapping) |
| Transformation | PySpark 3.5 |
| Warehouse | PostgreSQL 16 (staging + star schema, SCD2, materialized reporting views) |
| Object storage | MinIO (S3-compatible; swappable to AWS S3 via env config) |
| Cache / broker | Redis 7 |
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

This logs in, uploads the sample datasets (`data/samples/`), pulls a batch from the
simulated Sales Orders API, waits for the Airflow DAG to process everything, then
prints warehouse stats and live ML insights. Open http://localhost:3000 — every
chart reflects the ingestion you just ran.

Or do it manually: sign in → **Dataset Catalog → Upload dataset** (or **Ingest from
API**) → watch it go `uploaded → processing → ready` → click the dataset to explore
its profile, statistics, and ML insights.

> The Q1 sample intentionally contains 12 duplicate rows and 3 invalid rows
> (impossible date, negative quantity, missing key). The pipeline dedups/rejects
> them — visible in the run's *rejected* count and the quality report.

## Repository layout

```
├── backend/            FastAPI app (clean architecture)
│   ├── app/api/        routers + dependency wiring (auth guards, services)
│   ├── app/services/   domain logic (datasets, storage, insights, profiling,
│   │                   quality, warehouse, dashboard, sample_sources, …)
│   ├── app/repositories/  data access (SQLAlchemy async)
│   ├── app/models/     ORM models · app/schemas/  Pydantic DTOs
│   ├── alembic/        migrations (app tables + warehouse star schema + matviews)
│   └── tests/          pytest unit + API tests (incl. profiling/ML insights)
├── frontend/           React + TS + Tailwind + Recharts SPA
├── airflow/            Airflow image + 3 DAGs (ingestion, reporting, quality)
├── spark-jobs/         dataflow_etl package (PySpark) + run_etl.py + tests
├── docker/             Postgres init scripts
├── data/samples/       demo datasets (sales, customers, products, orders,
│                       payments, web events)
├── scripts/            sample-data generator, end-to-end demo script
└── docker-compose.yml  full local stack
```

## Design decisions & tradeoffs

- **Clean architecture in one deployable.** API / service / repository layers are
  strictly separated; ingestion, auth, catalog, insights, and dashboard modules
  share nothing but the DB session, so they can later split into microservices.
- **Explainable ML first.** Insights use transparent methods (z-score, IQR,
  moving-average + trend, Pearson) that are cheap to compute, easy to defend in an
  interview, and honest about their limits — with heavier models as a clear
  upgrade path.
- **Profiling reads the raw file, capped at 100k rows,** cached per
  (dataset, updated_at) — instant tab switching without a feature store.
- **Spark runs `local[*]` inside the Airflow worker by default.** Zero-config for a
  laptop demo while keeping real PySpark code; a standalone Spark cluster ships
  behind a compose profile (`docker compose --profile spark-cluster up -d`).
- **Warehouse load is set-based SQL from staging.** Dimension/fact upserts
  (including SCD2) are idempotent — re-running a dataset never duplicates facts.
  `fact_orders` is aggregated to order grain from the same staging rows.
- **Run bookkeeping lives in the app DB**, so the UI shows pipeline state without
  coupling to Airflow's internals; the Airflow REST API is proxied for live task
  logs, retries, and manual triggers.

## Configuration

All config is environment-based (`.env`, see `.env.example`) — no hardcoded secrets.
Key toggles:

| Variable | Purpose |
|---|---|
| `SPARK_MASTER_URL` | `local[*]` (default) or `spark://spark-master:7077` |
| `S3_ENDPOINT_URL` / `S3_*` | Point at MinIO (default) or real AWS S3 |
| `SEED_DEMO_USERS` | Auto-create demo admin/analyst on first boot (disable in prod) |
| `ALERT_WEBHOOK_URL` | Webhook for failure + quality alerts (Slack-style JSON) |
| `JWT_SECRET` | **Change for anything non-local** |

## Running tests

```bash
# Backend (unit + API tests, in-memory SQLite + fake storage)
cd backend && pip install -r requirements-dev.txt && pytest

# ETL (PySpark transformations, local Spark session — needs Java 11+)
cd spark-jobs && pip install -r requirements.txt pytest && pytest

# Frontend (typecheck + production build)
cd frontend && npm install && npm run build
```

CI (GitHub Actions) runs all three plus a `docker compose config` check on every
push/PR — see `.github/workflows/ci.yml`.

## Screenshots

> Add screenshots after running the demo — suggested captures:
>
> - `docs/screenshots/overview.png` — Overview dashboard with KPIs and charts
> - `docs/screenshots/dataset-ml-insights.png` — Dataset detail → ML Insights tab
> - `docs/screenshots/data-quality.png` — platform-wide Data Quality page
> - `docs/screenshots/warehouse.png` — Warehouse Explorer with star schema tables
> - `docs/screenshots/lineage.png` — Lineage view
> - `docs/screenshots/airflow.png` — Airflow DAGs

## What this demonstrates (portfolio notes)

- **Data engineering:** medallion-style zones (raw → staged → warehouse), star
  schema modeling at two grains, SCD Type 2 dimension, idempotent loads,
  schema-contract-driven routing, validation with reject metrics.
- **Orchestration:** multiple Airflow DAGs (ingestion with dynamic task mapping,
  hourly reporting refresh, daily quality monitoring) with retries and alerting.
- **Data governance:** per-run quality scoring, platform-wide quality dashboard,
  dataset lineage, drift detection, and a complete audit trail.
- **ML engineering:** explainable anomaly detection, forecasting, correlation and
  feature-importance analysis served per dataset through the API with clean
  empty/error states.
- **Backend engineering:** async FastAPI with clean architecture, JWT + RBAC,
  pagination, structured logging, Alembic migrations, 50+ tests with fakes.
- **Frontend engineering:** typed API client, TanStack Query server state,
  role-aware routing, a 12-page SaaS-style analytics UI with live-refreshing charts.
- **DevOps:** one-command containerized stack with healthcheck-ordered startup,
  environment-based config, CI for lint/test/build.

## Roadmap (future improvements)

- Kafka streaming ingestion + incremental/CDC-style ETL
- dbt models on top of the warehouse & dataset versioning/snapshots
- Great Expectations-style declarative validation rules
- Heavier ML (Prophet/ARIMA forecasting, isolation forests) behind the same APIs
- Pipeline cost/performance dashboard and SLA tracking
