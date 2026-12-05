"""Curated, structured safety knowledge used by the RxLens safety engine.

Provenance rules (important for a Clinical Decision Support System):

* DDI_RULES are the seven interaction pairs that already existed in the original
  project (`rxlens_ddi.KNOWN_DDI_PAIRS`). Their text and severities are unchanged.
  They were written by the project team and are NOT a complete DDI database.
  The engine labels every result produced from them as
  "RxLens curated rule (project team) - verify with a pharmacist".
* ALLERGY_CLASSES list textbook class membership (e.g. amoxicillin is a penicillin).
  Cross-reactivity entries (e.g. penicillin -> cephalosporins) are reported with
  lower certainty and an explicit "uncertain" flag.
* CONDITION_RULES are the original kidney / liver rules from the project.
  All other conditions are screened against the contraindication text in
  generic.csv instead of invented rules.

No severity or interaction is added here that the project did not already have.
"""

from __future__ import annotations

# Proposal severity scale: Minor/Low, Moderate, Major/High.
SEVERITY_SCALE = {
    "High": "Major",
    "Moderate-High": "Moderate",  # original label kept in `original_severity`
    "Moderate": "Moderate",
    "Low": "Minor",
}

RULE_SOURCE = "RxLens curated rule set (original project rules, not a complete DDI database)"

# key: frozenset of two base ingredient names (see rxlens_text.normalize_ingredient)
DDI_RULES: dict[frozenset[str], dict[str, str]] = {
    frozenset({"warfarin", "ibuprofen"}): {
        "severity": "High",
        "effect": "Increased risk of gastrointestinal and systemic bleeding.",
        "recommendation": "Avoid concurrent NSAID use with warfarin or monitor INR closely.",
    },
    frozenset({"warfarin", "aspirin"}): {
        "severity": "High",
        "effect": "Additive anticoagulant/antiplatelet effect increases bleeding risk.",
        "recommendation": "Consult physician before combining; watch for signs of bleeding.",
    },
    frozenset({"metformin", "alcohol"}): {
        "severity": "Moderate-High",
        "effect": "Increased risk of lactic acidosis and hypoglycemia.",
        "recommendation": "Avoid excessive alcohol intake while taking metformin.",
        # The rule is about drinking alcohol (systemic ethanol). Isopropyl alcohol in a
        # hand rub or antiseptic is a different substance used on the skin.
        "systemic_only": "true",
    },
    frozenset({"clarithromycin", "simvastatin"}): {
        "severity": "High",
        "effect": "Elevated statin levels increase risk of myopathy or rhabdomyolysis.",
        "recommendation": "Temporarily suspend simvastatin during clarithromycin therapy.",
    },
    frozenset({"ciprofloxacin", "tizanidine"}): {
        "severity": "High",
        "effect": "Markedly increased tizanidine concentration causing hypotension/sedation.",
        "recommendation": "Contraindicated; avoid co-administration.",
    },
    frozenset({"amoxicillin", "methotrexate"}): {
        "severity": "Moderate-High",
        "effect": "Reduced renal clearance of methotrexate may raise toxicity.",
        "recommendation": "Monitor for methotrexate toxicity if combined.",
    },
    frozenset({"omeprazole", "clopidogrel"}): {
        "severity": "Moderate",
        "effect": "May reduce antiplatelet activation of clopidogrel.",
        "recommendation": "Consider alternative acid suppressant (e.g., pantoprazole) if advised.",
    },
}

# Non-medicine exposures a user may type into a medication list.
LIFESTYLE_EXPOSURES = {"alcohol": "alcohol (drinking)", "ethanol": "alcohol (drinking)"}

# ---------------------------------------------------------------------------
# Allergy classes
# ---------------------------------------------------------------------------
# members: base ingredient names that belong to the class.
# cross_reactive: other classes with possible (not certain) cross-reactivity.
# dataset_class_keywords: words that, if present in generic.csv "drug class",
#   also indicate membership (secondary signal; the dataset classes are incomplete).
ALLERGY_CLASSES: dict[str, dict] = {
    "penicillin": {
        "label": "Penicillins (beta-lactam antibiotics)",
        "aliases": ["penicillin", "penicillins", "pcn"],
        "members": [
            "amoxicillin", "ampicillin", "cloxacillin", "flucloxacillin", "dicloxacillin",
            "benzylpenicillin", "phenoxymethylpenicillin", "benzathine penicillin",
            "procaine penicillin", "benzyl penicillin", "piperacillin", "pivmecillinam",
            "mecillinam", "ticarcillin", "temocillin", "bacampicillin",
        ],
        "dataset_class_keywords": ["penicillin"],
        "cross_reactive": ["cephalosporin", "carbapenem"],
    },
    "cephalosporin": {
        "label": "Cephalosporins",
        "aliases": ["cephalosporin", "cephalosporins"],
        "members": [
            "cefixime", "cefuroxime", "ceftriaxone", "cephradine", "cefradine", "cefaclor",
            "cefpodoxime", "cefadroxil", "cephalexin", "cefalexin", "cefotaxime", "ceftazidime",
            "cefepime", "cefoperazone", "cefprozil", "cefdinir", "ceftibuten", "cefazolin",
            "cefditoren", "ceftaroline", "cefuroxime axetil",
        ],
        "dataset_class_keywords": ["cephalosporin"],
        "cross_reactive": ["penicillin"],
    },
    "carbapenem": {
        "label": "Carbapenems",
        "aliases": ["carbapenem", "carbapenems"],
        "members": ["meropenem", "imipenem", "ertapenem", "doripenem"],
        "dataset_class_keywords": ["carbapenem"],
        "cross_reactive": ["penicillin"],
    },
    "sulfonamide": {
        "label": "Sulfonamide antibiotics",
        "aliases": ["sulfa", "sulpha", "sulfonamide", "sulphonamide", "sulfonamides"],
        "members": [
            "sulfamethoxazole", "sulphamethoxazole", "sulfadiazine", "silver sulfadiazine",
            "sulfasalazine", "sulphasalazine", "sulfacetamide", "sulfadoxine",
        ],
        "dataset_class_keywords": ["sulphonamide", "sulfonamide"],
        "cross_reactive": [],
    },
    "nsaid": {
        "label": "NSAIDs (non-steroidal anti-inflammatory drugs)",
        "aliases": ["nsaid", "nsaids", "non-steroidal anti-inflammatory"],
        "members": [
            "ibuprofen", "dexibuprofen", "diclofenac", "naproxen", "aceclofenac", "ketorolac",
            "indomethacin", "mefenamic acid", "piroxicam", "meloxicam", "tenoxicam",
            "lornoxicam", "etoricoxib", "celecoxib", "flurbiprofen", "ketoprofen",
            "dexketoprofen", "nabumetone", "etodolac", "tolfenamic acid", "aspirin",
        ],
        "dataset_class_keywords": ["nsaid", "non-steroidal anti-inflammatory"],
        "cross_reactive": [],
    },
    "macrolide": {
        "label": "Macrolide antibiotics",
        "aliases": ["macrolide", "macrolides"],
        "members": ["azithromycin", "clarithromycin", "erythromycin", "roxithromycin",
                    "spiramycin"],
        "dataset_class_keywords": ["macrolide"],
        "cross_reactive": [],
    },
    "quinolone": {
        "label": "Fluoroquinolones / quinolones",
        "aliases": ["quinolone", "quinolones", "fluoroquinolone", "fluoroquinolones"],
        "members": ["ciprofloxacin", "levofloxacin", "moxifloxacin", "ofloxacin",
                    "norfloxacin", "gemifloxacin", "nalidixic acid", "gatifloxacin"],
        "dataset_class_keywords": ["quinolone"],
        "cross_reactive": [],
    },
    "tetracycline": {
        "label": "Tetracyclines",
        "aliases": ["tetracycline", "tetracyclines"],
        "members": ["tetracycline", "doxycycline", "minocycline", "oxytetracycline",
                    "tigecycline", "demeclocycline"],
        "dataset_class_keywords": ["tetracycline"],
        "cross_reactive": [],
    },
}

# ---------------------------------------------------------------------------
# Drug-condition screening
# ---------------------------------------------------------------------------

# Original project rules (kept as-is, now matched on exact base ingredients).
CONDITION_RULES = [
    {
        "condition_keywords": ["kidney", "renal", "ckd", "nephro"],
        "ingredients": ["ibuprofen", "diclofenac", "ketorolac", "metformin"],
        "severity": "Moderate-High",
        "message": "Use caution with '{ingredient}' in renal/kidney conditions.",
    },
    {
        "condition_keywords": ["liver", "hepatic", "hepato", "cirrhosis"],
        "ingredients": ["paracetamol", "atorvastatin", "simvastatin"],
        "severity": "Moderate-High",
        "message": "Monitor hepatic safety when using '{ingredient}' with liver conditions.",
    },
]

# Search terms used to look for a patient condition inside contraindication /
# precaution text of generic.csv. Keys are matched against the user's condition.
CONDITION_SYNONYMS: dict[str, list[str]] = {
    "kidney": ["renal", "kidney", "nephro"],
    "renal": ["renal", "kidney"],
    "ckd": ["renal", "kidney"],
    "liver": ["hepatic", "liver", "hepato"],
    "hepatic": ["hepatic", "liver"],
    "pregnan": ["pregnan"],
    "breastfeed": ["lactation", "breast", "nursing"],
    "lactat": ["lactation", "breast"],
    "asthma": ["asthma", "bronchospasm"],
    "diabet": ["diabet"],
    "heart failure": ["heart failure", "cardiac failure"],
    "hypertension": ["hypertension"],
    "high blood pressure": ["hypertension"],
    "peptic ulcer": ["peptic ulcer", "gastrointestinal bleeding", "ulcer"],
    "ulcer": ["ulcer"],
    "epilep": ["epilep", "seizure", "convuls"],
    "seizure": ["seizure", "epilep", "convuls"],
    "glaucoma": ["glaucoma"],
    "g6pd": ["g6pd", "glucose-6-phosphate"],
    "porphyria": ["porphyria"],
    "myasthenia": ["myasthenia"],
    "bleeding": ["bleeding", "haemorrhag", "hemorrhag"],
    "thyroid": ["thyroid"],
}

# Lines in a prescription that are instructions, not medicines.
INSTRUCTION_PREFIXES = (
    "adv", "advice", "advise", "instruction", "follow up", "follow-up", "f/u", "next visit",
    "review", "c/c", "c/o", "o/e", "dx", "diagnosis", "investigation", "inv", "test",
    "patient", "name", "age", "sex", "date", "dr", "doctor", "reg", "bmdc", "mbbs",
    "chamber", "phone", "mobile", "signature", "bp", "pulse", "weight", "temp",
)
INSTRUCTION_WORDS = (
    "drink", "water", "rest", "avoid", "diet", "exercise", "walk", "sleep", "after meal",
    "before meal", "come back", "visit", "check", "plenty", "fluids",
)

MEDICAL_DISCLAIMER = (
    "RxLens AI is a clinical decision-support and information tool. It does not replace "
    "a licensed doctor or pharmacist. Results come from the bundled medicine dataset and a "
    "limited rule set; the absence of a warning does NOT mean a combination is safe. "
    "Always confirm with a healthcare professional before starting, stopping or changing "
    "any medicine."
)

# Words a monograph may use to refer to a drug's class instead of its name
# (e.g. the paracetamol monograph says "anticoagulant effect of warfarin and other
# coumarins"). Used only to *find* monograph text; never to create an interaction.
INGREDIENT_CLASS_TERMS: dict[str, list[str]] = {
    "warfarin": ["anticoagulant", "coumarin"],
    "aspirin": ["salicylate", "antiplatelet", "NSAID"],
    "clopidogrel": ["antiplatelet"],
    "metformin": ["biguanide", "antidiabetic", "hypoglycaemic", "hypoglycemic"],
    "omeprazole": ["proton pump inhibitor"],
    "esomeprazole": ["proton pump inhibitor"],
    "pantoprazole": ["proton pump inhibitor"],
    "simvastatin": ["statin", "HMG-CoA"],
    "atorvastatin": ["statin", "HMG-CoA"],
    "rosuvastatin": ["statin", "HMG-CoA"],
    "methotrexate": ["methotrexate"],
}
