// Decorative per-feature illustrations (inline SVG, no external images).
// viewBox is 200 x 150 for every piece so they can be swapped freely.

function Profile() {
  return (
    <>
      <circle cx="100" cy="78" r="62" fill="#e0f2fe" />
      <g className="float-slow">
        <rect x="52" y="36" width="96" height="84" rx="14" fill="#fff" stroke="#bae6fd" strokeWidth="2" />
        <circle cx="80" cy="66" r="13" fill="#38bdf8" />
        <path d="M62 98a18 18 0 0 1 36 0" fill="#0ea5e9" />
        <rect x="106" y="56" width="32" height="6" rx="3" fill="#94a3b8" />
        <rect x="106" y="68" width="24" height="5" rx="2.5" fill="#cbd5e1" />
        <rect x="106" y="86" width="30" height="5" rx="2.5" fill="#cbd5e1" />
        <rect x="106" y="96" width="20" height="5" rx="2.5" fill="#cbd5e1" />
      </g>
      <g className="pop" style={{ transformOrigin: "152px 40px" }}>
        <path d="M152 52s-16-9-16-20a8 8 0 0 1 16-3 8 8 0 0 1 16 3c0 11-16 20-16 20Z" fill="#f43f5e" />
      </g>
      <g className="float-a">
        <circle cx="40" cy="112" r="14" fill="#fff" stroke="#fda4af" strokeWidth="2" />
        <path d="M33 112h4l2-5 3 10 2-5h4" stroke="#f43f5e" strokeWidth="2" fill="none" strokeLinecap="round" strokeLinejoin="round" />
      </g>
    </>
  );
}

function Medications() {
  return (
    <>
      <circle cx="100" cy="78" r="62" fill="#dcfce7" />
      <g className="float-slow">
        <rect x="74" y="34" width="52" height="14" rx="4" fill="#15803d" />
        <rect x="68" y="46" width="64" height="80" rx="12" fill="#fff" stroke="#86efac" strokeWidth="2" />
        <rect x="76" y="66" width="48" height="34" rx="6" fill="#22c55e" />
        <path d="M100 74v18M91 83h18" stroke="#fff" strokeWidth="5" strokeLinecap="round" />
      </g>
      <g className="float-a">
        <g transform="rotate(-30 156 58)">
          <rect x="138" y="48" width="38" height="18" rx="9" fill="#f472b6" />
          <rect x="157" y="48" width="19" height="18" rx="9" fill="#fbcfe8" />
          <rect x="157" y="48" width="8" height="18" fill="#fbcfe8" />
        </g>
      </g>
      <g className="float-b">
        <circle cx="42" cy="100" r="14" fill="#fde68a" />
        <path d="M32 100h20" stroke="#f59e0b" strokeWidth="2.5" strokeLinecap="round" />
      </g>
      <g className="float-a">
        <circle cx="160" cy="112" r="9" fill="#a5f3fc" />
      </g>
    </>
  );
}

function Prescriptions() {
  return (
    <>
      <circle cx="100" cy="78" r="62" fill="#ede9fe" />
      <g className="float-slow">
        <rect x="64" y="22" width="72" height="104" rx="10" fill="#fff" stroke="#c4b5fd" strokeWidth="2" />
        <text x="74" y="48" fontSize="18" fontWeight="800" fill="#7c3aed" fontFamily="Georgia, serif">℞</text>
        {[58, 74, 90, 106].map((y, i) => (
          <g key={y}>
            <circle cx="76" cy={y + 3} r="3" fill={["#7c3aed", "#2563eb", "#0e7490", "#f59e0b"][i]} />
            <rect x="84" y={y} width={[40, 32, 38, 26][i]} height="6" rx="3" fill="#a5b4c8" />
          </g>
        ))}
        <rect className="scan-beam-sm" x="64" y="22" width="72" height="20" fill="url(#beamGradArt)" />
      </g>
      <g className="float-a">
        <rect x="140" y="84" width="40" height="30" rx="7" fill="#7c3aed" />
        <circle cx="160" cy="99" r="8" fill="#ede9fe" />
        <circle cx="160" cy="99" r="4" fill="#7c3aed" />
        <rect x="146" y="80" width="12" height="6" rx="2" fill="#7c3aed" />
      </g>
      <g className="float-b">
        <path d="M30 54l4 9 9 4-9 4-4 9-4-9-9-4 9-4 4-9Z" fill="#a78bfa" />
      </g>
    </>
  );
}

function Review() {
  return (
    <>
      <circle cx="100" cy="78" r="62" fill="#fef3c7" />
      <g className="float-slow">
        <rect x="58" y="26" width="84" height="100" rx="10" fill="#fff" stroke="#fcd34d" strokeWidth="2" />
        <rect x="82" y="20" width="36" height="14" rx="5" fill="#f59e0b" />
        {[48, 70, 92].map((y, i) => (
          <g key={y}>
            <rect x="68" y={y} width="14" height="14" rx="4" fill={i < 2 ? "#22c55e" : "#fff"} stroke={i < 2 ? "#22c55e" : "#fbbf24"} strokeWidth="2" />
            {i < 2 && <path d={`M71 ${y + 7}l3 3 5-6`} stroke="#fff" strokeWidth="2.2" fill="none" strokeLinecap="round" />}
            <rect x="90" y={y + 2} width={[40, 32, 36][i]} height="6" rx="3" fill="#a5b4c8" />
            <rect x="90" y={y + 10} width={[24, 30, 20][i]} height="4" rx="2" fill="#e2e8f0" />
          </g>
        ))}
      </g>
      <g className="float-a">
        <circle cx="150" cy="100" r="20" fill="none" stroke="#b45309" strokeWidth="6" />
        <path d="M164 114l14 14" stroke="#b45309" strokeWidth="8" strokeLinecap="round" />
        <circle cx="150" cy="100" r="15" fill="rgba(255,255,255,0.6)" />
      </g>
    </>
  );
}

function Safety() {
  return (
    <>
      <circle cx="100" cy="78" r="62" fill="#fee2e2" />
      <g className="pop" style={{ transformOrigin: "100px 78px" }}>
        <path d="M100 22l44 16v32c0 28-19 46-44 54-25-8-44-26-44-54V38l44-16Z" fill="#fff" stroke="#fca5a5" strokeWidth="3" />
        <path d="M100 34l32 12v24c0 20-13 33-32 39-19-6-32-19-32-39V46l32-12Z" fill="#22c55e" />
        <path d="M86 76l10 10 20-22" stroke="#fff" strokeWidth="7" fill="none" strokeLinecap="round" strokeLinejoin="round" />
      </g>
      <g className="float-a">
        <g transform="rotate(25 38 54)">
          <rect x="20" y="45" width="38" height="18" rx="9" fill="#60a5fa" />
          <rect x="39" y="45" width="19" height="18" rx="9" fill="#dbeafe" />
          <rect x="39" y="45" width="8" height="18" fill="#dbeafe" />
        </g>
      </g>
      <g className="float-b">
        <g transform="rotate(-25 162 54)">
          <rect x="143" y="45" width="38" height="18" rx="9" fill="#f97316" />
          <rect x="162" y="45" width="19" height="18" rx="9" fill="#ffedd5" />
          <rect x="162" y="45" width="8" height="18" fill="#ffedd5" />
        </g>
      </g>
      <g className="blink">
        <circle cx="160" cy="112" r="13" fill="#ef4444" />
        <path d="M160 105v8M160 118v.5" stroke="#fff" strokeWidth="3" strokeLinecap="round" />
      </g>
    </>
  );
}

function Medicines() {
  return (
    <>
      <circle cx="100" cy="78" r="62" fill="#ccfbf1" />
      <g className="float-slow">
        <path d="M60 46h56l30 30-40 40-46-46V46Z" fill="#fff" stroke="#5eead4" strokeWidth="2.5" strokeLinejoin="round" />
        <circle cx="76" cy="62" r="7" fill="#14b8a6" />
        <text x="92" y="100" fontSize="30" fontWeight="800" fill="#0f766e" fontFamily="system-ui, sans-serif">৳</text>
      </g>
      <g className="float-a">
        <rect x="140" y="100" width="12" height="20" rx="3" fill="#22c55e" />
        <rect x="156" y="88" width="12" height="32" rx="3" fill="#14b8a6" />
        <rect x="172" y="76" width="12" height="44" rx="3" fill="#0e7490" />
        <path d="M138 92l18-14 14 6 18-18" stroke="#f59e0b" strokeWidth="3" fill="none" strokeLinecap="round" strokeLinejoin="round" />
      </g>
      <g className="float-b">
        <circle cx="34" cy="104" r="15" fill="#fde68a" />
        <path d="M23 104h22" stroke="#f59e0b" strokeWidth="2.5" strokeLinecap="round" />
      </g>
    </>
  );
}

function History() {
  return (
    <>
      <circle cx="100" cy="78" r="62" fill="#e0e7ff" />
      <g className="float-slow">
        <rect x="70" y="30" width="78" height="96" rx="10" fill="#fff" stroke="#a5b4fc" strokeWidth="2" />
        <rect x="58" y="22" width="78" height="96" rx="10" fill="#fff" stroke="#818cf8" strokeWidth="2" />
        <rect x="58" y="22" width="78" height="22" rx="10" fill="#6366f1" />
        <text x="70" y="38" fontSize="11" fontWeight="800" fill="#fff" fontFamily="system-ui, sans-serif">PDF</text>
        <rect x="68" y="54" width="54" height="6" rx="3" fill="#a5b4c8" />
        <rect x="68" y="66" width="40" height="5" rx="2.5" fill="#cbd5e1" />
        <rect x="68" y="78" width="48" height="5" rx="2.5" fill="#cbd5e1" />
        <rect x="68" y="94" width="20" height="14" rx="3" fill="#fecaca" />
        <rect x="92" y="94" width="20" height="14" rx="3" fill="#bbf7d0" />
      </g>
      <g className="float-a">
        <circle cx="154" cy="104" r="22" fill="#fff" stroke="#6366f1" strokeWidth="4" />
        <path d="M154 92v12l8 6" stroke="#6366f1" strokeWidth="4" fill="none" strokeLinecap="round" />
      </g>
      <g className="float-b">
        <path d="M34 50l3 7 7 3-7 3-3 7-3-7-7-3 7-3 3-7Z" fill="#818cf8" />
      </g>
    </>
  );
}

const ART = {
  profile: Profile,
  medications: Medications,
  prescriptions: Prescriptions,
  review: Review,
  safety: Safety,
  medicines: Medicines,
  history: History,
};

export default function FeatureArt({ name, className = "" }) {
  const Art = ART[name];
  if (!Art) return null;
  return (
    <svg className={`feature-art ${className}`} viewBox="0 0 200 150" aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id="beamGradArt" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#a78bfa" stopOpacity="0" />
          <stop offset="0.5" stopColor="#a78bfa" stopOpacity="0.5" />
          <stop offset="1" stopColor="#a78bfa" stopOpacity="0" />
        </linearGradient>
      </defs>
      <Art />
    </svg>
  );
}
