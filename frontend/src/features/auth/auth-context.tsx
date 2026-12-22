"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useTheme } from "next-themes";
import React, { createContext, useCallback, useContext, useEffect } from "react";
import { authApi, usersApi } from "@/services/api";
import type { AuthUser } from "@/types/api";

interface AuthContextValue {
  user: AuthUser | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  refetchUser: () => Promise<void>;
  setSessionUser: (user: AuthUser | null) => void;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export const AUTH_QUERY_KEY = ["auth", "me"] as const;

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const queryClient = useQueryClient();
  const { setTheme } = useTheme();

  const { data: user = null, isLoading, refetch } = useQuery<AuthUser | null>({
    queryKey: AUTH_QUERY_KEY,
    queryFn: async () => {
      try {
        return await usersApi.me();
      } catch {
        return null;
      }
    },
    staleTime: 120_000,
    gcTime: 10 * 60_000,
    retry: false,
  });

  useEffect(() => {
    if (user?.preferences.theme) {
      setTheme(user.preferences.theme);
    }
  }, [user?.preferences.theme, setTheme]);

  const refetchUser = useCallback(async () => {
    await refetch();
  }, [refetch]);

  const setSessionUser = useCallback(
    (next: AuthUser | null) => {
      queryClient.setQueryData(AUTH_QUERY_KEY, next);
      if (next === null) {
        queryClient.clear();
        queryClient.setQueryData(AUTH_QUERY_KEY, null);
      }
    },
    [queryClient]
  );

  const logout = useCallback(async () => {
    try {
      await authApi.logout();
    } finally {
      setSessionUser(null);
    }
  }, [setSessionUser]);

  return (
    <AuthContext.Provider
      value={{
        user,
        isLoading,
        isAuthenticated: Boolean(user),
        refetchUser,
        setSessionUser,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
