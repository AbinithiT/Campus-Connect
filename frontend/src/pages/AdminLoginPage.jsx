import React, { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { isOfficialCollegeEmail } from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function AdminLoginPage() {
  const { user, loginAdminPortal } = useAuth();
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const activeRoles = user?.active_roles || [];
  if (activeRoles.includes("MAIN_ADMIN")) {
    return <Navigate to="/admin-portal/dashboard" replace />;
  }

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");

    const trimmedEmail = email.trim().toLowerCase();
    if (!isOfficialCollegeEmail(trimmedEmail)) {
      setError("Please sign in using your official college email ID (@kongu.edu or @kongu.ac.in).");
      return;
    }
    if (!password) {
      setError("Please enter your password.");
      return;
    }

    setSubmitting(true);
    try {
      await loginAdminPortal(trimmedEmail, password);
      navigate("/admin-portal/dashboard", { replace: true });
    } catch (err) {
      setError(err.message || "Unable to sign in to the Main Administrator Console.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-card">
        <div className="brand-header">
          <span className="brand-badge">Kongu Engineering College</span>
          <h1>CampusConnect Admin Login</h1>
          <p>Main Administrator Security, Staff Approvals &amp; RBAC Console</p>
        </div>

        {error && <div className="alert alert-danger">{error}</div>}

        <form onSubmit={handleSubmit} noValidate>
          <div className="form-group">
            <label htmlFor="admin-email">Official Admin Email ID</label>
            <input
              id="admin-email"
              type="email"
              className="form-control"
              placeholder="e.g. admin@kongu.edu"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              autoComplete="email"
              required
            />
          </div>

          <div className="form-group">
            <label htmlFor="admin-password">Password</label>
            <div className="password-wrapper">
              <input
                id="admin-password"
                type={showPassword ? "text" : "password"}
                className="form-control"
                placeholder="Enter administrator password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete="current-password"
                required
              />
              <button
                type="button"
                className="password-toggle"
                onClick={() => setShowPassword((prev) => !prev)}
                aria-label={showPassword ? "Hide password" : "Show password"}
              >
                {showPassword ? "Hide" : "Show"}
              </button>
            </div>
          </div>

          <button type="submit" className="btn btn-primary btn-block" disabled={submitting}>
            {submitting ? "Signing In..." : "Sign In to Admin Dashboard"}
          </button>
        </form>

        <div
          style={{
            marginTop: 20,
            paddingTop: 16,
            borderTop: "1px solid var(--border-color)",
            fontSize: 14,
            color: "var(--text-secondary)",
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            flexWrap: "wrap",
            gap: 8,
          }}
        >
          <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
            <Link to="/login">← Student Login</Link>
            <Link to="/staff-login">Staff Login</Link>
          </div>
          <Link to="/canteen-login">Canteen Admin Login →</Link>
        </div>
      </div>
    </div>
  );
}
