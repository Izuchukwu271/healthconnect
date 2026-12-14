import { useState } from "react";
import { Link } from "react-router-dom";
import { errorText } from "../api";
import { useAuth } from "../auth";
import { Field } from "../components/ui";

export default function Login() {
  const { login } = useAuth();
  const [form, setForm] = useState({ username: "", password: "" });
  const [touched, setTouched] = useState({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const problems = {
    username: form.username.trim() ? "" : "Enter your username.",
    password: form.password ? "" : "Enter your password.",
  };
  const change = (e) => setForm({ ...form, [e.target.name]: e.target.value });
  const blur = (e) => setTouched({ ...touched, [e.target.name]: true });

  const submit = async (e) => {
    e.preventDefault();
    setTouched({ username: true, password: true });
    if (problems.username || problems.password) return;
    setBusy(true);
    setError("");
    try {
      await login(form.username.trim(), form.password);
    } catch (err) {
      setError(err.status === 401 ? "That username and password don't match. Check them and try again." : errorText(err.data) || "Sign-in failed. Try again.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="auth">
      <form className="auth-card" onSubmit={submit} noValidate>
        <div className="brand">Health<span>Connect</span></div>
        <h1>Sign in</h1>
        {error && <div className="alert error" role="alert">{error}</div>}
        <Field id="username" name="username" label="Username" autoComplete="username"
          value={form.username} onChange={change} onBlur={blur} error={touched.username && problems.username} />
        <Field id="password" name="password" type="password" label="Password" autoComplete="current-password"
          value={form.password} onChange={change} onBlur={blur} error={touched.password && problems.password} />
        <button className="btn primary block" type="submit" aria-busy={busy}>{busy ? "Signing in…" : "Sign in"}</button>
        <p className="auth-escape">New facility? <Link to="/register">Register your facility</Link></p>
      </form>
    </div>
  );
}
