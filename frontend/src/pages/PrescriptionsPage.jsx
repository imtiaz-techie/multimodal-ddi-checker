import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api.js";
import { useAuth } from "../auth.jsx";
import Alert from "../components/Alert.jsx";
import PageBanner from "../components/PageBanner.jsx";
import { useLang } from "../i18n.jsx";

export default function PrescriptionsPage() {
  const { patient } = useAuth();
  const { t } = useLang();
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
      <PageBanner art="prescriptions" kicker={t("Prescriptions", "প্রেসক্রিপশন")} title={patient?.full_name}>
        {t("Upload a photo or PDF, or type the prescription. Every extracted line is reviewed before use.", "ছবি বা PDF আপলোড করুন, অথবা প্রেসক্রিপশন টাইপ করুন। ব্যবহারের আগে প্রতিটি লাইন আপনি যাচাই করবেন।")}
      </PageBanner>
      <Alert kind="error">{error}</Alert>
      <div className="card">
        <h3>{t("Prescription details (optional)", "প্রেসক্রিপশনের তথ্য (ঐচ্ছিক)")}</h3>
        <div className="row">
          <input placeholder={t("Prescriber / doctor", "চিকিৎসকের নাম")} value={meta.prescriber}
            onChange={(e) => setMeta({ ...meta, prescriber: e.target.value })} />
          <label className="inline">{t("Issued on", "তারিখ")} <input type="date" value={meta.issued_on}
            onChange={(e) => setMeta({ ...meta, issued_on: e.target.value })} /></label>
        </div>
      </div>
      <div className="grid two">
        <form className="card" onSubmit={upload}>
          <h3>{t("Upload a photo or PDF", "ছবি বা PDF আপলোড করুন")}</h3>
          <p className="muted small">{t("JPEG, PNG or PDF, up to 10 MB. Text is extracted automatically and you review every line before it is used.", "JPEG, PNG বা PDF, সর্বোচ্চ ১০ MB। লেখা স্বয়ংক্রিয়ভাবে পড়া হয়, আর ব্যবহারের আগে প্রতিটি লাইন আপনি যাচাই করেন।")}</p>
          {health?.gemini_configured && (
            <p className="small alert alert-info">{t("Gemini Vision is enabled: the uploaded image is sent to Google's Gemini API for reading.", "Gemini Vision চালু আছে: আপলোড করা ছবি পড়ার জন্য Google এর Gemini API তে পাঠানো হয়।")}</p>
          )}
          <input type="file" accept="image/jpeg,image/png,application/pdf" onChange={(e) => setFile(e.target.files[0] || null)} />
          <button type="submit" disabled={!file || busy}>{busy ? t("Reading prescription…", "প্রেসক্রিপশন পড়া হচ্ছে…") : t("Upload & extract", "আপলোড ও পড়ুন")}</button>
        </form>
        <form className="card" onSubmit={fromText}>
          <h3>{t("Or type / paste the prescription", "অথবা প্রেসক্রিপশন টাইপ / পেস্ট করুন")}</h3>
          <textarea rows={6} value={text} onChange={(e) => setText(e.target.value)} minLength={2} required
            placeholder={"Tab. Napa 500mg 1+0+1 x 5 days\nCap. Seclo 20mg 0+1+0"} />
          <button type="submit" disabled={busy || text.trim().length < 2}>{t("Extract medicines", "ওষুধ বের করুন")}</button>
        </form>
      </div>
      <div className="card">
        <h3>{t("History", "আগের প্রেসক্রিপশন")}</h3>
        {list.length === 0 ? <p className="muted">{t("No prescriptions yet.", "এখনো কোনো প্রেসক্রিপশন নেই।")}</p> : (
          <table>
            <thead><tr><th>#</th><th>{t("Date", "তারিখ")}</th><th>{t("Source", "উৎস")}</th><th>{t("Prescriber", "চিকিৎসক")}</th><th>{t("Medicines", "ওষুধ")}</th><th>{t("Status", "অবস্থা")}</th><th /></tr></thead>
            <tbody>
              {list.map((rx) => (
                <tr key={rx.id}>
                  <td>{rx.id}</td>
                  <td>{rx.issued_on || rx.created_at.slice(0, 10)}</td>
                  <td>{rx.input_type}{rx.ocr_engine ? ` (${rx.ocr_engine})` : ""}</td>
                  <td>{rx.prescriber || "—"}</td>
                  <td>{rx.items.filter((i) => !i.excluded).map((i) => i.medicine_query).join(", ") || "—"}</td>
                  <td><span className={`badge ${rx.status === "confirmed" ? "sev-minor" : rx.status === "failed" ? "sev-major" : "sev-review"}`}>{({ confirmed: t("confirmed", "নিশ্চিত"), needs_review: t("needs review", "যাচাই বাকি"), failed: t("failed", "ব্যর্থ") })[rx.status] || rx.status}</span></td>
                  <td><Link to={`/prescriptions/${rx.id}`}>{rx.status === "needs_review" ? t("Review", "যাচাই করুন") : t("Open", "খুলুন")}</Link></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </section>
  );
}
