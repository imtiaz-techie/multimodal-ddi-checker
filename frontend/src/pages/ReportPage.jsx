import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api.js";
import { useAuth } from "../auth.jsx";
import Alert from "../components/Alert.jsx";
import { DISCLAIMER } from "../components/Disclaimer.jsx";
import Icon from "../components/Icon.jsx";
import SafetyResults from "../components/SafetyResults.jsx";
import { formatDateTime, LanguageToggle, num, useLang } from "../i18n.jsx";
import { DISCLAIMER_BN, STATUS_BN } from "../safetyText.js";

// Plain-language summary built only from the counts in the saved result.
function summaryLines(r, t, lang) {
  const n = (v) => num(v, lang);
  const meds = r.consolidated_medications.length + (r.unconfirmed_medicines?.length || 0);
  const lines = [
    t(`${meds} medicine(s) were checked.`, `মোট ${n(meds)}টি ওষুধ পরীক্ষা করা হয়েছে।`),
  ];
  const add = (count, en, bn) => count > 0 && lines.push(t(`${count} ${en}`, `${n(count)}টি ${bn}`));
  add(r.ddi_alerts.length, "known drug–drug interaction(s) found.", "পরিচিত ওষুধ-ওষুধ প্রতিক্রিয়া পাওয়া গেছে।");
  add(r.monograph_mentions.length, "possible interaction(s) mentioned in medicine information sheets.", "সম্ভাব্য প্রতিক্রিয়ার উল্লেখ ওষুধের তথ্যপত্রে আছে।");
  add(r.duplicate_therapy_alerts.length, "possible duplicate medicine(s).", "একই ধরনের ওষুধ একাধিকবার থাকার সম্ভাবনা।");
  add(r.allergy_alerts.length, "allergy warning(s).", "অ্যালার্জি সতর্কতা।");
  add(r.condition_warnings.length, "warning(s) related to the patient's conditions.", "রোগীর রোগ/অবস্থা সংক্রান্ত সতর্কতা।");
  add(r.unconfirmed_medicines?.length || 0, "medicine(s) could not be identified and were NOT checked.", "ওষুধ শনাক্ত করা যায়নি, তাই পরীক্ষা করা হয়নি।");
  if (lines.length === 1)
    lines.push(t("No warning was found in the available data. This does NOT prove the combination is safe.",
      "উপলব্ধ তথ্যে কোনো সতর্কতা পাওয়া যায়নি। এর মানে এই নয় যে ওষুধগুলো একসাথে নিরাপদ।"));
  return lines;
}

export default function ReportPage() {
  const { checkId } = useParams();
  const { patient } = useAuth();
  const { t, lang } = useLang();
  const [r, setR] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!patient) return;
    api(`/patients/${patient.id}/safety-checks/${checkId}`).then(setR).catch((e) => setError(e.message));
  }, [patient, checkId]);

  if (error) return <Alert kind="error">{error}</Alert>;
  if (!r) return <div className="center muted"><span className="spinner" /> {t("Loading…", "লোড হচ্ছে…")}</div>;

  const p = r.patient || {};
  const steps = [
    t("Show this report to your doctor or pharmacist.", "এই রিপোর্টটি আপনার চিকিৎসক বা ফার্মাসিস্টকে দেখান।"),
    t("Do not stop, start or change any medicine on your own.", "নিজে থেকে কোনো ওষুধ বন্ধ, শুরু বা পরিবর্তন করবেন না।"),
    t("If you notice unusual bleeding, severe dizziness, rash, breathing difficulty or any serious problem, seek medical help immediately.",
      "অস্বাভাবিক রক্তক্ষরণ, তীব্র মাথা ঘোরা, র‍্যাশ, শ্বাসকষ্ট বা কোনো গুরুতর সমস্যা দেখা দিলে সঙ্গে সঙ্গে চিকিৎসা নিন।"),
    t("Keep your allergy and disease list up to date so the next check is more complete.",
      "আপনার অ্যালার্জি ও রোগের তালিকা হালনাগাদ রাখুন, যাতে পরের পরীক্ষা আরও সম্পূর্ণ হয়।"),
  ];

  return (
    <section className="report-page">
      <div className="report-toolbar no-print">
        <Link to={`/safety/${r.id}`}>← {t("Back to result", "ফলাফলে ফিরে যান")}</Link>
        <div className="report-toolbar-actions">
          <LanguageToggle />
          <button onClick={() => window.print()}><Icon name="history" size={17} /> {t("Print / Save as PDF", "প্রিন্ট / PDF হিসেবে সংরক্ষণ")}</button>
        </div>
      </div>
      <p className="small muted no-print">
        {t("Tip: in the print window choose “Save as PDF” as the printer.", "টিপস: প্রিন্ট উইন্ডোতে প্রিন্টার হিসেবে “Save as PDF” বেছে নিন।")}
      </p>

      <article className="report-sheet">
        <header className="report-head">
          <div className="report-brand">
            <span className="logo-mark"><Icon name="logo" size={20} /></span>
            <div>
              <strong>RxLens AI</strong>
              <span>{t("Medicine safety report", "ওষুধ নিরাপত্তা রিপোর্ট")}</span>
            </div>
          </div>
          <div className="report-meta">
            <div>{t("Report", "রিপোর্ট")} #{num(r.id, lang)}</div>
            <div>{formatDateTime(r.created_at, lang)}</div>
          </div>
        </header>

        <div className="report-grid">
          <div><span>{t("Patient", "রোগী")}</span><strong>{p.full_name || patient?.full_name}</strong></div>
          <div><span>{t("Date of birth", "জন্ম তারিখ")}</span><strong>{p.date_of_birth || "—"}</strong></div>
          <div><span>{t("Allergies", "অ্যালার্জি")}</span><strong>{p.allergies?.length ? p.allergies.join(", ") : t("none recorded", "লেখা নেই")}</strong></div>
          <div><span>{t("Conditions", "রোগ/অবস্থা")}</span><strong>{p.conditions?.length ? p.conditions.join(", ") : t("none recorded", "লেখা নেই")}</strong></div>
        </div>

        <div className="report-box">
          <h3>{t("Summary in simple words", "সহজ ভাষায় সারাংশ")}</h3>
          <p className="report-status"><strong>{lang === "bn" ? STATUS_BN[r.overall_status] || r.overall_label : r.overall_label}</strong></p>
          <ul>{summaryLines(r, t, lang).map((l, i) => <li key={i}>{l}</li>)}</ul>
        </div>

        <div className="report-box report-next">
          <h3>{t("What should you do now?", "এখন আপনার কী করা উচিত?")}</h3>
          <ol>{steps.map((s, i) => <li key={i}>{s}</li>)}</ol>
        </div>

        <h3 className="report-section-title">{t("Detailed findings", "বিস্তারিত ফলাফল")}</h3>
        <SafetyResults result={r} />

        <footer className="report-foot">
          <strong>{t("Medical disclaimer", "চিকিৎসা সংক্রান্ত সতর্কতা")}:</strong> {t(DISCLAIMER, DISCLAIMER_BN)}
          <div className="small muted">
            {t("Generated by RxLens AI from the bundled Bangladeshi medicine dataset and a limited rule set.",
              "RxLens AI সংযুক্ত বাংলাদেশি ওষুধ ডেটাসেট ও সীমিত নিয়মের তালিকা থেকে এই রিপোর্ট তৈরি করেছে।")}
          </div>
        </footer>
      </article>
    </section>
  );
}
