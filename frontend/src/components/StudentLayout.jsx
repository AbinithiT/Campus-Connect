import React from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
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
        <div>
          <strong style={{ fontSize: 17 }}>CampusConnect • KEC Canteen</strong>
          <div style={{ fontSize: 12, color: "#cbd5e1" }}>
            Kongu Engineering College • Food Ordering &amp; Collection
          </div>
        </div>
        <nav className="student-nav">
          <NavLink to="/workspace">Workspace</NavLink>
          <NavLink to="/canteen" end>
            Menu
          </NavLink>
          <NavLink to="/canteen/cart">Cart</NavLink>
          <NavLink to="/canteen/orders">My Orders &amp; PIN</NavLink>
          <span style={{ fontSize: 12, color: "#cbd5e1", marginLeft: 8 }}>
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
