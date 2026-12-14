import { useState } from "react";
import { Link } from "react-router-dom";
import { api, errorText } from "../api";
import { useAuth } from "../auth";
import { Field } from "../components/ui";

const KINDS = [["hospital", "Hospital"], ["pharmacy", "Pharmacy"], ["laboratory", "Laboratory"]];

export default function Register() {
  const { login } = useAuth();
  const [form, setForm] = useState({ facility_name: "", kind: "hospital", area: "", username: "", password: "" });
  const [touched, setTouched] = useState({});
  const [serverErrors, setServerErrors] = useState({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const problems = {
    facility_name: form.facility_name.trim() ? "" : "Enter the facility name.",
    username: form.username.trim() ? "" : "Choose a username.",
    password: form.password.length >= 10 ? "" : "Use at least 10 characters.",
  };
  const change = (e) => { setForm({ ...form, [e.target.name]: e.target.value }); setServerErrors({ ...serverErrors, [e.target.name]: "" }); };
  const blur = (e) => setTouched({ ...touched, [e.target.name]: true });
  const show = (name) => (touched[name] && problems[name]) || (serverErrors[name] && errorText(serverErrors[name]));

  const submit = async (e) => {
    e.preventDefault();
    setTouched({ facility_name: true, username: true, password: true });
    if (Object.values(problems).some(Boolean)) return;
    setBusy(true);
    setError("");
    try {
      await api.post("/facilities/register/", { ...form, facility_name: form.facility_name.trim(), username: form.username.trim() });
      await login(form.username.trim(), form.password);
    } catch (err) {
      if (err.status === 400 && err.data && typeof err.data === "object") setServerErrors(err.data);
      else setError("Registration failed. Check your connection and try again.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="auth">
      <form className="auth-card" onSubmit={submit} noValidate>
        <div className="brand">Health<span>Connect</span></div>
        <h1>Register your facility</h1>
        {error && <div className="alert error" role="alert">{error}</div>}
        <Field id="facility_name" name="facility_name" label="Facility name" value={form.facility_name}
          onChange={change} onBlur={blur} error={show("facility_name")} />
        <div className="field">
          <label htmlFor="kind">Facility type</label>
          <select id="kind" name="kind" value={form.kind} onChange={change}>
            {KINDS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
        </div>
        <Field id="area" name="area" label="Area or district (optional)" hint="Used to group disease reports."
          value={form.area} onChange={change} />
        <Field id="username" name="username" label="Admin username" autoComplete="username" value={form.username}
          onChange={change} onBlur={blur} error={show("username")} />
        <Field id="password" name="password" type="password" label="Password" autoComplete="new-password"
          hint="At least 10 characters, not only numbers." value={form.password}
          onChange={change} onBlur={blur} error={show("password")} />
        <button className="btn primary block" type="submit" aria-busy={busy}>{busy ? "Registering…" : "Register facility"}</button>
        <p className="auth-escape"><Link to="/login">Back to sign in</Link></p>
      </form>
    </div>
  );
}
