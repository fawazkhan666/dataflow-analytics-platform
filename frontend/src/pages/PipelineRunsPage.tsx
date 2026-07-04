import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import {
  Card,
  EmptyState,
  PageHeader,
  Pagination,
  StatusBadge,
  formatDateTime,
  formatNumber,
} from "../components/ui";
import { apiGet } from "../lib/api";
import type { Page, PipelineRun, RunStatus } from "../types";

const PAGE_SIZE = 15;
const STATUS_FILTERS: (RunStatus | "all")[] = [
  "all",
  "running",
  "success",
  "failed",
];

function duration(run: PipelineRun): string {
  if (!run.finished_at) return "—";
  const ms =
    new Date(run.finished_at).getTime() - new Date(run.started_at).getTime();
  if (ms < 1000) return "<1s";
  const seconds = Math.round(ms / 1000);
  return seconds < 60 ? `${seconds}s` : `${Math.floor(seconds / 60)}m ${seconds % 60}s`;
}

export default function PipelineRunsPage() {
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState<RunStatus | "all">("all");

  const { data, isLoading } = useQuery({
    queryKey: ["pipeline-runs", page, status],
    queryFn: () =>
      apiGet<Page<PipelineRun>>(
        `/pipeline-runs?page=${page}&page_size=${PAGE_SIZE}${
          status !== "all" ? `&status=${status}` : ""
        }`,
      ),
    refetchInterval: 10_000,
  });

  return (
    <div>
      <PageHeader
        title="Pipeline Runs"
        subtitle="Every execution of the ingestion DAG, with row counts and errors"
      />

      <div className="mb-4 flex gap-2">
        {STATUS_FILTERS.map((f) => (
          <button
            key={f}
            onClick={() => {
              setStatus(f);
              setPage(1);
            }}
            className={`rounded-full px-3 py-1 text-sm font-medium capitalize transition-colors ${
              status === f
                ? "bg-indigo-600 text-white"
                : "bg-white text-slate-600 ring-1 ring-slate-200 hover:bg-slate-100"
            }`}
          >
            {f}
          </button>
        ))}
      </div>

      <Card className="overflow-x-auto p-0">
        {isLoading ? (
          <EmptyState title="Loading…" />
        ) : !data || data.items.length === 0 ? (
          <EmptyState
            title="No pipeline runs yet"
            hint="Runs appear here once the Airflow DAG processes an uploaded dataset."
          />
        ) : (
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">DAG</th>
                <th className="px-4 py-3">Dataset</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Trigger</th>
                <th className="px-4 py-3">Started</th>
                <th className="px-4 py-3">Duration</th>
                <th className="px-4 py-3 text-right">Rows</th>
                <th className="px-4 py-3 text-right">Rejected</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.items.map((run) => (
                <tr key={run.id} className="align-top hover:bg-slate-50/60">
                  <td className="px-4 py-3 font-mono text-xs text-slate-600">
                    {run.dag_id}
                  </td>
                  <td className="px-4 py-3 font-medium text-slate-800">
                    {run.dataset_name ?? "—"}
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge status={run.status} />
                    {run.error_message && (
                      <p className="mt-1 max-w-xs truncate text-xs text-rose-500">
                        {run.error_message}
                      </p>
                    )}
                  </td>
                  <td className="px-4 py-3 text-slate-500">{run.triggered_by}</td>
                  <td className="px-4 py-3 text-slate-500">
                    {formatDateTime(run.started_at)}
                  </td>
                  <td className="px-4 py-3 text-slate-500">{duration(run)}</td>
                  <td className="px-4 py-3 text-right text-slate-600">
                    {formatNumber(run.rows_processed)}
                  </td>
                  <td className="px-4 py-3 text-right text-slate-600">
                    {formatNumber(run.rows_rejected)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>

      {data && (
        <Pagination
          page={page}
          pageSize={PAGE_SIZE}
          total={data.total}
          onPageChange={setPage}
        />
      )}
    </div>
  );
}
