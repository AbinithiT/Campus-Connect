import React, { useEffect, useState } from "react";
import { rbacApi } from "../../api/client";

export default function AdminAuditLogsPage() {
  const [logs, setLogs] = useState([]);
  const [moduleFilter, setModuleFilter] = useState("");
  const [actionFilter, setActionFilter] = useState("");
  const [error, setError] = useState("");

  const loadLogs = async (mod = moduleFilter, act = actionFilter) => {
    setError("");
    try {
      const params = {};
      if (mod) params.module = mod;
      if (act) params.action = act;
      const res = await rbacApi.listAuditLogs(params);
      setLogs(res.results || res);
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    loadLogs();
  }, []);

  return (
    <div>
      <div className="page-header">
        <h2>Security &amp; RBAC Audit Logs</h2>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <select
            className="form-control"
            style={{ width: 170 }}
            value={moduleFilter}
            onChange={(e) => {
              setModuleFilter(e.target.value);
              loadLogs(e.target.value, actionFilter);
            }}
          >
            <option value="">All Modules</option>
            <option value="LOST_FOUND">Lost &amp; Found</option>
            <option value="CANTEEN">Canteen</option>
            <option value="ROUTES">Route Management</option>
          </select>
          <input
            className="form-control"
            style={{ width: 190 }}
            placeholder="Filter by action..."
            value={actionFilter}
            onChange={(e) => {
              setActionFilter(e.target.value);
              loadLogs(moduleFilter, e.target.value);
            }}
          />
        </div>
      </div>

      {error && <div className="alert alert-danger">{error}</div>}

      <div className="card">
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Timestamp</th>
                <th>User</th>
                <th>Action</th>
                <th>Module</th>
                <th>Object</th>
                <th>IP</th>
                <th>Metadata</th>
              </tr>
            </thead>
            <tbody>
              {logs.map((l) => (
                <tr key={l.id}>
                  <td>{new Date(l.timestamp).toLocaleString()}</td>
                  <td>{l.user_email}</td>
                  <td>
                    <span className="badge badge-info">{l.action}</span>
                  </td>
                  <td>{l.module_code || "SYSTEM"}</td>
                  <td>
                    {l.object_type} {l.object_id ? `#${l.object_id}` : ""}
                  </td>
                  <td>{l.ip_address || "—"}</td>
                  <td>
                    <code style={{ fontSize: 11.5 }}>{JSON.stringify(l.metadata)}</code>
                  </td>
                </tr>
              ))}
              {logs.length === 0 && (
                <tr>
                  <td colSpan={7}>No matching audit logs found.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
