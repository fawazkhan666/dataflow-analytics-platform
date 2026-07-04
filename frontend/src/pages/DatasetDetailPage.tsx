import { useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import LineageView from "../components/LineageView";
import {
  Card,
  EmptyState,
  PageHeader,
  StatusBadge,
  formatBytes,
  formatDateTime,
  formatNumber,
} from "../components/ui";
import { ApiError, apiGet } from "../lib/api";
import type {
  Dataset,
  DatasetForecast,
  DatasetPreview,
  DatasetProfile,
  DatasetStatistics,
  LineageGraph,
  MlInsights,
  QualityReport,
} from "../types";

const COLORS = {
  primary: "#6366f1", // indigo-500
  success: "#10b981", // emerald-500
  danger: "#f43f5e", // rose-500
  warning: "#f59e0b", // amber-500
  secondary: "#0ea5e9", // sky-500
  muted: "#94a3b8", // slate-400
};

const axisTick = { fontSize: 12, fill: "#64748b" };
const grid = { strokeDasharray: "3 3", stroke: "#e2e8f0" };

function formatDay(day: string): string {
  return new Date(day).toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message;
  return "Something went wrong";
}

function QueryState({ title, hint }: { title: string; hint?: string }) {
  return (
    <Card>
      <EmptyState title={title} hint={hint} />
    </Card>
  );
}

// ------------------------------------------------------------------ overview

function ScoreRing({ score }: { score: number }) {
  const color = score >= 85 ? COLORS.success : score >= 60 ? COLORS.warning : COLORS.danger;
  const radius = 34;
  const circumference = 2 * Math.PI * radius;
  return (
    <div className="relative h-24 w-24">
      <svg viewBox="0 0 84 84" className="h-24 w-24 -rotate-90">
        <circle cx="42" cy="42" r={radius} fill="none" stroke="#e2e8f0" strokeWidth="8" />
        <circle
          cx="42"
          cy="42"
          r={radius}
          fill="none"
          stroke={color}
          strokeWidth="8"
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={circumference * (1 - score / 100)}
        />
      </svg>
      <span className="absolute inset-0 flex items-center justify-center text-xl font-bold">
        {score}
      </span>
    </div>
  );
}

function StatTile({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <Card>
      <p className="text-xs font-medium uppercase tracking-wide text-slate-400">{label}</p>
      <p className="mt-1 text-2xl font-bold tracking-tight">{value}</p>
      {hint && <p className="mt-0.5 text-xs text-slate-400">{hint}</p>}
    </Card>
  );
}

const kindStyles: Record<string, string> = {
  numeric: "bg-indigo-50 text-indigo-700",
  datetime: "bg-sky-50 text-sky-700",
  categorical: "bg-emerald-50 text-emerald-700",
  boolean: "bg-emerald-50 text-emerald-700",
  id: "bg-amber-50 text-amber-700",
  text: "bg-slate-100 text-slate-600",
};

function KindChip({ kind }: { kind: string }) {
  return (
    <span
      className={`inline-flex rounded-full px-2 py-0.5 text-[11px] font-medium ${kindStyles[kind] ?? kindStyles.text}`}
    >
      {kind}
    </span>
  );
}

function OverviewTab({
  dataset,
  profile,
  quality,
}: {
  dataset: Dataset;
  profile: DatasetProfile | undefined;
  quality: QualityReport | undefined;
}) {
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatTile
          label="Rows"
          value={profile ? formatNumber(profile.row_count) : "—"}
          hint={profile?.sampled ? "sampled (first 100k rows)" : undefined}
        />
        <StatTile label="Columns" value={profile ? String(profile.column_count) : "—"} />
        <StatTile
          label="Missing cells"
          value={profile ? `${(profile.missing_ratio * 100).toFixed(1)}%` : "—"}
          hint={profile ? `${formatNumber(profile.missing_cells)} cells` : undefined}
        />
        <StatTile
          label="Duplicate rows"
          value={profile ? formatNumber(profile.duplicate_rows) : "—"}
        />
      </div>

      {profile && (
        <Card>
          <h3 className="text-sm font-semibold">Auto-generated summary</h3>
          <p className="mt-1 text-sm leading-relaxed text-slate-600">{profile.summary}</p>
        </Card>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <h3 className="mb-3 text-sm font-semibold">Dataset details</h3>
          <dl className="grid grid-cols-1 gap-x-8 gap-y-3 sm:grid-cols-2">
            {[
              ["Format", dataset.source_format.toUpperCase()],
              ["Source", dataset.source_type === "api" ? "API pull" : "File upload"],
              ["Size", formatBytes(dataset.size_bytes)],
              ["Owner", dataset.owner_email ?? "—"],
              ["Object key", dataset.object_key],
              ["Created", formatDateTime(dataset.created_at)],
              ["Last ingestion", formatDateTime(dataset.updated_at)],
              ["Dataset ID", dataset.id],
            ].map(([label, value]) => (
              <div key={label}>
                <dt className="text-xs font-medium uppercase tracking-wide text-slate-400">
                  {label}
                </dt>
                <dd className="mt-0.5 break-all text-sm font-medium text-slate-800">{value}</dd>
              </div>
            ))}
          </dl>
        </Card>

        <Card>
          <h3 className="mb-3 text-sm font-semibold">Data quality</h3>
          {quality ? (
            <div className="flex items-center gap-5">
              <ScoreRing score={quality.score} />
              <dl className="grid flex-1 grid-cols-2 gap-3">
                {[
                  ["Rows ingested", quality.total_rows],
                  ["Empty removed", quality.empty_rows],
                  ["Duplicates removed", quality.duplicate_rows],
                  ["Rejected (invalid)", quality.rejected_rows],
                ].map(([label, value]) => (
                  <div key={label}>
                    <dt className="text-xs text-slate-400">{label}</dt>
                    <dd className="text-lg font-bold">{formatNumber(Number(value))}</dd>
                  </div>
                ))}
              </dl>
            </div>
          ) : (
            <EmptyState
              title="No quality report yet"
              hint="Generated when the ingestion pipeline processes this dataset."
            />
          )}
        </Card>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- statistics

function HistogramCard({ stat }: { stat: DatasetStatistics["numeric"][number] }) {
  const data = stat.histogram.map((bin) => ({
    label: `${formatNumber(Math.round(bin.bin_start))}–${formatNumber(Math.round(bin.bin_end))}`,
    count: bin.count,
  }));
  return (
    <Card>
      <div className="mb-2 flex items-baseline justify-between">
        <h3 className="font-mono text-sm font-semibold">{stat.name}</h3>
        <span className="text-xs text-slate-400">
          mean {stat.mean ?? "—"} · median {stat.median ?? "—"} · σ {stat.std ?? "—"}
        </span>
      </div>
      <div className="h-44">
        <ResponsiveContainer>
          <BarChart data={data} barCategoryGap="12%">
            <CartesianGrid {...grid} vertical={false} />
            <XAxis dataKey="label" tick={{ ...axisTick, fontSize: 10 }} tickLine={false} axisLine={false} interval="preserveStartEnd" />
            <YAxis tick={axisTick} tickLine={false} axisLine={false} width={40} allowDecimals={false} />
            <Tooltip formatter={(v) => [formatNumber(Number(v)), "Rows"]} />
            <Bar dataKey="count" fill={COLORS.primary} radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <div className="mt-2 grid grid-cols-4 gap-2 text-center text-xs text-slate-500">
        <span>min {stat.min ?? "—"}</span>
        <span>q25 {stat.q25 ?? "—"}</span>
        <span>q75 {stat.q75 ?? "—"}</span>
        <span>max {stat.max ?? "—"}</span>
      </div>
    </Card>
  );
}

function FrequencyCard({ stat }: { stat: DatasetStatistics["categorical"][number] }) {
  return (
    <Card>
      <div className="mb-2 flex items-baseline justify-between">
        <h3 className="font-mono text-sm font-semibold">{stat.name}</h3>
        <span className="text-xs text-slate-400">{stat.unique_count} distinct values</span>
      </div>
      <div style={{ height: Math.max(120, stat.top_values.length * 28) }}>
        <ResponsiveContainer>
          <BarChart data={stat.top_values} layout="vertical" margin={{ left: 8 }}>
            <CartesianGrid {...grid} horizontal={false} />
            <XAxis type="number" tick={axisTick} tickLine={false} axisLine={false} allowDecimals={false} />
            <YAxis
              type="category"
              dataKey="value"
              tick={{ fontSize: 12, fill: "#334155" }}
              tickLine={false}
              axisLine={false}
              width={120}
            />
            <Tooltip formatter={(v) => [formatNumber(Number(v)), "Rows"]} />
            <Bar dataKey="count" fill={COLORS.secondary} radius={[0, 4, 4, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </Card>
  );
}

function TimeSeriesCard({ stat }: { stat: DatasetStatistics["datetime"][number] }) {
  return (
    <Card>
      <div className="mb-2 flex items-baseline justify-between">
        <h3 className="font-mono text-sm font-semibold">{stat.name} — rows per day</h3>
        <span className="text-xs text-slate-400">
          {stat.min.slice(0, 10)} → {stat.max.slice(0, 10)} · {stat.span_days} days
        </span>
      </div>
      <div className="h-48">
        <ResponsiveContainer>
          <LineChart data={stat.daily_counts}>
            <CartesianGrid {...grid} vertical={false} />
            <XAxis dataKey="day" tickFormatter={formatDay} tick={axisTick} tickLine={false} axisLine={false} />
            <YAxis tick={axisTick} tickLine={false} axisLine={false} width={40} allowDecimals={false} />
            <Tooltip labelFormatter={(d) => formatDay(String(d))} formatter={(v) => [formatNumber(Number(v)), "Rows"]} />
            <Line type="monotone" dataKey="count" stroke={COLORS.primary} strokeWidth={2} dot={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </Card>
  );
}

function StatisticsTab({ id }: { id: string }) {
  const stats = useQuery({
    queryKey: ["dataset-statistics", id],
    queryFn: () => apiGet<DatasetStatistics>(`/datasets/${id}/statistics`),
    retry: 0,
  });
  if (stats.isLoading) return <QueryState title="Computing statistics…" />;
  if (stats.isError)
    return <QueryState title="Statistics unavailable" hint={errorMessage(stats.error)} />;
  const s = stats.data!;
  const empty = !s.numeric.length && !s.categorical.length && !s.datetime.length;
  if (empty) return <QueryState title="No profilable columns found" />;
  return (
    <div className="space-y-4">
      {s.datetime.map((stat) => (
        <TimeSeriesCard key={stat.name} stat={stat} />
      ))}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        {s.numeric.map((stat) => (
          <HistogramCard key={stat.name} stat={stat} />
        ))}
        {s.categorical.map((stat) => (
          <FrequencyCard key={stat.name} stat={stat} />
        ))}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- ML insights

const severityStyles: Record<string, string> = {
  critical: "bg-rose-50 text-rose-700 ring-rose-600/20",
  warning: "bg-amber-50 text-amber-700 ring-amber-600/20",
  info: "bg-sky-50 text-sky-700 ring-sky-600/20",
};

function CorrelationHeatmap({ correlation }: { correlation: MlInsights["correlation"] }) {
  if (correlation.columns.length < 2) {
    return (
      <EmptyState
        title="Not enough numeric columns"
        hint="Correlation needs at least two non-constant numeric columns."
      />
    );
  }
  // Diverging encoding: indigo = positive, amber = negative, faint = near zero.
  const cell = (r: number | null) => {
    if (r === null) return { background: "#f8fafc", color: "#94a3b8" };
    const alpha = Math.min(1, Math.abs(r));
    const background =
      r >= 0 ? `rgba(99, 102, 241, ${alpha * 0.85})` : `rgba(245, 158, 11, ${alpha * 0.85})`;
    return { background, color: alpha > 0.55 ? "#ffffff" : "#334155" };
  };
  return (
    <div className="overflow-x-auto">
      <table className="text-xs">
        <thead>
          <tr>
            <th />
            {correlation.columns.map((c) => (
              <th key={c} className="max-w-20 truncate px-1 pb-1 font-mono font-medium text-slate-500">
                {c}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {correlation.columns.map((row, i) => (
            <tr key={row}>
              <td className="max-w-32 truncate pr-2 text-right font-mono font-medium text-slate-500">
                {row}
              </td>
              {correlation.columns.map((col, j) => {
                const r = correlation.matrix[i]?.[j] ?? null;
                return (
                  <td
                    key={col}
                    title={`${row} × ${col}: ${r ?? "—"}`}
                    className="h-9 w-14 rounded text-center font-medium"
                    style={cell(r)}
                  >
                    {r === null ? "—" : r.toFixed(2)}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-2 text-xs text-slate-400">
        Pearson correlation · <span className="font-medium text-indigo-600">indigo positive</span>{" "}
        · <span className="font-medium text-amber-600">amber negative</span>
      </p>
    </div>
  );
}

function anomalyDot(props: {
  cx?: number;
  cy?: number;
  payload?: { is_anomaly?: boolean };
  index?: number;
}) {
  const { cx, cy, payload, index } = props;
  if (cx === undefined || cy === undefined) return <g key={`dot-${index}`} />;
  if (!payload?.is_anomaly)
    return <circle key={`dot-${index}`} cx={cx} cy={cy} r={2} fill={COLORS.primary} />;
  return (
    <circle
      key={`dot-${index}`}
      cx={cx}
      cy={cy}
      r={5}
      fill={COLORS.danger}
      stroke="#ffffff"
      strokeWidth={2}
    />
  );
}

function ForecastChart({ forecast }: { forecast: DatasetForecast }) {
  const data = useMemo(() => {
    const rows = forecast.points.map((p) => ({
      day: p.day,
      history: p.kind === "history" ? p.value : null,
      forecast: p.kind === "forecast" ? p.value : null,
    }));
    // connect the two lines at the boundary point
    const lastHistory = [...rows].reverse().find((r) => r.history !== null);
    if (lastHistory) lastHistory.forecast = lastHistory.history;
    return rows;
  }, [forecast]);
  return (
    <div className="h-64">
      <ResponsiveContainer>
        <LineChart data={data}>
          <CartesianGrid {...grid} vertical={false} />
          <XAxis dataKey="day" tickFormatter={formatDay} tick={axisTick} tickLine={false} axisLine={false} />
          <YAxis tick={axisTick} tickLine={false} axisLine={false} width={56} tickFormatter={(v) => formatNumber(Number(v))} />
          <Tooltip labelFormatter={(d) => formatDay(String(d))} formatter={(v, name) => [formatNumber(Number(v)), name === "history" ? "Actual" : "Forecast"]} />
          <Legend />
          <Line type="monotone" dataKey="history" name="Actual" stroke={COLORS.primary} strokeWidth={2} dot={false} connectNulls={false} />
          <Line
            type="monotone"
            dataKey="forecast"
            name="Forecast"
            stroke={COLORS.secondary}
            strokeWidth={2}
            strokeDasharray="6 4"
            dot={false}
            connectNulls={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

function MlInsightsTab({ id, profile }: { id: string; profile: DatasetProfile | undefined }) {
  const [target, setTarget] = useState<string>("");

  const insights = useQuery({
    queryKey: ["dataset-ml", id, target],
    queryFn: () =>
      apiGet<MlInsights>(
        `/datasets/${id}/ml-insights${target ? `?target=${encodeURIComponent(target)}` : ""}`,
      ),
    retry: 0,
  });
  const forecast = useQuery({
    queryKey: ["dataset-forecast", id],
    queryFn: () => apiGet<DatasetForecast>(`/datasets/${id}/forecast?horizon=14`),
    retry: 0,
  });

  if (insights.isLoading) return <QueryState title="Running insights…" hint="Profiling the dataset and computing anomalies, correlations, and recommendations." />;
  if (insights.isError)
    return <QueryState title="ML insights unavailable" hint={errorMessage(insights.error)} />;
  const ml = insights.data!;
  const anomalies = ml.anomalies;

  const targetOptions = (profile?.columns ?? []).filter(
    (c) => c.kind === "numeric" || (c.kind === "categorical" && c.unique_count <= 20),
  );

  return (
    <div className="space-y-4">
      {/* recommendations */}
      <Card>
        <h3 className="mb-3 text-sm font-semibold">Recommended cleaning actions</h3>
        <ul className="space-y-2">
          {ml.recommendations.map((rec, i) => (
            <li key={i} className="flex items-start gap-3 text-sm">
              <span
                className={`mt-0.5 inline-flex shrink-0 rounded-full px-2 py-0.5 text-[11px] font-semibold uppercase ring-1 ring-inset ${severityStyles[rec.severity]}`}
              >
                {rec.severity}
              </span>
              <span className="text-slate-700">{rec.message}</span>
            </li>
          ))}
        </ul>
      </Card>

      {/* drift */}
      <Card>
        <h3 className="mb-2 text-sm font-semibold">Data drift vs. previous ingestion</h3>
        {!ml.drift ? (
          <p className="text-sm text-slate-500">
            Only one processed ingestion so far — re-ingest this dataset to compare schema and
            null-ratio drift between runs.
          </p>
        ) : !ml.drift.has_drift ? (
          <p className="text-sm text-emerald-700">
            ✓ No drift detected — schema and null ratios are stable (
            {formatNumber(ml.drift.row_count_change.previous)} →{" "}
            {formatNumber(ml.drift.row_count_change.current)} rows).
          </p>
        ) : (
          <div className="space-y-2 text-sm text-slate-700">
            {ml.drift.added_columns.length > 0 && (
              <p>
                <span className="font-medium text-emerald-700">Added columns:</span>{" "}
                {ml.drift.added_columns.join(", ")}
              </p>
            )}
            {ml.drift.removed_columns.length > 0 && (
              <p>
                <span className="font-medium text-rose-700">Removed columns:</span>{" "}
                {ml.drift.removed_columns.join(", ")}
              </p>
            )}
            {ml.drift.dtype_changes.map((c) => (
              <p key={c.column}>
                <span className="font-medium text-amber-700">Type change:</span>{" "}
                <span className="font-mono">{c.column}</span> {c.from} → {c.to}
              </p>
            ))}
            {ml.drift.null_ratio_shifts.map((s) => (
              <p key={s.column}>
                <span className="font-medium text-amber-700">Null-ratio shift:</span>{" "}
                <span className="font-mono">{s.column}</span>{" "}
                {((s.previous_null_ratio ?? 0) * 100).toFixed(1)}% →{" "}
                {((s.current_null_ratio ?? 0) * 100).toFixed(1)}%
              </p>
            ))}
            <p className="text-xs text-slate-400">
              Rows: {formatNumber(ml.drift.row_count_change.previous)} →{" "}
              {formatNumber(ml.drift.row_count_change.current)}
            </p>
          </div>
        )}
      </Card>

      {/* forecast + time-series anomalies */}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <Card>
          <h3 className="text-sm font-semibold">Forecast</h3>
          {forecast.isLoading ? (
            <EmptyState title="Building forecast…" />
          ) : forecast.isError ? (
            <EmptyState title="No forecast available" hint={errorMessage(forecast.error)} />
          ) : (
            <>
              <p className="mb-2 text-xs text-slate-400">
                {forecast.data!.metric} · {forecast.data!.method} · next {forecast.data!.horizon}{" "}
                days
              </p>
              <ForecastChart forecast={forecast.data!} />
            </>
          )}
        </Card>

        <Card>
          <h3 className="text-sm font-semibold">Daily volume anomalies</h3>
          {anomalies.time_series ? (
            <>
              <p className="mb-2 text-xs text-slate-400">
                rows per day on '{anomalies.time_series.column}' ·{" "}
                {anomalies.time_series.anomalies} anomaly day(s) beyond ±{anomalies.threshold}σ
              </p>
              <div className="h-64">
                <ResponsiveContainer>
                  <LineChart data={anomalies.time_series.points}>
                    <CartesianGrid {...grid} vertical={false} />
                    <XAxis dataKey="day" tickFormatter={formatDay} tick={axisTick} tickLine={false} axisLine={false} />
                    <YAxis tick={axisTick} tickLine={false} axisLine={false} width={40} allowDecimals={false} />
                    <Tooltip
                      labelFormatter={(d) => formatDay(String(d))}
                      formatter={(v, _n, entry) => [
                        `${formatNumber(Number(v))} rows (z=${(entry?.payload as { zscore?: number })?.zscore ?? "—"})`,
                        "Volume",
                      ]}
                    />
                    <Line type="monotone" dataKey="value" stroke={COLORS.primary} strokeWidth={2} dot={anomalyDot} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
              <p className="mt-1 text-xs text-slate-400">
                <span className="font-medium text-rose-600">● red markers</span> are days whose
                volume deviates more than {anomalies.threshold}σ from the mean.
              </p>
            </>
          ) : (
            <EmptyState
              title="No time axis detected"
              hint="Daily anomaly detection needs a date column."
            />
          )}
        </Card>
      </div>

      {/* column outliers */}
      <Card className="p-0">
        <h3 className="border-b border-slate-100 px-5 py-3 text-sm font-semibold">
          Outliers per numeric column (IQR fences + z-score, ±{anomalies.threshold}σ)
        </h3>
        {anomalies.columns.length === 0 ? (
          <EmptyState title="No numeric columns" />
        ) : (
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-2">Column</th>
                <th className="px-4 py-2 text-right">IQR outliers</th>
                <th className="px-4 py-2 text-right">z-score outliers</th>
                <th className="px-4 py-2 text-right">Fences</th>
                <th className="px-4 py-2 text-right">Mean · σ</th>
                <th className="px-4 py-2">Examples</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {anomalies.columns.map((col) => (
                <tr key={col.name} className={col.iqr_outliers > 0 ? "bg-amber-50/40" : ""}>
                  <td className="px-4 py-2 font-mono text-xs">{col.name}</td>
                  <td className="px-4 py-2 text-right font-medium">
                    {formatNumber(col.iqr_outliers)}
                  </td>
                  <td className="px-4 py-2 text-right text-slate-500">
                    {formatNumber(col.zscore_outliers)}
                  </td>
                  <td className="px-4 py-2 text-right text-xs text-slate-500">
                    {col.lower_fence ?? "—"} … {col.upper_fence ?? "—"}
                  </td>
                  <td className="px-4 py-2 text-right text-xs text-slate-500">
                    {col.mean ?? "—"} · {col.std ?? "—"}
                  </td>
                  <td className="px-4 py-2 text-xs text-slate-500">
                    {col.examples.length ? col.examples.join(", ") : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>

      {/* correlation + feature importance */}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <Card>
          <h3 className="mb-3 text-sm font-semibold">Correlation matrix</h3>
          <CorrelationHeatmap correlation={ml.correlation} />
          {ml.correlation.strong_pairs.length > 0 && (
            <div className="mt-3 border-t border-slate-100 pt-3">
              <p className="text-xs font-medium uppercase tracking-wide text-slate-400">
                Strong relationships (|r| ≥ 0.5)
              </p>
              <ul className="mt-1 space-y-1 text-sm text-slate-700">
                {ml.correlation.strong_pairs.map((p) => (
                  <li key={`${p.a}-${p.b}`}>
                    <span className="font-mono text-xs">{p.a}</span> ×{" "}
                    <span className="font-mono text-xs">{p.b}</span>:{" "}
                    <span className="font-semibold">{p.correlation}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </Card>

        <Card>
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-semibold">Feature importance</h3>
            <select
              value={target}
              onChange={(e) => setTarget(e.target.value)}
              className="rounded-lg border border-slate-200 px-2 py-1 text-sm focus:border-indigo-500 focus:outline-none"
            >
              <option value="">Select target column…</option>
              {targetOptions.map((c) => (
                <option key={c.name} value={c.name}>
                  {c.name} ({c.kind})
                </option>
              ))}
            </select>
          </div>
          {!target ? (
            <EmptyState
              title="Pick a target column"
              hint="Ranks numeric features by |Pearson correlation| with the target."
            />
          ) : !ml.feature_importance ? (
            <EmptyState title="No importance computed" hint="The target may be unusable — try another column." />
          ) : (
            <div style={{ height: Math.max(120, ml.feature_importance.features.length * 32) }}>
              <ResponsiveContainer>
                <BarChart
                  data={ml.feature_importance.features}
                  layout="vertical"
                  margin={{ left: 8 }}
                >
                  <CartesianGrid {...grid} horizontal={false} />
                  <XAxis type="number" domain={[0, 1]} tick={axisTick} tickLine={false} axisLine={false} />
                  <YAxis
                    type="category"
                    dataKey="feature"
                    tick={{ fontSize: 12, fill: "#334155" }}
                    tickLine={false}
                    axisLine={false}
                    width={130}
                  />
                  <Tooltip
                    formatter={(v, _n, entry) => [
                      `${v} (r=${(entry?.payload as { correlation?: number })?.correlation ?? "—"})`,
                      "|correlation|",
                    ]}
                  />
                  <Bar dataKey="importance" fill={COLORS.primary} radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}

// -------------------------------------------------------------------- quality

function QualityTab({ id }: { id: string }) {
  const quality = useQuery({
    queryKey: ["dataset-quality", id],
    queryFn: () => apiGet<QualityReport>(`/datasets/${id}/quality`),
    retry: 0,
  });
  const history = useQuery({
    queryKey: ["dataset-quality-history", id],
    queryFn: () => apiGet<QualityReport[]>(`/datasets/${id}/quality/history`),
    retry: 0,
  });

  if (quality.isLoading) return <QueryState title="Loading quality report…" />;
  if (quality.isError || !quality.data)
    return (
      <QueryState
        title="No quality report yet"
        hint="The report is generated when the ingestion pipeline processes this dataset."
      />
    );
  const q = quality.data;
  const trend = (history.data ?? [])
    .slice()
    .reverse()
    .map((r) => ({ at: r.created_at, score: r.score }));

  return (
    <div className="space-y-4">
      <Card>
        <div className="flex flex-wrap items-center gap-8">
          <div className="flex items-center gap-4">
            <ScoreRing score={q.score} />
            <div>
              <p className="font-semibold">Data quality score</p>
              <p className="text-xs text-slate-400">
                completeness 50% · uniqueness 25% · validity 25%
              </p>
              <StatusBadge status={q.score >= 85 ? "success" : q.score >= 60 ? "processing" : "failed"} />
            </div>
          </div>
          <dl className="grid flex-1 grid-cols-2 gap-4 sm:grid-cols-4">
            {[
              ["Rows ingested", q.total_rows],
              ["Empty removed", q.empty_rows],
              ["Duplicates removed", q.duplicate_rows],
              ["Rejected (invalid)", q.rejected_rows],
            ].map(([label, value]) => (
              <div key={label}>
                <dt className="text-xs text-slate-400">{label}</dt>
                <dd className="text-lg font-bold">{formatNumber(Number(value))}</dd>
              </div>
            ))}
          </dl>
        </div>
      </Card>

      {trend.length > 1 && (
        <Card>
          <h3 className="mb-2 text-sm font-semibold">Score across ingestion runs</h3>
          <div className="h-40">
            <ResponsiveContainer>
              <LineChart data={trend}>
                <CartesianGrid {...grid} vertical={false} />
                <XAxis dataKey="at" tickFormatter={(v) => formatDateTime(String(v))} tick={{ ...axisTick, fontSize: 10 }} tickLine={false} axisLine={false} />
                <YAxis domain={[0, 100]} tick={axisTick} tickLine={false} axisLine={false} width={32} />
                <Tooltip labelFormatter={(v) => formatDateTime(String(v))} formatter={(v) => [v, "Score"]} />
                <Line type="monotone" dataKey="score" stroke={COLORS.success} strokeWidth={2} dot={{ r: 3 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>
      )}

      <Card className="overflow-x-auto p-0">
        <h3 className="border-b border-slate-100 px-5 py-3 text-sm font-semibold">
          Column completeness — {q.column_stats?.length ?? 0} columns
        </h3>
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
            <tr>
              <th className="px-4 py-2">Column</th>
              <th className="px-4 py-2">Type</th>
              <th className="px-4 py-2 text-right">Nulls</th>
              <th className="w-1/3 px-4 py-2">Completeness</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {(q.column_stats ?? []).map((col) => (
              <tr key={col.name}>
                <td className="px-4 py-2 font-mono text-xs">{col.name}</td>
                <td className="px-4 py-2 text-slate-500">{col.dtype}</td>
                <td className="px-4 py-2 text-right text-slate-500">
                  {formatNumber(col.null_count)}
                </td>
                <td className="px-4 py-2">
                  <div className="flex items-center gap-2">
                    <div className="h-2 flex-1 rounded-full bg-slate-100">
                      <div
                        className="h-2 rounded-full bg-emerald-500"
                        style={{ width: `${(1 - col.null_ratio) * 100}%` }}
                      />
                    </div>
                    <span className="w-12 text-right text-xs text-slate-500">
                      {((1 - col.null_ratio) * 100).toFixed(1)}%
                    </span>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </div>
  );
}

// --------------------------------------------------------------------- schema

function SchemaTab({ profile }: { profile: DatasetProfile | undefined }) {
  if (!profile) return <QueryState title="Schema unavailable" hint="Profile could not be computed." />;
  return (
    <Card className="overflow-x-auto p-0">
      <h3 className="border-b border-slate-100 px-5 py-3 text-sm font-semibold">
        Schema explorer — {profile.column_count} columns
      </h3>
      <table className="w-full text-left text-sm">
        <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
          <tr>
            <th className="px-4 py-2">Column</th>
            <th className="px-4 py-2">Dtype</th>
            <th className="px-4 py-2">Kind</th>
            <th className="px-4 py-2 text-right">Nulls</th>
            <th className="px-4 py-2 text-right">Distinct</th>
            <th className="px-4 py-2">Sample values</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {profile.columns.map((col) => (
            <tr key={col.name}>
              <td className="px-4 py-2 font-mono text-xs">{col.name}</td>
              <td className="px-4 py-2 text-slate-500">{col.dtype}</td>
              <td className="px-4 py-2">
                <KindChip kind={col.kind} />
              </td>
              <td className="px-4 py-2 text-right text-slate-500">
                {formatNumber(col.null_count)}{" "}
                <span className="text-xs text-slate-400">
                  ({(col.null_ratio * 100).toFixed(1)}%)
                </span>
              </td>
              <td className="px-4 py-2 text-right text-slate-500">
                {formatNumber(col.unique_count)}
              </td>
              <td className="max-w-xs truncate px-4 py-2 text-xs text-slate-500">
                {col.sample_values.map((v) => String(v)).join(" · ")}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
}

// -------------------------------------------------------------------- preview

function PreviewTab({ id }: { id: string }) {
  const preview = useQuery({
    queryKey: ["dataset-preview", id],
    queryFn: () => apiGet<DatasetPreview>(`/datasets/${id}/preview?rows=50`),
    retry: 0,
  });
  if (preview.isLoading) return <QueryState title="Loading sample records…" />;
  if (preview.isError)
    return <QueryState title="Preview unavailable" hint={errorMessage(preview.error)} />;
  const p = preview.data!;
  return (
    <Card className="overflow-x-auto p-0">
      <h3 className="border-b border-slate-100 px-5 py-3 text-sm font-semibold">
        Sample records — first {p.rows.length} of {formatNumber(p.total_rows)} rows
      </h3>
      <table className="w-full text-left text-sm">
        <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
          <tr>
            {p.columns.map((c) => (
              <th key={c} className="whitespace-nowrap px-3 py-2 font-mono">
                {c}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {p.rows.map((row, i) => (
            <tr key={i} className="hover:bg-slate-50/60">
              {row.map((value, j) => (
                <td key={j} className="max-w-48 truncate whitespace-nowrap px-3 py-1.5 text-xs text-slate-600">
                  {value === null ? <span className="text-slate-300">∅</span> : String(value)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
}

// ----------------------------------------------------------------------- page

type Tab = "overview" | "statistics" | "ml" | "quality" | "schema" | "preview" | "lineage";

const TABS: { key: Tab; label: string }[] = [
  { key: "overview", label: "Overview" },
  { key: "statistics", label: "Statistics" },
  { key: "ml", label: "ML Insights" },
  { key: "quality", label: "Data Quality" },
  { key: "schema", label: "Schema" },
  { key: "preview", label: "Preview" },
  { key: "lineage", label: "Lineage" },
];

export default function DatasetDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [tab, setTab] = useState<Tab>("overview");

  const dataset = useQuery({
    queryKey: ["dataset", id],
    queryFn: () => apiGet<Dataset>(`/datasets/${id}`),
    refetchInterval: 10_000,
  });
  const profile = useQuery({
    queryKey: ["dataset-profile", id],
    queryFn: () => apiGet<DatasetProfile>(`/datasets/${id}/profile`),
    retry: 0,
  });
  const quality = useQuery({
    queryKey: ["dataset-quality", id],
    queryFn: () => apiGet<QualityReport>(`/datasets/${id}/quality`),
    retry: 0,
  });
  const lineage = useQuery({
    queryKey: ["dataset-lineage", id],
    queryFn: () => apiGet<LineageGraph>(`/datasets/${id}/lineage`),
    enabled: tab === "lineage",
  });

  const d = dataset.data;
  if (dataset.isLoading) return <EmptyState title="Loading dataset…" />;
  if (!d) return <EmptyState title="Dataset not found" />;

  return (
    <div>
      <div className="mb-2 text-sm">
        <Link to="/datasets" className="text-indigo-600 hover:underline">
          ← Dataset catalog
        </Link>
      </div>
      <PageHeader
        title={d.name}
        subtitle={d.description ?? undefined}
        action={
          <div className="flex items-center gap-2">
            {d.source_type === "api" && (
              <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-medium text-indigo-700 ring-1 ring-inset ring-indigo-600/20">
                API source
              </span>
            )}
            <StatusBadge status={d.status} />
          </div>
        }
      />

      <div className="mb-5 flex flex-wrap gap-1 rounded-xl bg-slate-100 p-1 md:w-fit">
        {TABS.map((t) => (
          <button
            key={t.key}
            onClick={() => setTab(t.key)}
            className={`rounded-lg px-4 py-1.5 text-sm font-medium transition-colors ${
              tab === t.key ? "bg-white shadow-sm" : "text-slate-500 hover:text-slate-700"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {profile.isError && tab !== "quality" && tab !== "lineage" && tab !== "overview" ? (
        <QueryState
          title="This dataset cannot be profiled"
          hint={errorMessage(profile.error)}
        />
      ) : (
        <>
          {tab === "overview" && (
            <OverviewTab dataset={d} profile={profile.data} quality={quality.data} />
          )}
          {tab === "statistics" && <StatisticsTab id={d.id} />}
          {tab === "ml" && <MlInsightsTab id={d.id} profile={profile.data} />}
          {tab === "quality" && <QualityTab id={d.id} />}
          {tab === "schema" && <SchemaTab profile={profile.data} />}
          {tab === "preview" && <PreviewTab id={d.id} />}
          {tab === "lineage" && (
            <Card>
              <h3 className="text-sm font-semibold">Data lineage</h3>
              <p className="mt-0.5 text-xs text-slate-400">
                How this dataset flows from the raw zone to the warehouse
              </p>
              {lineage.isLoading ? (
                <EmptyState title="Loading lineage…" />
              ) : lineage.data ? (
                <LineageView lineage={lineage.data} />
              ) : (
                <EmptyState title="Lineage unavailable" />
              )}
            </Card>
          )}
        </>
      )}
    </div>
  );
}
