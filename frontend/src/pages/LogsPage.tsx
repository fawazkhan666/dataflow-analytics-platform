import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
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

const PAGE_SIZE = 20;

function duration(run: PipelineRun): string {
  if (!run.finished_at) return "—";
  const seconds = (new Date(run.finished_at).getTime() - new Date(run.started_at).getTime()) / 1000;
  if (seconds < 60) return `${seconds.toFixed(1)}s`;
  return `${Math.floor(seconds / 60)}m ${Math.round(seconds % 60)}s`;
}

function RunRow({ run }: { run: PipelineRun }) {
  const [expanded, setExpanded] = useState(false);
  const hasError = !!run.error_message;
  return (
    <>
      <tr
        className={`${hasError ? "cursor-pointer" : ""} hover:bg-slate-50/60 ${
          run.status === "failed" ? "bg-rose-50/40" : ""
        }`}
        onClick={() => hasError && setExpanded(!expanded)}
      >
        <td className="px-4 py-3 font-mono text-xs text-slate-500">{run.id.slice(0, 8)}</td>
        <td className="px-4 py-3 font-mono text-xs">{run.dag_id}</td>
        <td className="px-4 py-3">
          {run.dataset_id ? (
            <Link
              to={`/datasets/${run.dataset_id}`}
              onClick={(e) => e.stopPropagation()}
              className="font-medium text-slate-800 hover:text-indigo-600 hover:underline"
            >
              {run.dataset_name ?? run.dataset_id.slice(0, 8)}
            </Link>
          ) : (
            <span className="text-slate-400">—</span>
          )}
        </td>
        <td className="px-4 py-3">
          <StatusBadge status={run.status} />
        </td>
        <td className="px-4 py-3 text-slate-500">{run.triggered_by}</td>
        <td className="px-4 py-3 text-slate-500">{formatDateTime(run.started_at)}</td>
        <td className="px-4 py-3 text-right text-slate-500">{duration(run)}</td>
        <td className="px-4 py-3 text-right text-slate-500">
          {formatNumber(run.rows_processed)}
          {run.rows_rejected > 0 && (
            <span className="ml-1 text-xs text-rose-600">(−{run.rows_rejected})</span>
          )}
        </td>
        <td className="px-4 py-3 text-right text-xs text-indigo-600">
          {hasError && (expanded ? "Hide error ▲" : "Show error ▼")}
        </td>
      </tr>
      {expanded && hasError && (
        <tr>
          <td colSpan={9} className="bg-slate-950 px-6 py-3">
            <pre className="overflow-x-auto whitespace-pre-wrap text-xs leading-relaxed text-rose-300">
              {run.error_message}
            </pre>
          </td>
        </tr>
      )}
    </>
  );
}

export default function LogsPage() {
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState<RunStatus | "">("");

  const runs = useQuery({
    queryKey: ["pipeline-runs", "logs", page, status],
    queryFn: () =>
      apiGet<Page<PipelineRun>>(
        `/pipeline-runs?page=${page}&page_size=${PAGE_SIZE}${status ? `&status=${status}` : ""}`,
      ),
    refetchInterval: 10_000,
  });

  const data = runs.data;

  return (
    <div>
      <PageHeader
        title="Pipeline Logs"
        subtitle="Execution history with durations, row metrics, and failure details"
      />

      <Card className="overflow-x-auto p-0">
        <div className="flex items-center gap-3 border-b border-slate-100 p-4">
          <label className="text-sm font-medium text-slate-600">Status</label>
          <select
            value={status}
            onChange={(e) => {
              setStatus(e.target.value as RunStatus | "");
              setPage(1);
            }}
            className="rounded-lg border border-slate-200 px-3 py-1.5 text-sm focus:border-indigo-500 focus:outline-none"
          >
            <option value="">All</option>
            <option value="success">Success</option>
            <option value="failed">Failed</option>
            <option value="running">Running</option>
            <option value="queued">Queued</option>
          </select>
          <span className="text-xs text-slate-400">
            Task-level Airflow logs live under Monitoring → task → Logs.
          </span>
        </div>

        {runs.isLoading ? (
          <EmptyState title="Loading runs…" />
        ) : !data || data.items.length === 0 ? (
          <EmptyState
            title="No pipeline runs yet"
            hint="Runs appear as soon as the ingestion DAG processes a dataset."
          />
        ) : (
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">Run</th>
                <th className="px-4 py-3">DAG</th>
                <th className="px-4 py-3">Dataset</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Triggered by</th>
                <th className="px-4 py-3">Started</th>
                <th className="px-4 py-3 text-right">Duration</th>
                <th className="px-4 py-3 text-right">Rows</th>
                <th className="px-4 py-3" />
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.items.map((run) => (
                <RunRow key={run.id} run={run} />
              ))}
            </tbody>
          </table>
        )}
      </Card>

      {data && (
        <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onPageChange={setPage} />
      )}
    </div>
  );
}
