import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../lib/auth";

const navItems = [
  { to: "/", label: "Overview", icon: "▤", adminOnly: false },
  { to: "/datasets", label: "Dataset Catalog", icon: "◫", adminOnly: false },
  { to: "/runs", label: "Pipeline Runs", icon: "↻", adminOnly: false },
  { to: "/quality", label: "Data Quality", icon: "✓", adminOnly: false },
  { to: "/warehouse", label: "Warehouse", icon: "▦", adminOnly: false },
  { to: "/lineage", label: "Lineage", icon: "⇢", adminOnly: false },
  { to: "/monitoring", label: "Monitoring", icon: "◷", adminOnly: false },
  { to: "/logs", label: "Logs", icon: "≣", adminOnly: false },
  { to: "/insights", label: "ML Insights", icon: "✦", adminOnly: false },
  { to: "/audit", label: "Audit Log", icon: "≡", adminOnly: true },
  { to: "/users", label: "Users", icon: "◉", adminOnly: true },
];

export default function Layout() {
  const { user, logout } = useAuth();

  return (
    <div className="flex min-h-screen">
      <aside className="fixed inset-y-0 left-0 z-10 hidden w-60 flex-col bg-slate-900 md:flex">
        <div className="flex h-16 items-center gap-2 px-6">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-500 text-lg font-bold text-white">
            D
          </span>
          <span className="text-lg font-semibold tracking-tight text-white">
            DataFlow
          </span>
        </div>
        <nav className="mt-4 flex-1 space-y-1 px-3">
          {navItems
            .filter((item) => !item.adminOnly || user?.role === "admin")
            .map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/"}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                    isActive
                      ? "bg-slate-800 text-white"
                      : "text-slate-400 hover:bg-slate-800/60 hover:text-slate-200"
                  }`
                }
              >
                <span aria-hidden>{item.icon}</span>
                {item.label}
              </NavLink>
            ))}
        </nav>
        <div className="border-t border-slate-800 p-4">
          <p className="truncate text-sm font-medium text-slate-200">
            {user?.full_name}
          </p>
          <p className="truncate text-xs text-slate-500">{user?.email}</p>
          <span className="mt-1 inline-block rounded-full bg-slate-800 px-2 py-0.5 text-[11px] font-medium uppercase tracking-wide text-indigo-300">
            {user?.role}
          </span>
          <button
            onClick={logout}
            className="mt-3 w-full rounded-lg border border-slate-700 px-3 py-1.5 text-xs font-medium text-slate-300 transition-colors hover:bg-slate-800"
          >
            Sign out
          </button>
        </div>
      </aside>

      <div className="flex min-h-screen flex-1 flex-col md:pl-60">
        {/* mobile top bar */}
        <header className="flex h-14 items-center justify-between border-b border-slate-200 bg-white px-4 md:hidden">
          <span className="font-semibold">DataFlow</span>
          <nav className="flex gap-4 text-sm">
            {navItems
              .filter((item) => !item.adminOnly || user?.role === "admin")
              .map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to === "/"}
                  className={({ isActive }) =>
                    isActive ? "font-semibold text-indigo-600" : "text-slate-500"
                  }
                >
                  {item.label}
                </NavLink>
              ))}
          </nav>
        </header>
        <main className="flex-1 px-4 py-6 md:px-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
