import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";
import { useAuth } from "../auth.jsx";
import Alert from "../components/Alert.jsx";
import PageBanner from "../components/PageBanner.jsx";
import { useLang } from "../i18n.jsx";

const EMPTY = { name: "", strength: "", dosage_form: "", dose: "", frequency: "", duration: "" };

export default function MedicationsPage() {
  const { patient } = useAuth();
  const { t } = useLang();
  const [meds, setMeds] = useState([]);
  const [form, setForm] = useState(EMPTY);
  const [uncertain, setUncertain] = useState(null);
  const [message, setMessage] = useState({ text: "" });
  const base = patient ? `/patients/${patient.id}` : null;

  const reload = useCallback(async () => {
    if (base) setMeds(await api(`${base}/medications`));
  }, [base]);
  useEffect(() => {
    reload();
  }, [reload]);

  async function add(e, confirmUncertain = false) {
    e?.preventDefault();
    setMessage({ text: "" });
    const body = Object.fromEntries(Object.entries(form).map(([k, v]) => [k, v.trim() || null]));
    try {
      const res = await api(`${base}/medications${confirmUncertain ? "?confirm_uncertain=true" : ""}`, {
        method: "POST", body,
      });
      setForm(EMPTY);
      setUncertain(null);
      const r = res.resolution;
      setMessage({
        kind: r.needs_review ? "warning" : "success",
        text: t("Added", "যোগ হয়েছে:") + ` ${res.medication.name}${res.medication.generic ? ` (${res.medication.generic})` : ""}.` +
          (r.reasons?.length ? ` ${t("Note", "নোট")}: ${r.reasons.join(" ")}` : ""),
      });
      await reload();
    } catch (err) {
      if (err.status === 422 && err.detail?.candidates) setUncertain(err.detail);
      else setMessage({ kind: "error", text: err.message });
    }
  }

  async function update(id, body) {
    await api(`${base}/medications/${id}`, { method: "PATCH", body });
    await reload();
  }

  async function remove(id) {
    if (!window.confirm(t("Delete this medication record?", "এই ওষুধের রেকর্ড মুছে ফেলবেন?"))) return;
    await api(`${base}/medications/${id}`, { method: "DELETE" });
    await reload();
  }

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  return (
    <section>
      <PageBanner art="medications" kicker={t("Medications", "চলমান ওষুধ")} title={patient?.full_name}>
        {t("Medicines currently being taken, added by hand or from a confirmed prescription.", "এখন যে ওষুধগুলো খাওয়া হচ্ছে — হাতে যোগ করা বা নিশ্চিত প্রেসক্রিপশন থেকে আসা।")}
      </PageBanner>
      <Alert kind={message.kind}>{message.text}</Alert>
      <form className="card" onSubmit={add}>
        <h3>{t("Add a medicine manually", "নিজে ওষুধ যোগ করুন")}</h3>
        <div className="row">
          <input placeholder={t("Brand or generic name *", "ব্র্যান্ড বা জেনেরিক নাম *")} value={form.name} onChange={set("name")} required minLength={2} />
          <input placeholder={t("Strength, e.g. 500 mg", "শক্তি, যেমন 500 mg")} value={form.strength} onChange={set("strength")} />
          <input placeholder={t("Form, e.g. tablet", "ধরন, যেমন ট্যাবলেট")} value={form.dosage_form} onChange={set("dosage_form")} />
        </div>
        <div className="row">
          <input placeholder={t("Dose, e.g. 1 tab", "মাত্রা, যেমন ১টি")} value={form.dose} onChange={set("dose")} />
          <input placeholder={t("Frequency, e.g. 1+0+1", "কতবার, যেমন 1+0+1")} value={form.frequency} onChange={set("frequency")} />
          <input placeholder={t("Duration, e.g. 7 days", "কতদিন, যেমন ৭ দিন")} value={form.duration} onChange={set("duration")} />
          <button type="submit">{t("Add", "যোগ করুন")}</button>
        </div>
        {uncertain && (
          <div className="alert alert-warning">
            <p><strong>“{form.name}” {t("could not be confirmed.", "নিশ্চিত করা যায়নি।")}</strong> {uncertain.reasons?.join(" ")}</p>
            {uncertain.candidates?.length > 0 && (
              <p>
                {t("Did you mean:", "আপনি কি এটা বোঝাতে চেয়েছেন:")}{" "}
                {uncertain.candidates.map((c) => (
                  <button type="button" key={c.name} className="chip" onClick={() => { setForm({ ...form, name: c.name }); setUncertain(null); }}>
                    {c.name} {c.generic && <span className="muted">({c.generic})</span>}
                  </button>
                ))}
              </p>
            )}
            <button type="button" className="secondary" onClick={(e) => add(e, true)}>
              {t("Save as typed (unverified — it will not be checked for interactions)", "যেভাবে লিখেছি সেভাবে সংরক্ষণ (অযাচাইকৃত — এটি প্রতিক্রিয়ার জন্য পরীক্ষা হবে না)")}
            </button>
          </div>
        )}
      </form>

      <div className="card">
        <h3>{t("Medication list", "ওষুধের তালিকা")}</h3>
        {meds.length === 0 ? <p className="muted">{t("No medications recorded.", "কোনো ওষুধ লেখা নেই।")}</p> : (
          <table>
            <thead><tr><th>{t("Name", "নাম")}</th><th>{t("Generic", "জেনেরিক")}</th><th>{t("Strength / form", "শক্তি / ধরন")}</th><th>{t("Dose · frequency · duration", "মাত্রা · কতবার · কতদিন")}</th><th>{t("Source", "উৎস")}</th><th>{t("Status", "অবস্থা")}</th><th /></tr></thead>
            <tbody>
              {meds.map((m) => (
                <tr key={m.id} className={m.status === "stopped" ? "muted" : ""}>
                  <td>{m.brand || m.name}{m.match_status === "unverified" && <span className="badge sev-review">{t("unverified", "অযাচাইকৃত")}</span>}</td>
                  <td>{m.generic || "—"}</td>
                  <td>{[m.strength, m.dosage_form].filter(Boolean).join(" · ") || "—"}</td>
                  <td>{[m.dose, m.frequency, m.duration].filter(Boolean).join(" · ") || "—"}</td>
                  <td>{m.source}</td>
                  <td>{m.status === "active" ? t("active", "চলমান") : t("stopped", "বন্ধ")}{m.end_date && m.status === "stopped" ? ` (${m.end_date})` : ""}</td>
                  <td className="actions">
                    <button className="link" onClick={() => update(m.id, { status: m.status === "active" ? "stopped" : "active" })}>
                      {m.status === "active" ? t("Stop", "বন্ধ করুন") : t("Restart", "আবার শুরু")}
                    </button>
                    <button className="link danger" onClick={() => remove(m.id)}>{t("Delete", "মুছুন")}</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </section>
  );
}
