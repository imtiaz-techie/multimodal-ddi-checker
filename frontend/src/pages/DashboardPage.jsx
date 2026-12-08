import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";
import { useAuth } from "../auth.jsx";
import Icon from "../components/Icon.jsx";
import ScanIllustration from "../components/ScanIllustration.jsx";
import FeatureArt from "../components/FeatureArt.jsx";
import { num, useLang } from "../i18n.jsx";

export default function DashboardPage() {
  const { patient } = useAuth();
  const { t, lang } = useLang();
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

  if (!patient) return <p>{t("Loading profile…", "প্রোফাইল লোড হচ্ছে…")}</p>;
  const pendingRx = summary?.rx.filter((r) => r.status === "needs_review") || [];

  const activeConditions = summary ? summary.conditions.filter((c) => c.status === "active").length : 0;
  const stats = [
    ["profile", t("Health profile", "স্বাস্থ্য প্রোফাইল"), summary ? num(summary.allergies.length, lang) : "…", t("allergies", "টি অ্যালার্জি"),
      summary ? t(`${activeConditions} active condition(s)`, `${num(activeConditions, lang)}টি চলমান রোগ/অবস্থা`) : "", "/profile", t("Manage profile", "প্রোফাইল দেখুন"), "tone-blue", "profile"],
    ["pill", t("Active medications", "চলমান ওষুধ"), summary ? num(summary.meds.length, lang) : "…", t("medicines", "টি ওষুধ"),
      t("Currently being taken", "এখন খাওয়া হচ্ছে"), "/medications", t("View medications", "ওষুধের তালিকা দেখুন"), "tone-green", "medications"],
    ["rx", t("Prescriptions", "প্রেসক্রিপশন"), summary ? num(summary.rx.length, lang) : "…", t("uploaded", "টি আপলোড"),
      summary ? t(`${pendingRx.length} waiting for review`, `${num(pendingRx.length, lang)}টি যাচাইয়ের অপেক্ষায়`) : "", "/prescriptions", t("Upload or review", "আপলোড বা যাচাই করুন"), "tone-violet", "prescriptions"],
    ["shield", t("Safety checks", "নিরাপত্তা পরীক্ষা"), summary ? num(summary.checks.length, lang) : "…", t("saved", "টি সংরক্ষিত"),
      t("Interactions, allergies, conditions", "প্রতিক্রিয়া, অ্যালার্জি, রোগ"), "/safety", t("Run a safety check", "পরীক্ষা চালান"), "tone-amber", "safety"],
  ];
  const steps = [
    ["profile", t("Health profile", "স্বাস্থ্য প্রোফাইল"), t("Add allergies and conditions", "অ্যালার্জি ও রোগ যোগ করুন"),
      !!summary && summary.allergies.length + summary.conditions.length > 0, "/profile"],
    ["camera", t("Upload", "আপলোড"), t("Photo, PDF or typed prescription", "ছবি, PDF বা টাইপ করা প্রেসক্রিপশন"), !!summary && summary.rx.length > 0, "/prescriptions"],
    ["rx", t("Review & confirm", "যাচাই ও নিশ্চিত"), t("Check every extracted line", "প্রতিটি লাইন মিলিয়ে দেখুন"),
      !!summary && summary.rx.some((r) => r.status === "confirmed"), "/prescriptions"],
    ["shield", t("Safety check", "নিরাপত্তা পরীক্ষা"), t("Interactions, allergies, prices", "প্রতিক্রিয়া, অ্যালার্জি, দাম"), !!summary && summary.checks.length > 0, "/safety"],
  ];
  const doneSteps = steps.filter((st) => st[3]).length;
  const status = health
    ? [
        [t("Database", "ডেটাবেস"), health.database === "ok" ? t("ok", "সচল") : health.database, health.database === "ok"],
        [t("Offline OCR (Tesseract)", "অফলাইন OCR (Tesseract)"), health.ocr_tesseract ? t("available", "আছে") : t("not installed", "ইনস্টল করা নেই"), !!health.ocr_tesseract],
        ["Gemini AI", health.gemini_configured ? t("configured", "চালু") : t("not configured — offline mode", "চালু নেই — অফলাইন মোড"), !!health.gemini_configured],
        [t("Evidence index", "প্রমাণ সূচি"), health.rag_index_chunks > 0 ? t(`${health.rag_index_chunks} monograph chunks`, `${num(health.rag_index_chunks, lang)}টি তথ্যপত্র অংশ`) : t("not built", "তৈরি হয়নি"), health.rag_index_chunks > 0],
      ]
    : [];

  return (
    <section>
      <div className="hero">
        <div className="hero-text">
          <p className="hero-kicker">{t("Welcome to RxLens AI", "RxLens AI তে স্বাগতম")}</p>
          <h1>{t("Hello", "হ্যালো")}, {patient.full_name}</h1>
          <p>{t("Upload a prescription, confirm the medicines, then run a safety check against this health profile.", "প্রেসক্রিপশন আপলোড করুন, ওষুধগুলো নিশ্চিত করুন, তারপর এই স্বাস্থ্য প্রোফাইলের সাথে মিলিয়ে নিরাপত্তা পরীক্ষা চালান।")}</p>
          <div className="hero-actions">
            <Link className="button light" to="/prescriptions"><Icon name="camera" size={18} /> {t("Upload prescription", "প্রেসক্রিপশন আপলোড")}</Link>
            <Link className="button outline-light" to="/safety"><Icon name="shield" size={18} /> {t("Safety check", "নিরাপত্তা পরীক্ষা")}</Link>
          </div>
        </div>
        <ScanIllustration className="hero-illustration" />
      </div>

      <div className="card journey">
        <div className="journey-head">
          <h3><Icon name="spark" size={18} /> {t("Your safety journey", "আপনার নিরাপত্তা যাত্রা")}</h3>
          <span className="journey-count">{num(doneSteps, lang)} / {num(steps.length, lang)} {t("done", "সম্পন্ন")}</span>
        </div>
        <div className="journey-bar"><span style={{ width: `${(doneSteps / steps.length) * 100}%` }} /></div>
        <ol className="steps">
          {steps.map(([icon, title, text, done, to], i) => (
            <li key={title} className={done ? "done" : ""}>
              <Link to={to}>
                <span className="step-icon">{done ? "✓" : <Icon name={icon} size={18} />}</span>
                <span className="step-num">{t("Step", "ধাপ")} {num(i + 1, lang)}</span>
                <strong>{title}</strong>
                <span className="small muted">{text}</span>
              </Link>
            </li>
          ))}
        </ol>
      </div>

      {pendingRx.length > 0 && (
        <div className="alert alert-warning">
          {t(`${pendingRx.length} prescription(s) need your review before they can be used in a safety check.`, `${num(pendingRx.length, lang)}টি প্রেসক্রিপশন নিরাপত্তা পরীক্ষায় ব্যবহারের আগে আপনার যাচাই প্রয়োজন।`)}{" "}
          <Link to={`/prescriptions/${pendingRx[0].id}`}>{t("Review now", "এখনই যাচাই করুন")}</Link>
        </div>
      )}

      <div className="grid stats">
        {stats.map(([icon, title, value, unit, sub, to, cta, tone, art]) => (
          <Link key={title} to={to} className={`card stat ${tone}`}>
            <span className="stat-icon"><Icon name={icon} size={22} /></span>
            <span className="stat-title">{title}</span>
            <span className="stat-value">{value} <small>{unit}</small></span>
            <span className="stat-sub">{sub}</span>
            <span className="stat-cta">{cta} <Icon name="arrow" size={15} /></span>
            <FeatureArt name={art} className="stat-art" />
          </Link>
        ))}
      </div>

      <div className="card">
        <h3><Icon name="server" size={18} /> {t("System status", "সিস্টেমের অবস্থা")}</h3>
        {health ? (
          <ul className="status-list">
            {status.map(([label, value, ok]) => (
              <li key={label}>
                <span className={`dot ${ok ? "ok" : "warn"}`} />
                <span>{label}</span>
                <span className="muted">{value}</span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="muted">{t("Backend not reachable.", "সার্ভারে সংযোগ পাওয়া যাচ্ছে না।")}</p>
        )}
      </div>
    </section>
  );
}
