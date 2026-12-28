import { useState } from "react";
import { api, errorText, openPdf } from "../api";
import { can } from "../access";
import { useAuth } from "../auth";
import { ConfirmModal, Field, FormModal, Kpi, Modal, Notice, PageHead, Pager, Pill, SearchBox, StatusPill, Table, Tabs, money, when } from "../components/ui";
import { useData } from "../useData";
import { useList } from "../useList";

const PATIENT_FIELDS = [
  { name: "full_name", label: "Full name", required: true },
  { name: "date_of_birth", label: "Date of birth", type: "date", required: true },
  { name: "sex", label: "Sex", as: "select", required: true, options: [["female", "Female"], ["male", "Male"], ["other", "Other"]] },
  { name: "phone", label: "Phone" },
];

function Patients({ writable, notify }) {
  const list = useList("/patients/patients/");
  const [dialog, setDialog] = useState(null);
  const done = (m) => (c) => { setDialog(null); if (c) { list.reload(); notify(m); } };
  const cols = [
    { label: "Patient ID", key: "patient_number" }, { label: "Name", key: "full_name" },
    { label: "Date of birth", key: "date_of_birth" }, { label: "Sex", key: "sex" },
    ...(writable ? [{ label: "Phone", key: "phone" }, { label: "Actions", render: (r) => (
      <div className="actions">
        <button className="btn small" onClick={() => setDialog({ type: "edit", row: r })}>Edit</button>
        <button className="btn small" onClick={() => setDialog({ type: "delete", row: r })}>Delete</button>
      </div>) }] : []),
  ];
  return (
    <>
      <div className="toolbar">
        <div className="grow"><SearchBox value={list.search} onChange={list.setSearch} label="Search by name or patient ID" /></div>
        {writable && <button className="btn primary" onClick={() => setDialog({ type: "add" })}>Register patient</button>}
      </div>
      <Notice>{list.error}</Notice>
      <Table columns={cols} rows={list.rows} loading={list.loading}
        empty={list.search ? "No patient matches your search." : "No patients registered yet."}
        pager={<Pager {...list} count={list.count} />} />
      {dialog?.type === "add" && <FormModal title="Register patient" fields={PATIENT_FIELDS} onClose={done("Patient registered.")} onSubmit={(b) => api.post("/patients/patients/", b)} />}
      {dialog?.type === "edit" && <FormModal title="Edit patient" fields={PATIENT_FIELDS} initial={dialog.row} onClose={done("Patient updated.")} onSubmit={(b) => api.patch(`/patients/patients/${dialog.row.id}/`, b)} />}
      {dialog?.type === "delete" && <ConfirmModal title={`Delete ${dialog.row.patient_number}?`} confirmLabel="Delete patient"
        message="This only works for a patient with no laboratory requests. Patient records with history are kept."
        onConfirm={() => api.del(`/patients/patients/${dialog.row.id}/`)} onClose={done("Patient deleted.")} />}
    </>
  );
}

function PayModal({ bill, onClose }) {
  const [form, setForm] = useState({ method: "mobile_money", operator: "mtn", phone: "" });
  const [errors, setErrors] = useState({});
  const [general, setGeneral] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => { setForm({ ...form, [k]: e.target.value }); setErrors({ ...errors, [k]: "" }); };
  const submit = async (e) => {
    e.preventDefault();
    if (form.method === "mobile_money" && !form.phone.trim()) return setErrors({ phone: "Enter the payer's phone number." });
    setBusy(true); setGeneral("");
    try {
      await api.post(`/billing/bills/${bill.id}/pay/`, form.method === "cash" ? { method: "cash" } : form);
      onClose(true, form.method);
    } catch (err) {
      if (err.status === 400 && typeof err.data === "object") {
        const known = {}; const rest = [];
        Object.entries(err.data).forEach(([k, v]) => (k in form ? (known[k] = [].concat(v).join(" ")) : rest.push([].concat(v).join(" "))));
        setErrors(known); setGeneral(rest.join(" "));
      } else setGeneral(err.message);
      setBusy(false);
    }
  };
  return (
    <Modal title={`Pay ${bill.request_number}`} onClose={() => onClose(false)}>
      <form onSubmit={submit} noValidate>
        <p style={{ marginBottom: 16 }}>Amount due: <strong>{money(bill.amount)}</strong></p>
        <Notice>{general}</Notice>
        <Field id="pay-method" as="select" label="Payment method" value={form.method} onChange={set("method")}
          options={[["mobile_money", "Mobile Money (MTN or Orange)"], ["cash", "Cash at the counter"]]} />
        {form.method === "mobile_money" && (
          <>
            <Field id="pay-op" as="select" label="Operator" value={form.operator} onChange={set("operator")} options={[["mtn", "MTN Mobile Money"], ["orange", "Orange Money"]]} />
            <Field id="pay-phone" type="tel" label="Payer phone number" hint="For example 670000000. The payer approves the payment on their phone." value={form.phone} onChange={set("phone")} error={errors.phone} />
          </>)}
        <div className="modal-actions">
          <button type="button" className="btn" onClick={() => onClose(false)}>Cancel</button>
          <button type="submit" className="btn primary" aria-busy={busy}>{busy ? "Sending…" : form.method === "cash" ? "Record cash payment" : "Request payment"}</button>
        </div>
      </form>
    </Modal>
  );
}

function Details({ row, onClose }) {
  const r = row;
  return (
    <Modal title={`${r.request_number} · ${r.test_name}`} onClose={onClose} wide>
      <dl className="detail-grid">
        <dt>Patient</dt><dd>{r.patient_name} ({r.patient_number})</dd>
        <dt>Status</dt><dd><StatusPill status={r.status} /> {r.priority === "urgent" && <Pill tone="danger">urgent</Pill>}</dd>
        <dt>Requested by</dt><dd>{r.requested_by}, {when(r.created_at)}</dd>
        <dt>Bill</dt><dd>{r.bill ? <>{money(r.bill.amount)} <StatusPill status={r.bill.status} /></> : "–"}</dd>
        {r.specimen && <><dt>Specimen</dt><dd>{r.specimen.specimen_type}, {r.specimen.status}{r.specimen.rejection_reason && ` (${r.specimen.rejection_reason})`}</dd></>}
        {r.result && <><dt>Result</dt><dd><strong>{r.result.value} {r.result.unit}</strong>{r.result.reference_range && ` (reference ${r.result.reference_range})`}{r.result.notes && <><br />{r.result.notes}</>}</dd>
          <dt>Recorded by</dt><dd>{r.result.recorded_by}</dd>
          <dt>Validated</dt><dd>{r.result.validated_by ? `${r.result.validated_by}, ${when(r.result.validated_at)}` : "Not yet validated"}</dd></>}
      </dl>
    </Modal>
  );
}

function Requests({ user, notify, goBilling }) {
  const isClinician = user.role === "clinician";
  const isLab = user.role === "lab_personnel";
  const [filter, setFilter] = useState("");
  const list = useList("/patients/requests/", { params: filter ? { status: filter } : {} });
  const patients = useData("/patients/patients/?page_size=200", isClinician);
  const tests = useData("/billing/tests/?page_size=200", isClinician);
  const [dialog, setDialog] = useState(null);
  const [error, setError] = useState("");
  const done = (m) => (c) => { setDialog(null); if (c) { list.reload(); notify(m); } };
  const step = async (row, name, message) => {
    setError("");
    try { await api.post(`/patients/requests/${row.id}/${name}/`); list.reload(); notify(message); } catch (e) { setError(e.message); }
  };
  const pdf = (row) => openPdf(`/patients/requests/${row.id}/report/`).catch((e) => setError(e.message));
  const cleared = (r) => r.bill?.status === "paid" || r.priority === "urgent";

  const cols = [
    { label: "Request", key: "request_number" },
    { label: "Patient", render: (r) => <>{r.patient_name}<br /><span className="muted">{r.patient_number}</span></> },
    { label: "Test", render: (r) => <>{r.test_name} {r.priority === "urgent" && <Pill tone="danger">urgent</Pill>}</> },
    { label: "Status", render: (r) => <StatusPill status={r.status} /> },
    { label: "Payment", render: (r) => (r.bill ? <StatusPill status={r.bill.status} /> : "–") },
    { label: "Actions", render: (r) => {
      const open = !["cancelled", "validated"].includes(r.status);
      return (
        <div className="actions">
          {can.takePayments(user) && r.bill?.status === "unpaid" && open && <button className="btn small primary" onClick={() => setDialog({ type: "pay", row: r })}>Pay</button>}
          {isLab && ["requested", "specimen_rejected"].includes(r.status) && (cleared(r)
            ? <button className="btn small primary" onClick={() => setDialog({ type: "specimen", row: r })}>Record specimen</button>
            : <span className="muted">Awaiting payment</span>)}
          {isLab && ["specimen_received", "resulted"].includes(r.status) && <button className="btn small primary" onClick={() => setDialog({ type: "result", row: r })}>{r.status === "resulted" ? "Edit result" : "Record result"}</button>}
          {isLab && r.status === "resulted" && <button className="btn small" onClick={() => setDialog({ type: "validate", row: r })}>Validate</button>}
          {isClinician && ["requested", "specimen_rejected"].includes(r.status) && <button className="btn small" onClick={() => setDialog({ type: "cancel", row: r })}>Cancel</button>}
          {r.status === "validated" && <button className="btn small" onClick={() => pdf(r)}>Result PDF</button>}
          <button className="btn small" onClick={() => setDialog({ type: "details", row: r })}>Details</button>
        </div>);
    } },
  ];
  return (
    <>
      <div className="toolbar">
        <div className="grow"><SearchBox value={list.search} onChange={list.setSearch} label="Search by patient, ID or test" /></div>
        <div className="field" style={{ margin: 0, minWidth: 180 }}>
          <label htmlFor="status-filter" className="sr-only">Filter by status</label>
          <select id="status-filter" value={filter} onChange={(e) => setFilter(e.target.value)}>
            <option value="">All statuses</option>
            {["requested", "specimen_received", "specimen_rejected", "resulted", "validated", "cancelled"].map((s) => <option key={s} value={s}>{s.replace(/_/g, " ")}</option>)}
          </select>
        </div>
        {isClinician && <button className="btn primary" onClick={() => setDialog({ type: "new" })}>New lab request</button>}
      </div>
      <Notice>{error || list.error}</Notice>
      <Table columns={cols} rows={list.rows} loading={list.loading}
        empty={list.search || filter ? "No requests match." : isClinician ? "No lab requests yet. Create one for a registered patient." : "No lab requests yet."}
        pager={<Pager {...list} count={list.count} />} />
      {dialog?.type === "new" && (
        <FormModal title="New lab request" submitLabel="Create request" onClose={done("Lab request created and a bill was issued.")}
          intro={!tests.data?.results.length ? "Your laboratory has no price list yet. Ask laboratory staff to add tests in the Price list tab." : undefined}
          fields={[{ name: "patient", label: "Patient", as: "select", required: true, options: (patients.data?.results || []).map((p) => [p.id, `${p.full_name} (${p.patient_number})`]).concat(patients.data?.results.length ? [] : [["", "No patients yet"]]) },
            { name: "test_name", label: "Test", as: "select", required: true, options: (tests.data?.results || []).map((t) => [t.name, `${t.name}: ${money(t.price_xaf)}`]).concat(tests.data?.results.length ? [] : [["", "No tests priced yet"]]) },
            { name: "priority", label: "Priority", as: "select", options: [["routine", "Routine: pay first"], ["urgent", "Urgent: lab may start before payment"]] }]}
          onSubmit={(b) => api.post("/patients/requests/", b)} />)}
      {dialog?.type === "pay" && <PayModal bill={{ id: dialog.row.bill.id, amount: dialog.row.bill.amount, request_number: dialog.row.request_number }}
        onClose={(c, m) => { setDialog(null); if (c) { list.reload(); notify(m === "cash" ? "Cash payment recorded." : "Payment requested. It stays pending until the payer approves."); if (m !== "cash") goBilling(); } }} />}
      {dialog?.type === "specimen" && <FormModal title={`Specimen for ${dialog.row.request_number}`} submitLabel="Save specimen" onClose={done("Specimen recorded.")}
        fields={[{ name: "decision", label: "Decision", as: "select", options: [["accepted", "Accept specimen"], ["rejected", "Reject specimen"]] },
          { name: "specimen_type", label: "Specimen type", required: true, hint: "For example blood, urine or sputum." },
          { name: "rejection_reason", label: "Reason for rejection", hint: "Required only when rejecting." }]}
        onSubmit={({ decision, ...b }) => api.post(`/patients/requests/${dialog.row.id}/specimen/`, { ...b, accepted: decision === "accepted" })} />}
      {dialog?.type === "result" && <FormModal title={`Result for ${dialog.row.request_number}`} submitLabel="Save result" initial={dialog.row.result || {}} onClose={done("Result saved. Validate it to release it.")}
        fields={[{ name: "value", label: "Result", required: true }, { name: "unit", label: "Unit" }, { name: "reference_range", label: "Reference range" }, { name: "notes", label: "Notes" }]}
        onSubmit={(b) => api.post(`/patients/requests/${dialog.row.id}/result/`, b)} />}
      {dialog?.type === "validate" && <ConfirmModal title={`Validate ${dialog.row.request_number}?`} confirmLabel="Validate result"
        message="Validating releases the result to the clinician and locks it. It cannot be edited afterwards."
        onConfirm={() => api.post(`/patients/requests/${dialog.row.id}/validate/`)} onClose={done("Result validated. The clinician was notified.")} />}
      {dialog?.type === "cancel" && <ConfirmModal title={`Cancel ${dialog.row.request_number}?`} confirmLabel="Cancel request"
        message="The request will be marked cancelled. This cannot be undone." onConfirm={() => api.post(`/patients/requests/${dialog.row.id}/cancel/`)} onClose={done("Request cancelled.")} />}
      {dialog?.type === "details" && <Details row={dialog.row} onClose={() => setDialog(null)} />}
    </>
  );
}

function Billing({ user, notify }) {
  const bills = useList("/billing/bills/");
  const payments = useList("/billing/payments/");
  const summary = useData("/billing/summary/");
  const [dialog, setDialog] = useState(null);
  const [error, setError] = useState("");
  const reload = () => { bills.reload(); payments.reload(); summary.reload(); };
  const act = async (path, message) => {
    setError("");
    try { await api.post(path); reload(); notify(message); } catch (e) { setError(e.message); }
  };
  const billCols = [
    { label: "Request", key: "request_number" }, { label: "Test", key: "test_name" },
    { label: "Amount", render: (r) => <span className="num">{money(r.amount)}</span> },
    { label: "Status", render: (r) => <StatusPill status={r.status} /> },
    { label: "Actions", render: (r) => r.status === "unpaid" && can.takePayments(user)
      ? <button className="btn small primary" onClick={() => setDialog({ row: r })}>Take payment</button> : null },
  ];
  const payCols = [
    { label: "Request", key: "request_number" },
    { label: "Method", render: (r) => (r.method === "cash" ? "Cash" : `${r.operator.toUpperCase()} ${r.payer_phone}`) },
    { label: "Amount", render: (r) => <span className="num">{money(r.amount)}</span> },
    { label: "Status", render: (r) => <StatusPill status={r.status} /> },
    { label: "When", render: (r) => when(r.updated_at) },
    { label: "Actions", render: (r) => (
      <div className="actions">
        {r.status === "pending" && can.takePayments(user) && <button className="btn small" onClick={() => act(`/billing/payments/${r.id}/refresh/`, "Status checked with the provider.")}>Check status</button>}
        {r.status === "pending" && can.takePayments(user) && summary.data?.payment_mode === "mock" && <button className="btn small" title="Demo mode only" onClick={() => act(`/billing/payments/${r.id}/simulate/`, "Customer approval simulated.")}>Simulate approval (demo)</button>}
        {r.status === "successful" && <button className="btn small" onClick={() => openPdf(`/billing/payments/${r.id}/receipt/`).catch((e) => setError(e.message))}>Receipt PDF</button>}
      </div>) },
  ];
  return (
    <>
      <section className="kpis">
        <Kpi label="Unpaid bills" value={summary.data?.unpaid_bills} tone={summary.data?.unpaid_bills ? "warn" : ""} />
        <Kpi label="Collected today" value={summary.data && money(summary.data.collected_today_xaf)} />
        <Kpi label="Collected in total" value={summary.data && money(summary.data.collected_total_xaf)} />
      </section>
      <Notice>{error || bills.error}</Notice>
      <h2 className="section-title">Bills</h2>
      <Table columns={billCols} rows={bills.rows} loading={bills.loading} empty="No bills yet. A bill is created with each lab request." pager={<Pager {...bills} count={bills.count} />} />
      <h2 className="section-title">Payments</h2>
      <Table columns={payCols} rows={payments.rows} loading={payments.loading} empty="No payments yet." pager={<Pager {...payments} count={payments.count} />} />
      {dialog && <PayModal bill={dialog.row} onClose={(c, m) => { setDialog(null); if (c) { reload(); notify(m === "cash" ? "Cash payment recorded." : "Payment requested. It stays pending until the payer approves."); } }} />}
    </>
  );
}

function PriceList({ writable, notify }) {
  const list = useList("/billing/tests/");
  const [dialog, setDialog] = useState(null);
  const done = (m) => (c) => { setDialog(null); if (c) { list.reload(); notify(m); } };
  const fields = [{ name: "name", label: "Test name", required: true }, { name: "price_xaf", label: "Price (XAF)", type: "number", required: true, min: 1 }];
  const cols = [{ label: "Test", key: "name" }, { label: "Price", render: (r) => <span className="num">{money(r.price_xaf)}</span> },
    ...(writable ? [{ label: "Actions", render: (r) => (
      <div className="actions">
        <button className="btn small" onClick={() => setDialog({ type: "edit", row: r })}>Edit</button>
        <button className="btn small" onClick={() => setDialog({ type: "delete", row: r })}>Delete</button>
      </div>) }] : [])];
  return (
    <>
      <div className="toolbar">
        <div className="grow"><SearchBox value={list.search} onChange={list.setSearch} label="Search tests" /></div>
        {writable && <button className="btn primary" onClick={() => setDialog({ type: "add" })}>Add test</button>}
      </div>
      <Table columns={cols} rows={list.rows} loading={list.loading} empty="No tests priced yet." pager={<Pager {...list} count={list.count} />} />
      {dialog?.type === "add" && <FormModal title="Add test" fields={fields} onClose={done("Test added.")} onSubmit={(b) => api.post("/billing/tests/", b)} />}
      {dialog?.type === "edit" && <FormModal title="Edit test" fields={fields} initial={dialog.row} onClose={done("Test updated.")} onSubmit={(b) => api.patch(`/billing/tests/${dialog.row.id}/`, b)} />}
      {dialog?.type === "delete" && <ConfirmModal title={`Delete ${dialog.row.name}?`} confirmLabel="Delete test" message="Existing bills keep their price. New requests for this test will no longer be possible."
        onConfirm={() => api.del(`/billing/tests/${dialog.row.id}/`)} onClose={done("Test deleted.")} />}
    </>
  );
}

export default function PatientsLabs() {
  const { user } = useAuth();
  const clinical = can.patients(user);
  const tabs = [...(clinical ? [["requests", "Lab requests"], ["patients", "Patients"]] : []), ["billing", "Billing"], ["prices", "Price list"]];
  const [tab, setTab] = useState(tabs[0][0]);
  const [message, setMessage] = useState("");
  const notify = (m) => { setMessage(m); setTimeout(() => setMessage(""), 6000); };
  return (
    <>
      <PageHead title="Patients and laboratory">{clinical ? "Patient records, lab requests and payments. Patient details are visible only to clinical and laboratory staff." : "Billing figures for your facility. Patient details are not shown to your role."}</PageHead>
      <Notice tone="success" onClose={() => setMessage("")}>{message}</Notice>
      <Tabs value={tab} onChange={setTab} tabs={tabs} />
      {tab === "requests" && <Requests user={user} notify={notify} goBilling={() => setTab("billing")} />}
      {tab === "patients" && <Patients writable={user.role === "clinician"} notify={notify} />}
      {tab === "billing" && <Billing user={user} notify={notify} />}
      {tab === "prices" && <PriceList writable={can.priceList(user)} notify={notify} />}
    </>
  );
}
