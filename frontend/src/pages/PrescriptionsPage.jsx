import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api.js";
import { useAuth } from "../auth.jsx";
import Alert from "../components/Alert.jsx";

export default function PrescriptionsPage() {
  const { patient } = useAuth();
  const navigate = useNavigate();
  const [list, setList] = useState([]);
  const [file, setFile] = useState(null);
  const [text, setText] = useState("");
  const [meta, setMeta] = useState({ prescriber: "", issued_on: "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [health, setHealth] = useState(null);
  const base = patient ? `/patients/${patient.id}/prescriptions` : null;

  const reload = useCallback(async () => {
    if (base) setList(await api(base));
  }, [base]);
  useEffect(() => {
    reload();
    api("/health").then(setHealth).catch(() => {});
  }, [reload]);

  async function upload(e) {
    e.preventDefault();
    if (!file) return;
    setBusy(true);
    setError("");
    const form = new FormData();
    form.append("file", file);
    if (meta.prescriber) form.append("prescriber", meta.prescriber);
    if (meta.issued_on) form.append("issued_on", meta.issued_on);
    try {
      const rx = await api(`${base}/upload`, { method: "POST", form });
      navigate(`/prescriptions/${rx.id}`);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function fromText(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const rx = await api(`${base}/text`, {
        method: "POST",
        body: { text, prescriber: meta.prescriber || null, issued_on: meta.issued_on || null },
      });
      navigate(`/prescriptions/${rx.id}`);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section>
      <h1>Prescriptions — {patient?.full_name}</h1>
      <Alert kind="error">{error}</Alert>
      <div className="card">
        <h3>Prescription details (optional)</h3>
        <div className="row">
          <input placeholder="Prescriber / doctor" value={meta.prescriber}
            onChange={(e) => setMeta({ ...meta, prescriber: e.target.value })} />
          <label className="inline">Issued on <input type="date" value={meta.issued_on}
            onChange={(e) => setMeta({ ...meta, issued_on: e.target.value })} /></label>
        </div>
      </div>
      <div className="grid two">
        <form className="card" onSubmit={upload}>
          <h3>Upload a photo or PDF</h3>
          <p className="muted small">JPEG, PNG or PDF, up to 10 MB. Text is extracted automatically and you review every line before it is used.</p>
          {health?.gemini_configured && (
            <p className="small alert alert-info">Gemini Vision is enabled: the uploaded image is sent to Google's Gemini API for reading.</p>
          )}
          <input type="file" accept="image/jpeg,image/png,application/pdf" onChange={(e) => setFile(e.target.files[0] || null)} />
          <button type="submit" disabled={!file || busy}>{busy ? "Reading prescription…" : "Upload & extract"}</button>
        </form>
        <form className="card" onSubmit={fromText}>
          <h3>Or type / paste the prescription</h3>
          <textarea rows={6} value={text} onChange={(e) => setText(e.target.value)} minLength={2} required
            placeholder={"Tab. Napa 500mg 1+0+1 x 5 days\nCap. Seclo 20mg 0+1+0"} />
          <button type="submit" disabled={busy || text.trim().length < 2}>Extract medicines</button>
        </form>
      </div>
      <div className="card">
        <h3>History</h3>
        {list.length === 0 ? <p className="muted">No prescriptions yet.</p> : (
          <table>
            <thead><tr><th>#</th><th>Date</th><th>Source</th><th>Prescriber</th><th>Medicines</th><th>Status</th><th /></tr></thead>
            <tbody>
              {list.map((rx) => (
                <tr key={rx.id}>
                  <td>{rx.id}</td>
                  <td>{rx.issued_on || rx.created_at.slice(0, 10)}</td>
                  <td>{rx.input_type}{rx.ocr_engine ? ` (${rx.ocr_engine})` : ""}</td>
                  <td>{rx.prescriber || "—"}</td>
                  <td>{rx.items.filter((i) => !i.excluded).map((i) => i.medicine_query).join(", ") || "—"}</td>
                  <td><span className={`badge ${rx.status === "confirmed" ? "sev-minor" : rx.status === "failed" ? "sev-major" : "sev-review"}`}>{rx.status}</span></td>
                  <td><Link to={`/prescriptions/${rx.id}`}>{rx.status === "needs_review" ? "Review" : "Open"}</Link></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </section>
  );
}
