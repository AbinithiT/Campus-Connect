import React from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import KecLogo from "./KecLogo";
import ThemeToggle from "./ThemeToggle";
import { useAuth } from "../context/AuthContext";

export default function StudentLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  return (
    <div style={{ minHeight: "100vh", display: "flex", flexDirection: "column" }}>
      <header className="student-header">
        <KecLogo subtitle="Kongu Engineering College · Canteen" />
        <nav className="student-nav">
          <NavLink to="/workspace">Workspace</NavLink>
          <NavLink to="/canteen" end>
            Menu
          </NavLink>
          <NavLink to="/canteen/cart">Cart</NavLink>
          <NavLink to="/canteen/orders">My Orders</NavLink>
          <ThemeToggle />
          <span style={{ fontSize: 12.5, color: "var(--text-muted)", marginLeft: 4, marginRight: 4 }}>
            {user?.full_name || user?.username}
          </span>
          <button type="button" className="btn btn-secondary btn-sm" onClick={handleLogout}>
            Sign Out
          </button>
        </nav>
      </header>
      <main className="portal-content" style={{ flex: 1 }}>
        <Outlet />
      </main>
    </div>
  );
}
