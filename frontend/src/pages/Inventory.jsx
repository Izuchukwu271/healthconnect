import { useState } from "react";
import { api, errorText } from "../api";
import { can } from "../access";
import { useAuth } from "../auth";
import { ConfirmModal, FormModal, Modal, Notice, PageHead, Pager, Pill, SearchBox, StatusPill, Table, Tabs, when } from "../components/ui";
import { useData } from "../useData";
import { useList } from "../useList";

const MEDICINE_FIELDS = [
  { name: "name", label: "Medicine name", required: true },
  { name: "form", label: "Form", required: true, hint: "For example tablet, syrup or injection." },
  { name: "strength", label: "Strength", required: true, hint: "For example 500 mg." },
  { name: "minimum_stock", label: "Low-stock level", type: "number", min: 0, hint: "Alert when total stock reaches this number. 0 turns the alert off." },
];

function Medicines({ writable, notify }) {
  const list = useList("/inventory/medicines/");
  const [dialog, setDialog] = useState(null);
  const done = (message) => (changed) => { setDialog(null); if (changed) { list.reload(); notify(message); } };
  const cols = [
    { label: "Medicine", key: "name" }, { label: "Form", key: "form" }, { label: "Strength", key: "strength" },
    { label: "Low-stock level", render: (r) => r.minimum_stock || "Off" },
    ...(writable ? [{ label: "Actions", render: (r) => (
      <div className="actions">
        <button className="btn small" onClick={() => setDialog({ type: "edit", row: r })}>Edit</button>
        <button className="btn small" onClick={() => setDialog({ type: "delete", row: r })}>Delete</button>
      </div>) }] : []),
  ];
  return (
    <>
      <div className="toolbar">
        <div className="grow"><SearchBox value={list.search} onChange={list.setSearch} label="Search medicines" /></div>
        {writable && <button className="btn primary" onClick={() => setDialog({ type: "add" })}>Add medicine</button>}
      </div>
      <Notice>{list.error}</Notice>
      <Table columns={cols} rows={list.rows} loading={list.loading}
        empty={list.search ? "No medicines match your search." : "No medicines yet. Add the first one to start tracking stock."}
        pager={<Pager {...list} count={list.count} />} />
      {dialog?.type === "add" && <FormModal title="Add medicine" fields={MEDICINE_FIELDS} onClose={done("Medicine added.")}
        onSubmit={(b) => api.post("/inventory/medicines/", b)} />}
      {dialog?.type === "edit" && <FormModal title="Edit medicine" fields={MEDICINE_FIELDS} initial={dialog.row} onClose={done("Medicine updated.")}
        onSubmit={(b) => api.patch(`/inventory/medicines/${dialog.row.id}/`, b)} />}
      {dialog?.type === "delete" && <ConfirmModal title={`Delete ${dialog.row.name}?`} confirmLabel="Delete medicine"
        message={`${dialog.row.name} ${dialog.row.strength} will be removed from your catalogue. This only works if it has no batches.`}
        onConfirm={() => api.del(`/inventory/medicines/${dialog.row.id}/`)} onClose={done("Medicine deleted.")} />}
    </>
  );
}

function History({ batch, onClose }) {
  const list = useList("/inventory/transactions/", { params: { batch: batch.id }, pageSize: 50 });
  return (
    <Modal title={`History: ${batch.medicine_name} · ${batch.batch_number}`} onClose={onClose} wide>
      <Table loading={list.loading} rows={list.rows} empty="No stock movements yet." columns={[
        { label: "When", render: (r) => when(r.created_at) },
        { label: "Type", render: (r) => <Pill tone={r.kind === "receipt" ? "ok" : "warn"}>{r.kind}</Pill> },
        { label: "Quantity", render: (r) => <span className="num">{r.quantity}</span> },
        { label: "Balance after", render: (r) => <span className="num">{r.balance_after}</span> },
        { label: "By", key: "performed_by" }]} />
    </Modal>
  );
}

function Batches({ writable, notify }) {
  const list = useList("/inventory/batches/");
  const medicines = useData("/inventory/medicines/?page_size=200", writable);
  const [dialog, setDialog] = useState(null);
  const done = (message) => (changed) => { setDialog(null); if (changed) { list.reload(); notify(message); } };
  const move = (kind) => [{ name: "quantity", label: "Quantity", type: "number", required: true, min: 1 }];
  const today = new Date().toISOString().slice(0, 10);
  const cols = [
    { label: "Medicine", key: "medicine_name" }, { label: "Batch", key: "batch_number" },
    { label: "Expiry", render: (r) => <>{r.expiry_date} {r.expiry_date < today && r.quantity > 0 && <StatusPill status="expired" />}</> },
    { label: "In stock", render: (r) => <span className="num">{r.quantity}</span> },
    { label: "Actions", render: (r) => (
      <div className="actions">
        {writable && <button className="btn small" onClick={() => setDialog({ type: "receipt", row: r })}>Receive stock</button>}
        {writable && <button className="btn small" onClick={() => setDialog({ type: "issue", row: r })}>Issue stock</button>}
        <button className="btn small" onClick={() => setDialog({ type: "history", row: r })}>History</button>
        {writable && <button className="btn small" onClick={() => setDialog({ type: "delete", row: r })}>Delete</button>}
      </div>) },
  ];
  return (
    <>
      <div className="toolbar">
        <div className="grow"><SearchBox value={list.search} onChange={list.setSearch} label="Search batches" /></div>
        {writable && <button className="btn primary" onClick={() => setDialog({ type: "add" })}>Add batch</button>}
      </div>
      <Notice>{list.error}</Notice>
      <Table columns={cols} rows={list.rows} loading={list.loading}
        empty={list.search ? "No batches match your search." : "No batches yet. Add a medicine first, then register its batches."}
        pager={<Pager {...list} count={list.count} />} />
      {dialog?.type === "add" && (
        <FormModal title="Add batch" submitLabel="Add batch" onClose={done("Batch added.")}
          intro={medicines.data && !medicines.data.results.length ? "Add a medicine in the Medicines tab first." : undefined}
          fields={[{ name: "medicine", label: "Medicine", as: "select", required: true,
            options: (medicines.data?.results || []).map((m) => [m.id, `${m.name} ${m.strength}`]).concat(medicines.data?.results.length ? [] : [["", "No medicines yet"]]) },
          { name: "batch_number", label: "Batch number", required: true },
          { name: "expiry_date", label: "Expiry date", type: "date", required: true }]}
          onSubmit={(b) => api.post("/inventory/batches/", b)} />)}
      {["receipt", "issue"].includes(dialog?.type) && (
        <FormModal title={`${dialog.type === "receipt" ? "Receive" : "Issue"} stock: ${dialog.row.medicine_name} ${dialog.row.batch_number}`}
          submitLabel={dialog.type === "receipt" ? "Record receipt" : "Record issue"} fields={move(dialog.type)}
          intro={`Currently ${dialog.row.quantity} in stock.`}
          onClose={done(dialog.type === "receipt" ? "Stock received." : "Stock issued.")}
          onSubmit={(b) => api.post("/inventory/transactions/", { ...b, batch: dialog.row.id, kind: dialog.type })} />)}
      {dialog?.type === "history" && <History batch={dialog.row} onClose={() => setDialog(null)} />}
      {dialog?.type === "delete" && <ConfirmModal title={`Delete batch ${dialog.row.batch_number}?`} confirmLabel="Delete batch"
        message="A batch with stock history cannot be deleted, because stock records are kept permanently."
        onConfirm={() => api.del(`/inventory/batches/${dialog.row.id}/`)} onClose={done("Batch deleted.")} />}
    </>
  );
}

function Alerts({ writable, notify }) {
  const alerts = useData("/inventory/alerts/");
  const settings = useData("/inventory/settings/");
  const [edit, setEdit] = useState(false);
  const expiry = alerts.data?.expiry || [], low = alerts.data?.low_stock || [];
  return (
    <>
      <Notice>{alerts.error?.message}</Notice>
      <div className="split">
        <section className="panel">
          <div className="panel-head"><h2>Expiring or expired batches</h2><span className="muted">{expiry.length}</span></div>
          {expiry.length === 0 ? <p className="empty">Nothing is close to expiry.</p> : (
            <ul className="list">{expiry.map((e) => (
              <li key={e.batch}><span>{e.medicine} · {e.batch_number}<br /><span className="muted">{e.quantity} units · {e.expiry_date}</span></span>
                <span><StatusPill status={e.status} /></span></li>))}</ul>)}
        </section>
        <section className="panel">
          <div className="panel-head"><h2>Low stock</h2><span className="muted">{low.length}</span></div>
          {low.length === 0 ? <p className="empty">Every medicine with a low-stock level is above it.</p> : (
            <ul className="list">{low.map((l) => (
              <li key={l.medicine}><span>{l.name}<br /><span className="muted">Level set at {l.minimum_stock}</span></span>
                <strong>{l.total} left</strong></li>))}</ul>)}
        </section>
      </div>
      <h2 className="section-title">Facility settings</h2>
      <section className="panel"><div className="panel-body">
        {settings.data && (
          <dl className="detail-grid">
            <dt>Expiry warning</dt><dd>{settings.data.expiry_warning_days} days before expiry</dd>
            <dt>Share availability</dt><dd>{settings.data.share_availability ? "Yes: other facilities can see your stock totals" : "No: your stock is hidden from other facilities"}</dd>
          </dl>)}
        {writable && settings.data && <div style={{ marginTop: 16 }}><button className="btn" onClick={() => setEdit(true)}>Change settings</button></div>}
      </div></section>
      {edit && <FormModal title="Inventory settings" initial={settings.data} onClose={(c) => { setEdit(false); if (c) { notify("Settings saved."); settings.reload(); } }}
        fields={[{ name: "expiry_warning_days", label: "Warn this many days before expiry", type: "number", required: true, min: 1, max: 730 },
          { name: "share_availability", label: "Let other facilities see my stock totals", type: "checkbox" }]}
        onSubmit={(b) => api.patch("/inventory/settings/", b)} />}
    </>
  );
}

function Availability() {
  const [term, setTerm] = useState("");
  const [state, setState] = useState({ rows: null, error: "", busy: false });
  const search = async (e) => {
    e.preventDefault();
    if (term.trim().length < 3) return setState({ rows: null, error: "Enter at least 3 characters.", busy: false });
    setState({ rows: null, error: "", busy: true });
    try { setState({ rows: (await api.get(`/inventory/availability/?search=${encodeURIComponent(term.trim())}`)).results, error: "", busy: false }); }
    catch (err) { setState({ rows: null, error: errorText(err.data) || err.message, busy: false }); }
  };
  return (
    <>
      <form className="toolbar" onSubmit={search}>
        <div className="grow"><SearchBox value={term} onChange={setTerm} label="Medicine name (3 letters or more)" /></div>
        <button className="btn primary" type="submit" aria-busy={state.busy}>Find stock</button>
      </form>
      <Notice>{state.error}</Notice>
      {state.rows && <Table loading={false} rows={state.rows.map((r, i) => ({ ...r, id: i }))} empty="No other facility has this medicine in stock, or none shares its stock."
        columns={[{ label: "Facility", key: "facility" }, { label: "Type", key: "facility_kind" },
          { label: "Medicine", render: (r) => `${r.medicine} ${r.strength} (${r.form})` },
          { label: "Units available", render: (r) => <span className="num">{r.available}</span> }]} />}
    </>
  );
}

export default function Inventory() {
  const { user } = useAuth();
  const writable = can.inventoryWrite(user);
  const [tab, setTab] = useState("medicines");
  const [message, setMessage] = useState("");
  const notify = (m) => { setMessage(m); setTimeout(() => setMessage(""), 4000); };
  return (
    <>
      <PageHead title="Inventory">Medicines, batches and stock for {user.facility}.{!writable && " You have read-only access."}</PageHead>
      <Notice tone="success" onClose={() => setMessage("")}>{message}</Notice>
      <Tabs value={tab} onChange={setTab} tabs={[["medicines", "Medicines"], ["batches", "Batches and stock"], ["alerts", "Alerts"], ["find", "Find at other facilities"]]} />
      {tab === "medicines" && <Medicines writable={writable} notify={notify} />}
      {tab === "batches" && <Batches writable={writable} notify={notify} />}
      {tab === "alerts" && <Alerts writable={writable} notify={notify} />}
      {tab === "find" && <Availability />}
    </>
  );
}
