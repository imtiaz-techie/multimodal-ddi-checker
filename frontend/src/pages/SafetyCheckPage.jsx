import { useEffect, useState } from "react";
import { useParams, useSearchParams } from "react-router-dom";
import { api, downloadFile } from "../api.js";
import { useAuth } from "../auth.jsx";
import Alert from "../components/Alert.jsx";
import SafetyResults from "../components/SafetyResults.jsx";

export default function SafetyCheckPage() {
  const { patient } = useAuth();
  const { checkId } = useParams();
  const [params] = useSearchParams();
  const [prescriptions, setPrescriptions] = useState([]);
  const [activeCount, setActiveCount] = useState(0);
  const [form, setForm] = useState({
    include_active_medications: true,
    prescription_id: params.get("prescription") || "",
    extra: "",
    explain: true,
  });
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const base = patient ? `/patients/${patient.id}` : null;

  useEffect(() => {
    if (!base) return;
    api(`${base}/prescriptions`).then((list) => setPrescriptions(list.filter((p) => p.status === "confirmed")));
    api(`${base}/medications?status_filter=active`).then((m) => setActiveCount(m.length));
    if (checkId) api(`${base}/safety-checks/${checkId}`).then(setResult).catch((e) => setError(e.message));
  }, [base, checkId]);

  async function run(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setResult(null);
    try {
      const body = {
        include_active_medications: form.include_active_medications,
        prescription_id: form.prescription_id ? Number(form.prescription_id) : null,
        extra_medicines: form.extra.split(/\n|,/).map((s) => s.trim()).filter(Boolean),
        explain: form.explain,
      };
      setResult(await api(`${base}/safety-checks`, { method: "POST", body }));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section>
      <h1>Safety check — {patient?.full_name}</h1>
      {!checkId && (
        <form className="card" onSubmit={run}>
          <label className="inline">
            <input type="checkbox" checked={form.include_active_medications}
              onChange={(e) => setForm({ ...form, include_active_medications: e.target.checked })} />
            Include active medications ({activeCount})
          </label>
          <label>
            Confirmed prescription
            <select value={form.prescription_id} onChange={(e) => setForm({ ...form, prescription_id: e.target.value })}>
              <option value="">— none —</option>
              {prescriptions.map((p) => (
                <option key={p.id} value={p.id}>
                  #{p.id} {p.issued_on || p.created_at.slice(0, 10)} — {p.items.filter((i) => i.confirmed).map((i) => i.medicine_query).join(", ")}
                </option>
              ))}
            </select>
          </label>
          <label>
            Other medicines to check (one per line, optional)
            <textarea rows={3} value={form.extra} onChange={(e) => setForm({ ...form, extra: e.target.value })}
              placeholder={"Ecosprin 75mg\nalcohol"} />
          </label>
          <label className="inline">
            <input type="checkbox" checked={form.explain} onChange={(e) => setForm({ ...form, explain: e.target.checked })} />
            Retrieve supporting evidence from the medicine monographs (RAG)
          </label>
          <button type="submit" disabled={busy}>{busy ? "Analysing…" : "Run safety check"}</button>
        </form>
      )}
      <Alert kind="error">{error}</Alert>
      {result && (
        <>
          <div className="row">
            <button onClick={() => downloadFile(`${base}/safety-checks/${result.id}/report.pdf`, `rxlens-report-${result.id}.pdf`)}>
              Download PDF report
            </button>
            <span className="muted small">Saved as check #{result.id}</span>
          </div>
          <SafetyResults result={result} />
        </>
      )}
    </section>
  );
}
