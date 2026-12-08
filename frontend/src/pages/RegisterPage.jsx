import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api.js";
import { useAuth } from "../auth.jsx";
import Alert from "../components/Alert.jsx";
import AuthLayout from "../components/AuthLayout.jsx";
import { LanguageToggle, useLang } from "../i18n.jsx";

export default function RegisterPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const { t } = useLang();
  const [form, setForm] = useState({ full_name: "", email: "", password: "", confirm: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setError("");
    if (form.password !== form.confirm) return setError(t("Passwords do not match.", "দুটি পাসওয়ার্ড মেলেনি।"));
    setBusy(true);
    try {
      await api("/auth/register", {
        method: "POST",
        body: { full_name: form.full_name, email: form.email, password: form.password },
      });
      await login(form.email, form.password);
      navigate("/profile");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthLayout>
      <form className="auth-card" onSubmit={submit}>
        <LanguageToggle className="auth-lang" />
        <h1>{t("Create account", "অ্যাকাউন্ট খুলুন")}</h1>
        <p className="muted">{t("Start a secure health record for you and your family", "আপনার ও পরিবারের জন্য নিরাপদ স্বাস্থ্য রেকর্ড শুরু করুন")}</p>
        <Alert kind="error">{error}</Alert>
        <label>
          {t("Full name", "পুরো নাম")}
          <input value={form.full_name} onChange={set("full_name")} required maxLength={200} />
        </label>
        <label>
          {t("Email", "ইমেইল")}
          <input type="email" value={form.email} onChange={set("email")} required autoComplete="email" />
        </label>
        <label>
          {t("Password", "পাসওয়ার্ড")} <span className="muted small">{t("(8+ characters, letters and numbers)", "(কমপক্ষে ৮ অক্ষর, অক্ষর ও সংখ্যা মিলিয়ে)")}</span>
          <input type="password" value={form.password} onChange={set("password")} required minLength={8}
            autoComplete="new-password" />
        </label>
        <label>
          {t("Confirm password", "পাসওয়ার্ড আবার লিখুন")}
          <input type="password" value={form.confirm} onChange={set("confirm")} required autoComplete="new-password" />
        </label>
        <button type="submit" disabled={busy}>{busy ? t("Creating…", "তৈরি হচ্ছে…") : t("Create account", "অ্যাকাউন্ট খুলুন")}</button>
        <p className="small">
          {t("Already registered?", "আগে থেকেই অ্যাকাউন্ট আছে?")} <Link to="/login">{t("Sign in", "লগ ইন")}</Link>
        </p>
      </form>
    </AuthLayout>
  );
}
