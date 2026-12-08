import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { useAuth } from "../auth.jsx";
import Alert from "../components/Alert.jsx";
import AuthLayout from "../components/AuthLayout.jsx";
import { LanguageToggle, useLang } from "../i18n.jsx";

export default function LoginPage() {
  const { login, user } = useAuth();
  const navigate = useNavigate();
  const { t } = useLang();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to="/" replace />;

  async function submit(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      await login(email, password);
      navigate("/");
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
        <h1>{t("Welcome back", "আবার স্বাগতম")}</h1>
        <p className="muted">{t("Sign in to your RxLens AI health records", "আপনার RxLens AI স্বাস্থ্য রেকর্ডে লগ ইন করুন")}</p>
        <Alert kind="error">{error}</Alert>
        <label>
          {t("Email", "ইমেইল")}
          <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" />
        </label>
        <label>
          {t("Password", "পাসওয়ার্ড")}
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            autoComplete="current-password"
          />
        </label>
        <button type="submit" disabled={busy}>
          {busy ? t("Signing in…", "লগ ইন হচ্ছে…") : t("Sign in", "লগ ইন")}
        </button>
        <p className="small">
          {t("No account?", "অ্যাকাউন্ট নেই?")} <Link to="/register">{t("Create one", "নতুন অ্যাকাউন্ট খুলুন")}</Link>
        </p>
      </form>
    </AuthLayout>
  );
}
