import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import PortalLayout from "./components/PortalLayout";
import ProtectedRoute from "./components/ProtectedRoute";
import StudentLayout from "./components/StudentLayout";
import { AuthProvider } from "./context/AuthContext";
import AccountActivatePage from "./pages/AccountActivatePage";
import AdminLoginPage from "./pages/AdminLoginPage";
import CampusHubPage from "./pages/CampusHubPage";
import CanteenLoginPage from "./pages/CanteenLoginPage";
import StaffLoginPage from "./pages/StaffLoginPage";
import StaffRegisterPage from "./pages/StaffRegisterPage";
import StudentLoginPage from "./pages/StudentLoginPage";
import StudentSignupPage from "./pages/StudentSignupPage";
import UnauthorizedPage from "./pages/UnauthorizedPage";
import AdminAuditLogsPage from "./pages/admin/AdminAuditLogsPage";
import AdminDashboardPage from "./pages/admin/AdminDashboardPage";
import AdminLayout from "./pages/admin/AdminLayout";
import AdminStaffManagementPage from "./pages/admin/AdminStaffManagementPage";
import LostFoundPage from "./pages/modules/LostFoundPage";
import RouteManagementPage from "./pages/modules/RouteManagementPage";
import CategoriesPage from "./pages/operator/CategoriesPage";
import CollectionVerificationPage from "./pages/operator/CollectionVerificationPage";
import DashboardPage from "./pages/operator/DashboardPage";
import DispatchPage from "./pages/operator/DispatchPage";
import MenuManagementPage from "./pages/operator/MenuManagementPage";
import OrdersPage from "./pages/operator/OrdersPage";
import PaymentsPage from "./pages/operator/PaymentsPage";
import RefundsPage from "./pages/operator/RefundsPage";
import StudentCartPage from "./pages/student/StudentCartPage";
import StudentMenuPage from "./pages/student/StudentMenuPage";
import StudentOrdersPage from "./pages/student/StudentOrdersPage";

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<Navigate to="/login" replace />} />
          <Route path="/login" element={<StudentLoginPage />} />
          <Route path="/staff-login" element={<StaffLoginPage />} />
          <Route path="/signup" element={<StudentSignupPage />} />
          <Route path="/staff-register" element={<StaffRegisterPage />} />
          <Route path="/activate" element={<AccountActivatePage />} />
          <Route path="/admin-login" element={<AdminLoginPage />} />
          <Route path="/canteen-login" element={<CanteenLoginPage />} />
          <Route path="/unauthorized" element={<UnauthorizedPage />} />

          {/* Unified CampusConnect Module Workspace */}
          <Route
            path="/workspace"
            element={
              <ProtectedRoute
                allowedRoles={[
                  "STUDENT",
                  "GENERAL_STAFF",
                  "MAIN_ADMIN",
                  "LOST_FOUND_OFFICER",
                  "CANTEEN_OPERATOR",
                  "MINI_CANTEEN_OPERATOR",
                  "ROUTE_MANAGER",
                ]}
                loginPath="/login"
              >
                <CampusHubPage />
              </ProtectedRoute>
            }
          />
          <Route path="/campus" element={<Navigate to="/workspace" replace />} />

          {/* Main Administrator Console */}
          <Route
            path="/admin-portal"
            element={
              <ProtectedRoute allowedRoles={["MAIN_ADMIN"]} loginPath="/admin-login">
                <AdminLayout />
              </ProtectedRoute>
            }
          >
            <Route index element={<Navigate to="dashboard" replace />} />
            <Route path="dashboard" element={<AdminDashboardPage />} />
            <Route path="staff" element={<AdminStaffManagementPage />} />
            <Route path="audit-logs" element={<AdminAuditLogsPage />} />
          </Route>

          {/* Module 1: Lost & Found */}
          <Route
            path="/lost-found"
            element={
              <ProtectedRoute
                allowedRoles={["STUDENT", "GENERAL_STAFF", "LOST_FOUND_OFFICER", "MAIN_ADMIN"]}
                loginPath="/login"
              >
                <LostFoundPage />
              </ProtectedRoute>
            }
          />

          {/* Module 3: Route Management */}
          <Route
            path="/routes"
            element={
              <ProtectedRoute
                allowedRoles={["STUDENT", "GENERAL_STAFF", "ROUTE_MANAGER", "MAIN_ADMIN"]}
                loginPath="/login"
              >
                <RouteManagementPage />
              </ProtectedRoute>
            }
          />

          {/* Module 2A: Main Canteen Operator Portal */}
          <Route
            path="/canteen-admin"
            element={
              <ProtectedRoute allowedRoles={["CANTEEN_OPERATOR"]} loginPath="/canteen-login">
                <PortalLayout />
              </ProtectedRoute>
            }
          >
            <Route index element={<Navigate to="dashboard" replace />} />
            <Route path="dashboard" element={<DashboardPage />} />
            <Route path="categories" element={<CategoriesPage />} />
            <Route path="menu" element={<MenuManagementPage />} />
            <Route path="orders" element={<OrdersPage />} />
            <Route path="payments" element={<PaymentsPage />} />
            <Route path="dispatch" element={<DispatchPage />} />
            <Route path="refunds" element={<RefundsPage />} />
            <Route path="collection" element={<CollectionVerificationPage />} />
          </Route>

          {/* Module 2B: Mini-Canteen Operator Portal (MCA & SNH scoped) */}
          <Route
            path="/mini-canteen"
            element={
              <ProtectedRoute allowedRoles={["MINI_CANTEEN_OPERATOR"]} loginPath="/canteen-login">
                <PortalLayout />
              </ProtectedRoute>
            }
          >
            <Route index element={<Navigate to="dashboard" replace />} />
            <Route path="dashboard" element={<DashboardPage />} />
            <Route path="menu" element={<MenuManagementPage />} />
            <Route path="orders" element={<OrdersPage />} />
            <Route path="dispatch" element={<DispatchPage />} />
            <Route path="collection" element={<CollectionVerificationPage />} />
          </Route>

          {/* Module 2C: Student & General Staff Canteen Ordering */}
          <Route
            path="/canteen"
            element={
              <ProtectedRoute allowedRoles={["STUDENT", "GENERAL_STAFF"]} loginPath="/login">
                <StudentLayout />
              </ProtectedRoute>
            }
          >
            <Route index element={<StudentMenuPage />} />
            <Route path="cart" element={<StudentCartPage />} />
            <Route path="orders" element={<StudentOrdersPage />} />
          </Route>

          <Route path="*" element={<Navigate to="/login" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
