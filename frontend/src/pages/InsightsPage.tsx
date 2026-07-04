import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceDot,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  Card,
  EmptyState,
  PageHeader,
  formatDateTime,
  formatNumber,
} from "../components/ui";
import { apiGet, apiSend } from "../lib/api";
import type {
  AnomalyResponse,
  FeatureDefinition,
  ForecastResponse,
  Page,
} from "../types";

function formatDay(day: string): string {
  return new Date(day).toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
  });
}

function AnomalyCard() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["ml-anomalies"],
    queryFn: () => apiGet<AnomalyResponse>("/ml/anomalies?threshold=2.5"),
    retry: 0,
  });

  return (
    <Card>
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h2 className="text-sm font-semibold text-slate-700">
            Anomaly detection — daily revenue
          </h2>
          <p className="text-xs text-slate-400">
            Global z-score, |z| &gt; {data?.threshold ?? 2.5} flagged
          </p>
        </div>
        {data && (
          <span
            className={`rounded-full px-3 py-1 text-sm font-medium ring-1 ring-inset ${
              data.anomalies > 0
                ? "bg-rose-50 text-rose-700 ring-rose-600/20"
                : "bg-emerald-50 text-emerald-700 ring-emerald-600/20"
            }`}
          >
            {data.anomalies} anomal{data.anomalies === 1 ? "y" : "ies"}
          </span>
        )}
      </div>
      {isLoading ? (
        <EmptyState title="Analyzing…" />
      ) : error || !data ? (
        <EmptyState
          title="No warehouse data yet"
          hint="Ingest a sales dataset first — anomaly detection runs on daily revenue."
        />
      ) : (
        <div className="h-64">
          <ResponsiveContainer>
            <LineChart data={data.points}>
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
                formatter={(value, _name, item) => [
                  `$${formatNumber(Number(value))} (z=${item?.payload?.zscore})`,
                  "Revenue",
                ]}
              />
              <Line
                type="monotone"
                dataKey="value"
                stroke="#6366f1"
                strokeWidth={2}
                dot={false}
              />
              {data.points
                .filter((p) => p.is_anomaly)
                .map((p) => (
                  <ReferenceDot
                    key={p.day}
                    x={p.day}
                    y={p.value}
                    r={5}
                    fill="#f43f5e"
                    stroke="#fff"
                    strokeWidth={2}
                  />
                ))}
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </Card>
  );
}

function ForecastCard() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["ml-forecast"],
    queryFn: () => apiGet<ForecastResponse>("/ml/forecast?horizon=14"),
    retry: 0,
  });

  // Recharts renders history and forecast as two series that share the axis.
  const chartData = (data?.points ?? []).map((p) => ({
    day: p.day,
    history: p.kind === "history" ? p.value : undefined,
    forecast: p.kind === "forecast" ? p.value : undefined,
  }));
  // Connect the last history point with the first forecast point.
  let lastHistoryIndex = -1;
  for (let i = chartData.length - 1; i >= 0; i--) {
    if (chartData[i].history !== undefined) {
      lastHistoryIndex = i;
      break;
    }
  }
  if (lastHistoryIndex >= 0 && lastHistoryIndex + 1 < chartData.length) {
    chartData[lastHistoryIndex].forecast = chartData[lastHistoryIndex].history;
  }

  return (
    <Card>
      <div className="mb-4">
        <h2 className="text-sm font-semibold text-slate-700">
          Revenue forecast — next {data?.horizon ?? 14} days
        </h2>
        <p className="text-xs text-slate-400">
          {data ? `method: ${data.method}` : "Holt-Winters exponential smoothing"}
        </p>
      </div>
      {isLoading ? (
        <EmptyState title="Forecasting…" />
      ) : error || !data ? (
        <EmptyState
          title="No warehouse data yet"
          hint="Forecasting needs revenue history in the warehouse."
        />
      ) : (
        <div className="h-64">
          <ResponsiveContainer>
            <LineChart data={chartData}>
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
                formatter={(value, name) => [
                  `$${formatNumber(Number(value))}`,
                  name === "history" ? "Actual" : "Forecast",
                ]}
              />
              <Line
                type="monotone"
                dataKey="history"
                stroke="#6366f1"
                strokeWidth={2}
                dot={false}
              />
              <Line
                type="monotone"
                dataKey="forecast"
                stroke="#10b981"
                strokeWidth={2}
                strokeDasharray="6 4"
                dot={false}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </Card>
  );
}

function CreateFeatureModal({ onClose }: { onClose: () => void }) {
  const queryClient = useQueryClient();
  const [form, setForm] = useState({
    name: "",
    description: "",
    entity: "customer",
    dtype: "numeric",
    expression: "",
  });
  const [error, setError] = useState<string | null>(null);

  const create = useMutation({
    mutationFn: () =>
      apiSend<FeatureDefinition>("POST", "/features", {
        ...form,
        description: form.description || null,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["features"] });
      onClose();
    },
    onError: (err) =>
      setError(err instanceof Error ? err.message : "Failed to create feature"),
  });

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    create.mutate();
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 px-4">
      <form
        onSubmit={onSubmit}
        className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-2xl"
      >
        <h2 className="text-lg font-semibold">Register feature</h2>
        <p className="mt-1 text-sm text-slate-500">
          Add an engineered feature to the registry so analysts and models can
          discover and reuse it.
        </p>
        <label className="mt-4 block text-sm font-medium">
          Name <span className="font-normal text-slate-400">(snake_case)</span>
          <input
            required
            pattern="[a-z][a-z0-9_]*"
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            placeholder="customer_30d_order_count"
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm focus:border-indigo-500 focus:outline-none"
          />
        </label>
        <div className="mt-3 grid grid-cols-2 gap-3">
          <label className="block text-sm font-medium">
            Entity
            <select
              value={form.entity}
              onChange={(e) => setForm({ ...form, entity: e.target.value })}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 focus:border-indigo-500 focus:outline-none"
            >
              <option value="customer">customer</option>
              <option value="product">product</option>
              <option value="order">order</option>
            </select>
          </label>
          <label className="block text-sm font-medium">
            Type
            <select
              value={form.dtype}
              onChange={(e) => setForm({ ...form, dtype: e.target.value })}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 focus:border-indigo-500 focus:outline-none"
            >
              <option value="numeric">numeric</option>
              <option value="categorical">categorical</option>
              <option value="boolean">boolean</option>
              <option value="timestamp">timestamp</option>
            </select>
          </label>
        </div>
        <label className="mt-3 block text-sm font-medium">
          Expression <span className="font-normal text-slate-400">(SQL)</span>
          <textarea
            required
            rows={3}
            value={form.expression}
            onChange={(e) => setForm({ ...form, expression: e.target.value })}
            placeholder="SELECT customer_key, count(*) FROM warehouse.fact_sales …"
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-xs focus:border-indigo-500 focus:outline-none"
          />
        </label>
        <label className="mt-3 block text-sm font-medium">
          Description
          <input
            value={form.description}
            onChange={(e) => setForm({ ...form, description: e.target.value })}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 focus:border-indigo-500 focus:outline-none"
          />
        </label>
        {error && (
          <p className="mt-3 rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-700">
            {error}
          </p>
        )}
        <div className="mt-6 flex justify-end gap-2">
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={create.isPending}
            className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
          >
            {create.isPending ? "Saving…" : "Register"}
          </button>
        </div>
      </form>
    </div>
  );
}

function FeatureStoreCard() {
  const queryClient = useQueryClient();
  const [showCreate, setShowCreate] = useState(false);

  const { data, isLoading } = useQuery({
    queryKey: ["features"],
    queryFn: () => apiGet<Page<FeatureDefinition>>("/features?page=1&page_size=50"),
  });

  const remove = useMutation({
    mutationFn: (id: string) => apiSend<void>("DELETE", `/features/${id}`),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["features"] }),
  });

  return (
    <Card className="p-0">
      <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
        <div>
          <h2 className="text-sm font-semibold text-slate-700">Feature store</h2>
          <p className="text-xs text-slate-400">
            Registry of engineered features over the warehouse
          </p>
        </div>
        <button
          onClick={() => setShowCreate(true)}
          className="rounded-lg bg-indigo-600 px-3 py-1.5 text-sm font-semibold text-white hover:bg-indigo-500"
        >
          + Register feature
        </button>
      </div>
      {isLoading ? (
        <EmptyState title="Loading…" />
      ) : !data || data.items.length === 0 ? (
        <EmptyState
          title="No features registered"
          hint="Register engineered features so they can be discovered and reused."
        />
      ) : (
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
            <tr>
              <th className="px-4 py-2">Feature</th>
              <th className="px-4 py-2">Entity</th>
              <th className="px-4 py-2">Type</th>
              <th className="px-4 py-2">Owner</th>
              <th className="px-4 py-2">Created</th>
              <th className="px-4 py-2" />
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {data.items.map((feature) => (
              <tr key={feature.id} className="align-top hover:bg-slate-50/60">
                <td className="px-4 py-3">
                  <p className="font-mono text-xs font-semibold">{feature.name}</p>
                  {feature.description && (
                    <p className="mt-0.5 max-w-sm text-xs text-slate-400">
                      {feature.description}
                    </p>
                  )}
                  <p className="mt-1 max-w-sm truncate font-mono text-[11px] text-slate-400">
                    {feature.expression}
                  </p>
                </td>
                <td className="px-4 py-3 text-slate-500">{feature.entity}</td>
                <td className="px-4 py-3 text-slate-500">{feature.dtype}</td>
                <td className="px-4 py-3 text-slate-500">{feature.owner_email}</td>
                <td className="px-4 py-3 text-slate-500">
                  {formatDateTime(feature.created_at)}
                </td>
                <td className="px-4 py-3 text-right">
                  <button
                    onClick={() => {
                      if (confirm(`Delete feature "${feature.name}"?`))
                        remove.mutate(feature.id);
                    }}
                    className="text-xs font-medium text-rose-600 hover:underline"
                  >
                    Delete
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {showCreate && <CreateFeatureModal onClose={() => setShowCreate(false)} />}
    </Card>
  );
}

export default function InsightsPage() {
  return (
    <div>
      <PageHeader
        title="ML Insights"
        subtitle="Anomaly detection, forecasting, and the feature registry"
      />
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <AnomalyCard />
        <ForecastCard />
      </div>
      <div className="mt-6">
        <FeatureStoreCard />
      </div>
    </div>
  );
}
