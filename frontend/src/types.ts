export type UserRole = "admin" | "analyst";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

export type DatasetStatus = "uploaded" | "processing" | "ready" | "failed";

export interface Dataset {
  id: string;
  name: string;
  description: string | null;
  owner_id: string | null;
  owner_email: string | null;
  source_format: "csv" | "json" | "xlsx";
  source_type: "upload" | "api";
  object_key: string;
  size_bytes: number;
  row_count: number | null;
  status: DatasetStatus;
  created_at: string;
  updated_at: string;
}

export type RunStatus = "queued" | "running" | "success" | "failed";

export interface PipelineRun {
  id: string;
  dag_id: string;
  dataset_id: string | null;
  dataset_name: string | null;
  status: RunStatus;
  triggered_by: string;
  started_at: string;
  finished_at: string | null;
  rows_processed: number;
  rows_rejected: number;
  error_message: string | null;
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface DashboardStats {
  total_datasets: number;
  datasets_ready: number;
  total_runs: number;
  runs_succeeded: number;
  runs_failed: number;
  rows_processed_total: number;
  storage_bytes: number;
}

export interface RunsByDay {
  day: string;
  success: number;
  failed: number;
}

export interface RowsByDay {
  day: string;
  rows: number;
}

export interface WarehouseSummary {
  fact_rows: number;
  order_count: number;
  avg_order_value: number;
  revenue_by_category: { category: string; revenue: number }[];
  revenue_by_region: { region: string; revenue: number }[];
  revenue_by_day: { day: string; revenue: number }[];
}

// ---- Phase 2/3 ----

export interface ColumnStat {
  name: string;
  dtype: string;
  null_count: number;
  null_ratio: number;
}

export interface QualityReport {
  id: string;
  dataset_id: string;
  run_id: string | null;
  score: number;
  total_rows: number;
  empty_rows: number;
  duplicate_rows: number;
  rejected_rows: number;
  column_stats: ColumnStat[] | null;
  created_at: string;
}

export interface LineageNode {
  id: string;
  label: string;
  kind: "source" | "job" | "storage" | "table" | "warehouse";
}

export interface LineageGraph {
  nodes: LineageNode[];
  edges: { source: string; target: string }[];
}

export interface AuditLog {
  id: string;
  user_id: string | null;
  user_email: string;
  action: string;
  resource_type: string;
  resource_id: string | null;
  detail: Record<string, unknown> | null;
  created_at: string;
}

export interface AirflowDag {
  dag_id: string;
  is_paused: boolean;
  is_active: boolean;
  schedule_interval?: { value?: string } | null;
  next_dagrun?: string | null;
  description?: string | null;
}

export interface AirflowDagRun {
  dag_run_id: string;
  state: "queued" | "running" | "success" | "failed";
  execution_date: string;
  start_date: string | null;
  end_date: string | null;
  run_type: string;
}

export interface AirflowTaskInstance {
  task_id: string;
  state: string | null;
  try_number: number;
  map_index: number;
  duration: number | null;
}

export interface FeatureDefinition {
  id: string;
  name: string;
  description: string | null;
  entity: string;
  dtype: string;
  expression: string;
  owner_email: string;
  created_at: string;
}

// ---- Dataset insights (profiling + ML) ----

export interface ProfileColumn {
  name: string;
  dtype: string;
  kind: "numeric" | "datetime" | "boolean" | "categorical" | "text" | "id";
  null_count: number;
  null_ratio: number;
  unique_count: number;
  sample_values: (string | number | boolean | null)[];
}

export interface DatasetProfile {
  dataset_id: string;
  name: string;
  source_format: string;
  source_type: string;
  status: string;
  last_ingested_at: string;
  row_count: number;
  column_count: number;
  duplicate_rows: number;
  missing_cells: number;
  missing_ratio: number;
  memory_bytes: number;
  sampled: boolean;
  summary: string;
  columns: ProfileColumn[];
}

export interface HistogramBin {
  bin_start: number;
  bin_end: number;
  count: number;
}

export interface NumericStat {
  name: string;
  count: number;
  mean: number | null;
  std: number | null;
  min: number | null;
  q25: number | null;
  median: number | null;
  q75: number | null;
  max: number | null;
  negative_count: number;
  zero_count: number;
  histogram: HistogramBin[];
}

export interface CategoricalStat {
  name: string;
  unique_count: number;
  top_values: { value: string; count: number }[];
}

export interface DatetimeStat {
  name: string;
  min: string;
  max: string;
  span_days: number;
  daily_counts: { day: string; count: number }[];
}

export interface DatasetStatistics {
  numeric: NumericStat[];
  categorical: CategoricalStat[];
  datetime: DatetimeStat[];
}

export interface DatasetPreview {
  columns: string[];
  rows: (string | number | boolean | null)[][];
  total_rows: number;
}

export interface AnomalyColumn {
  name: string;
  iqr_outliers: number;
  zscore_outliers: number;
  lower_fence: number | null;
  upper_fence: number | null;
  mean: number | null;
  std: number | null;
  examples: number[];
}

export interface TimeSeriesAnomalies {
  column: string;
  metric: string;
  mean: number;
  std: number | null;
  anomalies: number;
  points: { day: string; value: number; zscore: number; is_anomaly: boolean }[];
}

export interface DatasetAnomalies {
  threshold: number;
  columns: AnomalyColumn[];
  time_series: TimeSeriesAnomalies | null;
}

export interface DatasetForecast {
  metric: string;
  date_column: string;
  value_column: string | null;
  method: string;
  horizon: number;
  points: { day: string; value: number; kind: "history" | "forecast" }[];
}

export interface CorrelationResult {
  columns: string[];
  matrix: (number | null)[][];
  strong_pairs: { a: string; b: string; correlation: number }[];
}

export interface Recommendation {
  severity: "critical" | "warning" | "info";
  column: string | null;
  action: string;
  message: string;
}

export interface FeatureImportance {
  target: string;
  target_kind: string;
  method: string;
  features: { feature: string; importance: number; correlation: number }[];
}

export interface SchemaDrift {
  has_drift: boolean;
  added_columns: string[];
  removed_columns: string[];
  dtype_changes: { column: string; from: string; to: string }[];
  null_ratio_shifts: {
    column: string;
    previous_null_ratio: number | null;
    current_null_ratio: number | null;
    delta: number;
  }[];
  row_count_change: {
    previous: number;
    current: number;
    delta: number;
    delta_ratio: number | null;
  };
}

export interface MlInsights {
  dataset_id: string;
  summary: string;
  correlation: CorrelationResult;
  anomalies: DatasetAnomalies;
  recommendations: Recommendation[];
  feature_importance: FeatureImportance | null;
  drift: SchemaDrift | null;
}

export interface SampleSource {
  id: string;
  name: string;
  description: string;
  default_records: number;
}

export interface QualityOverviewRow {
  dataset_id: string;
  dataset_name: string;
  dataset_status: string;
  score: number;
  quality_status: "passed" | "warning" | "failed";
  total_rows: number;
  duplicate_rows: number;
  rejected_rows: number;
  empty_rows: number;
  checked_at: string | null;
}

export interface WarehouseTableInfo {
  name: string;
  kind: "fact" | "dimension" | "report";
  description: string;
  row_count: number | null;
}

export interface WarehouseTableSample {
  name: string;
  columns: string[];
  rows: (string | null)[][];
}

export interface AnomalyResponse {
  metric: string;
  threshold: number;
  mean: number;
  std: number;
  points: { day: string; value: number; zscore: number; is_anomaly: boolean }[];
  anomalies: number;
}

export interface ForecastResponse {
  metric: string;
  method: string;
  horizon: number;
  points: { day: string; value: number; kind: "history" | "forecast" }[];
}
