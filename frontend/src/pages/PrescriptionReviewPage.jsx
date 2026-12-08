import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, downloadFile } from "../api.js";
import { useAuth } from "../auth.jsx";
import Alert from "../components/Alert.jsx";
import PageBanner from "../components/PageBanner.jsx";
import { useLang } from "../i18n.jsx";

const FIELDS = ["medicine_query", "strength", "dose", "frequency", "duration", "instructions"];

export function itemsReady(items) {
  return items.length > 0 && items.every((i) => i.confirmed || i.excluded) && items.some((i) => i.confirmed && !i.excluded);
}

export default function PrescriptionReviewPage() {
  const { id } = useParams();
  const { patient } = useAuth();
  const { t } = useLang();
  const navigate = useNavigate();
  const [rx, setRx] = useState(null);
  const [edits, setEdits] = useState({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [alreadyActive, setAlreadyActive] = useState(null);
  const base = patient ? `/patients/${patient.id}/prescriptions/${id}` : null;

  const load = useCallback(async () => {
    if (!base) return;
    try {
      setRx(await api(base));
      setEdits({});
    } catch (err) {
      setError(err.message);
    }
  }, [base]);
  useEffect(() => {
    load();
  }, [load]);

  async function save(items) {
    setBusy(true);
    setError("");
    try {
      setRx(await api(`${base}/review`, { method: "PUT", body: { items } }));
      setEdits({});
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const edit = (itemId, field, value) => setEdits({ ...edits, [itemId]: { ...edits[itemId], [field]: value } });
  const saveRow = (item) => save([{ id: item.id, ...edits[item.id] }]);
  const setFlag = (item, flag) =>
    save([{ id: item.id, ...(edits[item.id] || {}), confirmed: flag === "confirm", excluded: flag === "exclude" }]);

  async function confirmAll(onExisting = "ask") {
    setBusy(true);
    setError("");
    try {
      await api(`${base}/confirm?on_existing=${onExisting}`, { method: "POST" });
      // Items are now active medications; analyse them from there (not twice).
      navigate("/safety");
    } catch (err) {
      if (err.status === 409 && err.detail?.already_active) {
        setAlreadyActive(err.detail.already_active);
      } else {
        setError(err.detail?.message || err.message);
      }
      setBusy(false);
    }
  }

  if (!rx) return <Alert kind="error">{error || t("Loading…", "লোড হচ্ছে…")}</Alert>;
  const locked = rx.status === "confirmed";

  return (
    <section>
      <p><Link to="/prescriptions">← {t("Prescriptions", "প্রেসক্রিপশন")}</Link></p>
      <PageBanner art="review" kicker={t("Review & confirm", "যাচাই ও নিশ্চিত করুন")} title={`${t("Prescription", "প্রেসক্রিপশন")} #${rx.id}`}>
        {t("Check each medicine against the original. Nothing is used until you confirm it.", "প্রতিটি ওষুধ আসল প্রেসক্রিপশনের সাথে মিলিয়ে দেখুন। আপনি নিশ্চিত না করা পর্যন্ত কিছুই ব্যবহার হবে না।")}
      </PageBanner>
      <p className="muted">
        {t("Source", "উৎস")}: {rx.input_type} · OCR: {rx.ocr_engine || "—"} · {t("Status", "অবস্থা")}: <strong>{rx.status}</strong>
        {rx.original_filename && (
          <> · <button className="link" onClick={() => downloadFile(`${base}/file`, rx.original_filename)}>{t("View original file", "আসল ফাইল দেখুন")}</button></>
        )}
      </p>
      <Alert kind="error">{error || rx.error}</Alert>
      {!locked && (
        <Alert kind="warning">
          {t("Check every line against the original prescription. Correct any misread name or strength, then Confirm or Exclude each line. Nothing is analysed until you confirm.", "প্রতিটি লাইন আসল প্রেসক্রিপশনের সাথে মিলিয়ে দেখুন। ভুল পড়া নাম বা শক্তি ঠিক করুন, তারপর প্রতিটি লাইন “নিশ্চিত” বা “বাদ দিন” করুন। নিশ্চিত না করা পর্যন্ত কিছুই পরীক্ষা হবে না।")}
        </Alert>
      )}

      <div className="card">
        <table className="review">
          <thead>
            <tr><th>{t("Original line", "আসল লাইন")}</th><th>{t("Medicine", "ওষুধ")}</th><th>{t("Strength", "শক্তি")}</th><th>{t("Dose", "মাত্রা")}</th><th>{t("Frequency", "কতবার")}</th><th>{t("Duration", "কতদিন")}</th><th>{t("Instructions", "নির্দেশনা")}</th><th>{t("Match", "মিল")}</th><th>{t("Decision", "সিদ্ধান্ত")}</th></tr>
          </thead>
          <tbody>
            {rx.items.map((item) => {
              const dirty = Boolean(edits[item.id]);
              const flag = item.excluded ? "excluded" : item.confirmed ? "confirmed" : "pending";
              return (
                <tr key={item.id} className={`row-${flag} ${item.needs_review && !item.excluded ? "needs-review" : ""}`}>
                  <td className="small">{item.raw_line}</td>
                  {FIELDS.map((f) => (
                    <td key={f}>
                      <input aria-label={`${f} for line ${item.position + 1}`} disabled={locked} value={edits[item.id]?.[f] ?? item[f] ?? ""}
                        onChange={(e) => edit(item.id, f, e.target.value)} />
                    </td>
                  ))}
                  <td className="small">
                    <div>
                      <span className={`badge ${item.match_status === "exact" || item.match_status === "generic" ? "sev-minor" : "sev-review"}`}>
                        {item.match_status || t("not matched", "মেলেনি")}
                      </span>{" "}
                      <span className="muted">{t("conf.", "নিশ্চয়তা")} {Math.round(item.confidence * 100)}%{item.ocr_confidence != null && ` · OCR ${Math.round(item.ocr_confidence)}%`}</span>
                    </div>
                    {item.resolved_generic && <div>→ {item.resolved_brand ? `${item.resolved_brand} · ` : ""}{item.resolved_generic}</div>}
                    {item.reasons?.map((r, i) => <div key={i} className="muted">{r}</div>)}
                    {!locked && item.candidates?.length > 0 && (
                      <div>{t("Did you mean:", "আপনি কি এটা বোঝাতে চেয়েছেন:")} {item.candidates.map((c) => (
                        <button key={c.name} className="chip" onClick={() => save([{ id: item.id, medicine_query: c.name }])}>{c.name}</button>
                      ))}</div>
                    )}
                  </td>
                  <td>
                    {locked ? flag : (
                      <div className="stack">
                        {dirty && <button disabled={busy} onClick={() => saveRow(item)}>{t("Save & re-match", "সংরক্ষণ ও আবার মেলান")}</button>}
                        <button disabled={busy} className={item.confirmed ? "" : "secondary"} onClick={() => setFlag(item, "confirm")}>{t("Confirm", "নিশ্চিত")}</button>
                        <button disabled={busy} className="secondary" onClick={() => setFlag(item, "exclude")}>{t("Exclude", "বাদ দিন")}</button>
                        <span className="small muted">{flag}</span>
                      </div>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
        {!locked && (
          <button className="secondary" disabled={busy} onClick={() => {
            const name = window.prompt(t("Medicine name to add (as written on the prescription):", "যে ওষুধ যোগ করবেন তার নাম (প্রেসক্রিপশনে যেমন লেখা):"));
            if (name && name.trim()) save([{ medicine_query: name.trim() }]);
          }}>+ {t("Add a missed medicine", "বাদ পড়া ওষুধ যোগ করুন")}</button>
        )}
      </div>

      {alreadyActive && !locked && (
        <div className="alert alert-warning" role="alert">
          <p><strong>{t("Already in the active medication list:", "এগুলো আগে থেকেই চলমান ওষুধের তালিকায় আছে:")}</strong></p>
          <ul>
            {alreadyActive.map((a) => (
              <li key={a.item_id}>
                {a.medicine} {a.strength || ""} → {t("already active as", "আগে থেকেই চলমান:")} <strong>{a.existing}</strong>
                {a.existing_prescription_id ? ` (${t("from prescription", "প্রেসক্রিপশন থেকে")} #${a.existing_prescription_id})` : ` (${t("added manually", "হাতে যোগ করা")})`}
              </li>
            ))}
          </ul>
          <p className="small">{t("Adding them again would list the same medicine twice and trigger duplicate-therapy warnings.", "আবার যোগ করলে একই ওষুধ দুবার তালিকায় থাকবে এবং ডুপ্লিকেট সতর্কতা দেখাবে।")}</p>
          <div className="row">
            <button disabled={busy} onClick={() => confirmAll("skip")}>{t("Skip the ones already in my list", "তালিকায় থাকাগুলো বাদ দিন")}</button>
            <button disabled={busy} className="secondary" onClick={() => confirmAll("add")}>{t("Add anyway (new course)", "তবুও যোগ করুন (নতুন কোর্স)")}</button>
          </div>
        </div>
      )}

      {!locked ? (
        <button disabled={busy || !itemsReady(rx.items)} onClick={() => confirmAll()}>
          {t("Confirm prescription & continue to safety check", "প্রেসক্রিপশন নিশ্চিত করে নিরাপত্তা পরীক্ষায় যান")}
        </button>
      ) : (
        <Link className="button" to={`/safety?prescription=${rx.id}`}>{t("Run safety check with this prescription", "এই প্রেসক্রিপশন দিয়ে নিরাপত্তা পরীক্ষা চালান")}</Link>
      )}
    </section>
  );
}
