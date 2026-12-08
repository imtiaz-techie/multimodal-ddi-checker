import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, downloadFile } from "../api.js";
import { useAuth } from "../auth.jsx";
import Alert from "../components/Alert.jsx";
import PageBanner from "../components/PageBanner.jsx";
import { formatDateTime, useLang } from "../i18n.jsx";
import { STATUS_BN } from "../safetyText.js";

export default function HistoryPage() {
  const { patient } = useAuth();
  const { t, lang } = useLang();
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
      setMessage({ kind: "success", text: t("Report uploaded.", "রিপোর্ট আপলোড হয়েছে।") });
      await reload();
    } catch (err) {
      setMessage({ kind: "error", text: err.message });
    }
  }

  async function removeReport(id) {
    if (!window.confirm(t("Delete this medical report?", "এই মেডিকেল রিপোর্ট মুছে ফেলবেন?"))) return;
    await api(`${base}/reports/${id}`, { method: "DELETE" });
    await reload();
  }

  return (
    <section>
      <PageBanner art="history" kicker={t("Reports & history", "রিপোর্ট ও ইতিহাস")} title={patient?.full_name}>
        {t("Saved safety checks, PDF reports and uploaded medical reports.", "সংরক্ষিত নিরাপত্তা পরীক্ষা, রিপোর্ট এবং আপলোড করা মেডিকেল রিপোর্ট।")}
      </PageBanner>
      <Alert kind={message.kind}>{message.text}</Alert>
      <div className="card">
        <h3>{t("Safety checks", "নিরাপত্তা পরীক্ষা")}</h3>
        {checks.length === 0 ? <p className="muted">{t("No safety checks yet.", "এখনো কোনো নিরাপত্তা পরীক্ষা হয়নি।")}</p> : (
          <table>
            <thead><tr><th>#</th><th>{t("Date", "তারিখ")}</th><th>{t("Medicines", "ওষুধ")}</th><th>{t("Result", "ফলাফল")}</th><th /></tr></thead>
            <tbody>
              {checks.map((c) => (
                <tr key={c.id}>
                  <td>{c.id}</td>
                  <td>{formatDateTime(c.created_at, lang)}</td>
                  <td>{c.medicines.join(", ")}</td>
                  <td className="small">{lang === "bn" ? STATUS_BN[c.overall_status] || c.overall_status : c.overall_status.replaceAll("_", " ").toLowerCase()}</td>
                  <td className="actions">
                    <Link to={`/safety/${c.id}`}>{t("Open", "খুলুন")}</Link>
                    <Link to={`/safety/${c.id}/report`}>{t("Easy report", "সহজ রিপোর্ট")}</Link>
                    <button className="link" onClick={() => downloadFile(`${base}/safety-checks/${c.id}/report.pdf`, `rxlens-report-${c.id}.pdf`)}>{t("PDF (English)", "PDF (ইংরেজি)")}</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="card">
        <h3>{t("Medical reports (lab results, discharge summaries…)", "মেডিকেল রিপোর্ট (ল্যাব টেস্ট, ছাড়পত্র…)")}</h3>
        <p className="small muted">{t("Stored privately for your records. RxLens does not interpret these documents.", "আপনার রেকর্ডের জন্য গোপনে সংরক্ষিত। RxLens এই ডকুমেন্টগুলো বিশ্লেষণ করে না।")}</p>
        <form onSubmit={upload}>
          <div className="row">
            <input placeholder={t("Title *", "শিরোনাম *")} required minLength={2} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
            <input type="date" value={form.report_date} onChange={(e) => setForm({ ...form, report_date: e.target.value })} />
            <input type="file" accept="image/jpeg,image/png,application/pdf" required onChange={(e) => setFile(e.target.files[0] || null)} />
            <button type="submit" disabled={!file}>{t("Upload", "আপলোড")}</button>
          </div>
        </form>
        <ul className="list">
          {reports.map((r) => (
            <li key={r.id}>
              <strong>{r.title}</strong> <span className="muted small">{r.report_date || r.created_at.slice(0, 10)} · {r.original_filename}</span>
              <button className="link" onClick={() => downloadFile(`${base}/reports/${r.id}/file`, r.original_filename)}>{t("Download", "ডাউনলোড")}</button>
              <button className="link danger" onClick={() => removeReport(r.id)}>{t("Delete", "মুছুন")}</button>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
