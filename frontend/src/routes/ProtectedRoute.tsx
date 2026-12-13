import { Navigate, Outlet, useLocation } from "react-router-dom";
import { ShieldAlert } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import type { RoleCode } from "../types/auth";

interface ProtectedRouteProps {
  allowedRoles?: RoleCode[];
}

export function ProtectedRoute({ allowedRoles }: ProtectedRouteProps) {
  const { isAuthenticated, isLoading, hasRole } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F7F8F6]">
        <div className="rounded-xl border border-[#E8ECE9] bg-white px-6 py-4 text-sm text-[#858D88] shadow-xs">
          Verifying session...
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  if (allowedRoles && !hasRole(...allowedRoles)) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center p-6">
        <div className="max-w-md rounded-xl border border-[#E8ECE9] bg-white p-6 text-center shadow-xs">
          <div className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-[#F7F8F6] text-[#C5A45B]">
            <ShieldAlert className="h-5 w-5" />
          </div>
          <h2 className="text-base font-semibold text-[#252B28]">Access Restricted</h2>
          <p className="mt-1.5 text-sm text-[#858D88]">
            Your assigned role does not have permission to view this section.
          </p>
        </div>
      </div>
    );
  }

  return <Outlet />;
}
