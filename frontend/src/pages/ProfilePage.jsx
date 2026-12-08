import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";
import { useAuth } from "../auth.jsx";
import Alert from "../components/Alert.jsx";
import PageBanner from "../components/PageBanner.jsx";
import { useLang } from "../i18n.jsx";

export default function ProfilePage() {
  const { patient, loadPatients, setPatientId } = useAuth();
  const { t } = useLang();
  const [details, setDetails] = useState(null);
  const [allergies, setAllergies] = useState([]);
  const [conditions, setConditions] = useState([]);
  const [allergyForm, setAllergyForm] = useState({ substance: "", reaction: "", severity: "" });
  const [conditionForm, setConditionForm] = useState({ name: "", diagnosed_on: "" });
  const [family, setFamily] = useState({ full_name: "", relationship_to_owner: "child", date_of_birth: "" });
  const [message, setMessage] = useState({ kind: "info", text: "" });

  const base = patient ? `/patients/${patient.id}` : null;
  const reload = useCallback(async () => {
    if (!base) return;
    const [a, c] = await Promise.all([api(`${base}/allergies`), api(`${base}/conditions`)]);
    setAllergies(a);
    setConditions(c);
  }, [base]);

  useEffect(() => {
    if (patient) {
      setDetails({
        full_name: patient.full_name,
        date_of_birth: patient.date_of_birth || "",
        sex: patient.sex || "",
        notes: patient.notes || "",
      });
      reload();
    }
  }, [patient, reload]);

  const run = (fn, ok) => async (e) => {
    e?.preventDefault();
    setMessage({ text: "" });
    try {
      await fn();
      if (ok) setMessage({ kind: "success", text: ok });
    } catch (err) {
      setMessage({ kind: "error", text: err.message });
    }
  };

  if (!patient || !details) return <p>{t("Loading…", "লোড হচ্ছে…")}</p>;

  const clean = (obj) => Object.fromEntries(Object.entries(obj).map(([k, v]) => [k, v === "" ? null : v]));

  return (
    <section>
      <PageBanner art="profile" kicker={t("Health profile", "স্বাস্থ্য প্রোফাইল")} title={patient.full_name}>
        {t("Allergies and conditions recorded here are used in every safety check.", "এখানে লেখা অ্যালার্জি ও রোগের তথ্য প্রতিটি নিরাপত্তা পরীক্ষায় ব্যবহার হয়।")}
      </PageBanner>
      <Alert kind={message.kind}>{message.text}</Alert>

      <form className="card" onSubmit={run(async () => {
        await api(base, { method: "PATCH", body: clean(details) });
        await loadPatients();
      }, t("Profile saved.", "প্রোফাইল সংরক্ষণ হয়েছে।"))}>
        <h3>{t("Personal details", "ব্যক্তিগত তথ্য")}</h3>
        <div className="row">
          <label>{t("Name", "নাম")}<input value={details.full_name} required
            onChange={(e) => setDetails({ ...details, full_name: e.target.value })} /></label>
          <label>{t("Date of birth", "জন্ম তারিখ")}<input type="date" value={details.date_of_birth}
            onChange={(e) => setDetails({ ...details, date_of_birth: e.target.value })} /></label>
          <label>{t("Sex", "লিঙ্গ")}
            <select value={details.sex} onChange={(e) => setDetails({ ...details, sex: e.target.value })}>
              <option value="">—</option><option value="female">{t("Female", "নারী")}</option><option value="male">{t("Male", "পুরুষ")}</option>
              <option value="other">{t("Other", "অন্যান্য")}</option><option value="unspecified">{t("Prefer not to say", "বলতে চাই না")}</option>
            </select>
          </label>
        </div>
        <label>{t("Notes / medical history", "নোট / আগের রোগের ইতিহাস")}<textarea rows={2} value={details.notes}
          onChange={(e) => setDetails({ ...details, notes: e.target.value })} /></label>
        <button type="submit">{t("Save details", "সংরক্ষণ করুন")}</button>
      </form>

      <div className="grid two">
        <div className="card">
          <h3>{t("Allergies", "অ্যালার্জি")}</h3>
          {allergies.length === 0 && <p className="muted">{t("No allergies recorded. Allergy screening needs this information.", "কোনো অ্যালার্জি লেখা নেই। অ্যালার্জি পরীক্ষার জন্য এই তথ্য দরকার।")}</p>}
          <ul className="list">
            {allergies.map((a) => (
              <li key={a.id}>
                <strong>{a.substance}</strong> {a.reaction && `— ${a.reaction}`} {a.severity && <em>({a.severity})</em>}
                <button className="link danger" onClick={run(async () => {
                  await api(`${base}/allergies/${a.id}`, { method: "DELETE" });
                  await reload();
                })}>{t("Remove", "মুছুন")}</button>
              </li>
            ))}
          </ul>
          <form onSubmit={run(async () => {
            await api(`${base}/allergies`, { method: "POST", body: clean(allergyForm) });
            setAllergyForm({ substance: "", reaction: "", severity: "" });
            await reload();
          })}>
            <div className="row">
              <input placeholder={t("Substance, e.g. penicillin", "কিসে অ্যালার্জি, যেমন penicillin")} value={allergyForm.substance} required minLength={2}
                onChange={(e) => setAllergyForm({ ...allergyForm, substance: e.target.value })} />
              <input placeholder={t("Reaction (optional)", "কী সমস্যা হয় (ঐচ্ছিক)")} value={allergyForm.reaction}
                onChange={(e) => setAllergyForm({ ...allergyForm, reaction: e.target.value })} />
              <select value={allergyForm.severity} onChange={(e) => setAllergyForm({ ...allergyForm, severity: e.target.value })}>
                <option value="">{t("Severity", "তীব্রতা")}</option><option value="mild">{t("Mild", "হালকা")}</option><option value="moderate">{t("Moderate", "মাঝারি")}</option>
                <option value="severe">{t("Severe", "তীব্র")}</option><option value="unknown">{t("Unknown", "জানা নেই")}</option>
              </select>
              <button type="submit">{t("Add", "যোগ করুন")}</button>
            </div>
          </form>
        </div>

        <div className="card">
          <h3>{t("Diagnoses / conditions", "রোগ / শারীরিক অবস্থা")}</h3>
          {conditions.length === 0 && <p className="muted">{t("No conditions recorded.", "কোনো রোগ লেখা নেই।")}</p>}
          <ul className="list">
            {conditions.map((c) => (
              <li key={c.id}>
                <strong>{c.name}</strong> <span className={`badge ${c.status === "active" ? "sev-moderate" : "sev-neutral"}`}>{c.status === "active" ? t("active", "চলমান") : t("resolved", "সেরে গেছে")}</span>
                {c.diagnosed_on && <span className="muted small"> {t("since", "থেকে:")} {c.diagnosed_on}</span>}
                <button className="link" onClick={run(async () => {
                  await api(`${base}/conditions/${c.id}`, { method: "PATCH",
                    body: { status: c.status === "active" ? "resolved" : "active" } });
                  await reload();
                })}>{c.status === "active" ? t("Mark resolved", "সেরে গেছে চিহ্নিত করুন") : t("Mark active", "চলমান চিহ্নিত করুন")}</button>
                <button className="link danger" onClick={run(async () => {
                  await api(`${base}/conditions/${c.id}`, { method: "DELETE" });
                  await reload();
                })}>{t("Remove", "মুছুন")}</button>
              </li>
            ))}
          </ul>
          <form onSubmit={run(async () => {
            await api(`${base}/conditions`, { method: "POST", body: clean(conditionForm) });
            setConditionForm({ name: "", diagnosed_on: "" });
            await reload();
          })}>
            <div className="row">
              <input placeholder={t("Condition, e.g. chronic kidney disease", "রোগ, যেমন chronic kidney disease")} value={conditionForm.name} required minLength={2}
                onChange={(e) => setConditionForm({ ...conditionForm, name: e.target.value })} />
              <input type="date" value={conditionForm.diagnosed_on} title={t("Diagnosed on", "রোগ ধরা পড়ার তারিখ")}
                onChange={(e) => setConditionForm({ ...conditionForm, diagnosed_on: e.target.value })} />
              <button type="submit">{t("Add", "যোগ করুন")}</button>
            </div>
          </form>
        </div>
      </div>

      <form className="card" onSubmit={run(async () => {
        const created = await api("/patients", { method: "POST", body: clean(family) });
        setFamily({ full_name: "", relationship_to_owner: "child", date_of_birth: "" });
        await loadPatients();
        setPatientId(created.id);
      }, t("Family profile created and selected.", "পরিবারের সদস্যের প্রোফাইল তৈরি ও নির্বাচন করা হয়েছে।"))}>
        <h3>{t("Add a family member", "পরিবারের সদস্য যোগ করুন")}</h3>
        <p className="muted small">{t("Each family member has a separate, private health record. Switch with the “Viewing patient” selector at the top.", "পরিবারের প্রত্যেক সদস্যের আলাদা, গোপন স্বাস্থ্য রেকর্ড থাকে। উপরের “যার তথ্য দেখছেন” তালিকা থেকে বদলান।")}</p>
        <div className="row">
          <input placeholder={t("Full name", "পুরো নাম")} value={family.full_name} required
            onChange={(e) => setFamily({ ...family, full_name: e.target.value })} />
          <select value={family.relationship_to_owner}
            onChange={(e) => setFamily({ ...family, relationship_to_owner: e.target.value })}>
            {[["child", "সন্তান"], ["parent", "বাবা/মা"], ["spouse", "স্বামী/স্ত্রী"], ["sibling", "ভাই/বোন"], ["other", "অন্যান্য"]].map(([r, b]) => <option key={r} value={r}>{t(r, b)}</option>)}
          </select>
          <input type="date" value={family.date_of_birth}
            onChange={(e) => setFamily({ ...family, date_of_birth: e.target.value })} />
          <button type="submit">{t("Add profile", "প্রোফাইল যোগ করুন")}</button>
        </div>
      </form>
    </section>
  );
}
