import React, { useEffect, useState } from "react";
import { rbacApi } from "../../api/client";
import StatusBadge from "../../components/StatusBadge";

const OPERATIONAL_ROLES = [
  "LOST_FOUND_OFFICER",
  "CANTEEN_OPERATOR",
  "MINI_CANTEEN_OPERATOR",
  "ROUTE_MANAGER",
];

export default function AdminStaffManagementPage() {
  const [users, setUsers] = useState([]);
  const [requests, setRequests] = useState([]);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [issuedTokenInfo, setIssuedTokenInfo] = useState(null);

  const [createForm, setCreateForm] = useState({
    full_name: "",
    email: "",
    staff_id: "",
    department: "",
    designation: "",
    contact_number: "",
    role_codes: [],
    canteen_location_code: "",
    expires_at: "",
  });

  const [assignRoleByUser, setAssignRoleByUser] = useState({});
  const [assignExpiryByUser, setAssignExpiryByUser] = useState({});
  const [assignLocationByUser, setAssignLocationByUser] = useState({});

  const loadAll = async () => {
    setError("");
    try {
      const [usersData, reqData] = await Promise.all([
        rbacApi.listUsers(),
        rbacApi.listStaffRequests(),
      ]);
      setUsers(usersData);
      setRequests(reqData);
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const toggleCreateRole = (code) => {
    setCreateForm((prev) => ({
      ...prev,
      role_codes: prev.role_codes.includes(code)
        ? prev.role_codes.filter((c) => c !== code)
        : [...prev.role_codes, code],
    }));
  };

  const handleCreateStaff = async (e) => {
    e.preventDefault();
    setError("");
    setMessage("");
    setIssuedTokenInfo(null);
    try {
      const payload = {
        ...createForm,
        email: createForm.email.trim().toLowerCase(),
        expires_at: createForm.expires_at ? new Date(createForm.expires_at).toISOString() : null,
      };
      const res = await rbacApi.createStaff(payload);
      setIssuedTokenInfo({
        email: res.user.email,
        token: res.activation_token,
      });
      setCreateForm({
        full_name: "",
        email: "",
        staff_id: "",
        department: "",
        designation: "",
        contact_number: "",
        role_codes: [],
        canteen_location_code: "",
        expires_at: "",
      });
      setMessage(`Staff account created for ${res.user.email}.`);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleReviewRequest = async (reqId, decision, assignRequestedRole = false) => {
    setError("");
    setMessage("");
    try {
      await rbacApi.reviewStaffRequest(reqId, {
        decision,
        assign_requested_role: assignRequestedRole,
        admin_remarks: decision === "APPROVE" ? "Verified by Main Administrator" : "Rejected",
      });
      setMessage(`Request #${reqId} ${decision.toLowerCase()}d.`);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleAssignRole = async (userId) => {
    const roleCode = assignRoleByUser[userId] || "LOST_FOUND_OFFICER";
    const expiryVal = assignExpiryByUser[userId];
    const locVal = assignLocationByUser[userId] || "";
    setError("");
    setMessage("");
    try {
      await rbacApi.assignRoles(userId, {
        role_codes: [roleCode],
        expires_at: expiryVal ? new Date(expiryVal).toISOString() : null,
        canteen_location_code: locVal,
      });
      setMessage(`Assigned ${roleCode} role.`);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleRevokeRole = async (userId, roleCode) => {
    setError("");
    setMessage("");
    try {
      await rbacApi.revokeRole(userId, roleCode);
      setMessage(`Revoked ${roleCode} role immediately.`);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleStatusChange = async (userId, statusVal) => {
    setError("");
    setMessage("");
    try {
      await rbacApi.updateUserStatus(userId, statusVal);
      setMessage(`Updated user account status to ${statusVal}.`);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleReissueToken = async (userObj) => {
    setError("");
    try {
      const res = await rbacApi.issueActivationToken(userObj.id);
      setIssuedTokenInfo({ email: userObj.email, token: res.activation_token });
    } catch (err) {
      setError(err.message);
    }
  };

  const pendingRequests = requests.filter((r) => r.status === "PENDING");

  return (
    <div>
      <div className="page-header">
        <h2>Staff Registration Approvals &amp; Multi-Role RBAC</h2>
      </div>

      {error && <div className="alert alert-danger">{error}</div>}
      {message && <div className="alert alert-success">{message}</div>}

      {issuedTokenInfo && (
        <div className="alert alert-info">
          <strong>Secure One-Time Activation Token for {issuedTokenInfo.email}:</strong>
          <div style={{ marginTop: 6 }}>
            <code>{issuedTokenInfo.token}</code>
          </div>
          <div style={{ fontSize: 12, marginTop: 4 }}>
            Share securely with the staff member to set their own password at <code>/activate</code>{" "}
            (valid 24 hours; never stored in plaintext).
          </div>
        </div>
      )}

      <div className="card">
        <h3 className="card-title">Pending Staff Registrations &amp; Role Access Requests ({pendingRequests.length})</h3>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Staff Details</th>
                <th>Type</th>
                <th>Requested Role</th>
                <th>Reason</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {pendingRequests.map((req) => (
                <tr key={req.id}>
                  <td>
                    <strong>{req.user_full_name}</strong>
                    {req.user_staff_id ? ` (${req.user_staff_id})` : ""}
                    <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>
                      {req.user_email} • {req.user_department}
                      {req.user_designation ? ` (${req.user_designation})` : ""}
                    </div>
                  </td>
                  <td>{req.request_type.replaceAll("_", " ")}</td>
                  <td>{req.requested_role_code || "General Staff Only"}</td>
                  <td>{req.request_reason || "—"}</td>
                  <td>
                    <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                      <button
                        type="button"
                        className="btn btn-success btn-sm"
                        onClick={() => handleReviewRequest(req.id, "APPROVE", false)}
                      >
                        Approve Account
                      </button>
                      {req.requested_role_code && (
                        <button
                          type="button"
                          className="btn btn-primary btn-sm"
                          onClick={() => handleReviewRequest(req.id, "APPROVE", true)}
                        >
                          Approve + Grant Role
                        </button>
                      )}
                      <button
                        type="button"
                        className="btn btn-danger btn-sm"
                        onClick={() => handleReviewRequest(req.id, "REJECT", false)}
                      >
                        Reject
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
              {pendingRequests.length === 0 && (
                <tr>
                  <td colSpan={5}>No pending staff approvals.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card">
        <h3 className="card-title">Create Staff Account (Secure Token Activation)</h3>
        <form onSubmit={handleCreateStaff}>
          <div className="grid-2" style={{ gap: 12 }}>
            <div className="form-group">
              <label>Full Name</label>
              <input
                className="form-control"
                value={createForm.full_name}
                onChange={(e) => setCreateForm({ ...createForm, full_name: e.target.value })}
                required
              />
            </div>
            <div className="form-group">
              <label>Official College Email (@kongu.edu)</label>
              <input
                type="email"
                className="form-control"
                value={createForm.email}
                onChange={(e) => setCreateForm({ ...createForm, email: e.target.value })}
                required
              />
            </div>
            <div className="form-group">
              <label>Staff ID</label>
              <input
                className="form-control"
                value={createForm.staff_id}
                onChange={(e) => setCreateForm({ ...createForm, staff_id: e.target.value })}
                required
              />
            </div>
            <div className="form-group">
              <label>Department</label>
              <input
                className="form-control"
                value={createForm.department}
                onChange={(e) => setCreateForm({ ...createForm, department: e.target.value })}
                required
              />
            </div>
            <div className="form-group">
              <label>Designation</label>
              <input
                className="form-control"
                value={createForm.designation}
                onChange={(e) => setCreateForm({ ...createForm, designation: e.target.value })}
                required
              />
            </div>
            <div className="form-group">
              <label>Optional Role Expiry</label>
              <input
                type="datetime-local"
                className="form-control"
                value={createForm.expires_at}
                onChange={(e) => setCreateForm({ ...createForm, expires_at: e.target.value })}
              />
            </div>
          </div>

          <div className="form-group">
            <label>Assign Operational Module Roles (Multi-Role Supported)</label>
            <div style={{ display: "flex", gap: 14, flexWrap: "wrap" }}>
              {OPERATIONAL_ROLES.map((rc) => (
                <label key={rc} style={{ display: "flex", alignItems: "center", gap: 6, fontWeight: 500 }}>
                  <input
                    type="checkbox"
                    checked={createForm.role_codes.includes(rc)}
                    onChange={() => toggleCreateRole(rc)}
                  />
                  {rc}
                </label>
              ))}
            </div>
          </div>

          {createForm.role_codes.includes("MINI_CANTEEN_OPERATOR") && (
            <div className="form-group" style={{ maxWidth: 280 }}>
              <label>Mini-Canteen Location Assignment</label>
              <select
                className="form-control"
                value={createForm.canteen_location_code}
                onChange={(e) =>
                  setCreateForm({ ...createForm, canteen_location_code: e.target.value })
                }
                required
              >
                <option value="">Select Mini-Canteen</option>
                <option value="MCA">MCA Mini-Canteen</option>
                <option value="SNH">SNH Mini-Canteen</option>
              </select>
            </div>
          )}

          <button type="submit" className="btn btn-primary btn-sm">
            Create Staff Account &amp; Generate Activation Token
          </button>
        </form>
      </div>

      <div className="card">
        <h3 className="card-title">Campus Users &amp; Active Role Assignments</h3>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>User</th>
                <th>Category &amp; Status</th>
                <th>Active Roles</th>
                <th>Assign Operational Role</th>
                <th>Account Controls</th>
              </tr>
            </thead>
            <tbody>
              {users.map((u) => (
                <tr key={u.id}>
                  <td>
                    <strong>{u.full_name || u.username}</strong>
                    <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>
                      {u.email} {u.staff_id ? `• ${u.staff_id}` : ""}
                    </div>
                  </td>
                  <td>
                    <div>{u.account_category}</div>
                    <StatusBadge status={u.account_status === "ACTIVE" ? "APPROVED" : "CANCELLED"} />
                    <span style={{ fontSize: 11.5, marginLeft: 4 }}>{u.account_status}</span>
                  </td>
                  <td>
                    <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                      {u.active_roles.map((rc) => (
                        <span key={rc} className="badge badge-info">
                          {rc}
                          {OPERATIONAL_ROLES.includes(rc) && (
                            <button
                              type="button"
                              onClick={() => handleRevokeRole(u.id, rc)}
                              style={{
                                border: "none",
                                background: "transparent",
                                color: "var(--danger)",
                                fontWeight: 700,
                                marginLeft: 4,
                                cursor: "pointer",
                              }}
                              title="Revoke role immediately"
                            >
                              ×
                            </button>
                          )}
                        </span>
                      ))}
                    </div>
                  </td>
                  <td>
                    {u.account_category === "STAFF" && u.account_status === "ACTIVE" ? (
                      <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                        <div style={{ display: "flex", gap: 6 }}>
                          <select
                            className="form-control"
                            style={{ padding: "4px 6px", fontSize: 12 }}
                            value={assignRoleByUser[u.id] || "LOST_FOUND_OFFICER"}
                            onChange={(e) =>
                              setAssignRoleByUser({ ...assignRoleByUser, [u.id]: e.target.value })
                            }
                          >
                            {OPERATIONAL_ROLES.map((rc) => (
                              <option key={rc} value={rc}>
                                {rc}
                              </option>
                            ))}
                          </select>
                          <button
                            type="button"
                            className="btn btn-primary btn-sm"
                            onClick={() => handleAssignRole(u.id)}
                          >
                            Grant
                          </button>
                        </div>
                        {(assignRoleByUser[u.id] || "") === "MINI_CANTEEN_OPERATOR" && (
                          <select
                            className="form-control"
                            style={{ padding: "4px 6px", fontSize: 12 }}
                            value={assignLocationByUser[u.id] || ""}
                            onChange={(e) =>
                              setAssignLocationByUser({
                                ...assignLocationByUser,
                                [u.id]: e.target.value,
                              })
                            }
                          >
                            <option value="">Select Mini-Canteen</option>
                            <option value="MCA">MCA</option>
                            <option value="SNH">SNH</option>
                          </select>
                        )}
                        <input
                          type="datetime-local"
                          className="form-control"
                          style={{ padding: "3px 6px", fontSize: 11.5 }}
                          value={assignExpiryByUser[u.id] || ""}
                          onChange={(e) =>
                            setAssignExpiryByUser({ ...assignExpiryByUser, [u.id]: e.target.value })
                          }
                        />
                      </div>
                    ) : (
                      <span style={{ fontSize: 12, color: "var(--text-muted)" }}>—</span>
                    )}
                  </td>
                  <td>
                    {u.account_category !== "ADMINISTRATOR" && (
                      <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                        {u.account_status === "ACTIVE" ? (
                          <button
                            type="button"
                            className="btn btn-danger btn-sm"
                            onClick={() => handleStatusChange(u.id, "SUSPENDED")}
                          >
                            Suspend
                          </button>
                        ) : (
                          <button
                            type="button"
                            className="btn btn-success btn-sm"
                            onClick={() => handleStatusChange(u.id, "ACTIVE")}
                          >
                            Activate
                          </button>
                        )}
                        {u.account_category === "STAFF" && (
                          <button
                            type="button"
                            className="btn btn-secondary btn-sm"
                            onClick={() => handleReissueToken(u)}
                          >
                            Activation Token
                          </button>
                        )}
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
