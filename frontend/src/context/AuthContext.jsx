import { createContext, useContext, useEffect, useMemo, useState } from "react";
import * as authService from "../services/auth.js";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem("taskflow_user") || "null");
    } catch {
      return null;
    }
  });
  const [token, setToken] = useState(() => localStorage.getItem("taskflow_token"));

  const clearSession = () => {
    localStorage.removeItem("taskflow_token");
    localStorage.removeItem("taskflow_user");
    setToken(null);
    setUser(null);
  };

  useEffect(() => {
    const handleUnauthorized = () => {
      setToken(null);
      setUser(null);
    };
    window.addEventListener("taskflow:unauthorized", handleUnauthorized);
    return () => window.removeEventListener("taskflow:unauthorized", handleUnauthorized);
  }, []);

  const signIn = async (credentials) => {
    const { data } = await authService.login(credentials);
    localStorage.setItem("taskflow_token", data.access_token);
    localStorage.setItem("taskflow_user", JSON.stringify(data.user));
    setToken(data.access_token);
    setUser(data.user);
  };

  const signOut = async () => {
    try {
      if (token) await authService.logout();
    } finally {
      clearSession();
    }
  };

  const value = useMemo(
    () => ({ user, token, signIn, signOut, clearSession }),
    [user, token],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider.");
  return context;
}
