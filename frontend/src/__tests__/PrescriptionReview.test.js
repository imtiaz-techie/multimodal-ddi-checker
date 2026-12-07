import { describe, expect, it } from "vitest";
import { itemsReady } from "../pages/PrescriptionReviewPage.jsx";

describe("itemsReady (confirm button rule)", () => {
  it("requires every line to be confirmed or excluded", () => {
    expect(itemsReady([{ confirmed: true, excluded: false }, { confirmed: false, excluded: false }])).toBe(false);
  });
  it("requires at least one confirmed medicine", () => {
    expect(itemsReady([{ confirmed: false, excluded: true }])).toBe(false);
    expect(itemsReady([])).toBe(false);
  });
  it("is ready when all lines are decided", () => {
    expect(itemsReady([{ confirmed: true, excluded: false }, { confirmed: false, excluded: true }])).toBe(true);
  });
});
