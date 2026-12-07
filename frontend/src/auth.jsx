import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, getToken, setToken, setUnauthorizedHandler } from "./api.js";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [patients, setPatients] = useState([]);
  const [patientId, setPatientId] = useState(null);
  const [loading, setLoading] = useState(Boolean(getToken()));
  const navigate = useNavigate();

  const loadPatients = useCallback(async () => {
    const list = await api("/patients");
    setPatients(list);
    setPatientId((current) => (list.some((p) => p.id === current) ? current : list[0]?.id ?? null));
    return list;
  }, []);

  const loadSession = useCallback(async () => {
    try {
      setUser(await api("/auth/me"));
      await loadPatients();
    } catch {
      setToken(null);
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, [loadPatients]);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      setUser(null);
      navigate("/login");
    });
    if (getToken()) loadSession();
  }, [loadSession, navigate]);

  async function login(email, password) {
    const res = await api("/auth/login", { method: "POST", body: { email, password } });
    setToken(res.access_token);
    setLoading(true);
    await loadSession();
  }

  async function logout() {
    try {
      await api("/auth/logout", { method: "POST" });
    } catch {
      /* token may already be expired */
    }
    setToken(null);
    setUser(null);
    setPatients([]);
    navigate("/login");
  }

  const patient = patients.find((p) => p.id === patientId) || null;
  return (
    <AuthContext.Provider
      value={{ user, loading, login, logout, patients, patient, patientId, setPatientId, loadPatients }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
