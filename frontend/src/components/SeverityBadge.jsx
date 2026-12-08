import { useLang } from "../i18n.jsx";
import { SEVERITY_BN } from "../safetyText.js";

const CLASS = {
  Major: "sev-major",
  Moderate: "sev-moderate",
  Minor: "sev-minor",
  "Not graded": "sev-neutral",
  "Requires review": "sev-review",
};

export default function SeverityBadge({ value }) {
  const { lang } = useLang();
  const label = value || "Unknown";
  return <span className={`badge ${CLASS[value] || "sev-neutral"}`}>{lang === "bn" ? SEVERITY_BN[value] || label : label}</span>;
}
