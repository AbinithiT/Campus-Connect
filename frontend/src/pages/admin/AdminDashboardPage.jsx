import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { rbacApi } from "../../api/client";

export default function AdminDashboardPage() {
  const [users, setUsers] = useState([]);
  const [requests, setRequests] = useState([]);
  const [roles, setRoles] = useState([]);
  const [logs, setLogs] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([
      rbacApi.listUsers(),
      rbacApi.listStaffRequests("PENDING"),
      rbacApi.listRoles(),
      rbacApi.listAuditLogs(),
    ])
      .then(([u, reqs, r, l]) => {
        setUsers(u);
        setRequests(reqs);
        setRoles(r);
        setLogs(l.results || l);
      })
      .catch((err) => setError(err.message));
  }, []);

  const staffUsers = users.filter((u) => u.account_category === "STAFF");
  const studentUsers = users.filter((u) => u.account_category === "STUDENT");
  const suspendedUsers = users.filter((u) => u.account_status === "SUSPENDED");

  return (
    <div>
      <div className="page-header">
        <h2>RBAC &amp; Institutional Governance Overview</h2>
        <Link to="/admin-portal/staff" className="btn btn-primary btn-sm">
          Manage Staff &amp; Approvals →
        </Link>
      </div>

      {error && <div className="alert alert-danger">{error}</div>}

      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-label">Pending Staff Requests</div>
          <div className="kpi-value">{requests.length}</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Staff Accounts</div>
          <div className="kpi-value">{staffUsers.length}</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Student Accounts</div>
          <div className="kpi-value">{studentUsers.length}</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Suspended Accounts</div>
          <div className="kpi-value">{suspendedUsers.length}</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Configured Roles</div>
          <div className="kpi-value">{roles.length}</div>
        </div>
      </div>

      <div className="card">
        <h3 className="card-title">Recent Security &amp; RBAC Audit Events</h3>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Time</th>
                <th>Actor</th>
                <th>Action</th>
                <th>Module</th>
                <th>Target</th>
              </tr>
            </thead>
            <tbody>
              {logs.slice(0, 10).map((log) => (
                <tr key={log.id}>
                  <td>{new Date(log.timestamp).toLocaleString()}</td>
                  <td>{log.user_email}</td>
                  <td>
                    <span className="badge badge-info">{log.action}</span>
                  </td>
                  <td>{log.module_code || "SYSTEM"}</td>
                  <td>
                    {log.object_type} #{log.object_id}
                  </td>
                </tr>
              ))}
              {logs.length === 0 && (
                <tr>
                  <td colSpan={5}>No audit events recorded yet.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
