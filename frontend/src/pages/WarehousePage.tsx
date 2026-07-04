import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Card, EmptyState, PageHeader, formatNumber } from "../components/ui";
import { apiGet } from "../lib/api";
import type { WarehouseSummary, WarehouseTableInfo, WarehouseTableSample } from "../types";

const kindStyles: Record<string, string> = {
  fact: "bg-indigo-50 text-indigo-700 ring-indigo-600/20",
  dimension: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  report: "bg-amber-50 text-amber-700 ring-amber-600/20",
};

function TableSample({ tableName }: { tableName: string }) {
  const sample = useQuery({
    queryKey: ["warehouse-sample", tableName],
    queryFn: () =>
      apiGet<WarehouseTableSample>(
        `/warehouse/tables/${encodeURIComponent(tableName.replace("warehouse.", ""))}/sample?limit=25`,
      ),
  });

  if (sample.isLoading) return <EmptyState title="Loading sample rows…" />;
  const s = sample.data;
  if (!s || s.rows.length === 0)
    return (
      <EmptyState
        title="No rows yet"
        hint="This table fills once the pipeline loads a matching dataset into the warehouse."
      />
    );

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
          <tr>
            {s.columns.map((c) => (
              <th key={c} className="whitespace-nowrap px-3 py-2 font-mono">
                {c}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {s.rows.map((row, i) => (
            <tr key={i} className="hover:bg-slate-50/60">
              {row.map((value, j) => (
                <td
                  key={j}
                  className="max-w-52 truncate whitespace-nowrap px-3 py-1.5 text-xs text-slate-600"
                >
                  {value === null ? <span className="text-slate-300">∅</span> : value}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function WarehousePage() {
  const [selected, setSelected] = useState<string | null>(null);

  const tables = useQuery({
    queryKey: ["warehouse-tables"],
    queryFn: () => apiGet<WarehouseTableInfo[]>("/warehouse/tables"),
    refetchInterval: 30_000,
  });
  const summary = useQuery({
    queryKey: ["dashboard", "warehouse"],
    queryFn: () => apiGet<WarehouseSummary>("/dashboard/warehouse-summary"),
    refetchInterval: 30_000,
  });

  const s = summary.data;
  const facts = (tables.data ?? []).filter((t) => t.kind === "fact");
  const dims = (tables.data ?? []).filter((t) => t.kind === "dimension");
  const reports = (tables.data ?? []).filter((t) => t.kind === "report");

  return (
    <div>
      <PageHeader
        title="Warehouse Explorer"
        subtitle="Star schema: fact tables, dimensions, and reporting views in PostgreSQL"
      />

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {[
          ["Fact rows (sales)", s ? formatNumber(s.fact_rows) : "—"],
          ["Orders", s ? formatNumber(s.order_count) : "—"],
          ["Avg order value", s ? `$${formatNumber(Math.round(s.avg_order_value))}` : "—"],
          ["Tables & views", tables.data ? String(tables.data.length) : "—"],
        ].map(([label, value]) => (
          <Card key={label}>
            <p className="text-xs font-medium uppercase tracking-wide text-slate-400">{label}</p>
            <p className="mt-1 text-3xl font-bold tracking-tight">{value}</p>
          </Card>
        ))}
      </div>

      {s && s.revenue_by_region.length > 0 && (
        <Card className="mt-6">
          <h2 className="mb-4 text-sm font-semibold text-slate-700">Order revenue by region</h2>
          <div className="h-56">
            <ResponsiveContainer>
              <BarChart data={s.revenue_by_region} layout="vertical" margin={{ left: 8 }}>
                <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#e2e8f0" />
                <XAxis
                  type="number"
                  tick={{ fontSize: 12, fill: "#64748b" }}
                  tickLine={false}
                  axisLine={false}
                  tickFormatter={(v) => `$${formatNumber(Number(v))}`}
                />
                <YAxis
                  type="category"
                  dataKey="region"
                  tick={{ fontSize: 12, fill: "#334155" }}
                  tickLine={false}
                  axisLine={false}
                  width={90}
                />
                <Tooltip formatter={(v) => [`$${formatNumber(Number(v))}`, "Revenue"]} />
                <Bar dataKey="revenue" fill="#6366f1" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      )}

      {[
        ["Fact tables", facts],
        ["Dimensions", dims],
        ["Reporting views (materialized)", reports],
      ].map(([title, group]) => (
        <div key={title as string} className="mt-6">
          <h2 className="mb-3 text-sm font-semibold text-slate-700">{title as string}</h2>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">
            {(group as WarehouseTableInfo[]).map((table) => (
              <button
                key={table.name}
                onClick={() => setSelected(selected === table.name ? null : table.name)}
                className={`rounded-xl border p-4 text-left shadow-sm transition-colors ${
                  selected === table.name
                    ? "border-indigo-300 bg-indigo-50/50"
                    : "border-slate-200 bg-white hover:border-indigo-200"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-sm font-semibold text-slate-800">
                    {table.name.replace("warehouse.", "")}
                  </span>
                  <span
                    className={`rounded-full px-2 py-0.5 text-[11px] font-medium ring-1 ring-inset ${kindStyles[table.kind]}`}
                  >
                    {table.kind}
                  </span>
                </div>
                <p className="mt-1 text-xs text-slate-500">{table.description}</p>
                <p className="mt-2 text-sm font-bold">
                  {table.row_count === null ? "—" : formatNumber(table.row_count)}{" "}
                  <span className="text-xs font-normal text-slate-400">rows</span>
                </p>
              </button>
            ))}
          </div>
        </div>
      ))}

      {selected && (
        <Card className="mt-6 p-0">
          <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3">
            <h3 className="font-mono text-sm font-semibold">{selected} — sample</h3>
            <button
              onClick={() => setSelected(null)}
              className="rounded-lg border border-slate-200 px-3 py-1 text-xs font-medium text-slate-500"
            >
              Close
            </button>
          </div>
          <TableSample tableName={selected} />
        </Card>
      )}
    </div>
  );
}
