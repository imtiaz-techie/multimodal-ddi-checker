import { Navigate, NavLink, Outlet, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth.jsx";
import Disclaimer from "./components/Disclaimer.jsx";
import LoginPage from "./pages/LoginPage.jsx";
import RegisterPage from "./pages/RegisterPage.jsx";
import DashboardPage from "./pages/DashboardPage.jsx";
import ProfilePage from "./pages/ProfilePage.jsx";
import MedicationsPage from "./pages/MedicationsPage.jsx";
import PrescriptionsPage from "./pages/PrescriptionsPage.jsx";
import PrescriptionReviewPage from "./pages/PrescriptionReviewPage.jsx";
import SafetyCheckPage from "./pages/SafetyCheckPage.jsx";
import HistoryPage from "./pages/HistoryPage.jsx";
import MedicinesPage from "./pages/MedicinesPage.jsx";

function RequireAuth() {
  const { user, loading } = useAuth();
  if (loading) return <p className="center muted">Loading…</p>;
  if (!user) return <Navigate to="/login" replace />;
  return <Layout />;
}

function Layout() {
  const { user, logout, patients, patientId, setPatientId } = useAuth();
  const links = [
    ["/", "Dashboard"],
    ["/profile", "Health profile"],
    ["/medications", "Medications"],
    ["/prescriptions", "Prescriptions"],
    ["/safety", "Safety check"],
    ["/medicines", "Medicines & prices"],
    ["/history", "Reports & history"],
  ];
  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">RxLens AI</div>
        <nav>
          {links.map(([to, label]) => (
            <NavLink key={to} to={to} end={to === "/"}>
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="account">
          <label className="patient-select">
            <span className="muted small">Patient</span>
            <select value={patientId ?? ""} onChange={(e) => setPatientId(Number(e.target.value))}>
              {patients.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.full_name} ({p.relationship_to_owner})
                </option>
              ))}
            </select>
          </label>
          <span className="muted small">{user.email}</span>
          <button className="link" onClick={logout}>
            Log out
          </button>
        </div>
      </header>
      <main>
        <Outlet />
      </main>
      <Disclaimer />
    </div>
  );
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route element={<RequireAuth />}>
        <Route path="/" element={<DashboardPage />} />
        <Route path="/profile" element={<ProfilePage />} />
        <Route path="/medications" element={<MedicationsPage />} />
        <Route path="/prescriptions" element={<PrescriptionsPage />} />
        <Route path="/prescriptions/:id" element={<PrescriptionReviewPage />} />
        <Route path="/safety" element={<SafetyCheckPage />} />
        <Route path="/safety/:checkId" element={<SafetyCheckPage />} />
        <Route path="/medicines" element={<MedicinesPage />} />
        <Route path="/history" element={<HistoryPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
