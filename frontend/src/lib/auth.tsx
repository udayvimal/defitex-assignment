import { useCallback, useEffect, useState, type ReactNode } from "react";
import { api, tokenStore } from "@/lib/api";
import { AuthContext } from "@/lib/authContext";
import type { User } from "@/lib/types";

interface AuthProviderProps {
  children: ReactNode;
}

export function AuthProvider({ children }: AuthProviderProps) {
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(() => !tokenStore.get());

  useEffect(() => {
    if (ready) return;
    api<User>("/api/auth/me/")
      .then(setUser)
      .catch(() => tokenStore.clear())
      .finally(() => setReady(true));
  }, [ready]);

  const login = useCallback(async (username: string, password: string) => {
    const res = await api<{ token: string; user: User }>("/api/auth/login/", { body: { username, password } });
    tokenStore.set(res.token);
    setUser(res.user);
  }, []);

  const logout = useCallback(() => {
    tokenStore.clear();
    setUser(null);
  }, []);

  return <AuthContext.Provider value={{ user, ready, login, logout }}>{children}</AuthContext.Provider>;
}
