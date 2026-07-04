import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import {
  Card,
  EmptyState,
  PageHeader,
  Pagination,
  StatusBadge,
  formatBytes,
  formatDateTime,
  formatNumber,
} from "../components/ui";
import { apiGet, apiSend, apiUpload } from "../lib/api";
import { useAuth } from "../lib/auth";
import type { Dataset, Page, SampleSource } from "../types";

const PAGE_SIZE = 10;

function UploadModal({ onClose }: { onClose: () => void }) {
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);

  const upload = useMutation({
    mutationFn: async () => {
      if (!file) throw new Error("Choose a file to upload");
      const form = new FormData();
      form.append("name", name || file.name);
      if (description) form.append("description", description);
      form.append("file", file);
      return apiUpload<Dataset>("/datasets", form);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["datasets"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      onClose();
    },
    onError: (err) =>
      setError(err instanceof Error ? err.message : "Upload failed"),
  });

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    upload.mutate();
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 px-4">
      <form
        onSubmit={onSubmit}
        className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-2xl"
      >
        <h2 className="text-lg font-semibold">Upload dataset</h2>
        <p className="mt-1 text-sm text-slate-500">
          CSV, JSON, or Excel. The file lands in the raw zone and is processed
          by the ingestion pipeline within ~2 minutes.
        </p>

        <label className="mt-4 block text-sm font-medium">
          Name
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="e.g. January sales export"
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 focus:border-indigo-500 focus:outline-none"
          />
        </label>
        <label className="mt-3 block text-sm font-medium">
          Description <span className="font-normal text-slate-400">(optional)</span>
          <textarea
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            rows={2}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 focus:border-indigo-500 focus:outline-none"
          />
        </label>
        <label className="mt-3 block text-sm font-medium">
          File
          <input
            type="file"
            accept=".csv,.json,.xlsx,.xls"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            className="mt-1 w-full rounded-lg border border-dashed border-slate-300 px-3 py-4 text-sm file:mr-3 file:rounded-lg file:border-0 file:bg-indigo-50 file:px-3 file:py-1.5 file:font-medium file:text-indigo-700"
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
            disabled={upload.isPending || !file}
            className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
          >
            {upload.isPending ? "Uploading…" : "Upload"}
          </button>
        </div>
      </form>
    </div>
  );
}

function ApiIngestModal({ onClose }: { onClose: () => void }) {
  const queryClient = useQueryClient();
  const [source, setSource] = useState("");
  const [records, setRecords] = useState("");
  const [error, setError] = useState<string | null>(null);

  const sources = useQuery({
    queryKey: ["ingest-sources"],
    queryFn: () => apiGet<SampleSource[]>("/datasets/sources"),
  });
  const selected = sources.data?.find((s) => s.id === source);

  const ingest = useMutation({
    mutationFn: () =>
      apiSend<Dataset>("POST", "/datasets/ingest-api", {
        source,
        records: records ? Number(records) : undefined,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["datasets"] });
      queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      onClose();
    },
    onError: (err) => setError(err instanceof Error ? err.message : "Ingestion failed"),
  });

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    ingest.mutate();
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 px-4">
      <form onSubmit={onSubmit} className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-2xl">
        <h2 className="text-lg font-semibold">Ingest from API source</h2>
        <p className="mt-1 text-sm text-slate-500">
          Pull a fresh batch from a simulated external system. The batch lands in the raw zone
          and flows through the same pipeline as an upload.
        </p>

        <label className="mt-4 block text-sm font-medium">
          Source
          <select
            value={source}
            onChange={(e) => setSource(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 focus:border-indigo-500 focus:outline-none"
          >
            <option value="">Select a source…</option>
            {(sources.data ?? []).map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
        </label>
        {selected && <p className="mt-1 text-xs text-slate-400">{selected.description}</p>}

        <label className="mt-3 block text-sm font-medium">
          Records <span className="font-normal text-slate-400">(optional)</span>
          <input
            type="number"
            min={1}
            max={20000}
            value={records}
            onChange={(e) => setRecords(e.target.value)}
            placeholder={selected ? `default ${selected.default_records}` : "default per source"}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 focus:border-indigo-500 focus:outline-none"
          />
        </label>

        {error && (
          <p className="mt-3 rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-700">{error}</p>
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
            disabled={ingest.isPending || !source}
            className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
          >
            {ingest.isPending ? "Pulling…" : "Ingest batch"}
          </button>
        </div>
      </form>
    </div>
  );
}

export default function DatasetsPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [showUpload, setShowUpload] = useState(false);
  const [showIngest, setShowIngest] = useState(false);

  const { data, isLoading } = useQuery({
    queryKey: ["datasets", page, search],
    queryFn: () =>
      apiGet<Page<Dataset>>(
        `/datasets?page=${page}&page_size=${PAGE_SIZE}${
          search ? `&search=${encodeURIComponent(search)}` : ""
        }`,
      ),
    refetchInterval: 10_000,
  });

  const remove = useMutation({
    mutationFn: (id: string) => apiSend<void>("DELETE", `/datasets/${id}`),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: ["datasets"] }),
  });

  return (
    <div>
      <PageHeader
        title="Dataset Catalog"
        subtitle="Everything ingested into the raw zone — uploads and API pulls"
        action={
          <div className="flex gap-2">
            <button
              onClick={() => setShowIngest(true)}
              className="rounded-lg border border-indigo-200 bg-indigo-50 px-4 py-2 text-sm font-semibold text-indigo-700 shadow-sm hover:bg-indigo-100"
            >
              ⇣ Ingest from API
            </button>
            <button
              onClick={() => setShowUpload(true)}
              className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-indigo-500"
            >
              + Upload dataset
            </button>
          </div>
        }
      />

      <Card className="overflow-x-auto p-0">
        <div className="border-b border-slate-100 p-4">
          <input
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            placeholder="Search datasets…"
            className="w-full max-w-xs rounded-lg border border-slate-200 px-3 py-1.5 text-sm focus:border-indigo-500 focus:outline-none"
          />
        </div>
        {isLoading ? (
          <EmptyState title="Loading…" />
        ) : !data || data.items.length === 0 ? (
          <EmptyState
            title="No datasets yet"
            hint="Upload a CSV, JSON, or Excel file to get started."
          />
        ) : (
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">Name</th>
                <th className="px-4 py-3">Source</th>
                <th className="px-4 py-3">Format</th>
                <th className="px-4 py-3">Size</th>
                <th className="px-4 py-3">Rows</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Owner</th>
                <th className="px-4 py-3">Updated</th>
                {user?.role === "admin" && <th className="px-4 py-3" />}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.items.map((dataset) => (
                <tr key={dataset.id} className="hover:bg-slate-50/60">
                  <td className="px-4 py-3">
                    <Link
                      to={`/datasets/${dataset.id}`}
                      className="font-medium text-slate-800 hover:text-indigo-600 hover:underline"
                    >
                      {dataset.name}
                    </Link>
                    {dataset.description && (
                      <p className="max-w-xs truncate text-xs text-slate-400">
                        {dataset.description}
                      </p>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                        dataset.source_type === "api"
                          ? "bg-indigo-50 text-indigo-700"
                          : "bg-slate-100 text-slate-600"
                      }`}
                    >
                      {dataset.source_type === "api" ? "API pull" : "upload"}
                    </span>
                  </td>
                  <td className="px-4 py-3 uppercase text-slate-500">
                    {dataset.source_format}
                  </td>
                  <td className="px-4 py-3 text-slate-500">
                    {formatBytes(dataset.size_bytes)}
                  </td>
                  <td className="px-4 py-3 text-slate-500">
                    {dataset.row_count === null
                      ? "—"
                      : formatNumber(dataset.row_count)}
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge status={dataset.status} />
                  </td>
                  <td className="px-4 py-3 text-slate-500">
                    {dataset.owner_email ?? "—"}
                  </td>
                  <td className="px-4 py-3 text-slate-500">
                    {formatDateTime(dataset.updated_at)}
                  </td>
                  {user?.role === "admin" && (
                    <td className="px-4 py-3 text-right">
                      <button
                        onClick={() => {
                          if (confirm(`Delete dataset "${dataset.name}"?`))
                            remove.mutate(dataset.id);
                        }}
                        className="text-xs font-medium text-rose-600 hover:underline"
                      >
                        Delete
                      </button>
                    </td>
                  )}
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

      {showUpload && <UploadModal onClose={() => setShowUpload(false)} />}
      {showIngest && <ApiIngestModal onClose={() => setShowIngest(false)} />}
    </div>
  );
}
