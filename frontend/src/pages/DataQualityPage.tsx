import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import {
  Card,
  EmptyState,
  PageHeader,
  formatDateTime,
  formatNumber,
} from "../components/ui";
import { apiGet } from "../lib/api";
import type { QualityOverviewRow } from "../types";

const qualityStyles: Record<string, string> = {
  passed: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  warning: "bg-amber-50 text-amber-700 ring-amber-600/20",
  failed: "bg-rose-50 text-rose-700 ring-rose-600/20",
};

const qualityIcons: Record<string, string> = {
  passed: "✓",
  warning: "⚠",
  failed: "✕",
};

function QualityBadge({ status }: { status: string }) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${qualityStyles[status] ?? qualityStyles.warning}`}
    >
      <span aria-hidden>{qualityIcons[status]}</span>
      {status}
    </span>
  );
}

function ScoreBar({ score }: { score: number }) {
  const color = score >= 85 ? "bg-emerald-500" : score >= 60 ? "bg-amber-500" : "bg-rose-500";
  return (
    <div className="flex items-center gap-2">
      <div className="h-2 w-28 rounded-full bg-slate-100">
        <div className={`h-2 rounded-full ${color}`} style={{ width: `${score}%` }} />
      </div>
      <span className="w-8 text-right text-sm font-semibold">{score}</span>
    </div>
  );
}

export default function DataQualityPage() {
  const overview = useQuery({
    queryKey: ["quality-overview"],
    queryFn: () => apiGet<QualityOverviewRow[]>("/quality/overview"),
    refetchInterval: 30_000,
  });

  const rows = overview.data ?? [];
  const passed = rows.filter((r) => r.quality_status === "passed").length;
  const warning = rows.filter((r) => r.quality_status === "warning").length;
  const failed = rows.filter((r) => r.quality_status === "failed").length;
  const avgScore = rows.length
    ? Math.round(rows.reduce((sum, r) => sum + r.score, 0) / rows.length)
    : null;

  return (
    <div>
      <PageHeader
        title="Data Quality"
        subtitle="Latest quality score per dataset — completeness, uniqueness, and validity"
      />

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {[
          ["Average score", avgScore === null ? "—" : String(avgScore), ""],
          ["Passed (≥85)", String(passed), "text-emerald-600"],
          ["Warning (60–84)", String(warning), "text-amber-600"],
          ["Failed (<60)", String(failed), "text-rose-600"],
        ].map(([label, value, color]) => (
          <Card key={label}>
            <p className="text-xs font-medium uppercase tracking-wide text-slate-400">{label}</p>
            <p className={`mt-1 text-3xl font-bold tracking-tight ${color}`}>{value}</p>
          </Card>
        ))}
      </div>

      <Card className="mt-6 overflow-x-auto p-0">
        {overview.isLoading ? (
          <EmptyState title="Loading quality reports…" />
        ) : rows.length === 0 ? (
          <EmptyState
            title="No quality reports yet"
            hint="Reports are generated when the ingestion pipeline processes a dataset."
          />
        ) : (
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">Dataset</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Score</th>
                <th className="px-4 py-3 text-right">Rows</th>
                <th className="px-4 py-3 text-right">Duplicates</th>
                <th className="px-4 py-3 text-right">Rejected</th>
                <th className="px-4 py-3">Last checked</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {rows.map((row) => (
                <tr key={row.dataset_id} className="hover:bg-slate-50/60">
                  <td className="px-4 py-3">
                    <Link
                      to={`/datasets/${row.dataset_id}`}
                      className="font-medium text-slate-800 hover:text-indigo-600 hover:underline"
                    >
                      {row.dataset_name}
                    </Link>
                  </td>
                  <td className="px-4 py-3">
                    <QualityBadge status={row.quality_status} />
                  </td>
                  <td className="px-4 py-3">
                    <ScoreBar score={row.score} />
                  </td>
                  <td className="px-4 py-3 text-right text-slate-500">
                    {formatNumber(row.total_rows)}
                  </td>
                  <td className="px-4 py-3 text-right text-slate-500">
                    {formatNumber(row.duplicate_rows)}
                  </td>
                  <td className="px-4 py-3 text-right text-slate-500">
                    {formatNumber(row.rejected_rows)}
                  </td>
                  <td className="px-4 py-3 text-slate-500">
                    {row.checked_at ? formatDateTime(row.checked_at) : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </div>
  );
}
