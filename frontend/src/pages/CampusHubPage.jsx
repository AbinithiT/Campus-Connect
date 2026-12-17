import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { canteenApi, lostFoundApi, rbacApi, routesApi } from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function CampusHubPage() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const activeRoles = user?.active_roles || [];
  const isMainAdmin = activeRoles.includes("MAIN_ADMIN");
  const isStaff = user?.account_category === "STAFF";
  const isCanteenOnly =
    (activeRoles.includes("CANTEEN_OPERATOR") || activeRoles.includes("MINI_CANTEEN_OPERATOR")) &&
    !activeRoles.includes("LOST_FOUND_OFFICER") &&
    !activeRoles.includes("ROUTE_MANAGER") &&
    !isMainAdmin;

  const [requests, setRequests] = useState([]);
  const [reqRole, setReqRole] = useState("LOST_FOUND_OFFICER");
  const [reqReason, setReqReason] = useState("");
  const [reqMsg, setReqMsg] = useState("");
  const [reqErr, setReqErr] = useState("");

  const [quickRoomQuery, setQuickRoomQuery] = useState("");
  const [locations, setLocations] = useState([]);
  const [recentLf, setRecentLf] = useState([]);
  const [samplePlaces, setSamplePlaces] = useState([]);

  useEffect(() => {
    if (isStaff && !isMainAdmin) {
      rbacApi.listStaffRequests().then(setRequests).catch(() => {});
    }
    canteenApi.listLocations().then(setLocations).catch(() => {});
    if (!isCanteenOnly) {
      lostFoundApi
        .listItems()
        .then((res) => setRecentLf((res.results || res).slice(0, 3)))
        .catch(() => {});
      routesApi
        .listPlaces()
        .then((res) => setSamplePlaces((res.results || res).slice(0, 4)))
        .catch(() => {});
    }
  }, [isStaff, isMainAdmin, isCanteenOnly]);

  const handleLogout = async () => {
    await logout();
    navigate(isMainAdmin ? "/admin-login" : isStaff ? "/staff-login" : "/login", { replace: true });
  };

  const handleRoleRequest = async (e) => {
    e.preventDefault();
    setReqMsg("");
    setReqErr("");
    try {
      await rbacApi.submitStaffRequest({
        requested_role_code: reqRole,
        request_reason: reqReason,
      });
      setReqReason("");
      setReqMsg("Role access request submitted to Main Administrator.");
      const updated = await rbacApi.listStaffRequests();
      setRequests(updated);
    } catch (err) {
      setReqErr(err.message);
    }
  };

  const handleQuickNavigate = (e) => {
    e.preventDefault();
    navigate(`/routes${quickRoomQuery.trim() ? `?search=${encodeURIComponent(quickRoomQuery.trim())}` : ""}`);
  };

  const canUseLostFound =
    isMainAdmin ||
    activeRoles.includes("LOST_FOUND_OFFICER") ||
    (!isCanteenOnly && (activeRoles.includes("STUDENT") || activeRoles.includes("GENERAL_STAFF")));

  const canUseRoutes =
    isMainAdmin ||
    activeRoles.includes("ROUTE_MANAGER") ||
    (!isCanteenOnly && (activeRoles.includes("STUDENT") || activeRoles.includes("GENERAL_STAFF")));

  const canOrderCanteen =
    activeRoles.includes("STUDENT") || activeRoles.includes("GENERAL_STAFF");

  const hasCanteenOps = activeRoles.includes("CANTEEN_OPERATOR");
  const hasMiniCanteenOps = activeRoles.includes("MINI_CANTEEN_OPERATOR");

  return (
    <div style={{ minHeight: "100vh", display: "flex", flexDirection: "column" }}>
      <header className="student-header">
        <div>
          <strong>CampusConnect • Kongu Engineering College</strong>
          <div style={{ fontSize: 13.5, color: "#cbd5e1" }}>
            Centralized Campus Workspace
          </div>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 14, flexWrap: "wrap" }}>
          <div style={{ textAlign: "right", fontSize: 14 }}>
            <div style={{ fontWeight: 600 }}>{user?.full_name || user?.username}</div>
            <div style={{ fontSize: 13, color: "#cbd5e1" }}>
              {user?.email} • {activeRoles.join(", ")}
            </div>
          </div>
          <button type="button" className="btn btn-secondary btn-sm" onClick={handleLogout}>
            Sign Out
          </button>
        </div>
      </header>

      <main className="portal-content" style={{ flex: 1 }}>
        <div className="workspace-hero">
          <div style={{ maxWidth: 620 }}>
            <h2>Welcome, {user?.full_name || user?.username}</h2>
            <p style={{ margin: 0, color: "#e0e7ff", fontSize: "1rem" }}>
              Access Kongu Engineering College Lost &amp; Found, Canteen Ordering, and Campus Map &amp;
              Classroom Navigation from one unified workspace.
            </p>
          </div>
          <div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center" }}>
            {canUseRoutes && (
              <form onSubmit={handleQuickNavigate} style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                <input
                  className="form-control"
                  style={{ width: 250, background: "#fff" }}
                  placeholder="Find classroom, lab, block..."
                  value={quickRoomQuery}
                  onChange={(e) => setQuickRoomQuery(e.target.value)}
                />
                <button type="submit" className="btn btn-secondary">
                  Find Way →
                </button>
              </form>
            )}
            {isMainAdmin && (
              <Link to="/admin-portal/dashboard" className="btn btn-secondary">
                Admin Console →
              </Link>
            )}
          </div>
        </div>

        <div className="modules-grid-3">
          {canUseLostFound && (
            <div className="card" style={{ marginBottom: 0, display: "flex", flexDirection: "column" }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 10, marginBottom: 10 }}>
                <strong style={{ fontSize: "1.18rem" }}>1. Lost &amp; Found</strong>
                <span className="badge badge-info">
                  {activeRoles.includes("LOST_FOUND_OFFICER") ? "Officer Access" : "Campus Access"}
                </span>
              </div>
              <p style={{ fontSize: "0.96rem", color: "var(--text-secondary)", flex: 1, marginTop: 0 }}>
                Report lost or found items with photo attachments, submit ownership claims, and verify handovers.
              </p>
              <Link to="/lost-found" className="btn btn-primary btn-block">
                Open Lost &amp; Found →
              </Link>
            </div>
          )}

          {(canOrderCanteen || hasCanteenOps || hasMiniCanteenOps) && (
            <div className="card" style={{ marginBottom: 0, display: "flex", flexDirection: "column" }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 10, marginBottom: 10 }}>
                <strong style={{ fontSize: "1.18rem" }}>2. Canteen &amp; Payments</strong>
                <span className="badge badge-success">
                  {hasCanteenOps || hasMiniCanteenOps ? "Operator Portal" : "Ordering Open"}
                </span>
              </div>
              <p style={{ fontSize: "0.96rem", color: "var(--text-secondary)", flex: 1, marginTop: 0 }}>
                Order meals for Main Canteen, MCA Mini-Canteen, and SNH Mini-Canteen (11:30 AM cutoff) with Collection PINs.
              </p>
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                {canOrderCanteen && (
                  <Link to="/canteen" className="btn btn-primary" style={{ flex: 1 }}>
                    Order Food →
                  </Link>
                )}
                {hasCanteenOps && (
                  <Link to="/canteen-admin/dashboard" className="btn btn-secondary" style={{ flex: 1 }}>
                    Canteen Admin
                  </Link>
                )}
                {hasMiniCanteenOps && (
                  <Link to="/mini-canteen/dashboard" className="btn btn-secondary" style={{ flex: 1 }}>
                    Mini-Canteen
                  </Link>
                )}
              </div>
            </div>
          )}

          {canUseRoutes && (
            <div className="card" style={{ marginBottom: 0, display: "flex", flexDirection: "column" }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 10, marginBottom: 10 }}>
                <strong style={{ fontSize: "1.18rem" }}>3. Campus Map &amp; Classroom Nav</strong>
                <span className="badge badge-info">
                  {activeRoles.includes("ROUTE_MANAGER") ? "Manager Access" : "Indoor & Campus"}
                </span>
              </div>
              <p style={{ fontSize: "0.96rem", color: "var(--text-secondary)", flex: 1, marginTop: 0 }}>
                Interactive KEC campus map with step-by-step directions to blocks, floors, labs, canteens, and classrooms.
              </p>
              <Link to="/routes" className="btn btn-primary btn-block">
                Open Campus Map →
              </Link>
            </div>
          )}
        </div>

        {!isCanteenOnly && (
          <div className="modules-grid-3">
            <div className="card" style={{ marginBottom: 0 }}>
              <h3 className="card-title">Recent Lost &amp; Found</h3>
              {recentLf.length === 0 ? (
                <p style={{ color: "var(--text-secondary)", margin: 0 }}>No active Lost &amp; Found reports.</p>
              ) : (
                <ul style={{ margin: 0, paddingLeft: 18, display: "flex", flexDirection: "column", gap: 8 }}>
                  {recentLf.map((it) => (
                    <li key={it.id}>
                      <strong>[{it.item_type}]</strong> {it.title} — {it.location_detail}
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="card" style={{ marginBottom: 0 }}>
              <h3 className="card-title">Canteen Collection Points</h3>
              <ul style={{ margin: 0, paddingLeft: 18, display: "flex", flexDirection: "column", gap: 8 }}>
                {locations.map((loc) => (
                  <li key={loc.id}>
                    <strong>{loc.name}:</strong>{" "}
                    {loc.order_cutoff_time
                      ? loc.is_past_cutoff
                        ? "Cutoff passed (11:30 AM IST)"
                        : "Open until 11:30 AM IST"
                      : "Open (No 11:30 AM cutoff)"}
                  </li>
                ))}
              </ul>
            </div>

            <div className="card" style={{ marginBottom: 0 }}>
              <h3 className="card-title">Popular Campus Destinations</h3>
              <ul style={{ margin: 0, paddingLeft: 18, display: "flex", flexDirection: "column", gap: 8 }}>
                {samplePlaces.map((pl) => (
                  <li key={pl.id}>
                    <Link to={`/routes?to=${pl.id}`}>
                      {pl.name} ({pl.floor})
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        )}

        {isStaff && !isMainAdmin && (
          <div className="grid-2" style={{ marginTop: 24 }}>
            <div className="card">
              <h3 className="card-title">Request Operational Role Access</h3>
              {reqErr && <div className="alert alert-danger">{reqErr}</div>}
              {reqMsg && <div className="alert alert-success">{reqMsg}</div>}
              <form onSubmit={handleRoleRequest}>
                <div className="form-group">
                  <label htmlFor="req-role">Operational Role</label>
                  <select
                    id="req-role"
                    className="form-control"
                    value={reqRole}
                    onChange={(e) => setReqRole(e.target.value)}
                  >
                    <option value="LOST_FOUND_OFFICER">Lost &amp; Found Officer</option>
                    <option value="CANTEEN_OPERATOR">Canteen Operator</option>
                    <option value="MINI_CANTEEN_OPERATOR">Mini-Canteen Operator</option>
                    <option value="ROUTE_MANAGER">Route / Campus Map Manager</option>
                  </select>
                </div>
                <div className="form-group">
                  <label htmlFor="req-reason">Reason</label>
                  <input
                    id="req-reason"
                    className="form-control"
                    value={reqReason}
                    onChange={(e) => setReqReason(e.target.value)}
                    placeholder="Department responsibility or duty justification"
                    required
                  />
                </div>
                <button type="submit" className="btn btn-primary btn-sm">
                  Submit Role Request
                </button>
              </form>
            </div>

            <div className="card">
              <h3 className="card-title">My Role Access Requests</h3>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Role</th>
                      <th>Status</th>
                      <th>Remarks</th>
                    </tr>
                  </thead>
                  <tbody>
                    {requests.map((r) => (
                      <tr key={r.id}>
                        <td>{r.requested_role_code || "ACCOUNT"}</td>
                        <td>
                          <span className="badge">{r.status}</span>
                        </td>
                        <td>{r.admin_remarks || "—"}</td>
                      </tr>
                    ))}
                    {requests.length === 0 && (
                      <tr>
                        <td colSpan={3}>No role requests submitted.</td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
