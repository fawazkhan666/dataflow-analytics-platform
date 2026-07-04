import type { LineageGraph } from "../types";

const nodeStyles: Record<string, string> = {
  source: "border-sky-300 bg-sky-50 text-sky-800",
  job: "border-indigo-300 bg-indigo-50 text-indigo-800",
  storage: "border-amber-300 bg-amber-50 text-amber-800",
  table: "border-slate-300 bg-slate-50 text-slate-700",
  warehouse: "border-emerald-300 bg-emerald-50 text-emerald-800",
};

export default function LineageView({ lineage }: { lineage: LineageGraph }) {
  // Nodes render left-to-right in topological order (the API returns them ordered).
  return (
    <div className="flex flex-wrap items-center gap-2 overflow-x-auto py-4">
      {lineage.nodes.map((node, i) => (
        <div key={node.id} className="flex items-center gap-2">
          {i > 0 && <span className="text-2xl text-slate-300">→</span>}
          <div
            className={`max-w-56 rounded-xl border px-4 py-3 text-sm font-medium shadow-sm ${nodeStyles[node.kind] ?? nodeStyles.table}`}
          >
            <p className="text-[10px] font-semibold uppercase tracking-wider opacity-60">
              {node.kind}
            </p>
            <p className="break-words">{node.label}</p>
          </div>
        </div>
      ))}
    </div>
  );
}
