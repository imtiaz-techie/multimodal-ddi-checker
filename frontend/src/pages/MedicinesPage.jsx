import { useState } from "react";
import { api } from "../api.js";
import Alert from "../components/Alert.jsx";
import Price from "../components/Price.jsx";
import PageBanner from "../components/PageBanner.jsx";
import { useLang } from "../i18n.jsx";

export default function MedicinesPage() {
  const [q, setQ] = useState({ name: "", strength: "", dosage_form: "" });
  const [results, setResults] = useState(null);
  const [alts, setAlts] = useState(null);
  const [error, setError] = useState("");
  const { t } = useLang();

  const params = (o) => new URLSearchParams(Object.entries(o).filter(([, v]) => v)).toString();

  async function search(e) {
    e.preventDefault();
    setError("");
    setAlts(null);
    try {
      const r = await api(`/medicines/search?${params({ q: q.name, strength: q.strength, dosage_form: q.dosage_form, limit: 40 })}`);
      setResults(r.results);
    } catch (err) {
      setError(err.message);
    }
  }

  async function compare(item) {
    setError("");
    try {
      setAlts(await api(`/medicines/alternatives?${params({ q: `${item.brand_name} ${item.strength}`, dosage_form: item.dosage_form, limit: 10 })}`));
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <section>
      <PageBanner art="medicines" kicker={t("Medicines & prices", "ওষুধ ও দাম")} title={t("Find a medicine", "ওষুধ খুঁজুন")}>
        {t("Search by brand or generic and compare unit prices of equivalent products.", "ব্র্যান্ড বা জেনেরিক নামে খুঁজুন এবং একই ওষুধের বিভিন্ন ব্র্যান্ডের প্রতি ইউনিট দাম তুলনা করুন।")}
      </PageBanner>
      <form className="card" onSubmit={search}>
        <div className="row">
          <input placeholder={t("Brand or generic, e.g. Napa / omeprazole", "ব্র্যান্ড বা জেনেরিক, যেমন Napa / omeprazole")} value={q.name} onChange={(e) => setQ({ ...q, name: e.target.value })} />
          <input placeholder={t("Strength, e.g. 20 mg", "শক্তি, যেমন 20 mg")} value={q.strength} onChange={(e) => setQ({ ...q, strength: e.target.value })} />
          <input placeholder={t("Form, e.g. tablet", "ধরন, যেমন tablet")} value={q.dosage_form} onChange={(e) => setQ({ ...q, dosage_form: e.target.value })} />
          <button type="submit">{t("Search", "খুঁজুন")}</button>
        </div>
      </form>
      <Alert kind="error">{error}</Alert>

      {alts && (
        <div className="card">
          <h3>{t("Equivalent alternatives", "একই ওষুধের বিকল্প ব্র্যান্ড")}</h3>
          {alts.status !== "ok" ? <Alert kind="warning">{alts.message}</Alert> : (
            <>
              <p>
                {t("For", "যার জন্য:")} <strong>{alts.target.brand_name}</strong> ({alts.target.generic}, {alts.target.strength}, {alts.target.dosage_form},{" "}
                {alts.target.manufacturer}) — <Price item={alts.target} />
              </p>
              <p className="small muted">{t("Eligibility", "শর্ত")}: {alts.criteria.join(" · ")}. {t(`${alts.eligible_count} eligible products in the dataset.`, `ডেটাসেটে ${alts.eligible_count}টি উপযুক্ত পণ্য।`)} {t("Source", "উৎস")}: {alts.source}.</p>
              {alts.alternatives.length === 0 ? <p>{alts.message}</p> : (
                <table>
                  <thead><tr><th>#</th><th>{t("Brand", "ব্র্যান্ড")}</th><th>{t("Manufacturer", "প্রস্তুতকারক")}</th><th>{t("Unit price", "প্রতি ইউনিট দাম")}</th><th>{t("Package price", "প্যাকেটের দাম")}</th><th>{t("Saving", "সাশ্রয়")}</th></tr></thead>
                  <tbody>
                    {alts.alternatives.map((a, i) => (
                      <tr key={a.brand_id}>
                        <td>{i + 1}</td><td>{a.brand_name}</td><td>{a.manufacturer}</td><td><Price item={a} /></td>
                        <td className="small">{a.package_label ? `${a.package_label}: ৳ ${a.package_price}` : "—"}</td>
                        <td>{a.savings_vs_target_pct != null ? `${a.savings_vs_target_pct}%` : a.price_note || "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </>
          )}
        </div>
      )}

      {results && (
        <div className="card">
          <h3>{t("Search results", "খোঁজার ফলাফল")} ({results.length})</h3>
          <table>
            <thead><tr><th>{t("Brand", "ব্র্যান্ড")}</th><th>{t("Generic", "জেনেরিক")}</th><th>{t("Strength", "শক্তি")}</th><th>{t("Form", "ধরন")}</th><th>{t("Manufacturer", "প্রস্তুতকারক")}</th><th>{t("Unit price", "প্রতি ইউনিট দাম")}</th><th /></tr></thead>
            <tbody>
              {results.map((m) => (
                <tr key={m.brand_id}>
                  <td>{m.brand_name}</td><td>{m.generic}</td><td>{m.strength}</td><td>{m.dosage_form}</td>
                  <td className="small">{m.manufacturer}</td><td><Price item={m} /></td>
                  <td><button className="link" onClick={() => compare(m)}>{t("Compare prices", "দাম তুলনা করুন")}</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
