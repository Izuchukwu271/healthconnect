import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, tokens } from "./api";

const AuthContext = createContext(null);
export const useAuth = () => useContext(AuthContext);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(false);

  const loadUser = useCallback(async () => {
    try {
      setUser(await api.get("/me/"));
    } catch {
      tokens.clear();
      setUser(null);
    }
  }, []);

  useEffect(() => {
    (tokens.access ? loadUser() : Promise.resolve()).finally(() => setReady(true));
    const onLogout = () => setUser(null);
    window.addEventListener("hc:logout", onLogout);
    return () => window.removeEventListener("hc:logout", onLogout);
  }, [loadUser]);

  const login = async (username, password) => {
    const data = await api.post("/auth/login/", { username, password });
    tokens.set(data.access, data.refresh);
    await loadUser();
  };
  const logout = () => { tokens.clear(); setUser(null); };

  return <AuthContext.Provider value={{ user, ready, login, logout }}>{children}</AuthContext.Provider>;
}
