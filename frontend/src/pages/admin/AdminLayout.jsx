import React, { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import KecLogo from "../../components/KecLogo";
import ThemeToggle from "../../components/ThemeToggle";
import { useAuth } from "../../context/AuthContext";

const ADMIN_NAV = [
  { to: "/admin-portal/dashboard", label: "Overview" },
  { to: "/admin-portal/staff", label: "Staff & RBAC Management" },
  { to: "/admin-portal/audit-logs", label: "Security Audit Logs" },
  { to: "/workspace", label: "Module Workspace" },
];

export default function AdminLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [navOpen, setNavOpen] = useState(false);

  const handleLogout = async () => {
    await logout();
    navigate("/admin-login", { replace: true });
  };

  return (
    <div className="portal-shell">
      <aside className="portal-sidebar">
        <div className="sidebar-brand">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <KecLogo subtitle="Main Administrator" />
            <button
              type="button"
              className="btn btn-secondary btn-sm mobile-menu-btn"
              onClick={() => setNavOpen((v) => !v)}
            >
              Menu
            </button>
          </div>
        </div>
        <nav className={`sidebar-nav ${navOpen ? "" : "collapsed"}`}>
          {ADMIN_NAV.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}
              onClick={() => setNavOpen(false)}
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
      </aside>

      <div className="portal-main">
        <header className="portal-topbar">
          <div>
            <strong>Main Administrator Security &amp; RBAC Console</strong>
            <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
              Kongu Engineering College • Centralized Access Governance
            </div>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <ThemeToggle />
            <div style={{ textAlign: "right", fontSize: 13 }}>
              <div style={{ fontWeight: 600 }}>{user?.full_name || user?.username}</div>
              <div style={{ fontSize: 12, color: "var(--text-muted)" }}>{user?.email}</div>
            </div>
            <button type="button" className="btn btn-secondary btn-sm" onClick={handleLogout}>
              Sign Out
            </button>
          </div>
        </header>
        <main className="portal-content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
