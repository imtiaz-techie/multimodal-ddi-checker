"""Regression tests for the 11 bugs confirmed in PROJECT_AUDIT_REPORT.md.

Each test reproduces the exact failing example from the audit, so if a bug ever
returns, the test named after it fails.
"""

import subprocess
import sys
from pathlib import Path

from rxlens_advisor import RxLensAdvisor
from rxlens_ocr import analyze_prescription_text, parse_prescription_lines

PROJECT_ROOT = Path(__file__).resolve().parents[1]


# BUG-01 -------------------------------------------------------------------
def test_bug01_brand_with_strength_matches_correct_product(core):
    res = core.resolve_product("Seclo 20mg")
    assert res["matched"] and res["product_resolved"]
    assert res["generic"] == "omeprazole"
    assert res["product"]["brand_name"] == "Seclo"
    assert res["product"]["strength"] == "20 mg"
    # previously matched 'Eclo' (clobetasol ointment)
    assert "clobetasol" not in str(res["product"]["generic"]).lower()


def test_bug01_misspelling_is_not_silently_accepted(core):
    res = core.resolve_product("Sec1o 20mg")
    assert res["needs_review"] is True
    assert not (res["matched"] and res["status"] == "exact")
    assert any(c["name"] == "seclo" for c in res["candidates"])


def test_bug01_short_unknown_name_is_rejected(core):
    res = core.resolve_product("Xq")
    assert res["matched"] is False


# BUG-02 -------------------------------------------------------------------
def test_bug02_variant_selected_by_strength_not_first_row(core):
    # Seclo rows in CSV order: IV 40 mg/vial, Capsule 40 mg, Capsule 20 mg
    assert core.resolve_product("Seclo 40mg")["product"]["dosage_form"] == "Capsule (Delayed Release)"
    assert core.resolve_product("Inj. Seclo 40 mg/vial")["product"]["dosage_form"] == "IV Injection"


def test_bug02_brand_without_strength_is_not_guessed(core):
    res = core.resolve_product("Seclo")
    assert res["matched"] is True            # the generic (omeprazole) is certain
    assert res["product_resolved"] is False  # but the product variant is not chosen blindly
    assert len(res["variants"]) == 3


def test_bug02_unknown_strength_is_flagged(core):
    res = core.resolve_product("Seclo 25mg")
    assert res["needs_review"] is True
    assert res["product_resolved"] is False


# BUG-03 -------------------------------------------------------------------
def test_bug03_duplicate_paracetamol_detected_and_nothing_dropped(ddi):
    out = ddi.check_interactions(["Napa", "Ace", "Napa Extra"])
    inputs = [m["input"] for m in out["consolidated_medications"]]
    assert inputs == ["Napa", "Ace", "Napa Extra"]      # previously 'Ace' was dropped
    dup = [d for d in out["duplicate_therapy_alerts"] if d.get("ingredient") == "paracetamol"]
    assert dup, out["duplicate_therapy_alerts"]
    assert set(dup[0]["medicines"]) == {"Napa", "Ace", "Napa Extra"}
    assert "Napa Extra" in dup[0]["combination_products"]


def test_bug03_same_class_duplication(ddi):
    out = ddi.check_interactions(["Ibuprofen", "Diclofenac"])
    assert any(d["type"] == "same_drug_class" for d in out["duplicate_therapy_alerts"])


# BUG-04 -------------------------------------------------------------------
def test_bug04_penicillin_allergy_flags_amoxicillin(ddi):
    out = ddi.check_interactions(["Moxacil 500mg"], allergies=["penicillin"])
    alerts = out["allergy_alerts"]
    assert alerts and alerts[0]["ingredient"] == "amoxicillin"
    assert alerts[0]["match_type"] == "drug_class"
    assert alerts[0]["source"]


def test_bug04_cross_reactivity_is_marked_uncertain(ddi):
    out = ddi.check_interactions(["Cef-3"], allergies=["penicillin"])
    alert = out["allergy_alerts"][0]
    assert alert["match_type"] == "possible_cross_reactivity"
    assert alert["certainty"] == "uncertain"


def test_bug04_no_false_allergy_alert(ddi):
    out = ddi.check_interactions(["Napa"], allergies=["penicillin"])
    assert out["allergy_alerts"] == []


# BUG-05 -------------------------------------------------------------------
def test_bug05_unknown_medicine_is_never_safe(ddi):
    out = ddi.check_interactions(["xyzzy", "Napa"])
    assert out["overall_status"] == "UNKNOWN_MEDICINE"
    assert out["has_risk"] is True
    assert out["is_confirmed_safe"] is False
    assert "xyzzy" in out["unknown_medicines"]
    assert out["pair_results"][0]["status"] == "UNKNOWN_MEDICINE"


def test_bug05_no_finding_is_worded_as_absence_of_evidence(ddi):
    out = ddi.check_interactions(["Seclo 20mg", "Montene"])
    assert out["is_confirmed_safe"] is False
    assert out["requires_professional_verification"] is True
    assert "not a confirmation of safety" in out["overall_label"] or out["overall_status"] != \
        "NO_INTERACTION_FOUND_IN_AVAILABLE_EVIDENCE"


# BUG-06 -------------------------------------------------------------------
def test_bug06_prices_compared_per_unit(core):
    report = core.get_alternatives("Napa 500mg", limit=10)
    target = report["target"]
    assert target["unit_price"] == 1.2 and target["unit_basis"] == "per unit"
    assert target["package_price"] == 612.0          # 510's pack, shown separately
    prices = [a["unit_price"] for a in report["alternatives"] if a["price_comparable"]]
    assert prices == sorted(prices)
    for alt in report["alternatives"]:
        assert alt["strength"] == "500 mg" and alt["dosage_form"] == "Tablet"
        assert alt["ingredients"] == ["paracetamol"]


def test_bug06_liquid_prices_no_longer_missing(core):
    syrup = core.resolve_product("Syp. Napa 120 mg/5 ml")
    # 'Package Size' was empty for liquids, so the old code had no price at all
    assert syrup["matched"]
    rows = core.med_df[(core.med_df["brand name"] == "Napa") & (core.med_df["dosage form"] == "Syrup")]
    assert rows.iloc[0]["unit_basis"] == "per ml"
    assert rows.iloc[0]["unit_price"] is not None


def test_bug06_alternatives_never_cross_ingredient(core):
    report = core.get_alternatives("Seclo 20mg", limit=20)
    assert report["alternatives"]
    for alt in report["alternatives"]:
        assert alt["ingredients"] == ["omeprazole"]
        assert alt["strength"] == "20 mg"
        assert alt["dosage_form"] == "Capsule (Delayed Release)"


def test_bug06_unresolved_product_gets_no_alternatives(core):
    assert core.get_alternatives("Napa")["status"] == "needs_variant"
    assert core.get_alternatives("xyzzy")["status"] == "unresolved"


# BUG-07 -------------------------------------------------------------------
def test_bug07_advisor_uses_real_patient_profile(phr_ui):
    phr_ui.phr.set_patient_profile("Rahima Begum", 61, ["penicillin"], ["kidney"])
    advisor = RxLensAdvisor(phr_ui)
    result = advisor.evaluate_patient_safety("Moxacil 500mg\nIbuprofen 400mg")
    assert result["patient"]["name"] == "Rahima Begum"
    assert result["allergy_alerts"], "allergy from PHR must be used"
    assert result["condition_warnings"], "condition from PHR must be used"
    report = advisor.build_report_text("Napa 500mg", alt_query="Napa 500mg")
    assert "Patient: Rahima Begum" in report
    assert "Patient: Patient" not in report
    assert "Disclaimer" in report


# BUG-08 -------------------------------------------------------------------
def test_bug08_lookup_medicine_returns_real_data(phr_ui):
    out = phr_ui.lookup_medicine("Seclo 20mg")
    assert out["resolved"]["matched"] is True
    assert out["generic_info"]["omeprazole"]["generic_name"] == "Omeprazole"
    assert out["alternatives"]["alternatives"], "alternatives must not be empty"


# BUG-09 -------------------------------------------------------------------
def test_bug09_default_dataset_paths_work_from_any_directory(tmp_path):
    code = ("from rxlens_core import RxLensMedicineEngine; "
            "e = RxLensMedicineEngine(); print(len(e.med_df))")
    run = subprocess.run([sys.executable, "-c", code], cwd=tmp_path, capture_output=True, text=True,
                         env={"PYTHONPATH": str(PROJECT_ROOT), "SYSTEMROOT": "C:\\Windows", "PATH": ""},
                         timeout=120)
    assert run.returncode == 0, run.stderr
    assert int(run.stdout.strip()) > 20000


def test_bug09_folder_style_paths_accepted(core):
    from rxlens_core import RxLensMedicineEngine
    e = RxLensMedicineEngine("medicine.csv", "generic.csv")   # the old defaults (folders)
    assert len(e.med_df) == len(core.med_df)


# BUG-10 -------------------------------------------------------------------
def test_bug10_topical_isopropyl_alcohol_not_flagged_with_metformin(ddi):
    out = ddi.check_interactions(["Comet", "Aquisol"])      # metformin + antiseptic
    assert out["ddi_alerts"] == []
    assert any("isopropyl alcohol" in n for n in out["rule_notes"])


def test_bug10_drinking_alcohol_still_flagged(ddi):
    out = ddi.check_interactions(["Comet", "alcohol"])
    assert [a["pair"] for a in out["ddi_alerts"]] == ["metformin + alcohol"]


# BUG-11 -------------------------------------------------------------------
def test_bug11_prescription_parsing_noise(core):
    text = ("Rx\nTab. Napa 500mg 1+0+1 x 7 days\nAdv: drink water\n"
            "Tab. Ace Plus 1 tab tds\nFollow up after 7 days\nqwerty blah")
    analysis = analyze_prescription_text(text, resolver=core.resolve_product)
    names = [i["medicine_query"] for i in analysis["items"]]
    assert names == ["Napa", "Ace Plus"]
    napa = analysis["items"][0]
    assert (napa["strength"], napa["frequency"], napa["duration"]) == ("500mg", "1+0+1", "x 7 days")
    ace = analysis["items"][1]
    assert (ace["dose"], ace["frequency"]) == ("1 tab", "tds")
    ignored = [i["raw_line"] for i in analysis["ignored_lines"]]
    assert "Adv: drink water" in ignored and "Follow up after 7 days" in ignored
    assert [i["raw_line"] for i in analysis["uncertain_lines"]] == ["qwerty blah"]   # kept for review


def test_bug11_medicine_line_with_meal_instruction_kept():
    items = parse_prescription_lines("Napa Extra 1-0-1 after meal")
    assert items and items[0]["medicine_query"] == "Napa Extra"
    assert items[0]["instructions"] == "after meal"


# Found during end-to-end testing: Tesseract read "1+0+1" as "4+0+1" -------
def test_implausible_frequency_flagged_for_review(core):
    from rxlens_ocr import parse_line

    item = parse_line("Tab. Ibuprofen 400mg 4+0+1 x 5 days", resolver=core.resolve_product)
    assert item["needs_review"] is True
    assert any("Unusual frequency" in r for r in item["reasons"])
    normal = parse_line("Tab. Ibuprofen 400mg 1+0+1 x 5 days", resolver=core.resolve_product)
    assert normal["needs_review"] is False


# Found with a real prescription photo: the letterhead was offered as "uncertain medicine" lines
def test_letterhead_lines_are_ignored(core):
    text = ("— AAOS (USA), Fellow Member SICOT (Europe)\n"
            "york HOSPITAL A Department of Casualty, Traumatology\n"
            "Dhaka Medical College & Mitford Hospital\n"
            "Tab. Napa 500mg 1+0+1\n"
            "Cap. Seclo 20mg 1+0+0 before meal")
    analysis = analyze_prescription_text(text, resolver=core.resolve_product)
    assert [i["medicine_query"] for i in analysis["items"]] == ["Napa", "Seclo"]
    assert analysis["uncertain_lines"] == []
    assert len(analysis["ignored_lines"]) == 3


# Found with a real handwritten prescription (medicines typed in after Gemini / manual reading)
def test_real_prescription_lines(core):
    text = ("Dr. Md. Fazlul Hoque\nMBBS, FCPS (Medicine) BD\nDip-Nephrology (China)\n"
            "Ex Head of Deptt. of Medicine\nName: Patient  Age: 29 yrs  Date: 16.5.24\n"
            "1. Tab. Prosan 50mg 1+0+1 চলবে\n2. Tab. Cardizem SR 90 1+0+1 চলবে\n"
            "3. Cap. Dicaltrol 0.25mcg 1+0+0 চলবে\n4. Cap. Zif CI 1+0+0 চলবে")
    analysis = analyze_prescription_text(text, resolver=core.resolve_product)
    assert analysis["uncertain_lines"] == []
    items = analysis["items"]
    assert [i["resolution"]["generic"] for i in items] == ["losartan", "diltiazem", "calcitriol",
                                                           items[3]["resolution"]["generic"]]
    assert all(i["resolution"]["status"] == "exact" for i in items)
    assert all(i["duration"] == "চলবে" for i in items)
    assert len(analysis["ignored_lines"]) == 5


def test_hyphenated_brand_matches_spaced_spelling(core):
    assert core.resolve_product("Cardizem SR 90")["status"] == "exact"
    assert core.resolve_product("A Cof")["matched"] is True


# Found with Gemini output of a real handwritten prescription
def test_gemini_bangla_output_parsed(core):
    text = "Tab prosen 50mg ১+০+১/প্রতিদিন\nTab cardizem SR 90 ১+০+১/প্রতিদিন"
    items = analyze_prescription_text(text, resolver=core.resolve_product)["items"]
    assert [i["medicine_query"] for i in items] == ["prosen", "cardizem SR"]
    assert [i["frequency"] for i in items] == ["1+0+1", "1+0+1"]
    assert all(i["instructions"] == "প্রতিদিন" for i in items)
    # "prosen 50mg" must become Prosan (losartan, exists in 50 mg), never Rosen (a contraceptive)
    assert items[0]["resolution"]["generic"] == "losartan"
    assert items[0]["needs_review"] is True
    assert items[1]["resolution"]["generic"] == "diltiazem"


# Found with Gemini output of a second real handwritten prescription
def test_gemini_after_eat_and_double_strength(core):
    text = ("Tab. Alkanon 500mg/750mg 0+1+0+1 after eat x 14 days\n"
            "Cap. Pantonix 40mg 1+0+1 Before eat x 14 days\n"
            "Cap. Myolax 50mg 1+0+1 after eat x 14 days\n"
            "Cap. N-bion 1+0+1 after eat x 14 days\n"
            "Cap. Kendical DX 1+0+1 after eat x 1 month")
    items = analyze_prescription_text(text, resolver=core.resolve_product)["items"]
    assert [i["medicine_query"] for i in items] == ["Alkanon", "Pantonix", "Myolax", "N-bion", "Kendical DX"]
    assert [i["resolution"]["generic"] for i in items][:3] == ["nabumetone", "pantoprazole", "tolperisone"]
    assert items[0]["strength"] == "500mg" and items[0]["needs_review"] is True
    assert any("More than one strength" in r for r in items[0]["reasons"])
    assert items[1]["instructions"].lower() == "before eat"
    assert items[4]["resolution"]["status"] == "fuzzy"       # Kendical -> Kindical-DX, user confirms
