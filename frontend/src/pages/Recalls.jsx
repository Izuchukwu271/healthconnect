import { useState } from "react";
import { api } from "../api";
import { can, isAuthority } from "../access";
import { useAuth } from "../auth";
import { ConfirmModal, FormModal, Modal, Notice, PageHead, Pager, Field, StatusPill, Table, Tabs, when } from "../components/ui";
import { useList } from "../useList";

function Timeline({ action, onClose }) {
  return (
    <Modal title={`History: ${action.reference_number}`} onClose={onClose} wide>
      <p className="muted" style={{ marginBottom: 12 }}>{action.facility_name} · {action.reason}</p>
      <ul className="list">{action.events.map((e, i) => (
        <li key={i}><span>{e.event.replace(/_/g, " ")}{e.note && <><br /><span className="muted">{e.note}</span></>}</span>
          <span className="muted">{e.actor || "system"} · {when(e.created_at)}</span></li>))}</ul>
    </Modal>
  );
}

function Actions({ canAct, notify }) {
  const list = useList("/safety/actions/");
  const [dialog, setDialog] = useState(null);
  const [error, setError] = useState("");
  const done = (m) => (c) => { setDialog(null); if (c) { list.reload(); notify(m); } };
  const run = async (row, step, message) => {
    setError("");
    try { await api.post(`/safety/actions/${row.id}/${step}/`); list.reload(); notify(message); } catch (e) { setError(e.message); }
  };
  const cols = [
    { label: "Recall", key: "reference_number" }, { label: "Facility", key: "facility_name" },
    { label: "Reason", key: "reason" },
    { label: "Affected", render: (r) => <span className="num">{r.affected_quantity}</span> },
    { label: "Quarantined", render: (r) => <span className="num">{r.quarantined_quantity}</span> },
    { label: "Disposed", render: (r) => <span className="num">{r.disposed_quantity}</span> },
    { label: "Status", render: (r) => <StatusPill status={r.status} /> },
    { label: "Actions", render: (r) => (
      <div className="actions">
        {canAct && r.status === "pending" && <button className="btn small primary" onClick={() => run(r, "acknowledge", "Recall acknowledged.")}>Acknowledge</button>}
        {canAct && r.status === "acknowledged" && <button className="btn small" onClick={() => setDialog({ type: "record", row: r })}>Record quantities</button>}
        {canAct && r.status === "acknowledged" && <button className="btn small" onClick={() => setDialog({ type: "complete", row: r })}>Complete</button>}
        <button className="btn small" onClick={() => setDialog({ type: "history", row: r })}>History</button>
      </div>) },
  ];
  return (
    <>
      <Notice>{error || list.error}</Notice>
      <Table columns={cols} rows={list.rows} loading={list.loading}
        empty="No recall actions. You will be notified if a recalled batch is found in your stock."
        pager={<Pager {...list} count={list.count} />} />
      {dialog?.type === "record" && <FormModal title={`Record quantities: ${dialog.row.reference_number}`} submitLabel="Save quantities"
        intro={`${dialog.row.affected_quantity} units are affected. Disposed cannot exceed quarantined, and quarantined cannot exceed affected.`}
        initial={dialog.row} onClose={done("Quantities recorded.")}
        fields={[{ name: "quarantined_quantity", label: "Quarantined units", type: "number", required: true, min: 0 },
          { name: "disposed_quantity", label: "Disposed units", type: "number", required: true, min: 0 },
          { name: "note", label: "Note" }]}
        onSubmit={(b) => api.post(`/safety/actions/${dialog.row.id}/record/`, b)} />}
      {dialog?.type === "complete" && <ConfirmModal title={`Complete ${dialog.row.reference_number}?`} confirmLabel="Mark completed"
        message="Mark this recall as finished for your facility. You will not be able to change the quantities afterwards."
        onConfirm={() => api.post(`/safety/actions/${dialog.row.id}/complete/`)} onClose={done("Recall completed.")} />}
      {dialog?.type === "history" && <Timeline action={dialog.row} onClose={() => setDialog(null)} />}
    </>
  );
}

function NoticeForm({ onClose }) {
  const [head, setHead] = useState({ reference_number: "", source: "", reason: "", issued_date: new Date().toISOString().slice(0, 10) });
  const [items, setItems] = useState([{ medicine_name: "", form: "", strength: "", batch_number: "" }]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const setItem = (i, k, v) => setItems(items.map((it, n) => (n === i ? { ...it, [k]: v } : it)));
  const submit = async (e) => {
    e.preventDefault();
    if (!head.reference_number.trim() || !head.source.trim() || !head.reason.trim()) return setError("Fill in the reference, source and reason.");
    if (items.some((it) => Object.values(it).some((v) => !v.trim()))) return setError("Complete every batch row, or remove it.");
    setBusy(true); setError("");
    try { await api.post("/safety/recalls/", { ...head, items }); onClose(true); }
    catch (err) { setError(err.message); setBusy(false); }
  };
  return (
    <Modal title="New recall notice" onClose={() => onClose(false)} wide>
      <form onSubmit={submit} noValidate>
        <Notice>{error}</Notice>
        <Field id="rn-ref" label="Reference number" value={head.reference_number} onChange={(e) => setHead({ ...head, reference_number: e.target.value })} />
        <Field id="rn-src" label="Issuing authority" value={head.source} onChange={(e) => setHead({ ...head, source: e.target.value })} />
        <Field id="rn-date" label="Issue date" type="date" value={head.issued_date} onChange={(e) => setHead({ ...head, issued_date: e.target.value })} />
        <Field id="rn-reason" as="textarea" label="Reason" value={head.reason} onChange={(e) => setHead({ ...head, reason: e.target.value })} />
        <h3 className="section-title">Affected batches</h3>
        {items.map((it, i) => (
          <div key={i} className="panel" style={{ padding: 12, marginBottom: 12 }}>
            <Field id={`it-n-${i}`} label="Medicine name" value={it.medicine_name} onChange={(e) => setItem(i, "medicine_name", e.target.value)} />
            <Field id={`it-f-${i}`} label="Form" value={it.form} onChange={(e) => setItem(i, "form", e.target.value)} />
            <Field id={`it-s-${i}`} label="Strength" value={it.strength} onChange={(e) => setItem(i, "strength", e.target.value)} />
            <Field id={`it-b-${i}`} label="Batch number" value={it.batch_number} onChange={(e) => setItem(i, "batch_number", e.target.value)} />
            {items.length > 1 && <button type="button" className="btn small" onClick={() => setItems(items.filter((_, n) => n !== i))}>Remove this batch</button>}
          </div>))}
        <button type="button" className="btn" onClick={() => setItems([...items, { medicine_name: "", form: "", strength: "", batch_number: "" }])}>Add another batch</button>
        <div className="modal-actions">
          <button type="button" className="btn" onClick={() => onClose(false)}>Cancel</button>
          <button type="submit" className="btn primary" aria-busy={busy}>{busy ? "Saving…" : "Save as draft"}</button>
        </div>
      </form>
    </Modal>
  );
}

function Notices({ canIssue, notify }) {
  const list = useList("/safety/recalls/");
  const [dialog, setDialog] = useState(null);
  const done = (m) => (c) => { setDialog(null); if (c) { list.reload(); notify(m); } };
  const cols = [
    { label: "Reference", key: "reference_number" }, { label: "Source", key: "source" },
    { label: "Issued", key: "issued_date" },
    { label: "Batches", render: (r) => r.items.map((i) => `${i.medicine_name} ${i.batch_number}`).join(", ") },
    { label: "Status", render: (r) => <StatusPill status={r.status} /> },
    { label: "Actions", render: (r) => r.status === "draft" && canIssue
      ? <button className="btn small primary" onClick={() => setDialog({ type: "activate", row: r })}>Activate</button> : null },
  ];
  return (
    <>
      <div className="toolbar">
        <span className="grow muted">A draft is not actionable. Activating it notifies every facility that holds an affected batch.</span>
        {canIssue && <button className="btn primary" onClick={() => setDialog({ type: "new" })}>New recall notice</button>}
      </div>
      <Notice>{list.error}</Notice>
      <Table columns={cols} rows={list.rows} loading={list.loading} empty="No recall notices yet." pager={<Pager {...list} count={list.count} />} />
      {dialog?.type === "new" && <NoticeForm onClose={done("Draft saved. Activate it when it has been verified.")} />}
      {dialog?.type === "activate" && <ConfirmModal title={`Activate ${dialog.row.reference_number}?`} confirmLabel="Activate and notify"
        message="Facilities holding the listed batches will be notified now. Only activate a notice from a verified source."
        onConfirm={() => api.post(`/safety/recalls/${dialog.row.id}/activate/`)} onClose={done("Recall activated. Affected facilities were notified.")} />}
    </>
  );
}

export default function Recalls() {
  const { user } = useAuth();
  const authority = isAuthority(user);
  const [tab, setTab] = useState(authority ? "notices" : "actions");
  const [message, setMessage] = useState("");
  const notify = (m) => { setMessage(m); setTimeout(() => setMessage(""), 5000); };
  return (
    <>
      <PageHead title="Drug safety">{authority ? "Issue verified recall notices and follow each facility's response." : "Recalled batches found in your stock, and what your facility has done about them."}</PageHead>
      <Notice tone="success" onClose={() => setMessage("")}>{message}</Notice>
      {authority && <Tabs value={tab} onChange={setTab} tabs={[["notices", "Recall notices"], ["actions", "Facility responses"]]} />}
      {tab === "notices" && authority && <Notices canIssue={can.recallsIssue(user)} notify={notify} />}
      {tab === "actions" && <Actions canAct={can.recallsAct(user)} notify={notify} />}
    </>
  );
}
