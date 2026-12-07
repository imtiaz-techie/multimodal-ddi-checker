import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, downloadFile } from "../api.js";
import { useAuth } from "../auth.jsx";
import Alert from "../components/Alert.jsx";

export default function HistoryPage() {
  const { patient } = useAuth();
  const [checks, setChecks] = useState([]);
  const [reports, setReports] = useState([]);
  const [form, setForm] = useState({ title: "", report_date: "", notes: "" });
  const [file, setFile] = useState(null);
  const [message, setMessage] = useState({ text: "" });
  const base = patient ? `/patients/${patient.id}` : null;

  const reload = useCallback(async () => {
    if (!base) return;
    const [c, r] = await Promise.all([api(`${base}/safety-checks`), api(`${base}/reports`)]);
    setChecks(c);
    setReports(r);
  }, [base]);
  useEffect(() => {
    reload();
  }, [reload]);

  async function upload(e) {
    e.preventDefault();
    const data = new FormData();
    data.append("title", form.title);
    if (form.report_date) data.append("report_date", form.report_date);
    if (form.notes) data.append("notes", form.notes);
    data.append("file", file);
    try {
      await api(`${base}/reports`, { method: "POST", form: data });
      setForm({ title: "", report_date: "", notes: "" });
      setFile(null);
      e.target.reset();
      setMessage({ kind: "success", text: "Report uploaded." });
      await reload();
    } catch (err) {
      setMessage({ kind: "error", text: err.message });
    }
  }

  async function removeReport(id) {
    if (!window.confirm("Delete this medical report?")) return;
    await api(`${base}/reports/${id}`, { method: "DELETE" });
    await reload();
  }

  return (
    <section>
      <h1>Reports & history — {patient?.full_name}</h1>
      <Alert kind={message.kind}>{message.text}</Alert>
      <div className="card">
        <h3>Safety checks</h3>
        {checks.length === 0 ? <p className="muted">No safety checks yet.</p> : (
          <table>
            <thead><tr><th>#</th><th>Date</th><th>Medicines</th><th>Result</th><th /></tr></thead>
            <tbody>
              {checks.map((c) => (
                <tr key={c.id}>
                  <td>{c.id}</td>
                  <td>{new Date(c.created_at).toLocaleString()}</td>
                  <td>{c.medicines.join(", ")}</td>
                  <td className="small">{c.overall_status.replaceAll("_", " ").toLowerCase()}</td>
                  <td className="actions">
                    <Link to={`/safety/${c.id}`}>Open</Link>
                    <button className="link" onClick={() => downloadFile(`${base}/safety-checks/${c.id}/report.pdf`, `rxlens-report-${c.id}.pdf`)}>PDF</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="card">
        <h3>Medical reports (lab results, discharge summaries…)</h3>
        <p className="small muted">Stored privately for your records. RxLens does not interpret these documents.</p>
        <form onSubmit={upload}>
          <div className="row">
            <input placeholder="Title *" required minLength={2} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
            <input type="date" value={form.report_date} onChange={(e) => setForm({ ...form, report_date: e.target.value })} />
            <input type="file" accept="image/jpeg,image/png,application/pdf" required onChange={(e) => setFile(e.target.files[0] || null)} />
            <button type="submit" disabled={!file}>Upload</button>
          </div>
        </form>
        <ul className="list">
          {reports.map((r) => (
            <li key={r.id}>
              <strong>{r.title}</strong> <span className="muted small">{r.report_date || r.created_at.slice(0, 10)} · {r.original_filename}</span>
              <button className="link" onClick={() => downloadFile(`${base}/reports/${r.id}/file`, r.original_filename)}>Download</button>
              <button className="link danger" onClick={() => removeReport(r.id)}>Delete</button>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
