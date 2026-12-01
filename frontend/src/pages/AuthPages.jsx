import { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";
import { Notice } from "../components/Feedback.jsx";
import { errorMessage } from "../services/api.js";
import { register } from "../services/auth.js";

function AuthShell({ title, subtitle, children, footer }) {
  return (
    <main className="auth-page">
      <div className="auth-side">
        <div className="auth-brand"><span className="brand-icon">T</span> taskflow</div>
        <div className="auth-pitch">
          <div className="eyebrow">YOUR TEAM, IN SYNC</div>
          <h1>Make good work<br /><span>happen together.</span></h1>
          <p>One clear place for every project, task, and next step.</p>
          <div className="pitch-art" aria-hidden="true">
            <div className="art-card art-card-back" />
            <div className="art-card art-card-front">
              <div className="art-line wide" /><div className="art-line" />
              <div className="art-check">✓ <span>Design review</span></div>
              <div className="art-check">✓ <span>Product launch</span></div>
              <div className="art-progress"><span /></div>
            </div>
            <div className="art-orb" />
          </div>
        </div>
        <div className="auth-footnote">Plan with clarity. Ship with confidence.</div>
      </div>
      <section className="auth-panel">
        <div className="auth-form-wrap">
          <h2>{title}</h2><p className="muted">{subtitle}</p>
          {children}
          <div className="auth-switch">{footer}</div>
        </div>
        <span className="auth-copyright">© 2026 Taskflow</span>
      </section>
    </main>
  );
}

export function LoginPage() {
  const { token, signIn } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [form, setForm] = useState({ email: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  if (token) return <Navigate to="/dashboard" replace />;

  const submit = async (event) => {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      await signIn(form);
      navigate("/dashboard", { replace: true });
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthShell
      title="Welcome back"
      subtitle="Sign in to pick up where you left off."
      footer={<>New to Taskflow? <Link to="/register">Create an account</Link></>}
    >
      <Notice kind="success">{location.state?.message}</Notice>
      <Notice>{error}</Notice>
      <form className="form-stack" onSubmit={submit}>
        <label>Email address<input type="email" autoComplete="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></label>
        <label>Password<input type="password" autoComplete="current-password" required value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} /></label>
        <button className="button button-primary button-full" disabled={busy}>{busy ? "Signing in..." : "Sign in"} <span>→</span></button>
      </form>
    </AuthShell>
  );
}

export function RegisterPage() {
  const { token } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ name: "", email: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  if (token) return <Navigate to="/dashboard" replace />;

  const submit = async (event) => {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      await register(form);
      navigate("/login", { replace: true, state: { message: "Account created. Sign in to continue." } });
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthShell
      title="Create your account"
      subtitle="Get your projects organized in minutes."
      footer={<>Already have an account? <Link to="/login">Sign in</Link></>}
    >
      <Notice>{error}</Notice>
      <form className="form-stack" onSubmit={submit}>
        <label>Your name<input autoComplete="name" required maxLength={100} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></label>
        <label>Email address<input type="email" autoComplete="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></label>
        <label>Password<input type="password" autoComplete="new-password" minLength={10} required value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} /><small>Use at least 10 characters.</small></label>
        <button className="button button-primary button-full" disabled={busy}>{busy ? "Creating account..." : "Create account"} <span>→</span></button>
      </form>
    </AuthShell>
  );
}
