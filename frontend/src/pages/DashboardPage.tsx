import { useQuery } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Card, EmptyState, PageHeader, formatBytes, formatNumber } from "../components/ui";
import { apiGet } from "../lib/api";
import type {
  DashboardStats,
  RowsByDay,
  RunsByDay,
  WarehouseSummary,
} from "../types";

const CHART_COLORS = {
  primary: "#6366f1", // indigo-500
  success: "#10b981", // emerald-500
  danger: "#f43f5e", // rose-500
  secondary: "#0ea5e9", // sky-500
  muted: "#94a3b8", // slate-400
};

function formatDay(day: string): string {
  return new Date(day).toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
  });
}

function StatTile({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <Card>
      <p className="text-sm font-medium text-slate-500">{label}</p>
      <p className="mt-1 text-3xl font-bold tracking-tight">{value}</p>
      {hint && <p className="mt-1 text-xs text-slate-400">{hint}</p>}
    </Card>
  );
}

function ChartCard({
  title,
  children,
  empty,
}: {
  title: string;
  children: React.ReactNode;
  empty: boolean;
}) {
  return (
    <Card>
      <h2 className="mb-4 text-sm font-semibold text-slate-700">{title}</h2>
      {empty ? (
        <EmptyState
          title="No data yet"
          hint="Upload a dataset and let the pipeline run to populate this chart."
        />
      ) : (
        <div className="h-64">{children}</div>
      )}
    </Card>
  );
}

export default function DashboardPage() {
  const stats = useQuery({
    queryKey: ["dashboard", "stats"],
    queryFn: () => apiGet<DashboardStats>("/dashboard/stats"),
    refetchInterval: 15_000,
  });
  const runsByDay = useQuery({
    queryKey: ["dashboard", "runs-by-day"],
    queryFn: () => apiGet<RunsByDay[]>("/dashboard/runs-by-day?days=14"),
    refetchInterval: 30_000,
  });
  const rowsByDay = useQuery({
    queryKey: ["dashboard", "rows-by-day"],
    queryFn: () => apiGet<RowsByDay[]>("/dashboard/rows-by-day?days=14"),
    refetchInterval: 30_000,
  });
  const warehouse = useQuery({
    queryKey: ["dashboard", "warehouse"],
    queryFn: () => apiGet<WarehouseSummary>("/dashboard/warehouse-summary"),
    refetchInterval: 30_000,
  });

  const s = stats.data;

  return (
    <div>
      <PageHeader
        title="Overview"
        subtitle="Ingestion activity, pipeline health, and warehouse insights"
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatTile
          label="Datasets"
          value={s ? formatNumber(s.total_datasets) : "—"}
          hint={s ? `${s.datasets_ready} ready for analysis` : undefined}
        />
        <StatTile
          label="Pipeline runs"
          value={s ? formatNumber(s.total_runs) : "—"}
          hint={
            s ? `${s.runs_succeeded} succeeded · ${s.runs_failed} failed` : undefined
          }
        />
        <StatTile
          label="Rows processed"
          value={s ? formatNumber(s.rows_processed_total) : "—"}
          hint="Across all pipeline runs"
        />
        <StatTile
          label="Raw storage"
          value={s ? formatBytes(s.storage_bytes) : "—"}
          hint="Object storage, raw zone"
        />
      </div>

      <div className="mt-6 grid grid-cols-1 gap-4 xl:grid-cols-2">
        <ChartCard
          title="Pipeline runs per day (last 14 days)"
          empty={!runsByDay.data || runsByDay.data.length === 0}
        >
          <ResponsiveContainer>
            <BarChart data={runsByDay.data ?? []} barCategoryGap="30%">
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
              <XAxis
                dataKey="day"
                tickFormatter={formatDay}
                tickLine={false}
                axisLine={false}
                tick={{ fontSize: 12, fill: "#64748b" }}
              />
              <YAxis
                allowDecimals={false}
                tickLine={false}
                axisLine={false}
                tick={{ fontSize: 12, fill: "#64748b" }}
                width={32}
              />
              <Tooltip labelFormatter={(day) => formatDay(String(day))} />
              <Bar
                dataKey="success"
                name="Succeeded"
                stackId="runs"
                fill={CHART_COLORS.success}
                radius={[0, 0, 0, 0]}
              />
              <Bar
                dataKey="failed"
                name="Failed"
                stackId="runs"
                fill={CHART_COLORS.danger}
                radius={[4, 4, 0, 0]}
              />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard
          title="Rows processed per day"
          empty={!rowsByDay.data || rowsByDay.data.length === 0}
        >
          <ResponsiveContainer>
            <LineChart data={rowsByDay.data ?? []}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
              <XAxis
                dataKey="day"
                tickFormatter={formatDay}
                tickLine={false}
                axisLine={false}
                tick={{ fontSize: 12, fill: "#64748b" }}
              />
              <YAxis
                tickLine={false}
                axisLine={false}
                tick={{ fontSize: 12, fill: "#64748b" }}
                width={48}
                tickFormatter={(v) => formatNumber(Number(v))}
              />
              <Tooltip
                labelFormatter={(day) => formatDay(String(day))}
                formatter={(value) => [formatNumber(Number(value)), "Rows"]}
              />
              <Line
                type="monotone"
                dataKey="rows"
                stroke={CHART_COLORS.primary}
                strokeWidth={2}
                dot={{ r: 3 }}
              />
            </LineChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard
          title="Warehouse revenue by category"
          empty={
            !warehouse.data || warehouse.data.revenue_by_category.length === 0
          }
        >
          <ResponsiveContainer>
            <BarChart
              data={warehouse.data?.revenue_by_category ?? []}
              layout="vertical"
              margin={{ left: 8 }}
            >
              <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#e2e8f0" />
              <XAxis
                type="number"
                tickLine={false}
                axisLine={false}
                tick={{ fontSize: 12, fill: "#64748b" }}
                tickFormatter={(v) => `$${formatNumber(Number(v))}`}
              />
              <YAxis
                type="category"
                dataKey="category"
                tickLine={false}
                axisLine={false}
                tick={{ fontSize: 12, fill: "#334155" }}
                width={110}
              />
              <Tooltip
                formatter={(value) => [
                  `$${formatNumber(Number(value))}`,
                  "Revenue",
                ]}
              />
              <Bar dataKey="revenue" fill={CHART_COLORS.primary} radius={[0, 4, 4, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard
          title="Order revenue by region"
          empty={!warehouse.data || warehouse.data.revenue_by_region.length === 0}
        >
          <ResponsiveContainer>
            <BarChart
              data={warehouse.data?.revenue_by_region ?? []}
              layout="vertical"
              margin={{ left: 8 }}
            >
              <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#e2e8f0" />
              <XAxis
                type="number"
                tickLine={false}
                axisLine={false}
                tick={{ fontSize: 12, fill: "#64748b" }}
                tickFormatter={(v) => `$${formatNumber(Number(v))}`}
              />
              <YAxis
                type="category"
                dataKey="region"
                tickLine={false}
                axisLine={false}
                tick={{ fontSize: 12, fill: "#334155" }}
                width={90}
              />
              <Tooltip
                formatter={(value) => [
                  `$${formatNumber(Number(value))}`,
                  "Revenue",
                ]}
              />
              <Bar dataKey="revenue" fill={CHART_COLORS.secondary} radius={[0, 4, 4, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard
          title="Warehouse revenue over time"
          empty={!warehouse.data || warehouse.data.revenue_by_day.length === 0}
        >
          <ResponsiveContainer>
            <LineChart data={warehouse.data?.revenue_by_day ?? []}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
              <XAxis
                dataKey="day"
                tickFormatter={formatDay}
                tickLine={false}
                axisLine={false}
                tick={{ fontSize: 12, fill: "#64748b" }}
              />
              <YAxis
                tickLine={false}
                axisLine={false}
                tick={{ fontSize: 12, fill: "#64748b" }}
                width={56}
                tickFormatter={(v) => `$${formatNumber(Number(v))}`}
              />
              <Tooltip
                labelFormatter={(day) => formatDay(String(day))}
                formatter={(value) => [
                  `$${formatNumber(Number(value))}`,
                  "Revenue",
                ]}
              />
              <Line
                type="monotone"
                dataKey="revenue"
                stroke={CHART_COLORS.success}
                strokeWidth={2}
                dot={false}
              />
            </LineChart>
          </ResponsiveContainer>
        </ChartCard>
      </div>
    </div>
  );
}
