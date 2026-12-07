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

export default function SafetyResults({ result }) {
  const r = result;
  return (
    <div className="results">
      <div className={`alert ${STATUS_CLASS[r.overall_status] || "alert-info"}`} data-testid="overall-status">
        <strong>{r.overall_label}</strong>
        <div className="small">
          This tool never confirms that a combination is safe. Review all findings with a doctor or pharmacist.
        </div>
      </div>

      <Section title="Medicines analysed" count={r.consolidated_medications.length + (r.unconfirmed_medicines?.length || 0)}>
        <table>
          <thead><tr><th>Entered</th><th>Identified as</th><th>Generic</th><th>Strength / form</th><th>Source</th><th>Status</th></tr></thead>
          <tbody>
            {r.consolidated_medications.map((m) => (
              <tr key={m.entry_id}>
                <td>{m.input}</td>
                <td>{(m.matched && m.brand) || "—"}</td>
                <td>{m.generic_display || m.generic || "—"}</td>
                <td>{[m.strength, m.dosage_form].filter(Boolean).join(" · ") || "—"}</td>
                <td className="small">{m.source}</td>
                <td>{m.matched ? (m.needs_review ? <span className="badge sev-review">check</span> : "identified")
                  : <span className="badge sev-major">not identified</span>}</td>
              </tr>
            ))}
            {r.unconfirmed_medicines?.map((u) => (
              <tr key={u.input} className="muted">
                <td>{u.input}</td><td colSpan={4}>Not analysed — {u.reasons?.[0] || "could not be confirmed"}
                  {u.candidates?.length > 0 && ` Suggestions: ${u.candidates.map((c) => c.name).join(", ")}`}</td>
                <td><span className="badge sev-review">unconfirmed</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </Section>

      <Section title="Drug–drug interactions (structured rules)" count={r.ddi_alerts.length}
        empty="No curated rule matched. The rule set is limited — this is not a confirmation of safety.">
        {r.ddi_alerts.map((a, i) => (
          <div key={i} className="finding">
            <SeverityBadge value={a.severity} /> <strong>{a.medicines.join(" + ")}</strong> <span className="muted">({a.pair})</span>
            <p>{a.effect}</p>
            <p><strong>Recommendation:</strong> {a.recommendation}</p>
            <p className="small muted">Why: {a.why} · Source: {a.source} · {a.uncertainty}</p>
          </div>
        ))}
      </Section>

      <Section title="Mentions in medicine monographs (not graded)" count={r.monograph_mentions.length}
        empty="The bundled monograph text does not mention any of these combinations.">
        {r.monograph_mentions.map((m, i) => (
          <div key={i} className="finding">
            <SeverityBadge value="Not graded" /> <strong>{m.medicines.join(" + ")}</strong>
            <p>“{m.excerpt}”</p>
            <p className="small muted">
              {m.monograph} monograph, {m.section} section ·{" "}
              {m.monograph_link && <a href={m.monograph_link} target="_blank" rel="noreferrer noopener">source</a>}
            </p>
          </div>
        ))}
      </Section>

      <Section title="Duplicate therapy" count={r.duplicate_therapy_alerts.length} empty="No duplicate ingredient or same-class duplication found.">
        {r.duplicate_therapy_alerts.map((d, i) => (
          <div key={i} className="finding">
            <SeverityBadge value={d.severity} /> {d.message}
            <p className="small muted">Source: {d.source}</p>
          </div>
        ))}
      </Section>

      <Section title="Allergy warnings" count={r.allergy_alerts.length}
        empty={r.patient?.allergies?.length ? "No allergy warning." : "No allergies are recorded, so allergy screening was not possible."}>
        {r.allergy_alerts.map((a, i) => (
          <div key={i} className="finding">
            <SeverityBadge value={a.severity} /> <span className="badge sev-neutral">certainty: {a.certainty}</span> {a.message}
            <p className="small muted">Source: {a.source}</p>
          </div>
        ))}
      </Section>

      <Section title="Condition warnings" count={r.condition_warnings.length}
        empty={r.patient?.conditions?.length ? "No condition warning." : "No conditions are recorded, so condition screening was not possible."}>
        {r.condition_warnings.map((c, i) => (
          <div key={i} className="finding">
            <SeverityBadge value={c.severity} /> <strong>{c.condition}</strong> — {c.message}
            {c.excerpt && <p>“{c.excerpt}”</p>}
            <p className="small muted">Source: {c.source}</p>
          </div>
        ))}
      </Section>

      {r.evidence?.length > 0 && (
        <Section title="Retrieved clinical evidence (RAG)" count={r.evidence.length}>
          {r.evidence.map((e, i) => (
            <div key={i} className="finding">
              <strong>{e.ingredients.join(" + ")}</strong>{" "}
              <span className={`badge ${e.status === "grounded" ? "sev-minor" : "sev-review"}`}>{e.status.replaceAll("_", " ")}</span>{" "}
              {e.ai_generated ? <span className="badge ai">AI-generated summary</span> : e.mode && <span className="badge sev-neutral">retrieved text</span>}
              <p>{e.answer}</p>
              {e.citations?.length > 0 && (
                <ol className="citations">
                  {e.citations.map((c) => (
                    <li key={c.n} value={c.n} className="small">
                      {c.generic_name} — {c.section}{" "}
                      {c.monograph_link && <a href={c.monograph_link} target="_blank" rel="noreferrer noopener">monograph</a>}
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
          <h3>Cheaper equivalent products</h3>
          <p className="small muted">Only products with the same active ingredient, strength and dosage form. Prices come from the bundled dataset and may be outdated.</p>
          {Object.entries(r.alternatives).map(([query, rep]) => (
            <div key={query}>
              <h4>{query}: {rep.target.brand_name} ({rep.target.strength}, {rep.target.dosage_form}) — <Price item={rep.target} /></h4>
              <table>
                <thead><tr><th>Brand</th><th>Manufacturer</th><th>Unit price</th><th>Package</th><th>Saving</th></tr></thead>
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
          <h3>Limitations & missing information</h3>
          <ul>
            {[...(r.information_gaps || []), ...(r.rule_notes || [])].map((g, i) => <li key={i}>{g}</li>)}
          </ul>
        </div>
      )}
    </div>
  );
}
