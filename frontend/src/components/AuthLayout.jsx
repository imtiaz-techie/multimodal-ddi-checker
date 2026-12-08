import Disclaimer from "./Disclaimer.jsx";
import Icon from "./Icon.jsx";
import ScanIllustration from "./ScanIllustration.jsx";
import { useLang } from "../i18n.jsx";

const FEATURES = [
  ["camera", ["Scan", "স্ক্যান"], ["Printed or handwritten prescriptions (JPEG, PNG, PDF)", "ছাপা বা হাতে লেখা প্রেসক্রিপশন (JPEG, PNG, PDF)"]],
  ["shield", ["Check", "পরীক্ষা"], ["Drug interactions, allergies and conditions", "ওষুধের প্রতিক্রিয়া, অ্যালার্জি ও রোগ"]],
  ["spark", ["Explain", "ব্যাখ্যা"], ["Evidence-grounded answers with citations", "তথ্যসূত্রসহ প্রমাণভিত্তিক উত্তর"]],
  ["coin", ["Save", "সাশ্রয়"], ["Cheaper equivalent Bangladeshi brands", "একই ওষুধের কম দামের দেশি ব্র্যান্ড"]],
];

export default function AuthLayout({ children }) {
  const { t } = useLang();
  return (
    <div className="auth-page">
      <div className="auth-split">
        <aside className="auth-hero">
          <span className="blob blob-1" />
          <span className="blob blob-2" />
          <span className="blob blob-3" />
          <div className="auth-hero-inner">
            <div className="auth-hero-brand">
              <span className="logo-mark"><Icon name="logo" size={22} /></span>
              RxLens AI
            </div>
            <h2>
              {t("Snap a prescription.", "প্রেসক্রিপশনের ছবি তুলুন।")} <span className="shine">{t("See the risks.", "ঝুঁকি জানুন।")}</span>
            </h2>
            <p>{t("Image- and text-based prescription consolidator and drug–drug interaction checker.", "ছবি ও লেখা থেকে প্রেসক্রিপশন একত্র করা এবং ওষুধ-ওষুধ প্রতিক্রিয়া পরীক্ষার টুল।")}</p>
            <ScanIllustration className="auth-illustration" />
            <ul className="auth-features">
              {FEATURES.map(([icon, title, text], i) => (
                <li key={icon} style={{ animationDelay: `${0.15 + i * 0.1}s` }}>
                  <span className="feature-icon"><Icon name={icon} size={18} /></span>
                  <span>
                    <strong>{t(...title)}</strong>
                    <span>{t(...text)}</span>
                  </span>
                </li>
              ))}
            </ul>
          </div>
        </aside>
        <div className="auth-form-wrap">{children}</div>
      </div>
      <Disclaimer />
    </div>
  );
}
