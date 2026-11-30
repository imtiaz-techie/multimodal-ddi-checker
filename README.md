# RxLens AI — Multimodal Prescription Consolidator & Drug-Drug Interaction (DDI) Checker

**RxLens AI** is a clinical decision-support and medication safety assistant designed to parse multi-line prescriptions, resolve local brand names to generic molecules, detect Drug-Drug Interactions (DDIs), check patient-specific allergies and medical conditions, and recommend cost-effective generic alternatives ranked by price.

---

## System Architecture

```text
Prescription Text / OCR Input (rxlens_ocr.py)
        |
        v
Brand-to-Generic Resolution & Local Drug Catalog (rxlens_core.py)
        |
        v
Drug-Drug Interaction & Condition/Allergy Engine (rxlens_ddi.py)
        |
        v
Clinical Safety Synthesis & Price-Ranked Alternatives (rxlens_advisor.py)
        |
        v
Personal Health Record (PHR) & Interactive CLI / Report UI (phr_ui.py)
```

---

## Project Modules

| Module | Description |
| :--- | :--- |
| **`rxlens_core.py`** | Normalizes drug queries and resolves Bangladeshi brand names to active generic ingredients using `medicine.csv` and `generic.csv`. |
| **`rxlens_ddi.py`** | Evaluates pairwise Drug-Drug Interactions (DDIs), severity levels, clinical effects, and actionable recommendations. |
| **`rxlens_ocr.py`** | Parses multi-line prescription text (`parse_prescription_lines`) to extract drug names, strengths (`mg`/`ml`), and dosing schedules (`1+0+1`), building clean inputs for DDI checks. |
| **`rxlens_advisor.py`** | Synthesizes patient profile data (allergies, renal/hepatic conditions, active medications) with DDI findings (`evaluate_patient_safety`), ranks equivalent generic brands in ascending order of price (`rank_alternatives_by_price`), and generates structured clinical & price reports (`build_report_text`). |
| **`phr_ui.py`** | Manages persistent Personal Health Records (`PHRManager`) and provides an interactive 7-option CLI (`RxLensPHRUI`) for profile setup, medication tracking, medicine lookup, DDI analysis, and full safety/price reporting. |
| **`test_rxlens.py`** | End-to-end automated verification suite covering brand resolution, multi-line prescription parsing, DDI/condition warnings, price-ranked alternatives, and edge cases. |

---

## Setup & Running Instructions

### 1. Clone the Repository & Install Dependencies
```bash
git clone [https://github.com/imtiaz-techie/multimodal-ddi-checker.git](https://github.com/imtiaz-techie/multimodal-ddi-checker.git)
cd multimodal-ddi-checker
pip install rapidfuzz
```

### 2. Run Automated End-to-End Tests
```bash
python test_rxlens.py
```

### 3. Run a Quick Programmatic Clinical & Price Report Demo
```python
import phr_ui

ui = phr_ui.RxLensPHRUI("medicine.csv/medicine.csv", "generic.csv/generic.csv")
ui.phr.set_patient_profile("Demo Patient", 42, ["penicillin"], ["kidney"])
ui.phr.add_medication("Warfarin", "5mg", "0+0+1")

report = ui.get_advisor_report(
    prescription_text="Ibuprofen 400mg\nSeclo 20mg",
    alt_query="Napa 500mg",
)
print(report)
```

### 4. Launch Interactive CLI
```python
import phr_ui

ui = phr_ui.RxLensPHRUI("medicine.csv/medicine.csv", "generic.csv/generic.csv")
ui.run_cli()
```

---

## Team Contributions

- **Mohammad Shah Imtiaz (`imtiaz-techie`)** — Clinical & Price Synthesis Layer (`rxlens_advisor.py`), core verification framework (`test_rxlens.py`), repository architecture, and branch/PR integration.
- **Kakoli** — Prescription Line Parsing & OCR Preprocessing (`rxlens_ocr.py`) and expanded end-to-end test coverage (`test_rxlens.py`).
- **Tasnim (`tasnim501`)** — Personal Health Record (`PHRManager`), interactive CLI (`phr_ui.py`), and `RxLensAdvisor` report UI integration.
