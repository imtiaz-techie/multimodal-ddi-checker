const CLASS = {
  Major: "sev-major",
  Moderate: "sev-moderate",
  Minor: "sev-minor",
  "Not graded": "sev-neutral",
  "Requires review": "sev-review",
};

export default function SeverityBadge({ value }) {
  return <span className={`badge ${CLASS[value] || "sev-neutral"}`}>{value || "Unknown"}</span>;
}
