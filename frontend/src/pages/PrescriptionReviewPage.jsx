import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, downloadFile } from "../api.js";
import { useAuth } from "../auth.jsx";
import Alert from "../components/Alert.jsx";

const FIELDS = ["medicine_query", "strength", "dose", "frequency", "duration", "instructions"];

export function itemsReady(items) {
  return items.length > 0 && items.every((i) => i.confirmed || i.excluded) && items.some((i) => i.confirmed && !i.excluded);
}

export default function PrescriptionReviewPage() {
  const { id } = useParams();
  const { patient } = useAuth();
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

  if (!rx) return <Alert kind="error">{error || "Loading…"}</Alert>;
  const locked = rx.status === "confirmed";

  return (
    <section>
      <p><Link to="/prescriptions">← Prescriptions</Link></p>
      <h1>Review prescription #{rx.id}</h1>
      <p className="muted">
        Source: {rx.input_type} · OCR: {rx.ocr_engine || "—"} · Status: <strong>{rx.status}</strong>
        {rx.original_filename && (
          <> · <button className="link" onClick={() => downloadFile(`${base}/file`, rx.original_filename)}>View original file</button></>
        )}
      </p>
      <Alert kind="error">{error || rx.error}</Alert>
      {!locked && (
        <Alert kind="warning">
          Check every line against the original prescription. Correct any misread name or strength, then
          <strong> Confirm</strong> or <strong>Exclude</strong> each line. Nothing is analysed until you confirm.
        </Alert>
      )}

      <div className="card">
        <table className="review">
          <thead>
            <tr><th>Original line</th><th>Medicine</th><th>Strength</th><th>Dose</th><th>Frequency</th><th>Duration</th><th>Instructions</th><th>Match</th><th>Decision</th></tr>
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
                        {item.match_status || "not matched"}
                      </span>{" "}
                      <span className="muted">conf. {Math.round(item.confidence * 100)}%{item.ocr_confidence != null && ` · OCR ${Math.round(item.ocr_confidence)}%`}</span>
                    </div>
                    {item.resolved_generic && <div>→ {item.resolved_brand ? `${item.resolved_brand} · ` : ""}{item.resolved_generic}</div>}
                    {item.reasons?.map((r, i) => <div key={i} className="muted">{r}</div>)}
                    {!locked && item.candidates?.length > 0 && (
                      <div>Did you mean: {item.candidates.map((c) => (
                        <button key={c.name} className="chip" onClick={() => save([{ id: item.id, medicine_query: c.name }])}>{c.name}</button>
                      ))}</div>
                    )}
                  </td>
                  <td>
                    {locked ? flag : (
                      <div className="stack">
                        {dirty && <button disabled={busy} onClick={() => saveRow(item)}>Save & re-match</button>}
                        <button disabled={busy} className={item.confirmed ? "" : "secondary"} onClick={() => setFlag(item, "confirm")}>Confirm</button>
                        <button disabled={busy} className="secondary" onClick={() => setFlag(item, "exclude")}>Exclude</button>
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
            const name = window.prompt("Medicine name to add (as written on the prescription):");
            if (name && name.trim()) save([{ medicine_query: name.trim() }]);
          }}>+ Add a missed medicine</button>
        )}
      </div>

      {alreadyActive && !locked && (
        <div className="alert alert-warning" role="alert">
          <p><strong>Already in the active medication list:</strong></p>
          <ul>
            {alreadyActive.map((a) => (
              <li key={a.item_id}>
                {a.medicine} {a.strength || ""} → already active as <strong>{a.existing}</strong>
                {a.existing_prescription_id ? ` (from prescription #${a.existing_prescription_id})` : " (added manually)"}
              </li>
            ))}
          </ul>
          <p className="small">Adding them again would list the same medicine twice and trigger duplicate-therapy warnings.</p>
          <div className="row">
            <button disabled={busy} onClick={() => confirmAll("skip")}>Skip the ones already in my list</button>
            <button disabled={busy} className="secondary" onClick={() => confirmAll("add")}>Add anyway (new course)</button>
          </div>
        </div>
      )}

      {!locked ? (
        <button disabled={busy || !itemsReady(rx.items)} onClick={() => confirmAll()}>
          Confirm prescription & continue to safety check
        </button>
      ) : (
        <Link className="button" to={`/safety?prescription=${rx.id}`}>Run safety check with this prescription</Link>
      )}
    </section>
  );
}
