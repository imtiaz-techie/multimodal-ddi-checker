import { useLang } from "../i18n.jsx";
import { allergyBn, CERTAINTY_BN, conditionBn, ddiBn, duplicateBn, gapBn, mentionBn, STATUS_BN } from "../safetyText.js";
import Icon from "./Icon.jsx";
import Price from "./Price.jsx";
import SeverityBadge from "./SeverityBadge.jsx";

const STATUS_CLASS = {
  KNOWN_INTERACTION: "alert-error",
  MONOGRAPH_MENTION: "alert-warning",
  UNKNOWN_MEDICINE: "alert-warning",
  INSUFFICIENT_EVIDENCE: "alert-warning",
  NO_INTERACTION_FOUND_IN_AVAILABLE_EVIDENCE: "alert-info",
};

function Section({ title, count, children, empty }) {
  return (
    <div className="card">
      <h3>{title} {count !== undefined && <span className="count">{count}</span>}</h3>
      {count === 0 ? <p className="muted">{empty}</p> : children}
    </div>
  );
}

/** Bangla sentence when we have a safe one; otherwise the original English. In Bangla mode the
 *  original English is kept underneath so nothing is lost in translation. */
function Bi({ bn, en }) {
  const { lang } = useLang();
  if (lang !== "bn" || !bn) return <>{en}</>;
  return (
    <>
      {bn}
      <span className="original-en">{en}</span>
    </>
  );
}

export default function SafetyResults({ result }) {
  const r = result;
  const { t, lang } = useLang();
  const bn = lang === "bn";
  return (
    <div className="results">
      <div className={`alert status-banner ${STATUS_CLASS[r.overall_status] || "alert-info"}`} data-testid="overall-status">
        <span className="status-icon"><Icon name={r.overall_status === "NO_INTERACTION_FOUND_IN_AVAILABLE_EVIDENCE" ? "shield" : "alert"} size={26} /></span>
        <div>
          <strong>{bn ? STATUS_BN[r.overall_status] || r.overall_label : r.overall_label}</strong>
          <div className="small">
            {t("This tool never confirms that a combination is safe. Review all findings with a doctor or pharmacist.",
              "এই টুল কখনো কোনো ওষুধের সংমিশ্রণকে নিরাপদ বলে নিশ্চিত করে না। সব ফলাফল চিকিৎসক বা ফার্মাসিস্টের সাথে মিলিয়ে নিন। নিজে থেকে কোনো ওষুধ বন্ধ বা শুরু করবেন না।")}
          </div>
        </div>
      </div>

      <Section title={t("Medicines analysed", "যে ওষুধগুলো পরীক্ষা করা হয়েছে")} count={r.consolidated_medications.length + (r.unconfirmed_medicines?.length || 0)}>
        <table>
          <thead><tr>
            <th>{t("Entered", "লেখা হয়েছে")}</th><th>{t("Identified as", "শনাক্ত হয়েছে")}</th><th>{t("Generic", "জেনেরিক")}</th>
            <th>{t("Strength / form", "শক্তি / ধরন")}</th><th>{t("Source", "উৎস")}</th><th>{t("Status", "অবস্থা")}</th>
          </tr></thead>
          <tbody>
            {r.consolidated_medications.map((m) => (
              <tr key={m.entry_id}>
                <td>{m.input}</td>
                <td>{(m.matched && m.brand) || "—"}</td>
                <td>{m.generic_display || m.generic || "—"}</td>
                <td>{[m.strength, m.dosage_form].filter(Boolean).join(" · ") || "—"}</td>
                <td className="small">{m.source}</td>
                <td>{m.matched ? (m.needs_review ? <span className="badge sev-review">{t("check", "যাচাই করুন")}</span> : t("identified", "শনাক্ত"))
                  : <span className="badge sev-major">{t("not identified", "শনাক্ত হয়নি")}</span>}</td>
              </tr>
            ))}
            {r.unconfirmed_medicines?.map((u) => (
              <tr key={u.input} className="muted">
                <td>{u.input}</td><td colSpan={4}>{t("Not analysed", "পরীক্ষা করা হয়নি")} — {u.reasons?.[0] || t("could not be confirmed", "নিশ্চিত করা যায়নি")}
                  {u.candidates?.length > 0 && ` ${t("Suggestions", "সম্ভাব্য নাম")}: ${u.candidates.map((c) => c.name).join(", ")}`}</td>
                <td><span className="badge sev-review">{t("unconfirmed", "অনিশ্চিত")}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </Section>

      <Section title={t("Drug–drug interactions (structured rules)", "ওষুধ-ওষুধ প্রতিক্রিয়া (নির্ধারিত নিয়ম অনুযায়ী)")} count={r.ddi_alerts.length}
        empty={t("No curated rule matched. The rule set is limited — this is not a confirmation of safety.",
          "কোনো নির্ধারিত নিয়মের সাথে মেলেনি। নিয়মের তালিকা সীমিত — এর মানে নিরাপদ নিশ্চিত নয়।")}>
        {r.ddi_alerts.map((a, i) => {
          const tr = ddiBn(a);
          return (
            <div key={i} className="finding">
              <SeverityBadge value={a.severity} /> <strong>{a.medicines.join(" + ")}</strong> <span className="muted">({a.pair})</span>
              <p><Bi bn={tr?.effect} en={a.effect} /></p>
              <p><strong>{t("Recommendation", "পরামর্শ")}:</strong> <Bi bn={tr?.recommendation} en={a.recommendation} /></p>
              <p className="small muted">
                {bn ? `কেন: '${a.medicines[0]}' এ ${a.ingredients[0]} এবং '${a.medicines[1]}' এ ${a.ingredients[1]} আছে; এই জোড়াটি RxLens এর নির্ধারিত নিয়মে আছে। · উৎস: প্রকল্পের নির্ধারিত নিয়ম (সম্পূর্ণ ডেটাবেস নয়) · ঝুঁকির মাত্রা স্বাধীনভাবে যাচাই করা হয়নি।`
                  : `Why: ${a.why} · Source: ${a.source} · ${a.uncertainty}`}
              </p>
            </div>
          );
        })}
      </Section>

      <Section title={t("Mentions in medicine monographs (not graded)", "ওষুধের তথ্যপত্রে উল্লেখ (মাত্রা নির্ধারিত নয়)")} count={r.monograph_mentions.length}
        empty={t("The bundled monograph text does not mention any of these combinations.", "সংযুক্ত তথ্যপত্রে এই সংমিশ্রণগুলোর কোনো উল্লেখ নেই।")}>
        {r.monograph_mentions.map((m, i) => (
          <div key={i} className="finding">
            <SeverityBadge value="Not graded" /> <strong>{m.medicines.join(" + ")}</strong>
            {bn && <p>{mentionBn(m)}</p>}
            {bn && <p className="small muted">{t("", "মূল লেখা (ইংরেজি):")}</p>}
            <p>“{m.excerpt}”</p>
            <p className="small muted">
              {m.monograph} {t("monograph", "তথ্যপত্র")}, {m.section} {t("section", "অংশ")} ·{" "}
              {m.monograph_link && <a href={m.monograph_link} target="_blank" rel="noreferrer noopener">{t("source", "উৎস")}</a>}
            </p>
          </div>
        ))}
      </Section>

      <Section title={t("Duplicate therapy", "একই ওষুধ/একই ধরনের ওষুধ একাধিকবার")} count={r.duplicate_therapy_alerts.length}
        empty={t("No duplicate ingredient or same-class duplication found.", "একই উপাদান বা একই গ্রুপের ওষুধ দুবার পাওয়া যায়নি।")}>
        {r.duplicate_therapy_alerts.map((d, i) => (
          <div key={i} className="finding">
            <SeverityBadge value={d.severity} /> <Bi bn={duplicateBn(d)} en={d.message} />
            {!bn && <p className="small muted">Source: {d.source}</p>}
          </div>
        ))}
      </Section>

      <Section title={t("Allergy warnings", "অ্যালার্জি সতর্কতা")} count={r.allergy_alerts.length}
        empty={r.patient?.allergies?.length ? t("No allergy warning.", "কোনো অ্যালার্জি সতর্কতা নেই।")
          : t("No allergies are recorded, so allergy screening was not possible.", "কোনো অ্যালার্জি লেখা নেই, তাই অ্যালার্জি পরীক্ষা করা যায়নি।")}>
        {r.allergy_alerts.map((a, i) => (
          <div key={i} className="finding">
            <SeverityBadge value={a.severity} />{" "}
            <span className="badge sev-neutral">{t("certainty", "নিশ্চয়তা")}: {bn ? CERTAINTY_BN[a.certainty] || a.certainty : a.certainty}</span>{" "}
            <Bi bn={allergyBn(a)} en={a.message} />
            {!bn && <p className="small muted">Source: {a.source}</p>}
          </div>
        ))}
      </Section>

      <Section title={t("Condition warnings", "রোগ/শারীরিক অবস্থা সংক্রান্ত সতর্কতা")} count={r.condition_warnings.length}
        empty={r.patient?.conditions?.length ? t("No condition warning.", "কোনো সতর্কতা নেই।")
          : t("No conditions are recorded, so condition screening was not possible.", "কোনো রোগ বা অবস্থা লেখা নেই, তাই এই পরীক্ষা করা যায়নি।")}>
        {r.condition_warnings.map((c, i) => (
          <div key={i} className="finding">
            <SeverityBadge value={c.severity} /> <strong>{c.condition}</strong> — <Bi bn={conditionBn(c)} en={c.message} />
            {c.excerpt && <p>{bn && <span className="small muted">মূল লেখা (ইংরেজি): </span>}“{c.excerpt}”</p>}
            {!bn && <p className="small muted">Source: {c.source}</p>}
          </div>
        ))}
      </Section>

      {r.evidence?.length > 0 && (
        <Section title={t("Retrieved clinical evidence (RAG)", "তথ্যপত্র থেকে পাওয়া প্রমাণ (RAG)")} count={r.evidence.length}>
          {bn && <p className="small muted">এই অংশের উত্তর ও উদ্ধৃতি মূল ইংরেজি তথ্যসূত্র থেকে নেওয়া, তাই অনুবাদ না করে হুবহু দেখানো হয়েছে।</p>}
          {r.evidence.map((e, i) => (
            <div key={i} className="finding">
              <strong>{e.ingredients.join(" + ")}</strong>{" "}
              <span className={`badge ${e.status === "grounded" ? "sev-minor" : "sev-review"}`}>{e.status.replaceAll("_", " ")}</span>{" "}
              {e.ai_generated ? <span className="badge ai">{t("AI-generated summary", "AI দিয়ে তৈরি সারাংশ")}</span>
                : e.mode && <span className="badge sev-neutral">{t("retrieved text", "উদ্ধৃত লেখা")}</span>}
              <p lang="en">{e.answer}</p>
              {e.citations?.length > 0 && (
                <ol className="citations">
                  {e.citations.map((c) => (
                    <li key={c.n} value={c.n} className="small">
                      {c.generic_name} — {c.section}{" "}
                      {c.monograph_link && <a href={c.monograph_link} target="_blank" rel="noreferrer noopener">{t("monograph", "তথ্যপত্র")}</a>}
                    </li>
                  ))}
                </ol>
              )}
            </div>
          ))}
        </Section>
      )}

      {r.alternatives && Object.keys(r.alternatives).length > 0 && (
        <div className="card">
          <h3>{t("Cheaper equivalent products", "একই ওষুধের কম দামের বিকল্প")}</h3>
          <p className="small muted">{t("Only products with the same active ingredient, strength and dosage form. Prices come from the bundled dataset and may be outdated.",
            "শুধু একই উপাদান, একই শক্তি ও একই ধরনের (ট্যাবলেট/ক্যাপসুল ইত্যাদি) ওষুধ দেখানো হয়েছে। দাম সংযুক্ত ডেটাসেট থেকে নেওয়া, তাই পুরোনো হতে পারে। ব্র্যান্ড বদলানোর আগে চিকিৎসক বা ফার্মাসিস্টকে জিজ্ঞেস করুন।")}</p>
          {Object.entries(r.alternatives).map(([query, rep]) => (
            <div key={query}>
              <h4>{query}: {rep.target.brand_name} ({rep.target.strength}, {rep.target.dosage_form}) — <Price item={rep.target} /></h4>
              <table>
                <thead><tr><th>{t("Brand", "ব্র্যান্ড")}</th><th>{t("Manufacturer", "প্রস্তুতকারক")}</th><th>{t("Unit price", "প্রতি ইউনিট দাম")}</th>
                  <th>{t("Package", "প্যাকেট")}</th><th>{t("Saving", "সাশ্রয়")}</th></tr></thead>
                <tbody>
                  {rep.alternatives.map((a) => (
                    <tr key={a.brand_id}>
                      <td>{a.brand_name}</td><td>{a.manufacturer}</td><td><Price item={a} /></td>
                      <td className="small">{a.package_label ? `${a.package_label}: ৳ ${a.package_price}` : "—"}</td>
                      <td>{a.savings_vs_target_pct != null ? `${a.savings_vs_target_pct}%` : a.price_note || "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ))}
        </div>
      )}

      {(r.information_gaps?.length > 0 || r.rule_notes?.length > 0) && (
        <div className="card">
          <h3>{t("Limitations & missing information", "সীমাবদ্ধতা ও যে তথ্য নেই")}</h3>
          <ul>
            {[...(r.information_gaps || []), ...(r.rule_notes || [])].map((g, i) => (
              <li key={i}><Bi bn={gapBn(g)} en={g} /></li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
