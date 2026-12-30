"use client";

import * as React from "react";
import {
  AUTH_UNAUTHORIZED_EVENT,
  apiRequest,
  getStoredToken,
  setStoredToken,
} from "@/lib/api-client";
import type { AuthUser, TokenResponse } from "@/types/api";

interface AuthContextValue {
  user: AuthUser | null;
  token: string | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  login: (email: string, password: string) => Promise<AuthUser>;
  register: (payload: {
    full_name: string;
    email: string;
    password: string;
    confirm_password: string;
  }) => Promise<AuthUser>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<AuthUser | null>;
}

const AuthContext = React.createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = React.useState<AuthUser | null>(null);
  const [token, setToken] = React.useState<string | null>(null);
  const [isLoading, setIsLoading] = React.useState(true);

  const clearSession = React.useCallback(() => {
    setStoredToken(null);
    setToken(null);
    setUser(null);
  }, []);

  const refreshUser = React.useCallback(async (): Promise<AuthUser | null> => {
    const activeToken = getStoredToken();
    if (!activeToken) {
      clearSession();
      return null;
    }
    try {
      const me = await apiRequest<AuthUser>("/api/v1/auth/me", {
        skipAuthRedirect: true,
      });
      setToken(activeToken);
      setUser(me);
      return me;
    } catch {
      clearSession();
      return null;
    }
  }, [clearSession]);

  React.useEffect(() => {
    let active = true;
    (async () => {
      await refreshUser();
      if (active) setIsLoading(false);
    })();
    return () => {
      active = false;
    };
  }, [refreshUser]);

  React.useEffect(() => {
    const onUnauthorized = () => clearSession();
    window.addEventListener(AUTH_UNAUTHORIZED_EVENT, onUnauthorized);
    return () =>
      window.removeEventListener(AUTH_UNAUTHORIZED_EVENT, onUnauthorized);
  }, [clearSession]);

  const login = React.useCallback(
    async (email: string, password: string): Promise<AuthUser> => {
      const form = new URLSearchParams();
      form.set("username", email.trim());
      form.set("password", password);

      const res = await apiRequest<TokenResponse>("/api/v1/auth/login", {
        method: "POST",
        body: form,
        skipAuth: true,
        skipAuthRedirect: true,
      });

      setStoredToken(res.access_token);
      setToken(res.access_token);

      const me = await apiRequest<AuthUser>("/api/v1/auth/me", {
        skipAuthRedirect: true,
      });
      setUser(me);
      return me;
    },
    []
  );

  const register = React.useCallback(
    async (payload: {
      full_name: string;
      email: string;
      password: string;
      confirm_password: string;
    }): Promise<AuthUser> => {
      await apiRequest<AuthUser>("/api/v1/auth/register", {
        method: "POST",
        body: payload,
        skipAuth: true,
        skipAuthRedirect: true,
      });
      return login(payload.email, payload.password);
    },
    [login]
  );

  const logout = React.useCallback(async (): Promise<void> => {
    try {
      if (getStoredToken()) {
        await apiRequest("/api/v1/auth/logout", {
          method: "POST",
          skipAuthRedirect: true,
        });
      }
    } catch {
      // Clear local session regardless of network error during logout
    } finally {
      clearSession();
    }
  }, [clearSession]);

  const value = React.useMemo<AuthContextValue>(
    () => ({
      user,
      token,
      isLoading,
      isAuthenticated: Boolean(user && token),
      login,
      register,
      logout,
      refreshUser,
    }),
    [user, token, isLoading, login, register, logout, refreshUser]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = React.useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside <AuthProvider>.");
  }
  return ctx;
}
