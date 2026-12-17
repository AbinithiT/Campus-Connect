import React, { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { isOfficialCollegeEmail } from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function CanteenLoginPage() {
  const { user, loginCanteenPortal } = useAuth();
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const activeRoles = user?.active_roles || [];
  if (activeRoles.includes("CANTEEN_OPERATOR")) {
    return <Navigate to="/canteen-admin/dashboard" replace />;
  }
  if (activeRoles.includes("MINI_CANTEEN_OPERATOR")) {
    return <Navigate to="/mini-canteen/dashboard" replace />;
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
      const loggedInUser = await loginCanteenPortal(trimmedEmail, password);
      const targetPath = (loggedInUser.active_roles || []).includes("CANTEEN_OPERATOR")
        ? "/canteen-admin/dashboard"
        : "/mini-canteen/dashboard";
      navigate(targetPath, { replace: true });
    } catch (err) {
      setError(err.message || "Unable to sign in to the Canteen Admin Portal.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-card">
        <div className="brand-header">
          <span className="brand-badge">Kongu Engineering College</span>
          <h1>CampusConnect Canteen Admin Login</h1>
          <p>Authorized Canteen &amp; Mini-Canteen Operator Portal</p>
        </div>

        {error && <div className="alert alert-danger">{error}</div>}

        <form onSubmit={handleSubmit} noValidate>
          <div className="form-group">
            <label htmlFor="canteen-email">Official College Email ID</label>
            <input
              id="canteen-email"
              type="email"
              className="form-control"
              placeholder="e.g. canteen.admin@kongu.edu"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              autoComplete="email"
              required
            />
          </div>

          <div className="form-group">
            <label htmlFor="canteen-password">Password</label>
            <div className="password-wrapper">
              <input
                id="canteen-password"
                type={showPassword ? "text" : "password"}
                className="form-control"
                placeholder="Enter your password"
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
            {submitting ? "Signing In..." : "Sign In to Canteen Portal"}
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
          <span>Requires @kongu.edu / @kongu.ac.in</span>
          <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
            <Link to="/login">← Student Login</Link>
            <Link to="/staff-login">Staff Login</Link>
          </div>
        </div>
      </div>
    </div>
  );
}
