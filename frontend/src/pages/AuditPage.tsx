import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import {
  Card,
  EmptyState,
  PageHeader,
  Pagination,
  formatDateTime,
} from "../components/ui";
import { apiGet } from "../lib/api";
import type { AuditLog, Page } from "../types";

const PAGE_SIZE = 25;

const actionStyles: Record<string, string> = {
  "auth.login": "bg-sky-50 text-sky-700 ring-sky-600/20",
  "dataset.upload": "bg-indigo-50 text-indigo-700 ring-indigo-600/20",
  "dataset.delete": "bg-rose-50 text-rose-700 ring-rose-600/20",
  "pipeline.trigger": "bg-amber-50 text-amber-700 ring-amber-600/20",
};

export default function AuditPage() {
  const [page, setPage] = useState(1);
  const [action, setAction] = useState("");

  const actions = useQuery({
    queryKey: ["audit-actions"],
    queryFn: () => apiGet<string[]>("/audit/actions"),
  });

  const { data, isLoading } = useQuery({
    queryKey: ["audit", page, action],
    queryFn: () =>
      apiGet<Page<AuditLog>>(
        `/audit?page=${page}&page_size=${PAGE_SIZE}${
          action ? `&action=${encodeURIComponent(action)}` : ""
        }`,
      ),
    refetchInterval: 30_000,
  });

  return (
    <div>
      <PageHeader
        title="Audit Log"
        subtitle="Every sensitive action: sign-ins, uploads, deletions, role changes, triggers"
        action={
          <select
            value={action}
            onChange={(e) => {
              setAction(e.target.value);
              setPage(1);
            }}
            className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-sm focus:border-indigo-500 focus:outline-none"
          >
            <option value="">All actions</option>
            {(actions.data ?? []).map((a) => (
              <option key={a} value={a}>
                {a}
              </option>
            ))}
          </select>
        }
      />

      <Card className="overflow-x-auto p-0">
        {isLoading ? (
          <EmptyState title="Loading…" />
        ) : !data || data.items.length === 0 ? (
          <EmptyState
            title="No audit entries"
            hint="Actions appear here as users interact with the platform."
          />
        ) : (
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">When</th>
                <th className="px-4 py-3">Actor</th>
                <th className="px-4 py-3">Action</th>
                <th className="px-4 py-3">Resource</th>
                <th className="px-4 py-3">Detail</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.items.map((entry) => (
                <tr key={entry.id} className="align-top hover:bg-slate-50/60">
                  <td className="whitespace-nowrap px-4 py-3 text-slate-500">
                    {formatDateTime(entry.created_at)}
                  </td>
                  <td className="px-4 py-3 font-medium text-slate-800">
                    {entry.user_email}
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${
                        actionStyles[entry.action] ??
                        "bg-slate-100 text-slate-600 ring-slate-500/20"
                      }`}
                    >
                      {entry.action}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-slate-500">
                    {entry.resource_type}
                    {entry.resource_id && (
                      <span className="block max-w-40 truncate font-mono text-[11px] text-slate-400">
                        {entry.resource_id}
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    {entry.detail ? (
                      <code className="block max-w-sm truncate text-[11px] text-slate-500">
                        {JSON.stringify(entry.detail)}
                      </code>
                    ) : (
                      "—"
                    )}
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
