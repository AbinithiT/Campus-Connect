import React, { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { isOfficialCollegeEmail } from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function StudentLoginPage() {
  const { user, loginStudentPortal } = useAuth();
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  if (user && user.account_category === "STUDENT") {
    return <Navigate to={user.portal_redirect || "/workspace"} replace />;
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
      const loggedIn = await loginStudentPortal(trimmedEmail, password);
      navigate(loggedIn.portal_redirect || "/workspace", { replace: true });
    } catch (err) {
      setError(
        err.status === 401
          ? "Invalid student email ID or password. First-time students must Sign Up first."
          : err.message || "Unable to sign in as Student."
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-card">
        <div className="brand-header">
          <span className="brand-badge">Kongu Engineering College</span>
          <h1>CampusConnect Student Login</h1>
          <p>Student Portal • Official College Email Required</p>
        </div>

        {error && <div className="alert alert-danger">{error}</div>}

        <form onSubmit={handleSubmit} noValidate>
          <div className="form-group">
            <label htmlFor="campus-email">Official Student Email ID</label>
            <input
              id="campus-email"
              type="email"
              className="form-control"
              placeholder="e.g. student1@kongu.edu"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              autoComplete="email"
              required
            />
          </div>

          <div className="form-group">
            <label htmlFor="campus-password">Password</label>
            <div className="password-wrapper">
              <input
                id="campus-password"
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
              >
                {showPassword ? "Hide" : "Show"}
              </button>
            </div>
          </div>

          <button type="submit" className="btn btn-primary btn-block" disabled={submitting}>
            {submitting ? "Signing In..." : "Sign In as Student"}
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
            <Link to="/signup">Student Sign Up</Link>
            <Link to="/staff-login">Staff Login →</Link>
            <Link to="/staff-register">Staff Registration</Link>
          </div>
          <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
            <Link to="/admin-login">Admin Login →</Link>
            <Link to="/canteen-login">Canteen Admin Login →</Link>
          </div>
        </div>
      </div>
    </div>
  );
}
