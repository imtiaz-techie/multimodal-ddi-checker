"""Personal Health Record (JSON file) + interactive command-line interface.

Run from the project folder:   python phr_ui.py
The web application (backend/ + frontend/) is the main interface; this CLI is kept
as a lightweight offline tool and for teaching/debugging.
"""

import json
import os
from pathlib import Path
from typing import Any

from rxlens_core import PROJECT_ROOT, RxLensMedicineEngine
from rxlens_ddi import RxLensDDIEngine

# Default PHR file lives in <project>/data/, not in whatever folder the terminal is in.
DEFAULT_PHR_PATH = Path(os.environ.get("RXLENS_PHR_PATH", PROJECT_ROOT / "data" / "phr_records.json"))


class PHRManager:
    """Simple Personal Health Record (PHR) store backed by a local JSON file."""

    def __init__(self, storage_path: str | Path | None = None) -> None:
        self.storage_path = Path(storage_path) if storage_path else DEFAULT_PHR_PATH
        self.data = self._load()

    def _default_data(self) -> dict[str, Any]:
        return {
            "patient": {"name": "", "age": None, "allergies": [], "conditions": []},
            "medications": [],
        }

    def _load(self) -> dict[str, Any]:
        if self.storage_path.exists():
            try:
                with self.storage_path.open("r", encoding="utf-8") as f:
                    loaded = json.load(f)
                if isinstance(loaded, dict):
                    loaded.setdefault("patient", {"name": "", "age": None, "allergies": [], "conditions": []})
                    loaded.setdefault("medications", [])
                    return loaded
            except Exception:
                pass
        return self._default_data()

    def save(self) -> None:
        if not isinstance(self.data, dict):
            self.data = self._default_data()
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        with self.storage_path.open("w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=2, ensure_ascii=False)

    def set_patient_profile(
        self,
        name: str,
        age: int | None = None,
        allergies: list[str] | None = None,
        conditions: list[str] | None = None,
    ) -> dict[str, Any]:
        if not isinstance(self.data, dict):
            self.data = self._default_data()
        self.data["patient"] = {
            "name": (name or "").strip(),
            "age": age,
            "allergies": [a.strip() for a in (allergies or []) if a and a.strip()],
            "conditions": [c.strip() for c in (conditions or []) if c and c.strip()],
        }
        self.save()
        return self.data["patient"]

    def add_medication(
        self, medicine_input: str, dosage: str = "", schedule: str = ""
    ) -> list[dict[str, str]]:
        if not isinstance(self.data, dict):
            self.data = self._default_data()
        meds = self.data.get("medications")
        if not isinstance(meds, list):
            meds = []
            self.data["medications"] = meds

        clean_med = (medicine_input or "").strip()
        if not clean_med:
            return meds

        entry = {
            "medicine": clean_med,
            "dosage": (dosage or "").strip(),
            "schedule": (schedule or "").strip(),
        }
        existing_names = {
            str(m.get("medicine", "")).lower()
            for m in meds
            if isinstance(m, dict)
        }
        if clean_med.lower() not in existing_names:
            meds.append(entry)
            self.save()
        return meds

    def update_medication(
        self, medicine_name: str, dosage: str | None = None, schedule: str | None = None
    ) -> list[dict[str, str]]:
        """Edit dosage / schedule of an existing medication (matched case-insensitively)."""
        if not isinstance(self.data, dict):
            self.data = self._default_data()
        target = (medicine_name or "").strip().lower()
        for med in self.data.get("medications") or []:
            if isinstance(med, dict) and str(med.get("medicine", "")).lower() == target:
                if dosage is not None:
                    med["dosage"] = dosage.strip()
                if schedule is not None:
                    med["schedule"] = schedule.strip()
                self.save()
                break
        return self.data.get("medications") or []

    def remove_medication(self, medicine_name: str) -> list[dict[str, str]]:
        if not isinstance(self.data, dict):
            self.data = self._default_data()
        meds = self.data.get("medications") or []
        target = (medicine_name or "").strip().lower()
        self.data["medications"] = [
            m for m in meds
            if isinstance(m, dict) and str(m.get("medicine", "")).lower() != target
        ]
        self.save()
        return self.data["medications"]

    def get_summary(self) -> dict[str, Any]:
        if not isinstance(self.data, dict):
            self.data = self._default_data()
        return self.data


class RxLensPHRUI:
    """Interactive CLI / helper interface connecting PHR with Core & DDI Engines."""

    def __init__(
        self,
        medicine_csv_path: str | None = None,
        generic_csv_path: str | None = None,
        phr_path: str | Path | None = None,
        engine: RxLensMedicineEngine | None = None,
    ) -> None:
        # None -> <project>/medicine.csv/medicine.csv (see rxlens_core.resolve_dataset_path)
        self.engine = engine or RxLensMedicineEngine(
            medicine_csv_path=medicine_csv_path,
            generic_csv_path=generic_csv_path,
        )
        self.ddi_engine = RxLensDDIEngine(core_engine=self.engine)
        self.phr = PHRManager(phr_path)

    def lookup_medicine(self, query: str) -> dict[str, Any]:
        """Resolve a medicine, show its monograph summary and eligible cheaper alternatives.

        (The previous version called engine.get_generic_info / engine.get_alternatives,
        which did not exist, so it always returned empty results.)
        """
        resolved = self.ddi_engine.resolve_medicine(query)
        monographs = {}
        if resolved.get("matched"):
            for ingredient in resolved.get("ingredients") or []:
                mono = self.engine.get_monograph(ingredient)
                monographs[ingredient] = None if mono is None else {
                    "generic_name": mono["generic_name"],
                    "drug_class": mono["drug_class"],
                    "monograph_link": mono["monograph_link"],
                    "interaction": mono["sections"]["interaction"][:400],
                    "contraindications": mono["sections"]["contraindications"][:400],
                }
        alternatives = self.engine.get_alternatives(query, limit=5)
        return {
            "query": query,
            "resolved": {k: v for k, v in resolved.items() if k != "raw"},
            "generic_info": monographs,
            "alternatives": alternatives,
        }

    def run_ddi_check(self, prescription_text: str = "") -> dict[str, Any]:
        phr_data = self.phr.data if isinstance(self.phr.data, dict) else {}
        patient = phr_data.get("patient") if isinstance(phr_data.get("patient"), dict) else {}
        raw_meds = phr_data.get("medications") if isinstance(phr_data.get("medications"), list) else []
        phr_meds = [
            " ".join(p for p in (m.get("medicine", ""), m.get("dosage", "")) if p)
            for m in raw_meds
            if isinstance(m, dict) and m.get("medicine")
        ]

        report = self.ddi_engine.check_interactions(
            medications=phr_meds,
            prescription_text=prescription_text or "",
            allergies=patient.get("allergies") or [],
            conditions=patient.get("conditions") or [],
            sources=["phr"] * len(phr_meds),
        )
        if not isinstance(report, dict):
            return {
                "consolidated_medications": [],
                "ddi_alerts": [],
                "allergy_alerts": [],
                "condition_warnings": [],
                "has_risk": False,
            }
        return report

    def get_advisor_report(self, prescription_text: str = "", alt_query: str = "Napa 500mg"):
        from rxlens_advisor import RxLensAdvisor

        advisor = RxLensAdvisor(self)
        return advisor.build_report_text(prescription_text=prescription_text, alt_query=alt_query)

    def run_cli(self) -> None:
        print("--- RxLens AI - PHR, Medicine Lookup & DDI Checker ---")
        while True:
            print("\n1. Set Patient Profile")
            print("2. Add Medication to PHR")
            print("3. View PHR Summary")
            print("4. Lookup Medicine Info & Alternatives")
            print("5. Consolidate Prescription & Check DDI")
            print("6. Full Safety & Price-Ranked Report")
            print("7. Exit")
            choice = input("Choose an option (1-7): ").strip()

            if choice == "1":
                name = input("Patient name: ").strip()
                age_raw = input("Age (optional): ").strip()
                age = int(age_raw) if age_raw.isdigit() else None
                allergies = [a.strip() for a in input("Allergies (comma separated): ").split(",") if a.strip()]
                conditions = [c.strip() for c in input("Conditions (comma separated): ").split(",") if c.strip()]
                profile = self.phr.set_patient_profile(name, age, allergies, conditions)
                print("Saved profile:", profile)
            elif choice == "2":
                med = input("Medicine brand/name: ").strip()
                dosage = input("Dosage (e.g. 500mg): ").strip()
                schedule = input("Schedule (e.g. 1+0+1): ").strip()
                meds = self.phr.add_medication(med, dosage, schedule)
                print("Current medications:", meds)
            elif choice == "3":
                print(json.dumps(self.phr.get_summary(), indent=2, ensure_ascii=False))
            elif choice == "4":
                query = input("Enter medicine name to inspect: ").strip()
                result = self.lookup_medicine(query)
                print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
            elif choice == "5":
                rx_text = input("Paste prescription text (optional, press Enter to skip): ").strip()
                report = self.run_ddi_check(prescription_text=rx_text)
                print(json.dumps(report, indent=2, ensure_ascii=False, default=str))
            elif choice == "6":
                alt_q = input("Medicine name for price-ranked alternatives (default Napa 500mg): ").strip() or "Napa 500mg"
                rx_text = input("Paste prescription text (optional, press Enter to skip): ").strip()
                print("\n" + self.get_advisor_report(prescription_text=rx_text, alt_query=alt_q))
            elif choice == "7":
                print("Exiting PHR & UI module.")
                break
            else:
                print("Invalid option. Please enter 1 to 7.")


if __name__ == "__main__":
    RxLensPHRUI().run_cli()
