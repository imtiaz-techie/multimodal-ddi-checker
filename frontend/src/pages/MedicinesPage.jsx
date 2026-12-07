import { useState } from "react";
import { api } from "../api.js";
import Alert from "../components/Alert.jsx";
import Price from "../components/Price.jsx";

export default function MedicinesPage() {
  const [q, setQ] = useState({ name: "", strength: "", dosage_form: "" });
  const [results, setResults] = useState(null);
  const [alts, setAlts] = useState(null);
  const [error, setError] = useState("");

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
      <h1>Medicines & price comparison</h1>
      <form className="card" onSubmit={search}>
        <div className="row">
          <input placeholder="Brand or generic, e.g. Napa / omeprazole" value={q.name} onChange={(e) => setQ({ ...q, name: e.target.value })} />
          <input placeholder="Strength, e.g. 20 mg" value={q.strength} onChange={(e) => setQ({ ...q, strength: e.target.value })} />
          <input placeholder="Form, e.g. tablet" value={q.dosage_form} onChange={(e) => setQ({ ...q, dosage_form: e.target.value })} />
          <button type="submit">Search</button>
        </div>
      </form>
      <Alert kind="error">{error}</Alert>

      {alts && (
        <div className="card">
          <h3>Equivalent alternatives</h3>
          {alts.status !== "ok" ? <Alert kind="warning">{alts.message}</Alert> : (
            <>
              <p>
                For <strong>{alts.target.brand_name}</strong> ({alts.target.generic}, {alts.target.strength}, {alts.target.dosage_form},{" "}
                {alts.target.manufacturer}) — <Price item={alts.target} />
              </p>
              <p className="small muted">Eligibility: {alts.criteria.join(" · ")}. {alts.eligible_count} eligible products in the dataset. Source: {alts.source}.</p>
              {alts.alternatives.length === 0 ? <p>{alts.message}</p> : (
                <table>
                  <thead><tr><th>#</th><th>Brand</th><th>Manufacturer</th><th>Unit price</th><th>Package price</th><th>Saving</th></tr></thead>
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
          <h3>Search results ({results.length})</h3>
          <table>
            <thead><tr><th>Brand</th><th>Generic</th><th>Strength</th><th>Form</th><th>Manufacturer</th><th>Unit price</th><th /></tr></thead>
            <tbody>
              {results.map((m) => (
                <tr key={m.brand_id}>
                  <td>{m.brand_name}</td><td>{m.generic}</td><td>{m.strength}</td><td>{m.dosage_form}</td>
                  <td className="small">{m.manufacturer}</td><td><Price item={m} /></td>
                  <td><button className="link" onClick={() => compare(m)}>Compare prices</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
