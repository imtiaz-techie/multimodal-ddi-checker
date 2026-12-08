// English / Bangla language support.
// Usage: const { t, lang } = useLang();  t("English text", "বাংলা লেখা")
// The choice is a UI preference only (stored in localStorage, never sent to the server).
import { createContext, useContext, useEffect, useMemo, useState } from "react";

const KEY = "rxlens-lang";
const LangContext = createContext(null);

function initialLang() {
  try {
    return localStorage.getItem(KEY) === "bn" ? "bn" : "en";
  } catch {
    return "en";
  }
}

export function LanguageProvider({ children }) {
  const [lang, setLang] = useState(initialLang);
  useEffect(() => {
    try {
      localStorage.setItem(KEY, lang);
    } catch {
      /* storage unavailable: keep in memory only */
    }
    document.documentElement.lang = lang;
  }, [lang]);
  const value = useMemo(() => ({ lang, setLang, t: (en, bn) => (lang === "bn" && bn != null ? bn : en) }), [lang]);
  return <LangContext.Provider value={value}>{children}</LangContext.Provider>;
}

const FALLBACK = { lang: "en", setLang: () => {}, t: (en) => en };

export function useLang() {
  return useContext(LangContext) || FALLBACK;
}

const BN_DIGITS = "০১২৩৪৫৬৭৮৯";
/** Western digits → Bangla digits (only when the UI is in Bangla). */
export function num(value, lang) {
  const s = String(value ?? "");
  return lang === "bn" ? s.replace(/[0-9]/g, (d) => BN_DIGITS[d]) : s;
}

export function formatDateTime(value, lang) {
  if (!value) return "";
  const d = new Date(value);
  return d.toLocaleString(lang === "bn" ? "bn-BD" : undefined);
}

export function LanguageToggle({ className = "" }) {
  const { lang, setLang } = useLang();
  return (
    <div className={`lang-toggle ${className}`} role="group" aria-label="Language / ভাষা">
      <button type="button" className={lang === "en" ? "on" : ""} aria-pressed={lang === "en"} onClick={() => setLang("en")}>
        EN
      </button>
      <button type="button" className={lang === "bn" ? "on" : ""} aria-pressed={lang === "bn"} onClick={() => setLang("bn")}>
        বাংলা
      </button>
    </div>
  );
}
