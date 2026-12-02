import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";

import Layout from "./components/Layout";
import { NAV_ITEMS, resolveNavPath } from "./components/navigation";
import ProtectedRoute from "./components/ProtectedRoute";
import { useAuth } from "./lib/auth";
import { LoadingState } from "./components/ui";
import Unauthorized from "./pages/Unauthorized";
const AdminUsers = lazy(() => import("./pages/AdminUsers"));
const Dashboard = lazy(() => import("./pages/Dashboard"));
const IncidentDetails = lazy(() => import("./pages/IncidentDetails"));
const IncidentRegistry = lazy(() => import("./pages/IncidentRegistry"));
const Login = lazy(() => import("./pages/Login"));
const RegisterIncident = lazy(() => import("./pages/RegisterIncident"));
const Reports = lazy(() => import("./pages/Reports"));
const ReferenceData = lazy(() => import("./pages/ReferenceData"));
const AuditTrail = lazy(() => import("./pages/AuditTrail"));
const EntityRegistry = lazy(() => import("./pages/EntityRegistry"));
const VictimRegistry = lazy(() => import("./pages/VictimRegistry"));
const IndicatorSearch = lazy(() => import("./pages/IndicatorSearch"));
const HistoricalIntelligence = lazy(() => import("./pages/HistoricalIntelligence"));
const SystemStatus = lazy(() => import("./pages/SystemStatus"));
const EfmIntelligence = lazy(() => import("./pages/EfmIntelligence"));
const AiGovernance = lazy(() => import("./pages/AiGovernance"));
const Notifications = lazy(() => import("./pages/Notifications"));
const CoordinationWorkspace = lazy(() => import("./pages/CoordinationWorkspace"));

/** Start page: the dashboard for users who can view incidents, otherwise their first accessible module. */
function Home() {
  const { can } = useAuth();
  if (can("incident.view") || can("incident.oversight.view")) return <Dashboard />;
  const first = NAV_ITEMS.find((n) => n.permission ? can(n.permission) : n.anyPermissions ? n.anyPermissions.some(can) : true);
  return first ? <Navigate to={resolveNavPath(first, can)} replace /> : <Unauthorized />;
}

export default function App() {
  return (
    <Suspense fallback={<LoadingState label="Loading page" />}><Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<ProtectedRoute />}>
        <Route element={<Layout />}>
          <Route index element={<Home />} />
          <Route element={<ProtectedRoute permission="system.health.manage" />}>
            <Route path="status" element={<SystemStatus />} />
            <Route path="notifications" element={<Notifications />} />
            <Route path="ai-governance" element={<AiGovernance />} />
          </Route>
          <Route element={<ProtectedRoute anyPermissions={["incident.view", "incident.oversight.view", "entity.view", "victim.view", "victim.search", "indicator.search"]} />}>
            <Route path="intelligence" element={<HistoricalIntelligence />} />
          </Route>
            <Route element={<ProtectedRoute anyPermissions={["incident.view", "incident.oversight.view", "report.view", "coordination.request.view"]} />}>
            <Route path="efm-intelligence" element={<EfmIntelligence />} />
          </Route>
          <Route element={<ProtectedRoute anyPermissions={["incident.view", "incident.oversight.view", "report.view"]} />}>
            <Route path="efm-intelligence/demo" element={<EfmIntelligence demonstrationOnly />} />
          </Route>
          <Route element={<ProtectedRoute permission="entity.view" />}>
            <Route path="entities" element={<EntityRegistry />} />
            <Route path="entities/:entityId" element={<EntityRegistry />} />
          </Route>
          <Route element={<ProtectedRoute anyPermissions={["victim.view", "victim.search"]} />}>
            <Route path="victims" element={<VictimRegistry />} />
            <Route path="victims/:victimId" element={<VictimRegistry />} />
          </Route>
          <Route element={<ProtectedRoute permission="indicator.search" />}>
            <Route path="indicators" element={<IndicatorSearch />} />
            <Route path="indicators/:indicatorId" element={<IndicatorSearch />} />
          </Route>
          <Route path="incidents" element={<ProtectedRoute anyPermissions={["incident.view", "incident.oversight.view"]} />}>
            <Route index element={<IncidentRegistry />} />
            <Route path="new" element={<ProtectedRoute permission="incident.create" />}>
              <Route index element={<RegisterIncident />} />
            </Route>
            <Route path=":incidentId" element={<IncidentDetails />} />
          </Route>
          <Route element={<ProtectedRoute permission="user.manage" />}>
            <Route path="admin" element={<AdminUsers />} />
          </Route>
          <Route element={<ProtectedRoute permission="report.view" />}>
            <Route path="reports" element={<Reports />} />
          </Route>
          <Route element={<ProtectedRoute anyPermissions={["reference.manage", "department.manage", "department.membership.manage"]} />}>
            <Route path="references" element={<ReferenceData />} />
            <Route path="organization" element={<Navigate to="/references?section=departments" replace />} />
          </Route>
          <Route element={<ProtectedRoute permission="coordination.request.view" />}>
            <Route path="coordination" element={<CoordinationWorkspace />} />
          </Route>
          <Route element={<ProtectedRoute permission="audit.view" />}>
            <Route path="audit" element={<AuditTrail />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Route>
    </Routes></Suspense>
  );
}
