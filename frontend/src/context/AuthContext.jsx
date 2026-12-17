import React, { createContext, useContext, useEffect, useState } from "react";
import { authApi } from "../api/client";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  const refreshUser = async () => {
    try {
      const data = await authApi.me();
      setUser(data.user);
    } catch {
      setUser(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    refreshUser();
  }, []);

  const signupCampus = async (payload) => {
    const data = await authApi.signupCampus(payload);
    setUser(data.user);
    return data.user;
  };

  const loginCampus = async (email, password) => {
    const data = await authApi.loginCampus(email, password);
    setUser(data.user);
    return data.user;
  };

  const loginStudentPortal = async (email, password) => {
    const data = await authApi.loginStudentPortal(email, password);
    setUser(data.user);
    return data.user;
  };

  const loginStaffPortal = async (email, password) => {
    const data = await authApi.loginStaffPortal(email, password);
    setUser(data.user);
    return data.user;
  };

  const loginCanteenPortal = async (email, password) => {
    const data = await authApi.loginCanteenPortal(email, password);
    setUser(data.user);
    return data.user;
  };

  const loginAdminPortal = async (email, password) => {
    const data = await authApi.loginAdminPortal(email, password);
    setUser(data.user);
    return data.user;
  };

  const logout = async () => {
    try {
      await authApi.logout();
    } finally {
      setUser(null);
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        refreshUser,
        signupCampus,
        loginCampus,
        loginStudentPortal,
        loginStaffPortal,
        loginCanteenPortal,
        loginAdminPortal,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
