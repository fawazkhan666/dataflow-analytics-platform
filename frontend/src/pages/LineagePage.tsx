import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import LineageView from "../components/LineageView";
import { Card, EmptyState, PageHeader, StatusBadge } from "../components/ui";
import { apiGet } from "../lib/api";
import type { Dataset, LineageGraph, Page } from "../types";

export default function LineagePage() {
  const [selectedId, setSelectedId] = useState<string>("");

  const datasets = useQuery({
    queryKey: ["datasets", "lineage-picker"],
    queryFn: () => apiGet<Page<Dataset>>("/datasets?page=1&page_size=100"),
  });
  const lineage = useQuery({
    queryKey: ["dataset-lineage", selectedId],
    queryFn: () => apiGet<LineageGraph>(`/datasets/${selectedId}/lineage`),
    enabled: !!selectedId,
  });

  const items = datasets.data?.items ?? [];
  const selected = items.find((d) => d.id === selectedId);

  return (
    <div>
      <PageHeader
        title="Lineage"
        subtitle="Trace any dataset from its raw-zone file through Spark to the warehouse"
      />

      <Card>
        <label className="block text-sm font-medium">
          Dataset
          <select
            value={selectedId}
            onChange={(e) => setSelectedId(e.target.value)}
            className="mt-1 w-full max-w-md rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
          >
            <option value="">Select a dataset…</option>
            {items.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name} ({d.status})
              </option>
            ))}
          </select>
        </label>

        {!selectedId ? (
          <EmptyState
            title="Pick a dataset to trace its lineage"
            hint="The graph shows raw file → Spark job → staged parquet + staging table → star schema."
          />
        ) : lineage.isLoading ? (
          <EmptyState title="Loading lineage…" />
        ) : lineage.data ? (
          <div className="mt-4">
            <div className="mb-2 flex items-center gap-3">
              <Link
                to={`/datasets/${selectedId}`}
                className="text-sm font-medium text-indigo-600 hover:underline"
              >
                {selected?.name} →
              </Link>
              {selected && <StatusBadge status={selected.status} />}
            </div>
            <LineageView lineage={lineage.data} />
            <p className="mt-2 text-xs text-slate-400">
              Datasets matching the sales contract continue past staging into the star schema
              (fact_sales, fact_orders + dimensions). Other datasets end at their staging table.
            </p>
          </div>
        ) : (
          <EmptyState title="Lineage unavailable" />
        )}
      </Card>
    </div>
  );
}
