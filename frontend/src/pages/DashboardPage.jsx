import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";
import { useAuth } from "../auth.jsx";

export default function DashboardPage() {
  const { patient } = useAuth();
  const [health, setHealth] = useState(null);
  const [summary, setSummary] = useState(null);

  useEffect(() => {
    api("/health").then(setHealth).catch(() => setHealth(null));
  }, []);

  useEffect(() => {
    if (!patient) return;
    const base = `/patients/${patient.id}`;
    Promise.all([
      api(`${base}/allergies`),
      api(`${base}/conditions`),
      api(`${base}/medications?status_filter=active`),
      api(`${base}/prescriptions`),
      api(`${base}/safety-checks`),
    ])
      .then(([allergies, conditions, meds, rx, checks]) => setSummary({ allergies, conditions, meds, rx, checks }))
      .catch(() => setSummary(null));
  }, [patient]);

  if (!patient) return <p>Loading profile…</p>;
  const pendingRx = summary?.rx.filter((r) => r.status === "needs_review") || [];

  return (
    <section>
      <h1>Hello, {patient.full_name}</h1>
      <div className="grid">
        <div className="card">
          <h3>Health profile</h3>
          <p>{summary ? `${summary.allergies.length} allergies · ${summary.conditions.filter((c) => c.status === "active").length} active conditions` : "…"}</p>
          <Link to="/profile">Manage profile</Link>
        </div>
        <div className="card">
          <h3>Active medications</h3>
          <p>{summary ? summary.meds.length : "…"}</p>
          <Link to="/medications">View medications</Link>
        </div>
        <div className="card">
          <h3>Prescriptions</h3>
          <p>{summary ? `${summary.rx.length} total · ${pendingRx.length} waiting for review` : "…"}</p>
          <Link to="/prescriptions">Upload or review</Link>
        </div>
        <div className="card">
          <h3>Safety checks</h3>
          <p>{summary ? `${summary.checks.length} saved` : "…"}</p>
          <Link to="/safety">Run a safety check</Link>
        </div>
      </div>
      {pendingRx.length > 0 && (
        <div className="alert alert-warning">
          {pendingRx.length} prescription(s) need your review before they can be used in a safety check.{" "}
          <Link to={`/prescriptions/${pendingRx[0].id}`}>Review now</Link>
        </div>
      )}
      <div className="card">
        <h3>System status</h3>
        {health ? (
          <ul className="plain">
            <li>Database: {health.database}</li>
            <li>Offline OCR (Tesseract): {health.ocr_tesseract ? "available" : "not installed"}</li>
            <li>Gemini AI: {health.gemini_configured ? "configured" : "not configured — offline mode"}</li>
            <li>Evidence index: {health.rag_index_chunks > 0 ? `${health.rag_index_chunks} monograph chunks` : "not built"}</li>
          </ul>
        ) : (
          <p className="muted">Backend not reachable.</p>
        )}
      </div>
    </section>
  );
}
