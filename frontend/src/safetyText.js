// Bangla wording for safety results.
//
// Rules (patient safety):
// * Every Bangla sentence is built from the structured fields the engine returns, or is a
//   faithful translation of the project's existing curated rule text (rxlens_knowledge.py).
// * Nothing new is claimed. Text we cannot translate safely (monograph excerpts, AI/RAG
//   answers, unknown messages) is shown in the original English and labelled as such.

export const STATUS_BN = {
  KNOWN_INTERACTION: "পরিচিত ওষুধ-ওষুধ প্রতিক্রিয়া (ইন্টারঅ্যাকশন) পাওয়া গেছে",
  MONOGRAPH_MENTION: "ওষুধের তথ্যপত্রে সম্ভাব্য প্রতিক্রিয়ার উল্লেখ আছে",
  NO_INTERACTION_FOUND_IN_AVAILABLE_EVIDENCE: "উপলব্ধ তথ্যে কোনো প্রতিক্রিয়া পাওয়া যায়নি (এর মানে নিরাপদ নিশ্চিত নয়)",
  INSUFFICIENT_EVIDENCE: "সংযুক্ত তথ্যে যথেষ্ট ক্লিনিক্যাল প্রমাণ নেই",
  UNKNOWN_MEDICINE: "অজানা বা অসমর্থিত ওষুধ",
  REQUIRES_PROFESSIONAL_VERIFICATION: "চিকিৎসক বা ফার্মাসিস্টের যাচাই প্রয়োজন",
};

export const SEVERITY_BN = {
  Major: "উচ্চ ঝুঁকি",
  Moderate: "মাঝারি ঝুঁকি",
  Minor: "কম ঝুঁকি",
  "Not graded": "মাত্রা নির্ধারিত নয়",
  "Requires review": "যাচাই প্রয়োজন",
};

export const CERTAINTY_BN = { high: "উচ্চ", possible: "সম্ভাব্য", uncertain: "অনিশ্চিত" };

// Translations of the seven curated rules in rxlens_knowledge.DDI_RULES (same meaning, plain words).
const DDI_BN = {
  "ibuprofen+warfarin": {
    effect: "পাকস্থলী-অন্ত্রে এবং শরীরের অন্যান্য স্থানে রক্তক্ষরণের ঝুঁকি বাড়ে।",
    recommendation: "ওয়ারফারিনের সাথে NSAID জাতীয় ব্যথানাশক একসাথে ব্যবহার এড়িয়ে চলুন, অথবা ঘন ঘন INR পরীক্ষা করুন।",
  },
  "aspirin+warfarin": {
    effect: "রক্ত জমাট বাঁধা রোধের প্রভাব একসাথে বেড়ে যায়, ফলে রক্তক্ষরণের ঝুঁকি বাড়ে।",
    recommendation: "একসাথে খাওয়ার আগে চিকিৎসকের পরামর্শ নিন; রক্তক্ষরণের লক্ষণ খেয়াল রাখুন।",
  },
  "alcohol+metformin": {
    effect: "ল্যাকটিক অ্যাসিডোসিস এবং রক্তে শর্করা কমে যাওয়ার (হাইপোগ্লাইসেমিয়া) ঝুঁকি বাড়ে।",
    recommendation: "মেটফরমিন চলাকালীন অতিরিক্ত অ্যালকোহল পান এড়িয়ে চলুন।",
  },
  "clarithromycin+simvastatin": {
    effect: "রক্তে স্ট্যাটিনের মাত্রা বেড়ে যায়, ফলে পেশির ক্ষতির (মায়োপ্যাথি বা র‍্যাবডোমায়োলাইসিস) ঝুঁকি বাড়ে।",
    recommendation: "ক্ল্যারিথ্রোমাইসিন চলাকালীন সাময়িকভাবে সিমভাস্টাটিন বন্ধ রাখার বিষয়ে চিকিৎসকের সাথে কথা বলুন।",
  },
  "ciprofloxacin+tizanidine": {
    effect: "টিজানিডিনের মাত্রা অনেক বেড়ে যায়, ফলে রক্তচাপ কমে যাওয়া ও অতিরিক্ত ঝিমুনি হতে পারে।",
    recommendation: "এই দুটি একসাথে ব্যবহার নিষিদ্ধ (contraindicated); একসাথে খাওয়া এড়িয়ে চলুন।",
  },
  "amoxicillin+methotrexate": {
    effect: "কিডনি দিয়ে মেথোট্রেক্সেট বের হওয়া কমে যেতে পারে, ফলে বিষক্রিয়ার ঝুঁকি বাড়ে।",
    recommendation: "একসাথে দেওয়া হলে মেথোট্রেক্সেটের বিষক্রিয়ার লক্ষণ পর্যবেক্ষণ করুন।",
  },
  "clopidogrel+omeprazole": {
    effect: "ক্লোপিডোগ্রেলের রক্ত পাতলা রাখার (অ্যান্টিপ্লেটলেট) কার্যকারিতা কমে যেতে পারে।",
    recommendation: "চিকিৎসক পরামর্শ দিলে অন্য অ্যাসিড-কমানোর ওষুধ (যেমন প্যান্টোপ্রাজল) বিবেচনা করুন।",
  },
};

export function ddiBn(alert) {
  const key = [...(alert.ingredients || [])].sort().join("+");
  return DDI_BN[key] || null;
}

const list = (arr) => (arr || []).join(", ");

export function duplicateBn(d) {
  if (d.type === "same_active_ingredient") {
    return `${d.medicines.length}টি ওষুধে একই উপাদান (${d.ingredient}) আছে: ${list(d.medicines)}। একসাথে খেলে দৈনিক নিরাপদ মোট মাত্রা ছাড়িয়ে যেতে পারে।`;
  }
  if (d.type === "same_drug_class") {
    return `সম্ভাব্য একই ধরনের ওষুধ একাধিকবার: ${list(d.ingredients)} — সবগুলোই ${d.drug_class} গ্রুপের।`;
  }
  return null;
}

export function allergyBn(a) {
  const m = a.message || "";
  switch (a.match_type) {
    case "direct_ingredient":
      return `'${a.medicine}' ওষুধে ${a.ingredient} আছে, যা রোগীর অ্যালার্জি হিসেবে লেখা আছে।`;
    case "drug_class": {
      const cls = (m.match(/belongs to (.+); patient/) || [])[1];
      return cls ? `${a.ingredient} ('${a.medicine}') ${cls} গ্রুপের ওষুধ; রোগীর ${a.allergy} এ অ্যালার্জি আছে।` : null;
    }
    case "same_class_as_allergen": {
      const cls = (m.match(/same class \((.+)\) as/) || [])[1];
      return cls ? `${a.ingredient} ('${a.medicine}') রেকর্ড করা অ্যালার্জেন ${a.allergy} এর একই গ্রুপের (${cls})।` : null;
    }
    case "possible_cross_reactivity":
      return `${a.ingredient} ('${a.medicine}') এর সাথে ${a.allergy} অ্যালার্জির ক্রস-রিঅ্যাকশন হতে পারে। এটি সম্ভব, তবে নিশ্চিত নয়।`;
    case "dataset_drug_class": {
      const cls = (m.match(/drug class '(.+)', related/) || [])[1];
      return cls ? `ওষুধের ডেটাসেটে ${a.ingredient} কে '${cls}' গ্রুপে রাখা হয়েছে, যা ${a.allergy} অ্যালার্জির সাথে সম্পর্কিত।` : null;
    }
    default:
      return null;
  }
}

export function conditionBn(c) {
  const m = c.message || "";
  if (m.startsWith("Use caution with")) return `কিডনির রোগে '${c.generic}' ব্যবহারে সতর্কতা প্রয়োজন।`;
  if (m.startsWith("Monitor hepatic safety")) return `লিভারের রোগে '${c.generic}' ব্যবহারের সময় লিভারের নিরাপত্তা পর্যবেক্ষণ করুন।`;
  const hit = (m.match(/contraindication text mentions '(.+)'\. Review before use\./) || [])[1];
  if (hit) return `${c.generic} এর তথ্যপত্রে যেসব ক্ষেত্রে ব্যবহার নিষেধ (contraindication), সেখানে '${hit}' এর উল্লেখ আছে। ব্যবহারের আগে চিকিৎসকের সাথে যাচাই করুন।`;
  return null;
}

export function mentionBn(mm) {
  return `${mm.monograph} এর তথ্যপত্রে (${mm.section} অংশে) এই সংমিশ্রণের উল্লেখ আছে। তথ্যসূত্রে ঝুঁকির মাত্রা বলা নেই।`;
}

const GAP_PATTERNS = [
  [/^No allergies are recorded; allergy screening could not be performed\.$/, () => "কোনো অ্যালার্জি লেখা নেই, তাই অ্যালার্জি পরীক্ষা করা যায়নি।"],
  [/^No medical conditions are recorded; condition screening could not be performed\.$/, () => "কোনো রোগ বা শারীরিক অবস্থা লেখা নেই, তাই সেই পরীক্ষা করা যায়নি।"],
  [/^'(.+)' could not be identified; it was not checked for interactions\.$/, (x) => `'${x[1]}' শনাক্ত করা যায়নি; এটি ইন্টারঅ্যাকশনের জন্য পরীক্ষা করা হয়নি।`],
  [/^'(.+)' needs confirmation: (.+)$/, (x) => `'${x[1]}' নিশ্চিত করা প্রয়োজন (কারণ: ${x[2]})`],
  [/^Fewer than two medicines were provided; no drug-drug pairs to check\.$/, () => "দুটির কম ওষুধ দেওয়া হয়েছে, তাই ওষুধ-ওষুধ জোড়া পরীক্ষা করার কিছু নেই।"],
  [/^Condition '(.+)' could not be screened/, (x) => `'${x[1]}' অবস্থাটি পরীক্ষা করা যায়নি (এর জন্য কোনো নিয়ম বা খোঁজার শব্দ নেই)।`],
  [/^'(.+)' was not analysed because it could not be confirmed/, (x) => `'${x[1]}' নিশ্চিত করা যায়নি বলে পরীক্ষা করা হয়নি। সঠিক ওষুধটি বেছে নিয়ে আবার পরীক্ষা করুন।`],
];

export function gapBn(text) {
  for (const [re, fn] of GAP_PATTERNS) {
    const x = String(text).match(re);
    if (x) return fn(x);
  }
  return null;
}

export const DISCLAIMER_BN =
  "RxLens AI একটি ক্লিনিক্যাল সিদ্ধান্ত-সহায়ক ও তথ্যভিত্তিক টুল। এটি নিবন্ধিত চিকিৎসক বা ফার্মাসিস্টের বিকল্প নয়। " +
  "কোনো সতর্কতা না দেখানো মানে এই নয় যে ওষুধগুলো একসাথে নিরাপদ। কোনো ওষুধ শুরু, বন্ধ বা পরিবর্তনের আগে " +
  "অবশ্যই একজন স্বাস্থ্যসেবা পেশাদারের সাথে পরামর্শ করুন।";
