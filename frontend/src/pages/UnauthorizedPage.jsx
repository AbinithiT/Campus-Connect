import React from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function UnauthorizedPage() {
  const { user, logout } = useAuth();

  return (
    <div className="auth-page">
      <div className="auth-card" style={{ textAlign: "center" }}>
        <span className="badge badge-danger" style={{ marginBottom: 12 }}>
          403 • Access Restricted
        </span>
        <h2 style={{ margin: "0 0 8px" }}>Unauthorized Access</h2>
        <p style={{ color: "var(--text-secondary)", fontSize: 14, marginBottom: 20 }}>
          Your current account ({user?.role_display || "Guest"}) is not authorized to view this
          CampusConnect portal section.
        </p>
        <div style={{ display: "flex", gap: 10, justifyContent: "center", flexWrap: "wrap" }}>
          <Link className="btn btn-primary" to={user?.portal_redirect || "/login"}>
            Go to Authorized Home
          </Link>
          {user && (
            <button type="button" className="btn btn-secondary" onClick={logout}>
              Sign Out
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
