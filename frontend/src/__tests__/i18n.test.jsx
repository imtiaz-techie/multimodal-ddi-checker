import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import Disclaimer from "../components/Disclaimer.jsx";
import { LanguageProvider, LanguageToggle, num } from "../i18n.jsx";
import { allergyBn, ddiBn, gapBn, STATUS_BN } from "../safetyText.js";

describe("Bangla language support", () => {
  it("switches the disclaimer to Bangla and back", () => {
    render(<LanguageProvider><LanguageToggle /><Disclaimer /></LanguageProvider>);
    expect(screen.getByRole("note")).toHaveTextContent("does not replace");
    fireEvent.click(screen.getByRole("button", { name: "বাংলা" }));
    expect(screen.getByRole("note")).toHaveTextContent("বিকল্প নয়");
    fireEvent.click(screen.getByRole("button", { name: "EN" }));
    expect(screen.getByRole("note")).toHaveTextContent("does not replace");
  });

  it("translates curated rules by ingredient pair, in either order", () => {
    expect(ddiBn({ ingredients: ["warfarin", "aspirin"] }).effect).toContain("রক্তক্ষরণ");
    expect(ddiBn({ ingredients: ["aspirin", "warfarin"] })).toEqual(ddiBn({ ingredients: ["warfarin", "aspirin"] }));
    expect(ddiBn({ ingredients: ["paracetamol", "napa"] })).toBeNull(); // unknown rule → keep English
  });

  it("never claims safety and keeps unknown text in English", () => {
    expect(STATUS_BN.NO_INTERACTION_FOUND_IN_AVAILABLE_EVIDENCE).toContain("নিরাপদ নিশ্চিত নয়");
    expect(gapBn("Some new engine message")).toBeNull();
    expect(gapBn("'Xyz' could not be identified; it was not checked for interactions.")).toContain("'Xyz'");
    expect(allergyBn({ match_type: "drug_class", message: "unexpected wording" })).toBeNull();
  });

  it("converts digits only in Bangla", () => {
    expect(num(2026, "bn")).toBe("২০২৬");
    expect(num(2026, "en")).toBe("2026");
  });
});
