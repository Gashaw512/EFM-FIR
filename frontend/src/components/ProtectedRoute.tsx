import { Navigate, Outlet, useLocation } from "react-router-dom";

import { useAuth } from "../lib/auth";
import { ErrorState, LoadingState } from "./ui";
import Unauthorized from "../pages/Unauthorized";

/** Requires a signed-in user; optionally also a specific permission (otherwise renders the 403 page). */
export default function ProtectedRoute({ permission, anyPermissions }: { permission?: string; anyPermissions?: string[] }) {
  const { isAuthenticated, isLoading, loadError, user, can } = useAuth();
  const location = useLocation();

  if (!isAuthenticated) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  if (isLoading) return <LoadingState label="Loading your session" />;
  if (loadError || !user) return <ErrorState message="Your session could not be loaded. Please sign in again." />;
  if (permission && !can(permission)) return <Unauthorized />;
  if (anyPermissions && !anyPermissions.some(can)) return <Unauthorized />;
  return <Outlet />;
}
