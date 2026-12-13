import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { apiClient, tokenStorage } from "../api/client";
import type { RegisterOrganizationPayload, RoleCode, UserOut } from "../types/auth";

interface AuthContextValue {
  user: UserOut | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  registerOrganization: (payload: RegisterOrganizationPayload) => Promise<void>;
  logout: () => Promise<void>;
  hasRole: (...roles: RoleCode[]) => boolean;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserOut | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);

  const bootstrapSession = useCallback(async () => {
    const accessToken = tokenStorage.getAccessToken();
    const refreshToken = tokenStorage.getRefreshToken();
    if (!accessToken && !refreshToken) {
      setIsLoading(false);
      return;
    }

    try {
      const currentUser = await apiClient.getCurrentUser();
      setUser(currentUser);
    } catch {
      tokenStorage.clear();
      setUser(null);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void bootstrapSession();
  }, [bootstrapSession]);

  const login = useCallback(async (email: string, password: string) => {
    const tokens = await apiClient.login(email, password);
    tokenStorage.setTokens(tokens.access_token, tokens.refresh_token);
    setUser(tokens.user);
  }, []);

  const registerOrganization = useCallback(async (payload: RegisterOrganizationPayload) => {
    const tokens = await apiClient.registerOrganization(payload);
    tokenStorage.setTokens(tokens.access_token, tokens.refresh_token);
    setUser(tokens.user);
  }, []);

  const logout = useCallback(async () => {
    const refreshToken = tokenStorage.getRefreshToken();
    tokenStorage.clear();
    setUser(null);
    if (refreshToken) {
      try {
        await apiClient.logout(refreshToken);
      } catch {
        // Local session is already cleared even if backend revocation fails.
      }
    }
  }, []);

  const hasRole = useCallback(
    (...roles: RoleCode[]) => {
      if (!user) {
        return false;
      }
      return roles.includes(user.role.code);
    },
    [user]
  );

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      isAuthenticated: Boolean(user),
      isLoading,
      login,
      registerOrganization,
      logout,
      hasRole,
    }),
    [user, isLoading, login, registerOrganization, logout, hasRole]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return ctx;
}
