import { useEffect, useState } from "react";
import { Navigate, NavLink, Outlet, Route, Routes, useLocation } from "react-router-dom";
import { useAuth } from "./auth.jsx";
import Disclaimer from "./components/Disclaimer.jsx";
import Icon from "./components/Icon.jsx";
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
import ReportPage from "./pages/ReportPage.jsx";
import { LanguageToggle, useLang } from "./i18n.jsx";

function RequireAuth() {
  const { user, loading } = useAuth();
  const { t } = useLang();
  if (loading) return <div className="center muted"><span className="spinner" /> {t("Loading…", "লোড হচ্ছে…")}</div>;
  if (!user) return <Navigate to="/login" replace />;
  return <Layout />;
}

function Layout() {
  const { user, logout, patients, patientId, setPatientId } = useAuth();
  const location = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);
  const { t } = useLang();
  useEffect(() => setMenuOpen(false), [location.pathname]);
  const links = [
    ["/", t("Dashboard", "ড্যাশবোর্ড"), "dashboard"],
    ["/profile", t("Health profile", "স্বাস্থ্য প্রোফাইল"), "profile"],
    ["/medications", t("Medications", "চলমান ওষুধ"), "pill"],
    ["/prescriptions", t("Prescriptions", "প্রেসক্রিপশন"), "rx"],
    ["/safety", t("Safety check", "নিরাপত্তা পরীক্ষা"), "shield"],
    ["/medicines", t("Medicines & prices", "ওষুধ ও দাম"), "search"],
    ["/history", t("Reports & history", "রিপোর্ট ও ইতিহাস"), "history"],
  ];
  const current = links.find(([to]) => (to === "/" ? location.pathname === "/" : location.pathname.startsWith(to)));
  const initials = (user.full_name || user.email).split(/\s+/).map((w) => w[0]).slice(0, 2).join("").toUpperCase();
  return (
    <div className="app">
      <aside className={`sidebar ${menuOpen ? "open" : ""}`}>
        <div className="brand">
          <span className="logo-mark"><Icon name="logo" size={20} /></span>
          <span>RxLens <b>AI</b></span>
        </div>
        <nav>
          {links.map(([to, label, icon]) => (
            <NavLink key={to} to={to} end={to === "/"}>
              <Icon name={icon} size={19} />
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-foot">
          <div className="user-chip">
            <span className="avatar">{initials}</span>
            <span className="user-meta">
              <strong>{user.full_name || t("Account", "অ্যাকাউন্ট")}</strong>
              <span className="small">{user.email}</span>
            </span>
          </div>
          <button className="ghost" onClick={logout}>
            <Icon name="logout" size={17} /> {t("Log out", "লগ আউট")}
          </button>
        </div>
      </aside>
      {menuOpen && <div className="scrim" onClick={() => setMenuOpen(false)} />}
      <div className="content">
        <header className="topbar">
          <button className="menu-btn" aria-label={t("Open menu", "মেনু খুলুন")} onClick={() => setMenuOpen(true)}>
            <span /><span /><span />
          </button>
          <div className="page-title">{current ? current[1] : "RxLens AI"}</div>
          <LanguageToggle />
          <label className="patient-select">
            <span className="muted small">{t("Viewing patient", "যার তথ্য দেখছেন")}</span>
            <select value={patientId ?? ""} onChange={(e) => setPatientId(Number(e.target.value))}>
              {patients.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.full_name} ({p.relationship_to_owner})
                </option>
              ))}
            </select>
          </label>
        </header>
        <main>
          <Outlet />
        </main>
        <Disclaimer />
      </div>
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
        <Route path="/safety/:checkId/report" element={<ReportPage />} />
        <Route path="/medicines" element={<MedicinesPage />} />
        <Route path="/history" element={<HistoryPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
