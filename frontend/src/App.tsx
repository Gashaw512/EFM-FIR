import { Navigate, Route, Routes } from "react-router-dom";

import Layout from "./components/Layout";
import { NAV_ITEMS } from "./components/navigation";
import ProtectedRoute from "./components/ProtectedRoute";
import { useAuth } from "./lib/auth";
import AdminUsers from "./pages/AdminUsers";
import Dashboard from "./pages/Dashboard";
import Login from "./pages/Login";
import Placeholder from "./pages/Placeholder";
import SystemStatus from "./pages/SystemStatus";
import Unauthorized from "./pages/Unauthorized";

/** Start page: the dashboard for users who can view incidents, otherwise their first accessible module. */
function Home() {
  const { can } = useAuth();
  if (can("incident.view")) return <Dashboard />;
  const first = NAV_ITEMS.find((n) => can(n.permission));
  return first ? <Navigate to={first.path} replace /> : <Unauthorized />;
}

const STUB_ROUTES = NAV_ITEMS.filter((n) => !["/", "/admin"].includes(n.path));

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<ProtectedRoute />}>
        <Route element={<Layout />}>
          <Route index element={<Home />} />
          <Route path="status" element={<SystemStatus />} />
          <Route element={<ProtectedRoute permission="user.manage" />}>
            <Route path="admin" element={<AdminUsers />} />
          </Route>
          {STUB_ROUTES.map((n) => (
            <Route key={n.path} element={<ProtectedRoute permission={n.permission} />}>
              <Route path={`${n.path.slice(1)}/*`} element={<Placeholder />} />
            </Route>
          ))}
          <Route path="*" element={<Placeholder />} />
        </Route>
      </Route>
    </Routes>
  );
}
