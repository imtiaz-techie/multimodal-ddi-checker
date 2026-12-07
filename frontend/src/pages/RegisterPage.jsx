import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api.js";
import { useAuth } from "../auth.jsx";
import Alert from "../components/Alert.jsx";
import Disclaimer from "../components/Disclaimer.jsx";

export default function RegisterPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ full_name: "", email: "", password: "", confirm: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setError("");
    if (form.password !== form.confirm) return setError("Passwords do not match.");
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
    <div className="auth-page">
      <form className="card auth-card" onSubmit={submit}>
        <h1>Create account</h1>
        <Alert kind="error">{error}</Alert>
        <label>
          Full name
          <input value={form.full_name} onChange={set("full_name")} required maxLength={200} />
        </label>
        <label>
          Email
          <input type="email" value={form.email} onChange={set("email")} required autoComplete="email" />
        </label>
        <label>
          Password <span className="muted small">(8+ characters, letters and numbers)</span>
          <input type="password" value={form.password} onChange={set("password")} required minLength={8}
            autoComplete="new-password" />
        </label>
        <label>
          Confirm password
          <input type="password" value={form.confirm} onChange={set("confirm")} required autoComplete="new-password" />
        </label>
        <button type="submit" disabled={busy}>{busy ? "Creating…" : "Create account"}</button>
        <p className="small">
          Already registered? <Link to="/login">Sign in</Link>
        </p>
      </form>
      <Disclaimer />
    </div>
  );
}
