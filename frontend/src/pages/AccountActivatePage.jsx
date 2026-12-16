import React, { useState } from "react";
import { Link } from "react-router-dom";
import { authApi } from "../api/client";

export default function AccountActivatePage() {
  const [token, setToken] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState("");
  const [doneMessage, setDoneMessage] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    if (!token.trim()) {
      setError("Enter the one-time activation token provided by the administrator.");
      return;
    }
    if (password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }
    if (password !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }
    setSubmitting(true);
    try {
      const res = await authApi.activateAccount({
        token: token.trim(),
        password,
        confirm_password: confirmPassword,
      });
      setDoneMessage(res.detail);
    } catch (err) {
      setError(err.message || "Activation failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-card">
        <div className="brand-header">
          <span className="brand-badge">Kongu Engineering College</span>
          <h1>Activate Staff Account</h1>
          <p>Set your password using your one-time activation token</p>
        </div>

        {error && <div className="alert alert-danger">{error}</div>}
        {doneMessage ? (
          <div className="alert alert-success">
            <p style={{ marginTop: 0 }}>{doneMessage}</p>
            <Link to="/login" className="btn btn-primary btn-sm">
              Proceed to Sign In
            </Link>
          </div>
        ) : (
          <form onSubmit={handleSubmit} noValidate>
            <div className="form-group">
              <label htmlFor="act-token">One-Time Activation Token</label>
              <input
                id="act-token"
                className="form-control"
                value={token}
                onChange={(e) => setToken(e.target.value)}
                required
              />
            </div>
            <div className="form-group">
              <label htmlFor="act-pass">New Password (min 8 characters)</label>
              <input
                id="act-pass"
                type="password"
                className="form-control"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>
            <div className="form-group">
              <label htmlFor="act-confirm">Confirm Password</label>
              <input
                id="act-confirm"
                type="password"
                className="form-control"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                required
              />
            </div>
            <button type="submit" className="btn btn-primary btn-block" disabled={submitting}>
              {submitting ? "Activating..." : "Activate Account"}
            </button>
          </form>
        )}

        <div style={{ marginTop: 18, paddingTop: 14, borderTop: "1px solid var(--border-color)", fontSize: 12.5 }}>
          <Link to="/login">← Back to Login</Link>
        </div>
      </div>
    </div>
  );
}
