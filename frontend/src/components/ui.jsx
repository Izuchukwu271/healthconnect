import { useEffect, useRef, useState } from "react";

export function Kpi({ label, value, tone }) {
  return (
    <div className={`kpi ${tone || ""}`}>
      <div className="kpi-label">{label}</div>
      <div className="kpi-value">{value ?? "–"}</div>
    </div>
  );
}

export function PageHead({ title, children, action }) {
  return (
    <div className="page-head page-head-row">
      <div>
        <h1>{title}</h1>
        {children && <p className="muted">{children}</p>}
      </div>
      {action}
    </div>
  );
}

export function Field({ id, label, error, hint, as = "input", options, children, ...props }) {
  const common = { id, "aria-invalid": error ? "true" : undefined, "aria-describedby": error ? `${id}-err` : undefined };
  let control;
  if (as === "select") {
    control = (
      <select {...common} {...props}>
        {options.map(([value, text]) => <option key={value} value={value}>{text}</option>)}
      </select>
    );
  } else if (as === "textarea") {
    control = <textarea rows={3} {...common} {...props} />;
  } else {
    control = <input {...common} {...props} />;
  }
  const isCheck = props.type === "checkbox";
  return (
    <div className={`field ${isCheck ? "field-check" : ""}`}>
      {isCheck ? <label htmlFor={id}>{control} {label}</label> : <label htmlFor={id}>{label}</label>}
      {!isCheck && control}
      {hint && !error && <span className="hint">{hint}</span>}
      {error && <span id={`${id}-err`} className="field-error">{error}</span>}
      {children}
    </div>
  );
}

export function Notice({ tone = "error", children, onClose }) {
  if (!children) return null;
  return (
    <div className={`alert ${tone}`} role={tone === "error" ? "alert" : "status"}>
      <span>{children}</span>
      {onClose && <button className="link-btn" onClick={onClose} aria-label="Dismiss">Dismiss</button>}
    </div>
  );
}

export function Pill({ tone = "neutral", children }) {
  return <span className={`pill ${tone}`}>{children}</span>;
}

const STATUS_TONES = {
  paid: "ok", successful: "ok", validated: "ok", accepted: "ok", completed: "ok", closed: "ok", active: "warn",
  unpaid: "warn", pending: "warn", submitted: "warn", requested: "warn", acknowledged: "info",
  specimen_received: "info", resulted: "info", under_investigation: "info", open: "danger",
  failed: "danger", returned: "danger", specimen_rejected: "danger", cancelled: "neutral", draft: "neutral",
  expired: "danger", expiring_soon: "warn",
};
export const StatusPill = ({ status }) => <Pill tone={STATUS_TONES[status] || "neutral"}>{String(status).replace(/_/g, " ")}</Pill>;

// Native <dialog>: focus is trapped, Escape closes, focus returns to the opener.
export function Modal({ title, onClose, children, wide }) {
  const ref = useRef(null);
  useEffect(() => {
    const dialog = ref.current;
    if (dialog && !dialog.open) dialog.showModal();
    return () => dialog?.open && dialog.close();
  }, []);
  return (
    <dialog ref={ref} className={`modal ${wide ? "wide" : ""}`} onCancel={(e) => { e.preventDefault(); onClose(); }}
      onClick={(e) => e.target === ref.current && onClose()} aria-labelledby="modal-title">
      <div className="modal-head">
        <h2 id="modal-title">{title}</h2>
        <button className="btn" onClick={onClose} aria-label="Close">✕</button>
      </div>
      <div className="modal-body">{children}</div>
    </dialog>
  );
}

// fields: [{name,label,type,as,options,hint,required}]
export function FormModal({ title, fields, initial = {}, submitLabel, onSubmit, onClose, intro }) {
  const [values, setValues] = useState(() => Object.fromEntries(fields.map((f) => [f.name, initial[f.name] ?? (f.type === "checkbox" ? false : f.options ? f.options[0][0] : "")])));
  const [errors, setErrors] = useState({});
  const [general, setGeneral] = useState("");
  const [busy, setBusy] = useState(false);

  const change = (field) => (e) => {
    const value = field.type === "checkbox" ? e.target.checked : e.target.value;
    setValues((v) => ({ ...v, [field.name]: value }));
    setErrors((er) => ({ ...er, [field.name]: "" }));
  };

  const submit = async (e) => {
    e.preventDefault();
    const missing = {};
    fields.forEach((f) => { if (f.required && f.type !== "checkbox" && String(values[f.name]).trim() === "") missing[f.name] = `Enter ${f.label.toLowerCase()}.`; });
    if (Object.keys(missing).length) return setErrors(missing);
    setBusy(true); setGeneral("");
    try {
      const body = {};
      fields.forEach((f) => { body[f.name] = f.type === "number" && values[f.name] !== "" ? Number(values[f.name]) : values[f.name]; });
      await onSubmit(body);
      onClose(true);
    } catch (err) {
      if (err.status === 400 && err.data && typeof err.data === "object" && !Array.isArray(err.data)) {
        const known = {}; let rest = [];
        Object.entries(err.data).forEach(([k, v]) => { if (fields.some((f) => f.name === k)) known[k] = [].concat(v).join(" "); else rest.push(`${v}`); });
        setErrors(known); setGeneral(rest.join(" "));
      } else setGeneral(err.message || "Something went wrong. Try again.");
    } finally { setBusy(false); }
  };

  return (
    <Modal title={title} onClose={() => onClose(false)}>
      <form onSubmit={submit} noValidate>
        {intro && <p className="muted" style={{ marginBottom: 16 }}>{intro}</p>}
        <Notice>{general}</Notice>
        {fields.map((f) => (
          <Field key={f.name} id={`f-${f.name}`} label={f.required ? f.label : `${f.label} (optional)`} as={f.as} type={f.type || "text"}
            options={f.options} hint={f.hint} error={errors[f.name]} value={f.type === "checkbox" ? undefined : values[f.name]}
            checked={f.type === "checkbox" ? values[f.name] : undefined} onChange={change(f)} min={f.min} max={f.max} autoComplete="off" />
        ))}
        <div className="modal-actions">
          <button type="button" className="btn" onClick={() => onClose(false)}>Cancel</button>
          <button type="submit" className="btn primary" aria-busy={busy}>{busy ? "Saving…" : submitLabel || "Save"}</button>
        </div>
      </form>
    </Modal>
  );
}

// Names the thing being destroyed, as required for destructive actions.
export function ConfirmModal({ title, message, confirmLabel, onConfirm, onClose }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const go = async () => {
    setBusy(true);
    try { await onConfirm(); onClose(true); } catch (e) { setError(e.message); setBusy(false); }
  };
  return (
    <Modal title={title} onClose={() => onClose(false)}>
      <Notice>{error}</Notice>
      <p>{message}</p>
      <div className="modal-actions">
        <button className="btn" onClick={() => onClose(false)}>Keep it</button>
        <button className="btn danger" onClick={go} aria-busy={busy}>{confirmLabel}</button>
      </div>
    </Modal>
  );
}

export function Tabs({ tabs, value, onChange }) {
  return (
    <div className="tabs" role="tablist">
      {tabs.map(([key, label]) => (
        <button key={key} role="tab" className="tab" aria-selected={value === key} aria-pressed={value === key} onClick={() => onChange(key)}>{label}</button>
      ))}
    </div>
  );
}

// columns: [{label, render(row) | key, className}]
export function Table({ columns, rows, loading, empty, pager }) {
  return (
    <section className="panel">
      <div className="table-wrap">
        <table className="table">
          <thead><tr>{columns.map((c) => <th key={c.label} scope="col">{c.label}</th>)}</tr></thead>
          <tbody>
            {loading && !rows.length ? (
              <tr><td colSpan={columns.length} className="empty">Loading…</td></tr>
            ) : rows.length === 0 ? (
              <tr><td colSpan={columns.length} className="empty">{empty}</td></tr>
            ) : rows.map((row) => (
              <tr key={row.id}>{columns.map((c) => <td key={c.label} data-label={c.label}>{c.render ? c.render(row) : row[c.key]}</td>)}</tr>
            ))}
          </tbody>
        </table>
      </div>
      {pager}
    </section>
  );
}

export function Pager({ page, setPage, count, pageSize = 20 }) {
  const last = Math.max(1, Math.ceil(count / pageSize));
  return (
    <div className="pager">
      <button className="btn" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous page</button>
      <span className="muted">Page {page} of {last} · {count} records</span>
      <button className="btn" disabled={page >= last} onClick={() => setPage(page + 1)}>Next page</button>
    </div>
  );
}

export function SearchBox({ value, onChange, label = "Search" }) {
  return (
    <div className="searchbox">
      <label htmlFor="search" className="sr-only">{label}</label>
      <input id="search" type="search" placeholder={label} value={value} onChange={(e) => onChange(e.target.value)} />
    </div>
  );
}

export const money = (n) => `${Number(n || 0).toLocaleString("fr-FR")} XAF`;
export const when = (iso) => (iso ? new Date(iso).toLocaleString() : "–");
