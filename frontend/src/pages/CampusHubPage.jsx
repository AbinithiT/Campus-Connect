import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import KecLogo from "../components/KecLogo";
import ThemeToggle from "../components/ThemeToggle";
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

  const [quickRoomQuery, setQuickRoomQuery] = useState("");

  const handleLogout = async () => {
    await logout();
    navigate(isMainAdmin ? "/admin-login" : isStaff ? "/staff-login" : "/login", { replace: true });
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
        <KecLogo subtitle="Kongu Engineering College · Campus Workspace" />
        <div style={{ display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
          <ThemeToggle />
          <div style={{ textAlign: "right", fontSize: 13.5 }}>
            <div style={{ fontWeight: 500 }}>{user?.full_name || user?.username}</div>
            <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
              {user?.email} · {activeRoles.join(", ")}
            </div>
          </div>
          <button type="button" className="btn btn-secondary btn-sm" onClick={handleLogout}>
            Sign Out
          </button>
        </div>
      </header>

      <main className="portal-content" style={{ flex: 1 }}>
        <div className="workspace-hero">
          <div style={{ maxWidth: 560 }}>
            <h2>Welcome, {user?.full_name || user?.username}</h2>
            <p>
              Lost &amp; Found, Canteen ordering, and KEC campus navigation in one place.
            </p>
          </div>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
            {canUseRoutes && (
              <form onSubmit={handleQuickNavigate} style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                <input
                  className="form-control"
                  style={{ width: 240 }}
                  placeholder="Find classroom, lab, or block"
                  value={quickRoomQuery}
                  onChange={(e) => setQuickRoomQuery(e.target.value)}
                />
                <button type="submit" className="btn btn-primary">
                  Find Way
                </button>
              </form>
            )}
            {isMainAdmin && (
              <Link to="/admin-portal/dashboard" className="btn btn-secondary">
                Admin Console
              </Link>
            )}
          </div>
        </div>

        <div className="modules-grid-3">
          {canUseLostFound && (
            <div className="card" style={{ marginBottom: 0, display: "flex", flexDirection: "column" }}>
              <img
                src="/images/kec-lostfound.jpg"
                alt="Lost and Found courtyard"
                className="module-card-photo"
              />
              <div className="module-card-eyebrow">
                <span className="module-index" style={{ color: "var(--accent-lostfound)" }}>
                  01 · LOST &amp; FOUND
                </span>
                <span className="badge badge-info">
                  {activeRoles.includes("LOST_FOUND_OFFICER") ? "Officer Access" : "Campus Access"}
                </span>
              </div>
              <strong style={{ fontSize: "1.18rem", marginBottom: 6 }}>Left something behind?</strong>
              <p style={{ fontSize: "0.92rem", color: "var(--text-secondary)", flex: 1, marginTop: 0 }}>
                Report lost or found items with photo attachments, submit ownership claims, and verify handovers.
              </p>
              <Link to="/lost-found" className="btn btn-lostfound btn-block">
                Open Lost &amp; Found →
              </Link>
            </div>
          )}

          {(canOrderCanteen || hasCanteenOps || hasMiniCanteenOps) && (
            <div className="card" style={{ marginBottom: 0, display: "flex", flexDirection: "column" }}>
              <img
                src="/images/kec-canteen.jpg"
                alt="South Indian campus canteen meal"
                className="module-card-photo"
              />
              <div className="module-card-eyebrow">
                <span className="module-index" style={{ color: "var(--accent-canteen)" }}>
                  02 · CANTEEN
                </span>
                <span className="badge badge-warning">
                  {hasCanteenOps || hasMiniCanteenOps ? "Operator Portal" : "Ordering Open"}
                </span>
              </div>
              <strong style={{ fontSize: "1.18rem", marginBottom: 6 }}>Less waiting. More eating.</strong>
              <p style={{ fontSize: "0.92rem", color: "var(--text-secondary)", flex: 1, marginTop: 0 }}>
                Order meals for Main Canteen, MCA Mini-Canteen, and S&amp;H Mini-Canteen (11:30 AM cutoff) with Collection PINs.
              </p>
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                {canOrderCanteen && (
                  <Link to="/canteen" className="btn btn-canteen" style={{ flex: 1 }}>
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
              <img
                src="/images/kec-campus.jpg"
                alt="Kongu Engineering College courtyard walkway"
                className="module-card-photo"
              />
              <div className="module-card-eyebrow">
                <span className="module-index" style={{ color: "var(--accent-explorer)" }}>
                  03 · CAMPUS EXPLORER
                </span>
                <span className="badge badge-success">
                  {activeRoles.includes("ROUTE_MANAGER") ? "Manager Access" : "Live Map"}
                </span>
              </div>
              <strong style={{ fontSize: "1.18rem", marginBottom: 6 }}>Somewhere new?</strong>
              <p style={{ fontSize: "0.92rem", color: "var(--text-secondary)", flex: 1, marginTop: 0 }}>
                Interactive KEC map with live GPS, inside-campus shortest paths, and step-by-step directions to blocks and hostels.
              </p>
              <Link to="/routes" className="btn btn-explorer btn-block">
                Open Campus Map →
              </Link>
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
