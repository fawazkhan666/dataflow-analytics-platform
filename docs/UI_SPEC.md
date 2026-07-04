# DataFlow Analytics — UI Specification

A screen-by-screen design reference for the platform UI. Every screen lists its
purpose, layout, the data it shows (with the API endpoint that feeds it), its
states, and its interactions — enough to redesign each page in Figma or code
without reading the source.

---

## 1. Design foundations

### 1.1 Layout system

| Token | Value |
|---|---|
| App shell | Fixed left sidebar **240px** (desktop ≥768px), content area fills the rest |
| Content padding | 32px horizontal, 24px vertical (16px horizontal on mobile) |
| Card | White surface, 1px `slate-200` border, 12px radius, subtle shadow, 20px padding |
| Grid gaps | 16px between cards, 24px between page sections |
| Page header | Title 24px bold + one-line grey subtitle; optional action button top-right |
| Mobile | Sidebar collapses to a top bar with horizontal nav links |

### 1.2 Color language

**Neutrals** — Slate scale. Page background `slate-50`-ish white, body text
`slate-800`, secondary text `slate-500`, muted/labels `slate-400`, borders
`slate-200`, sidebar `slate-900` (dark).

**Brand / accent** — Indigo. `indigo-600` for primary buttons and links,
`indigo-500 #6366f1` as the primary chart color.

**Status colors (reserved — never used for decorative series):**

| Meaning | Fill | Text | Used for |
|---|---|---|---|
| Success / ready / passed | `emerald-50` | `emerald-700` | dataset ready, run success, quality ≥85 |
| Warning / processing / running | `amber-50` | `amber-700` | processing, quality 60–84 |
| Error / failed | `rose-50` | `rose-700` | failed runs, quality <60, errors |
| Info / uploaded / queued | `sky-50` / `slate-100` | `sky-700` / `slate-600` | uploaded, queued |

**Chart palette (validated CVD-safe):** indigo `#6366f1` (primary), emerald
`#10b981` (success series), rose `#f43f5e` (failure/anomaly series), amber
`#f59e0b` (warning / negative correlation), sky `#0ea5e9` (secondary series),
slate `#94a3b8` (muted). Grid lines `#e2e8f0` dashed; axis text 12px `#64748b`;
no axis/tick lines. Legends appear whenever a chart has ≥2 series.

### 1.3 Shared components

- **StatusBadge** — pill, 12px medium text, tinted background + ring (colors above).
- **StatTile / KPI card** — small uppercase grey label, 30px bold value, optional
  12px hint line below.
- **Data table** — full-width; header row `slate-50` background, 11px uppercase
  tracking-wide `slate-500`; rows divided by `slate-100` hairlines; row hover
  `slate-50/60`. Identifiers/columns render in monospace 12px.
- **Tabs** — segmented control: `slate-100` track, active segment = white pill
  with shadow; inactive text `slate-500`.
- **EmptyState** — centered block: medium `slate-600` title + smaller `slate-400`
  hint that tells the user *how to populate the screen* ("Upload a dataset and
  let the pipeline run…"). Every list/chart has one.
- **Modal** — centered card (max-width 512px), 16px radius, dark
  `slate-900/50` scrim; title + description + form fields + right-aligned
  Cancel / primary buttons; inline rose error strip on failure.
- **Pagination** — "Page X of Y · N items" left, Previous/Next buttons right.
- **ScoreRing** — circular progress ring showing the 0–100 quality score, ring
  color by band (≥85 emerald, 60–84 amber, <60 rose), score number centered.
- **KindChip** — small tinted chip for column kinds: numeric=indigo,
  datetime=sky, categorical/boolean=emerald, id=amber, text=slate.

### 1.4 Global behaviors

- Server state via polling: dashboards refresh every 15–30s, run/dataset lists
  every 10s. No manual refresh buttons needed.
- Loading = EmptyState "Loading…" inside the card (no skeletons currently — a
  redesign could add shimmer skeletons).
- Errors = EmptyState with the API's human-readable message (`detail` field).
- 401 anywhere → token cleared → redirected to Login.
- Role gating: `admin` sees Audit Log + Users nav items, Delete buttons, and
  DAG trigger buttons; `analyst` does not.

---

## 2. App shell & navigation

**Sidebar (dark `slate-900`, 240px):**
logo block (indigo square "D" + "DataFlow"), then nav items with tiny glyph
icons; active item = `slate-800` background + white text. Bottom block: user's
full name, email, role chip, Sign out button.

Nav order:

1. Overview `/`
2. Dataset Catalog `/datasets`
3. Pipeline Runs `/runs`
4. Data Quality `/quality`
5. Warehouse `/warehouse`
6. Lineage `/lineage`
7. Monitoring `/monitoring`
8. Logs `/logs`
9. ML Insights `/insights`
10. Audit Log `/audit` *(admin)*
11. Users `/users` *(admin)*

**Primary user journey:** Catalog → upload/ingest → watch status chip go
`uploaded → processing → ready` → click dataset → explore the 7-tab detail
dashboard. Secondary journeys: quality triage (Data Quality → dataset), failure
triage (Logs/Monitoring → error → dataset).

---

## 3. Screens

### 3.1 Login `/login`

Full-screen dark (`slate-950`) centered layout. Logo mark, "DataFlow Analytics"
title, "Sign in to your workspace" subtitle. Card (dark `slate-900`, border
`slate-800`): Email + Password fields, indigo submit button ("Signing in…" while
pending), rose inline error on bad credentials. No self-registration — demo
credentials live in the README.

### 3.2 Overview `/` (home dashboard)

**Purpose:** 10-second health read of the whole platform.

**Layout:** 4 KPI tiles in a row, then a 2-column chart grid (5 charts).

| Element | Data | Endpoint |
|---|---|---|
| KPI: Datasets | total + "N ready" hint | `GET /dashboard/stats` |
| KPI: Pipeline runs | total + "N succeeded · N failed" | same |
| KPI: Rows processed | lifetime sum | same |
| KPI: Raw storage | bytes in raw zone | same |
| Stacked bar: Runs per day (14d) | success (emerald) + failed (rose) stacked | `GET /dashboard/runs-by-day` |
| Line: Rows processed per day | indigo line | `GET /dashboard/rows-by-day` |
| Horizontal bar: Revenue by category | indigo bars, $-formatted axis | `GET /dashboard/warehouse-summary` |
| Horizontal bar: Order revenue by region | sky bars | same |
| Line: Warehouse revenue over time | emerald line | same |

Refresh 15–30s. Every chart has an EmptyState until the pipeline has run.

### 3.3 Dataset Catalog `/datasets`

**Purpose:** the entry point for all data — everything ingested, uploads and
API pulls alike.

**Header actions:** two buttons — secondary "⇣ Ingest from API" (indigo tint)
and primary "+ Upload dataset" (solid indigo).

**Body:** one card containing a search input (debounced filter, resets to page
1) and the datasets table:

| Column | Rendering |
|---|---|
| Name | link to detail page; truncated grey description under it |
| Source | chip: "API pull" (indigo tint) or "upload" (slate) |
| Format | uppercase CSV/JSON/XLSX |
| Size | human bytes |
| Rows | number or "—" until processed |
| Status | StatusBadge (uploaded/processing/ready/failed) |
| Owner | email |
| Updated | datetime |
| *(admin)* | rose "Delete" text button with confirm dialog |

Polls every 10s so users watch status change live. Pagination (10/page).

**Upload modal:** Name, optional Description, file picker (.csv/.json/.xlsx),
note that processing takes ~2 min. **API ingest modal:** Source dropdown
(Sales Orders API / Payments Provider / Web Analytics Export — description of
the selected source shown beneath), optional record count (placeholder shows
the source default), "Ingest batch" button. Endpoints: `POST /datasets`
(multipart), `GET /datasets/sources`, `POST /datasets/ingest-api`.

### 3.4 Dataset Detail `/datasets/:id` — the flagship screen

**Header:** "← Dataset catalog" breadcrumb, dataset name + description,
right side: "API source" chip when applicable + StatusBadge. Below: 7-tab
segmented control.

All tabs (except Quality/Lineage) are computed live from the actual ingested
file. If the file can't be parsed, tabs show one clean error state with the
backend's message.

**Tab 1 — Overview**
- 4 KPI tiles: Rows (with "sampled" hint if >100k), Columns, Missing cells %,
  Duplicate rows. (`GET /datasets/{id}/profile`)
- "Auto-generated summary" card — one natural-language paragraph describing
  shape, completeness, time span, key numeric range.
- Two-column: "Dataset details" definition list (format, source, size, owner,
  object key, created, last ingestion, ID) · "Data quality" card (ScoreRing +
  4 mini-metrics, or EmptyState if not yet processed).

**Tab 2 — Statistics** (`GET /datasets/{id}/statistics`)
- Full-width time-series card per date column: rows-per-day indigo line,
  min→max range + span in the header.
- Then a 2-column grid: **Histogram card** per numeric column (indigo bars,
  mean/median/σ in header, min/q25/q75/max strip below) and **Frequency card**
  per categorical column (horizontal sky bars, top-12 values, height adapts to
  value count).

**Tab 3 — ML Insights** (`GET /datasets/{id}/ml-insights`, `GET .../forecast`)
Stacked sections:
1. **Recommended cleaning actions** — list; each row = severity chip
   (CRITICAL rose / WARNING amber / INFO sky) + sentence ("'email' has 8%
   missing values — impute or backfill…").
2. **Data drift vs. previous ingestion** — three states: grey "only one
   ingestion so far", green "✓ no drift", or a change list (added/removed
   columns, dtype changes, null-ratio shifts, row-count delta).
3. **Forecast** (left) — actual = solid indigo line, forecast = dashed sky
   line, legend, method + horizon caption.
   **Daily volume anomalies** (right) — indigo line with small dots; anomaly
   days = larger rose dots with white ring; caption explains the ±σ rule.
4. **Outliers per numeric column** — table (IQR count, z-score count, fences,
   mean·σ, example values); rows with outliers get faint amber tint.
5. **Correlation matrix** (left) — colored cell grid, diverging encoding:
   indigo = positive, amber = negative, intensity = |r|, value printed in each
   cell; "strong relationships (|r|≥0.5)" list underneath.
   **Feature importance** (right) — target-column dropdown (numeric or
   low-cardinality categorical); horizontal indigo bars of |Pearson r|, domain
   0–1; empty state prompts "Pick a target column".

**Tab 4 — Data Quality** (`GET /datasets/{id}/quality`, `.../quality/history`)
- ScoreRing + weight caption ("completeness 50% · uniqueness 25% · validity
  25%") + Passed/Warning/Failed badge + 4 metrics (ingested / empty removed /
  duplicates removed / rejected).
- "Score across ingestion runs" line chart (emerald, y 0–100) when ≥2 runs.
- Column completeness table: per column an emerald progress bar of
  (1 − null ratio) with percentage.

**Tab 5 — Schema** (from profile)
Table: column (mono), dtype, KindChip, nulls (count + %), distinct count,
sample values ("A · B · C").

**Tab 6 — Preview** (`GET /datasets/{id}/preview?rows=50`)
"First 50 of N rows" horizontally scrollable table; nulls render as a faint ∅.

**Tab 7 — Lineage** (`GET /datasets/{id}/lineage`)
Horizontal node chain with arrows: raw file (sky) → PySpark job (indigo) →
staged parquet (amber) + staging table (slate) → warehouse star schema
(emerald, only when fact rows exist). Each node = rounded card with tiny
uppercase kind label + name.

### 3.5 Pipeline Runs `/runs`

Filter pills (All / Running / Success / Failed) above a table: run id, DAG,
dataset link, StatusBadge, triggered by, started, duration, rows processed
(with rejected count). 15/page, polls 10s.

### 3.6 Data Quality `/quality` (`GET /quality/overview`)

- 4 KPI tiles: Average score, Passed ≥85 (emerald number), Warning 60–84
  (amber), Failed <60 (rose).
- Table sorted worst-first: dataset link, QualityBadge (✓ passed / ⚠ warning /
  ✕ failed — icon + word, never color alone), ScoreBar (mini progress bar +
  number), rows, duplicates, rejected, last checked.

### 3.7 Warehouse Explorer `/warehouse`

- 4 KPI tiles: Fact rows (sales), Orders, Avg order value, Tables & views.
  (`GET /dashboard/warehouse-summary`, `GET /warehouse/tables`)
- "Order revenue by region" horizontal bar chart.
- Three card groups — **Fact tables**, **Dimensions**, **Reporting views** —
  each table = clickable card: mono table name, kind chip
  (fact=indigo / dimension=emerald / report=amber), one-line description, bold
  row count. Selected card gets indigo border/tint.
- Clicking a card opens a "sample" card below: first 25 rows
  (`GET /warehouse/tables/{name}/sample`), scrollable, Close button.

### 3.8 Lineage `/lineage`

One card: dataset dropdown (name + status) → renders the same LineageView
chain as the detail tab, plus a link to the dataset and a caption explaining
that only sales-contract datasets continue into the star schema.

### 3.9 Monitoring `/monitoring` (Airflow live)

- Header pill: "● Airflow healthy" (emerald) / "● Airflow unreachable" (rose).
- One card per DAG (`dataset_ingestion`, `reporting_refresh`,
  `data_quality_monitor`): mono DAG id, description + schedule + paused state;
  admin sees "▶ Trigger run". Inside, a runs table (last 10) — each row
  expands to its task instances (task id, duration, "N tries" retry count,
  StatusBadge, "Logs" button).
- **Log modal:** dark terminal-style `slate-950` panel, 12px mono light text,
  full raw Airflow task log, max-height 80vh.

### 3.10 Logs `/logs`

Execution history for run-level triage: status dropdown filter + note that
task-level logs live in Monitoring. Table: run id (short mono), DAG, dataset
link, StatusBadge, triggered by, started, **duration**, rows (with −rejected
in rose). Failed rows are tinted rose and expand to a dark panel showing the
full error message. 20/page, polls 10s.

### 3.11 ML Insights `/insights` (warehouse-level)

Global (not per-dataset) analytics on warehouse revenue: anomaly card
(z-score on daily revenue, ReferenceDot markers, anomaly-count pill), forecast
card (Holt-Winters/linear), and the feature registry (definitions table + add
form). Complements the per-dataset ML tab.

### 3.12 Audit Log `/audit` *(admin)*

Filterable table of every sensitive action (sign-ins, uploads, deletions, role
changes, pipeline triggers): timestamp, user email, action code (mono),
resource, JSON detail.

### 3.13 Users `/users` *(admin)*

User management table: name, email, role chip, active state, created; create
user form; role/active toggles.

---

## 4. State matrix (design every screen for all four)

| State | Treatment |
|---|---|
| Loading | EmptyState "Loading…" inside the card |
| Empty (no data yet) | EmptyState title + actionable hint |
| Error | EmptyState with the API's `detail` message (e.g. "The dataset is empty — nothing to profile") |
| Populated | as specced above |

Special cases worth designing deliberately: dataset detail for an **unparseable
file** (single error panel replaces tabs 2/3/5/6), drift with **only one
ingestion**, forecast with **no date column**, warehouse tables **before first
ETL run** (row counts 0 / "—").
