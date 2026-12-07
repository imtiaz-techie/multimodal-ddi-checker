import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";
import { useAuth } from "../auth.jsx";
import Alert from "../components/Alert.jsx";

const EMPTY = { name: "", strength: "", dosage_form: "", dose: "", frequency: "", duration: "" };

export default function MedicationsPage() {
  const { patient } = useAuth();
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
        text: `Added ${res.medication.name}${res.medication.generic ? ` (${res.medication.generic})` : ""}.` +
          (r.reasons?.length ? ` Note: ${r.reasons.join(" ")}` : ""),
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
    if (!window.confirm("Delete this medication record?")) return;
    await api(`${base}/medications/${id}`, { method: "DELETE" });
    await reload();
  }

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  return (
    <section>
      <h1>Medications — {patient?.full_name}</h1>
      <Alert kind={message.kind}>{message.text}</Alert>
      <form className="card" onSubmit={add}>
        <h3>Add a medicine manually</h3>
        <div className="row">
          <input placeholder="Brand or generic name *" value={form.name} onChange={set("name")} required minLength={2} />
          <input placeholder="Strength, e.g. 500 mg" value={form.strength} onChange={set("strength")} />
          <input placeholder="Form, e.g. tablet" value={form.dosage_form} onChange={set("dosage_form")} />
        </div>
        <div className="row">
          <input placeholder="Dose, e.g. 1 tab" value={form.dose} onChange={set("dose")} />
          <input placeholder="Frequency, e.g. 1+0+1" value={form.frequency} onChange={set("frequency")} />
          <input placeholder="Duration, e.g. 7 days" value={form.duration} onChange={set("duration")} />
          <button type="submit">Add</button>
        </div>
        {uncertain && (
          <div className="alert alert-warning">
            <p><strong>“{form.name}” could not be confirmed.</strong> {uncertain.reasons?.join(" ")}</p>
            {uncertain.candidates?.length > 0 && (
              <p>
                Did you mean:{" "}
                {uncertain.candidates.map((c) => (
                  <button type="button" key={c.name} className="chip" onClick={() => { setForm({ ...form, name: c.name }); setUncertain(null); }}>
                    {c.name} {c.generic && <span className="muted">({c.generic})</span>}
                  </button>
                ))}
              </p>
            )}
            <button type="button" className="secondary" onClick={(e) => add(e, true)}>
              Save as typed (unverified — it will not be checked for interactions)
            </button>
          </div>
        )}
      </form>

      <div className="card">
        <h3>Medication list</h3>
        {meds.length === 0 ? <p className="muted">No medications recorded.</p> : (
          <table>
            <thead><tr><th>Name</th><th>Generic</th><th>Strength / form</th><th>Dose · frequency · duration</th><th>Source</th><th>Status</th><th /></tr></thead>
            <tbody>
              {meds.map((m) => (
                <tr key={m.id} className={m.status === "stopped" ? "muted" : ""}>
                  <td>{m.brand || m.name}{m.match_status === "unverified" && <span className="badge sev-review">unverified</span>}</td>
                  <td>{m.generic || "—"}</td>
                  <td>{[m.strength, m.dosage_form].filter(Boolean).join(" · ") || "—"}</td>
                  <td>{[m.dose, m.frequency, m.duration].filter(Boolean).join(" · ") || "—"}</td>
                  <td>{m.source}</td>
                  <td>{m.status}{m.end_date && m.status === "stopped" ? ` (${m.end_date})` : ""}</td>
                  <td className="actions">
                    <button className="link" onClick={() => update(m.id, { status: m.status === "active" ? "stopped" : "active" })}>
                      {m.status === "active" ? "Stop" : "Restart"}
                    </button>
                    <button className="link danger" onClick={() => remove(m.id)}>Delete</button>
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
