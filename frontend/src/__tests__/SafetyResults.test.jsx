import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import SafetyResults from "../components/SafetyResults.jsx";

const base = {
  overall_status: "KNOWN_INTERACTION",
  overall_label: "Known interaction detected",
  consolidated_medications: [
    { entry_id: 0, input: "Warfarin", matched: true, brand: null, generic: "warfarin", source: "active_medication" },
    { entry_id: 1, input: "xyzzy", matched: false, generic: "", source: "entered_for_check" },
  ],
  ddi_alerts: [{ pair: "warfarin + ibuprofen", medicines: ["Warfarin", "Ibuprofen"], severity: "Major",
    effect: "Bleeding risk.", recommendation: "Avoid.", why: "rule", source: "RxLens curated rule set", uncertainty: "" }],
  monograph_mentions: [],
  duplicate_therapy_alerts: [],
  allergy_alerts: [],
  condition_warnings: [],
  evidence: [{ ingredients: ["omeprazole", "clopidogrel"], status: "grounded", mode: "gemini-grounded", ai_generated: true,
    answer: "May reduce effect [1].", citations: [{ n: 1, generic_name: "Clopidogrel", section: "interaction", monograph_link: "https://x" }] }],
  information_gaps: ["'xyzzy' could not be identified; it was not checked for interactions."],
  rule_notes: [],
  patient: { allergies: [], conditions: [] },
};

describe("<SafetyResults>", () => {
  it("never presents results as safe and shows the disclaimer line", () => {
    render(<SafetyResults result={base} />);
    expect(screen.getByTestId("overall-status")).toHaveTextContent("never confirms that a combination is safe");
  });

  it("shows severity, unidentified medicines and missing-information notes", () => {
    render(<SafetyResults result={base} />);
    expect(screen.getByText("Major")).toBeInTheDocument();
    expect(screen.getByText("not identified")).toBeInTheDocument();
    expect(screen.getByText(/could not be identified/)).toBeInTheDocument();
    expect(screen.getByText(/allergy screening was not possible/)).toBeInTheDocument();
  });

  it("labels AI-generated evidence separately from rules", () => {
    render(<SafetyResults result={base} />);
    expect(screen.getByText("AI-generated summary")).toBeInTheDocument();
    expect(screen.getByText(/Drug–drug interactions \(structured rules\)/)).toBeInTheDocument();
  });
});
