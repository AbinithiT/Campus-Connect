import React, { useEffect, useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { canteenApi } from "../api/client";
import KecLogo from "./KecLogo";
import ThemeToggle from "./ThemeToggle";
import { useAuth } from "../context/AuthContext";

const MAIN_OPERATOR_NAV = [
  { to: "/canteen-admin/dashboard", label: "Dashboard" },
  { to: "/canteen-admin/categories", label: "Food Categories" },
  { to: "/canteen-admin/menu", label: "Food Menu" },
  { to: "/canteen-admin/orders", label: "Orders" },
  { to: "/canteen-admin/payments", label: "Payments" },
  { to: "/canteen-admin/dispatch", label: "Dispatch" },
  { to: "/canteen-admin/refunds", label: "Refunds" },
  { to: "/canteen-admin/collection", label: "Collection Verification" },
];

const MINI_OPERATOR_NAV = [
  { to: "/mini-canteen/dashboard", label: "Dashboard" },
  { to: "/mini-canteen/menu", label: "Food Menu" },
  { to: "/mini-canteen/orders", label: "Orders" },
  { to: "/mini-canteen/dispatch", label: "Dispatch" },
  { to: "/mini-canteen/collection", label: "Collection Verification" },
];

export default function PortalLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [navOpen, setNavOpen] = useState(false);
  const [notifications, setNotifications] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);

  const activeRoles = user?.active_roles || [user?.role];
  const isMini = activeRoles.includes("MINI_CANTEEN_OPERATOR") && !activeRoles.includes("CANTEEN_OPERATOR");
  const hasOtherModuleRoles =
    activeRoles.includes("LOST_FOUND_OFFICER") ||
    activeRoles.includes("ROUTE_MANAGER") ||
    activeRoles.includes("MAIN_ADMIN");
  const navItems = isMini ? MINI_OPERATOR_NAV : MAIN_OPERATOR_NAV;
  const ordersPath = isMini ? "/mini-canteen/orders" : "/canteen-admin/orders";
  const scopeLabel = isMini
    ? user?.assigned_canteen_location?.name || "Mini-Canteen Portal"
    : "Main Canteen Portal";

  const fetchNotifications = async () => {
    try {
      const data = await canteenApi.listNotifications();
      setNotifications(data.notifications || []);
      setUnreadCount(data.unread_count || 0);
    } catch {
      // Ignore transient polling failures
    }
  };

  useEffect(() => {
    fetchNotifications();
    const timer = setInterval(fetchNotifications, 5000);
    return () => clearInterval(timer);
  }, []);

  const handleMarkRead = async (id) => {
    try {
      await canteenApi.markNotificationRead(id);
      await fetchNotifications();
    } catch {
      // ignore
    }
  };

  const handleMarkAllRead = async () => {
    try {
      await canteenApi.markAllNotificationsRead();
      await fetchNotifications();
    } catch {
      // ignore
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate("/canteen-login", { replace: true });
  };

  const unreadItems = notifications.filter((n) => !n.is_read);

  return (
    <div className="portal-shell">
      <aside className="portal-sidebar">
        <div className="sidebar-brand">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <KecLogo subtitle={scopeLabel} />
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
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}
              onClick={() => setNavOpen(false)}
            >
              {item.label}
            </NavLink>
          ))}
          {hasOtherModuleRoles && (
            <NavLink to="/workspace" className="nav-link" onClick={() => setNavOpen(false)}>
              ← Campus Workspace
            </NavLink>
          )}
        </nav>
      </aside>

      <div className="portal-main">
        <header className="portal-topbar">
          <div>
            <strong>{scopeLabel}</strong>
            <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
              Kongu Engineering College • Session-Protected Operations
            </div>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
            <ThemeToggle />
            <NavLink
              to={ordersPath}
              className={`badge ${unreadCount > 0 ? "badge-warning" : "badge"}`}
              style={{ textDecoration: "none" }}
            >
              New Orders: {unreadCount}
            </NavLink>
            <div style={{ textAlign: "right", fontSize: 13 }}>
              <div style={{ fontWeight: 600 }}>{user?.full_name || user?.username}</div>
              <div style={{ fontSize: 12, color: "var(--text-muted)" }}>{user?.role_display}</div>
            </div>
            <button type="button" className="btn btn-secondary btn-sm" onClick={handleLogout}>
              Sign Out
            </button>
          </div>
        </header>

        <main className="portal-content">
          {unreadItems.length > 0 && (
            <div className="alert alert-info" style={{ marginBottom: 18 }}>
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  flexWrap: "wrap",
                  gap: 8,
                  marginBottom: 8,
                }}
              >
                <strong>
                  Incoming Confirmed Order Alerts ({unreadItems.length})
                </strong>
                <div style={{ display: "flex", gap: 8 }}>
                  <NavLink to={ordersPath} className="btn btn-primary btn-sm">
                    View Orders
                  </NavLink>
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={handleMarkAllRead}
                  >
                    Mark All Read
                  </button>
                </div>
              </div>
              {unreadItems.slice(0, 3).map((n) => (
                <div
                  key={n.id}
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    gap: 10,
                    paddingTop: 6,
                    borderTop: "1px solid #bfdbfe",
                    fontSize: 13,
                  }}
                >
                  <span>
                    <strong>{n.title}:</strong> {n.message}
                  </span>
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => handleMarkRead(n.id)}
                  >
                    Dismiss
                  </button>
                </div>
              ))}
            </div>
          )}

          <Outlet />
        </main>
      </div>
    </div>
  );
}
