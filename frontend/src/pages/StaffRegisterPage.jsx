import React, { useState } from "react";
import { Link } from "react-router-dom";
import { authApi, isOfficialCollegeEmail } from "../api/client";

export default function StaffRegisterPage() {
  const [form, setForm] = useState({
    full_name: "",
    email: "",
    staff_id: "",
    department: "",
    designation: "",
    contact_number: "",
    requested_role_code: "",
    request_reason: "",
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
    if (!form.full_name.trim() || !form.staff_id.trim() || !form.department.trim() || !form.designation.trim()) {
      setError("Full name, Staff ID, Department, and Designation are required.");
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
          <p>Submit institutional details for Main Administrator verification</p>
        </div>

        {error && <div className="alert alert-danger">{error}</div>}

        {submittedUser ? (
          <div className="alert alert-success">
            <strong>Registration Submitted ({submittedUser.user?.staff_id})</strong>
            <p style={{ margin: "8px 0 12px" }}>{submittedUser.detail}</p>
            <Link to="/login" className="btn btn-primary btn-sm">
              Return to CampusConnect Login
            </Link>
          </div>
        ) : (
          <form onSubmit={handleSubmit} noValidate>
            <div className="grid-2" style={{ gap: 12 }}>
              <div className="form-group">
                <label htmlFor="sr-name">Full Name</label>
                <input
                  id="sr-name"
                  className="form-control"
                  value={form.full_name}
                  onChange={(e) => updateField("full_name", e.target.value)}
                  required
                />
              </div>
              <div className="form-group">
                <label htmlFor="sr-id">Staff ID</label>
                <input
                  id="sr-id"
                  className="form-control"
                  placeholder="e.g. KEC-STF-104"
                  value={form.staff_id}
                  onChange={(e) => updateField("staff_id", e.target.value)}
                  required
                />
              </div>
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
                <label htmlFor="sr-desig">Designation</label>
                <input
                  id="sr-desig"
                  className="form-control"
                  placeholder="e.g. Assistant Professor"
                  value={form.designation}
                  onChange={(e) => updateField("designation", e.target.value)}
                  required
                />
              </div>
            </div>

            <div className="grid-2" style={{ gap: 12 }}>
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
              <div className="form-group">
                <label htmlFor="sr-role">Requested Operational Role (Optional)</label>
                <select
                  id="sr-role"
                  className="form-control"
                  value={form.requested_role_code}
                  onChange={(e) => updateField("requested_role_code", e.target.value)}
                >
                  <option value="">General Staff Access Only</option>
                  <option value="LOST_FOUND_OFFICER">Lost &amp; Found Officer</option>
                  <option value="CANTEEN_OPERATOR">Canteen Operator</option>
                  <option value="MINI_CANTEEN_OPERATOR">Mini-Canteen Operator</option>
                  <option value="ROUTE_MANAGER">Route Manager</option>
                </select>
              </div>
            </div>

            <div className="form-group">
              <label htmlFor="sr-reason">Operational Justification (Optional)</label>
              <input
                id="sr-reason"
                className="form-control"
                value={form.request_reason}
                onChange={(e) => updateField("request_reason", e.target.value)}
              />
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
          <Link to="/login">← Common Campus Login</Link>
          <Link to="/activate">Have an Activation Token?</Link>
        </div>
      </div>
    </div>
  );
}
