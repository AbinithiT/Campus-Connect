import React, { useState } from "react";
import { Link } from "react-router-dom";
import { authApi, isOfficialCollegeEmail } from "../api/client";

export default function StaffRegisterPage() {
  const [form, setForm] = useState({
    full_name: "",
    email: "",
    department: "",
    contact_number: "",
    password: "",
    confirm_password: "",
  });
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [submittedUser, setSubmittedUser] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  const updateField = (key, val) => setForm((prev) => ({ ...prev, [key]: val }));

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    const email = form.email.trim().toLowerCase();
    if (!form.full_name.trim() || !form.department.trim() || !form.contact_number.trim()) {
      setError("Full name, Department, and Contact Number are required.");
      return;
    }
    if (!isOfficialCollegeEmail(email)) {
      setError("Only official college email IDs (@kongu.edu or @kongu.ac.in) are permitted.");
      return;
    }
    if (form.password.length < 8) {
      setError("Password must be at least 8 characters long.");
      return;
    }
    if (form.password !== form.confirm_password) {
      setError("Passwords do not match.");
      return;
    }

    setSubmitting(true);
    try {
      const res = await authApi.registerStaff({ ...form, email });
      setSubmittedUser(res);
    } catch (err) {
      setError(err.message || "Staff registration failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-card" style={{ maxWidth: 540 }}>
        <div className="brand-header">
          <span className="brand-badge">Kongu Engineering College</span>
          <h1>CampusConnect Staff Registration</h1>
          <p>Submit institutional details for Main Administrator approval before signing in</p>
        </div>

        {error && <div className="alert alert-danger">{error}</div>}

        {submittedUser ? (
          <div className="alert alert-success">
            <strong>Registration Submitted ({submittedUser.user?.email})</strong>
            <p style={{ margin: "8px 0 8px" }}>{submittedUser.detail}</p>
            <p style={{ margin: "0 0 12px", fontSize: 13 }}>
              Status: <strong>PENDING ADMIN APPROVAL</strong>. Once approved at{" "}
              <code>/admin-portal/staff</code>, sign in at the Staff Login page.
            </p>
            <Link to="/staff-login" className="btn btn-primary btn-sm">
              Go to Staff Login
            </Link>
          </div>
        ) : (
          <form onSubmit={handleSubmit} noValidate>
            <div className="form-group">
              <label htmlFor="sr-name">Full Name</label>
              <input
                id="sr-name"
                className="form-control"
                placeholder="Enter your full name"
                value={form.full_name}
                onChange={(e) => updateField("full_name", e.target.value)}
                required
              />
            </div>

            <div className="form-group">
              <label htmlFor="sr-email">Official College Email ID</label>
              <input
                id="sr-email"
                type="email"
                className="form-control"
                placeholder="name@kongu.edu"
                value={form.email}
                onChange={(e) => updateField("email", e.target.value)}
                required
              />
            </div>

            <div className="grid-2" style={{ gap: 12 }}>
              <div className="form-group">
                <label htmlFor="sr-dept">Department</label>
                <input
                  id="sr-dept"
                  className="form-control"
                  placeholder="e.g. MCA / CSE / Transport"
                  value={form.department}
                  onChange={(e) => updateField("department", e.target.value)}
                  required
                />
              </div>
              <div className="form-group">
                <label htmlFor="sr-contact">Contact Number</label>
                <input
                  id="sr-contact"
                  className="form-control"
                  placeholder="10-digit mobile number"
                  value={form.contact_number}
                  onChange={(e) => updateField("contact_number", e.target.value)}
                  required
                />
              </div>
            </div>

            <div className="grid-2" style={{ gap: 12 }}>
              <div className="form-group">
                <label htmlFor="sr-pass">Password</label>
                <div className="password-wrapper">
                  <input
                    id="sr-pass"
                    type={showPassword ? "text" : "password"}
                    className="form-control"
                    value={form.password}
                    onChange={(e) => updateField("password", e.target.value)}
                    required
                  />
                  <button
                    type="button"
                    className="password-toggle"
                    onClick={() => setShowPassword((v) => !v)}
                  >
                    {showPassword ? "Hide" : "Show"}
                  </button>
                </div>
              </div>
              <div className="form-group">
                <label htmlFor="sr-confirm">Confirm Password</label>
                <input
                  id="sr-confirm"
                  type={showPassword ? "text" : "password"}
                  className="form-control"
                  value={form.confirm_password}
                  onChange={(e) => updateField("confirm_password", e.target.value)}
                  required
                />
              </div>
            </div>

            <button type="submit" className="btn btn-primary btn-block" disabled={submitting}>
              {submitting ? "Submitting..." : "Submit Staff Registration"}
            </button>
          </form>
        )}

        <div
          style={{
            marginTop: 18,
            paddingTop: 14,
            borderTop: "1px solid var(--border-color)",
            fontSize: 14,
            display: "flex",
            justifyContent: "space-between",
          }}
        >
          <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
            <Link to="/staff-login">← Staff Login</Link>
            <Link to="/login">Student Login</Link>
          </div>
          <Link to="/activate">Have an Activation Token?</Link>
        </div>
      </div>
    </div>
  );
}
