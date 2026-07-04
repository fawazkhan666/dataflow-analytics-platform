import { Navigate, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import { useAuth } from "./lib/auth";
import AuditPage from "./pages/AuditPage";
import DashboardPage from "./pages/DashboardPage";
import DataQualityPage from "./pages/DataQualityPage";
import DatasetDetailPage from "./pages/DatasetDetailPage";
import DatasetsPage from "./pages/DatasetsPage";
import InsightsPage from "./pages/InsightsPage";
import LineagePage from "./pages/LineagePage";
import LoginPage from "./pages/LoginPage";
import LogsPage from "./pages/LogsPage";
import MonitoringPage from "./pages/MonitoringPage";
import PipelineRunsPage from "./pages/PipelineRunsPage";
import UsersPage from "./pages/UsersPage";
import WarehousePage from "./pages/WarehousePage";

export default function App() {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="flex h-screen items-center justify-center text-slate-400">
        Loading…
      </div>
    );
  }

  if (!user) {
    return (
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    );
  }

  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<DashboardPage />} />
        <Route path="/datasets" element={<DatasetsPage />} />
        <Route path="/datasets/:id" element={<DatasetDetailPage />} />
        <Route path="/runs" element={<PipelineRunsPage />} />
        <Route path="/quality" element={<DataQualityPage />} />
        <Route path="/warehouse" element={<WarehousePage />} />
        <Route path="/lineage" element={<LineagePage />} />
        <Route path="/logs" element={<LogsPage />} />
        <Route path="/monitoring" element={<MonitoringPage />} />
        <Route path="/insights" element={<InsightsPage />} />
        {user.role === "admin" && <Route path="/audit" element={<AuditPage />} />}
        {user.role === "admin" && <Route path="/users" element={<UsersPage />} />}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
