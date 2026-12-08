// Decorative animated illustration: a prescription being scanned, with pills and a safety shield.
export default function ScanIllustration({ className = "" }) {
  return (
    <svg className={`scan-illustration ${className}`} viewBox="0 0 320 260" aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id="paperGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#ffffff" />
          <stop offset="1" stopColor="#e8f1fb" />
        </linearGradient>
        <linearGradient id="beamGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#38bdf8" stopOpacity="0" />
          <stop offset="0.5" stopColor="#38bdf8" stopOpacity="0.55" />
          <stop offset="1" stopColor="#38bdf8" stopOpacity="0" />
        </linearGradient>
        <linearGradient id="shieldGrad" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#22c55e" />
          <stop offset="1" stopColor="#0e9f6e" />
        </linearGradient>
        <clipPath id="paperClip">
          <rect x="70" y="30" width="150" height="196" rx="14" />
        </clipPath>
      </defs>

      {/* glow */}
      <circle cx="160" cy="130" r="112" fill="rgba(255,255,255,0.08)" />
      <circle cx="160" cy="130" r="82" fill="rgba(255,255,255,0.08)" />

      {/* prescription paper */}
      <g className="float-slow">
        <rect x="70" y="30" width="150" height="196" rx="14" fill="url(#paperGrad)" />
        <text x="88" y="70" fontSize="26" fontWeight="800" fill="#0e7490" fontFamily="Georgia, serif">℞</text>
        <rect x="120" y="52" width="80" height="7" rx="3.5" fill="#cbd5e1" />
        <rect x="120" y="65" width="54" height="7" rx="3.5" fill="#e2e8f0" />
        {[92, 118, 144, 170].map((y, i) => (
          <g key={y}>
            <circle cx="92" cy={y + 4} r="4" fill={["#2563eb", "#0e7490", "#7c3aed", "#f59e0b"][i]} />
            <rect x="104" y={y} width={[92, 70, 84, 60][i]} height="8" rx="4" fill="#94a3b8" opacity="0.7" />
            <rect x="104" y={y + 12} width={[52, 64, 40, 56][i]} height="5" rx="2.5" fill="#cbd5e1" />
          </g>
        ))}
        <g clipPath="url(#paperClip)">
          <rect className="scan-beam" x="70" y="30" width="150" height="40" fill="url(#beamGrad)" />
        </g>
        <path d="M78 38h18M78 38v18 M212 38h-18M212 38v18 M78 218h18M78 218v-18 M212 218h-18M212 218v-18"
          stroke="#38bdf8" strokeWidth="3" strokeLinecap="round" fill="none" />
      </g>

      {/* floating capsule */}
      <g className="float-a">
        <g transform="rotate(-35 268 70)">
          <rect x="240" y="58" width="56" height="24" rx="12" fill="#f472b6" />
          <rect x="268" y="58" width="28" height="24" rx="12" fill="#fbcfe8" />
          <rect x="268" y="58" width="12" height="24" fill="#fbcfe8" />
        </g>
      </g>

      {/* floating tablet */}
      <g className="float-b">
        <circle cx="42" cy="88" r="20" fill="#fde68a" />
        <path d="M28 88h28" stroke="#f59e0b" strokeWidth="3" strokeLinecap="round" />
      </g>

      {/* small tablet */}
      <g className="float-a">
        <circle cx="38" cy="190" r="12" fill="#a5f3fc" />
        <path d="M30 190h16" stroke="#06b6d4" strokeWidth="2.5" strokeLinecap="round" />
      </g>

      {/* shield badge */}
      <g className="pop">
        <path d="M262 150l34 13v24c0 21-15 34-34 39-19-5-34-18-34-39v-24l34-13Z" fill="url(#shieldGrad)" />
        <path d="M249 188l9 9 18-19" stroke="#fff" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round" fill="none" />
      </g>
    </svg>
  );
}
