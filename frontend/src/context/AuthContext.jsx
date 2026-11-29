import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { api } from "../services/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const authRequestId = useRef(0);

  const refresh = useCallback(async () => {
    const requestId = ++authRequestId.current;
    try {
      const payload = await api.authMe();
      if (requestId !== authRequestId.current) return null;
      setUser(payload.user);
      return payload.user;
    } catch {
      if (requestId !== authRequestId.current) return null;
      setUser(null);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
    const handleUnauthorized = () => { setUser(null); setError("Your session expired. Please sign in again."); };
    globalThis.addEventListener("resolveai:unauthorized", handleUnauthorized);
    return () => globalThis.removeEventListener("resolveai:unauthorized", handleUnauthorized);
  }, [refresh]);

  const authenticate = useCallback(async (action, payload = {}) => {
    authRequestId.current += 1;
    setError("");
    try {
      const result = await action(payload);
      setUser(result.user);
      return result.user;
    } catch (requestError) {
      setError(requestError.message || "Authentication failed.");
      throw requestError;
    }
  }, []);

  const login = useCallback((payload) => authenticate(api.login, payload), [authenticate]);
  const register = useCallback((payload) => authenticate(api.register, payload), [authenticate]);
  const demoLogin = useCallback(() => authenticate(api.demoLogin), [authenticate]);
  const logout = useCallback(async () => { await api.logout().catch(() => {}); setUser(null); }, []);
  const value = useMemo(() => ({ user, loading, error, setError, refresh, login, register, demoLogin, logout }), [user, loading, error, refresh, login, register, demoLogin, logout]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() { return useContext(AuthContext); }
