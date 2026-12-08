import { useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import Icon from "../components/Icon.jsx";
import { api, downloadFile } from "../api.js";
import { useAuth } from "../auth.jsx";
import Alert from "../components/Alert.jsx";
import SafetyResults from "../components/SafetyResults.jsx";
import PageBanner from "../components/PageBanner.jsx";
import { num, useLang } from "../i18n.jsx";

export default function SafetyCheckPage() {
  const { patient } = useAuth();
  const { t, lang } = useLang();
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
      <PageBanner art="safety" kicker={t("Safety check", "নিরাপত্তা পরীক্ষা")} title={patient?.full_name}>
        {t("Drug interactions, duplicate therapy, allergies and conditions, with cited evidence.", "ওষুধ-ওষুধ প্রতিক্রিয়া, একই ওষুধ দুবার, অ্যালার্জি ও রোগ — তথ্যসূত্রসহ।")}
      </PageBanner>
      {!checkId && (
        <form className="card" onSubmit={run}>
          <label className="inline">
            <input type="checkbox" checked={form.include_active_medications}
              onChange={(e) => setForm({ ...form, include_active_medications: e.target.checked })} />
            {t("Include active medications", "চলমান ওষুধগুলোও ধরুন")} ({num(activeCount, lang)})
          </label>
          <label>
            {t("Confirmed prescription", "নিশ্চিত করা প্রেসক্রিপশন")}
            <select value={form.prescription_id} onChange={(e) => setForm({ ...form, prescription_id: e.target.value })}>
              <option value="">— {t("none", "কোনোটি না")} —</option>
              {prescriptions.map((p) => (
                <option key={p.id} value={p.id}>
                  #{p.id} {p.issued_on || p.created_at.slice(0, 10)} — {p.items.filter((i) => i.confirmed).map((i) => i.medicine_query).join(", ")}
                </option>
              ))}
            </select>
          </label>
          <label>
            {t("Other medicines to check (one per line, optional)", "আরও যে ওষুধ পরীক্ষা করবেন (প্রতি লাইনে একটি, ঐচ্ছিক)")}
            <textarea rows={3} value={form.extra} onChange={(e) => setForm({ ...form, extra: e.target.value })}
              placeholder={"Ecosprin 75mg\nalcohol"} />
          </label>
          <label className="inline">
            <input type="checkbox" checked={form.explain} onChange={(e) => setForm({ ...form, explain: e.target.checked })} />
            {t("Retrieve supporting evidence from the medicine monographs (RAG)", "ওষুধের তথ্যপত্র থেকে প্রমাণ খুঁজে আনুন (RAG)")}
          </label>
          <button type="submit" disabled={busy}>{busy ? t("Analysing…", "পরীক্ষা চলছে…") : t("Run safety check", "নিরাপত্তা পরীক্ষা চালান")}</button>
        </form>
      )}
      <Alert kind="error">{error}</Alert>
      {result && (
        <>
          <div className="row">
            <button onClick={() => downloadFile(`${base}/safety-checks/${result.id}/report.pdf`, `rxlens-report-${result.id}.pdf`)}>
              {t("Download PDF (English)", "PDF ডাউনলোড (ইংরেজি)")}
            </button>
            <Link className="button" to={`/safety/${result.id}/report`}><Icon name="history" size={17} /> {t("Easy report (Bangla / English)", "সহজ রিপোর্ট (বাংলা / ইংরেজি)")}</Link>
            <span className="muted small">{t("Saved as check", "সংরক্ষিত পরীক্ষা")} #{num(result.id, lang)}</span>
          </div>
          <SafetyResults result={result} />
        </>
      )}
    </section>
  );
}
