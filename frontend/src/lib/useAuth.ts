import { useContext } from "react";
import { AuthContext, type AuthState } from "@/lib/authContext";
import type { User } from "@/lib/types";

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth outside AuthProvider");
  return ctx;
}

export function useCurrentUser(): User {
  const { user } = useAuth();
  if (!user) throw new Error("not signed in");
  return user;
}
