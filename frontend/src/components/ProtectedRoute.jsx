import React from "react";
import { Navigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function ProtectedRoute({ allowedRoles, loginPath = "/login", children }) {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="portal-content">
        <div className="card">Verifying CampusConnect session...</div>
      </div>
    );
  }

  if (!user) {
    return <Navigate to={loginPath} replace />;
  }

  const userRoles = user.active_roles && user.active_roles.length > 0 ? user.active_roles : [user.role];
  if (allowedRoles && !allowedRoles.some((r) => userRoles.includes(r))) {
    return <Navigate to="/unauthorized" replace />;
  }

  return children;
}
