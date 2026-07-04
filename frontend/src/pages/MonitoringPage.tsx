import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import {
  Card,
  EmptyState,
  PageHeader,
  StatusBadge,
  formatDateTime,
} from "../components/ui";
import { apiGet, apiSend } from "../lib/api";
import { useAuth } from "../lib/auth";
import type { AirflowDag, AirflowDagRun, AirflowTaskInstance } from "../types";

function TaskLogModal({
  dagId,
  runId,
  task,
  onClose,
}: {
  dagId: string;
  runId: string;
  task: AirflowTaskInstance;
  onClose: () => void;
}) {
  const { data, isLoading, error } = useQuery({
    queryKey: ["task-log", dagId, runId, task.task_id, task.map_index],
    queryFn: () =>
      apiGet<{ log: string }>(
        `/monitoring/dags/${dagId}/runs/${encodeURIComponent(runId)}/tasks/${task.task_id}/logs?try_number=${Math.max(1, task.try_number)}&map_index=${task.map_index}`,
      ),
  });

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 px-4">
      <div className="flex max-h-[80vh] w-full max-w-3xl flex-col rounded-2xl bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3">
          <div>
            <h3 className="font-semibold">
              Logs — {task.task_id}
              {task.map_index >= 0 && ` [${task.map_index}]`}
            </h3>
            <p className="text-xs text-slate-400">
              try {Math.max(1, task.try_number)} · {runId}
            </p>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg border border-slate-200 px-3 py-1 text-sm"
          >
            Close
          </button>
        </div>
        <pre className="flex-1 overflow-auto bg-slate-950 p-4 text-xs leading-relaxed text-slate-200">
          {isLoading
            ? "Loading logs…"
            : error
              ? `Could not fetch logs: ${error instanceof Error ? error.message : "unknown error"}`
              : data?.log || "No log output."}
        </pre>
      </div>
    </div>
  );
}

function DagRunRow({ dagId, run }: { dagId: string; run: AirflowDagRun }) {
  const [expanded, setExpanded] = useState(false);
  const [logTask, setLogTask] = useState<AirflowTaskInstance | null>(null);

  const tasks = useQuery({
    queryKey: ["task-instances", dagId, run.dag_run_id],
    queryFn: () =>
      apiGet<{ task_instances: AirflowTaskInstance[] }>(
        `/monitoring/dags/${dagId}/runs/${encodeURIComponent(run.dag_run_id)}/tasks`,
      ),
    enabled: expanded,
  });

  return (
    <>
      <tr
        className="cursor-pointer hover:bg-slate-50/60"
        onClick={() => setExpanded(!expanded)}
      >
        <td className="px-4 py-3 font-mono text-xs text-slate-600">
          {run.dag_run_id}
        </td>
        <td className="px-4 py-3">
          <StatusBadge status={run.state} />
        </td>
        <td className="px-4 py-3 text-slate-500">{run.run_type}</td>
        <td className="px-4 py-3 text-slate-500">
          {run.start_date ? formatDateTime(run.start_date) : "—"}
        </td>
        <td className="px-4 py-3 text-right text-xs text-indigo-600">
          {expanded ? "Hide tasks ▲" : "Show tasks ▼"}
        </td>
      </tr>
      {expanded && (
        <tr>
          <td colSpan={5} className="bg-slate-50 px-6 py-3">
            {tasks.isLoading ? (
              <p className="text-sm text-slate-400">Loading task instances…</p>
            ) : (
              <div className="space-y-1">
                {(tasks.data?.task_instances ?? []).map((task) => (
                  <div
                    key={`${task.task_id}-${task.map_index}`}
                    className="flex items-center justify-between rounded-lg bg-white px-3 py-2 text-sm ring-1 ring-slate-200"
                  >
                    <span className="font-mono text-xs">
                      {task.task_id}
                      {task.map_index >= 0 && ` [${task.map_index}]`}
                    </span>
                    <span className="flex items-center gap-3">
                      <span className="text-xs text-slate-400">
                        {task.duration ? `${task.duration.toFixed(1)}s` : ""}
                        {task.try_number > 1 && ` · ${task.try_number} tries`}
                      </span>
                      <StatusBadge status={task.state ?? "queued"} />
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          setLogTask(task);
                        }}
                        className="text-xs font-medium text-indigo-600 hover:underline"
                      >
                        Logs
                      </button>
                    </span>
                  </div>
                ))}
              </div>
            )}
          </td>
        </tr>
      )}
      {logTask && (
        <TaskLogModal
          dagId={dagId}
          runId={run.dag_run_id}
          task={logTask}
          onClose={() => setLogTask(null)}
        />
      )}
    </>
  );
}

function DagCard({ dag }: { dag: AirflowDag }) {
  const { user } = useAuth();
  const queryClient = useQueryClient();

  const runs = useQuery({
    queryKey: ["dag-runs", dag.dag_id],
    queryFn: () =>
      apiGet<{ dag_runs: AirflowDagRun[] }>(
        `/monitoring/dags/${dag.dag_id}/runs?limit=10`,
      ),
    refetchInterval: 15_000,
  });

  const trigger = useMutation({
    mutationFn: () => apiSend("POST", `/monitoring/dags/${dag.dag_id}/trigger`),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: ["dag-runs", dag.dag_id] }),
  });

  return (
    <Card className="p-0">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
        <div>
          <h2 className="font-mono text-sm font-semibold">{dag.dag_id}</h2>
          <p className="mt-0.5 text-xs text-slate-400">
            {dag.description ?? "—"} · schedule:{" "}
            {dag.schedule_interval?.value ?? "manual"} ·{" "}
            {dag.is_paused ? "paused" : "active"}
          </p>
        </div>
        {user?.role === "admin" && (
          <button
            onClick={() => trigger.mutate()}
            disabled={trigger.isPending}
            className="rounded-lg bg-indigo-600 px-3 py-1.5 text-sm font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
          >
            {trigger.isPending ? "Triggering…" : "▶ Trigger run"}
          </button>
        )}
      </div>
      {trigger.isError && (
        <p className="border-b border-slate-100 bg-rose-50 px-5 py-2 text-sm text-rose-700">
          {trigger.error instanceof Error
            ? trigger.error.message
            : "Trigger failed"}
        </p>
      )}
      {runs.isLoading ? (
        <EmptyState title="Loading runs…" />
      ) : (runs.data?.dag_runs ?? []).length === 0 ? (
        <EmptyState title="No runs yet" />
      ) : (
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
            <tr>
              <th className="px-4 py-2">Run</th>
              <th className="px-4 py-2">State</th>
              <th className="px-4 py-2">Type</th>
              <th className="px-4 py-2">Started</th>
              <th className="px-4 py-2" />
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {(runs.data?.dag_runs ?? []).map((run) => (
              <DagRunRow key={run.dag_run_id} dagId={dag.dag_id} run={run} />
            ))}
          </tbody>
        </table>
      )}
    </Card>
  );
}

export default function MonitoringPage() {
  const health = useQuery({
    queryKey: ["airflow-health"],
    queryFn: () => apiGet<Record<string, { status: string }>>("/monitoring/health"),
    refetchInterval: 30_000,
    retry: 0,
  });

  const dags = useQuery({
    queryKey: ["airflow-dags"],
    queryFn: () => apiGet<{ dags: AirflowDag[] }>("/monitoring/dags"),
    enabled: health.isSuccess,
  });

  return (
    <div>
      <PageHeader
        title="Pipeline Monitoring"
        subtitle="Live Airflow DAG status, execution logs, and manual triggers"
        action={
          health.isSuccess ? (
            <span className="flex items-center gap-2 rounded-full bg-emerald-50 px-3 py-1 text-sm font-medium text-emerald-700 ring-1 ring-inset ring-emerald-600/20">
              <span className="h-2 w-2 rounded-full bg-emerald-500" />
              Airflow healthy
            </span>
          ) : health.isError ? (
            <span className="flex items-center gap-2 rounded-full bg-rose-50 px-3 py-1 text-sm font-medium text-rose-700 ring-1 ring-inset ring-rose-600/20">
              <span className="h-2 w-2 rounded-full bg-rose-500" />
              Airflow unreachable
            </span>
          ) : null
        }
      />

      {health.isError ? (
        <Card>
          <EmptyState
            title="Cannot reach the Airflow API"
            hint="Make sure the airflow-webserver container is healthy (docker compose ps), then refresh."
          />
        </Card>
      ) : (
        <div className="space-y-6">
          {(dags.data?.dags ?? []).map((dag) => (
            <DagCard key={dag.dag_id} dag={dag} />
          ))}
          {dags.isSuccess && (dags.data?.dags ?? []).length === 0 && (
            <Card>
              <EmptyState title="No DAGs registered" />
            </Card>
          )}
        </div>
      )}
    </div>
  );
}
