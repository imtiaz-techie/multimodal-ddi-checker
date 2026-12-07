import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";
import { useAuth } from "../auth.jsx";
import Alert from "../components/Alert.jsx";

export default function ProfilePage() {
  const { patient, loadPatients, setPatientId } = useAuth();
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

  if (!patient || !details) return <p>Loading…</p>;

  const clean = (obj) => Object.fromEntries(Object.entries(obj).map(([k, v]) => [k, v === "" ? null : v]));

  return (
    <section>
      <h1>Health profile — {patient.full_name}</h1>
      <Alert kind={message.kind}>{message.text}</Alert>

      <form className="card" onSubmit={run(async () => {
        await api(base, { method: "PATCH", body: clean(details) });
        await loadPatients();
      }, "Profile saved.")}>
        <h3>Personal details</h3>
        <div className="row">
          <label>Name<input value={details.full_name} required
            onChange={(e) => setDetails({ ...details, full_name: e.target.value })} /></label>
          <label>Date of birth<input type="date" value={details.date_of_birth}
            onChange={(e) => setDetails({ ...details, date_of_birth: e.target.value })} /></label>
          <label>Sex
            <select value={details.sex} onChange={(e) => setDetails({ ...details, sex: e.target.value })}>
              <option value="">—</option><option value="female">Female</option><option value="male">Male</option>
              <option value="other">Other</option><option value="unspecified">Prefer not to say</option>
            </select>
          </label>
        </div>
        <label>Notes / medical history<textarea rows={2} value={details.notes}
          onChange={(e) => setDetails({ ...details, notes: e.target.value })} /></label>
        <button type="submit">Save details</button>
      </form>

      <div className="grid two">
        <div className="card">
          <h3>Allergies</h3>
          {allergies.length === 0 && <p className="muted">No allergies recorded. Allergy screening needs this information.</p>}
          <ul className="list">
            {allergies.map((a) => (
              <li key={a.id}>
                <strong>{a.substance}</strong> {a.reaction && `— ${a.reaction}`} {a.severity && <em>({a.severity})</em>}
                <button className="link danger" onClick={run(async () => {
                  await api(`${base}/allergies/${a.id}`, { method: "DELETE" });
                  await reload();
                })}>Remove</button>
              </li>
            ))}
          </ul>
          <form onSubmit={run(async () => {
            await api(`${base}/allergies`, { method: "POST", body: clean(allergyForm) });
            setAllergyForm({ substance: "", reaction: "", severity: "" });
            await reload();
          })}>
            <div className="row">
              <input placeholder="Substance, e.g. penicillin" value={allergyForm.substance} required minLength={2}
                onChange={(e) => setAllergyForm({ ...allergyForm, substance: e.target.value })} />
              <input placeholder="Reaction (optional)" value={allergyForm.reaction}
                onChange={(e) => setAllergyForm({ ...allergyForm, reaction: e.target.value })} />
              <select value={allergyForm.severity} onChange={(e) => setAllergyForm({ ...allergyForm, severity: e.target.value })}>
                <option value="">Severity</option><option value="mild">Mild</option><option value="moderate">Moderate</option>
                <option value="severe">Severe</option><option value="unknown">Unknown</option>
              </select>
              <button type="submit">Add</button>
            </div>
          </form>
        </div>

        <div className="card">
          <h3>Diagnoses / conditions</h3>
          {conditions.length === 0 && <p className="muted">No conditions recorded.</p>}
          <ul className="list">
            {conditions.map((c) => (
              <li key={c.id}>
                <strong>{c.name}</strong> <span className={`badge ${c.status === "active" ? "sev-moderate" : "sev-neutral"}`}>{c.status}</span>
                {c.diagnosed_on && <span className="muted small"> since {c.diagnosed_on}</span>}
                <button className="link" onClick={run(async () => {
                  await api(`${base}/conditions/${c.id}`, { method: "PATCH",
                    body: { status: c.status === "active" ? "resolved" : "active" } });
                  await reload();
                })}>{c.status === "active" ? "Mark resolved" : "Mark active"}</button>
                <button className="link danger" onClick={run(async () => {
                  await api(`${base}/conditions/${c.id}`, { method: "DELETE" });
                  await reload();
                })}>Remove</button>
              </li>
            ))}
          </ul>
          <form onSubmit={run(async () => {
            await api(`${base}/conditions`, { method: "POST", body: clean(conditionForm) });
            setConditionForm({ name: "", diagnosed_on: "" });
            await reload();
          })}>
            <div className="row">
              <input placeholder="Condition, e.g. chronic kidney disease" value={conditionForm.name} required minLength={2}
                onChange={(e) => setConditionForm({ ...conditionForm, name: e.target.value })} />
              <input type="date" value={conditionForm.diagnosed_on} title="Diagnosed on"
                onChange={(e) => setConditionForm({ ...conditionForm, diagnosed_on: e.target.value })} />
              <button type="submit">Add</button>
            </div>
          </form>
        </div>
      </div>

      <form className="card" onSubmit={run(async () => {
        const created = await api("/patients", { method: "POST", body: clean(family) });
        setFamily({ full_name: "", relationship_to_owner: "child", date_of_birth: "" });
        await loadPatients();
        setPatientId(created.id);
      }, "Family profile created and selected.")}>
        <h3>Add a family member</h3>
        <p className="muted small">Each family member has a separate, private health record. Switch with the “Patient” selector at the top.</p>
        <div className="row">
          <input placeholder="Full name" value={family.full_name} required
            onChange={(e) => setFamily({ ...family, full_name: e.target.value })} />
          <select value={family.relationship_to_owner}
            onChange={(e) => setFamily({ ...family, relationship_to_owner: e.target.value })}>
            {["child", "parent", "spouse", "sibling", "other"].map((r) => <option key={r} value={r}>{r}</option>)}
          </select>
          <input type="date" value={family.date_of_birth}
            onChange={(e) => setFamily({ ...family, date_of_birth: e.target.value })} />
          <button type="submit">Add profile</button>
        </div>
      </form>
    </section>
  );
}
