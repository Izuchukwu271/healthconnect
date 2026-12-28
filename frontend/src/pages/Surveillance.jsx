import { useState } from "react";
import { api, openPdf } from "../api";
import { can, isAuthority } from "../access";
import { useAuth } from "../auth";
import { ConfirmModal, Field, FormModal, Modal, Notice, PageHead, Pager, Pill, StatusPill, Table, Tabs, when } from "../components/ui";
import { useData } from "../useData";
import { useList } from "../useList";

const SIGNAL = "A signal for human assessment. It is not a confirmed outbreak or a diagnosis.";

function ReportHistory({ row, onClose }) {
  return (
    <Modal title={`Report DR-${row.id} history`} onClose={onClose} wide>
      {row.review_note && <Notice tone="info">Reviewer's note: {row.review_note}</Notice>}
      <ul className="list">{row.events.map((e, i) => (
        <li key={i}><span>{e.event}{e.note && <><br /><span className="muted">{e.note}</span></>}</span><span className="muted">{e.actor} · {when(e.created_at)}</span></li>))}</ul>
    </Modal>
  );
}

function Reports({ user, analyst, notify }) {
  const [status, setStatus] = useState(analyst ? "submitted" : "");
  const list = useList("/surveillance/reports/", { params: status ? { status } : {} });
  const diseases = useData("/surveillance/diseases/?page_size=200", !analyst);
  const [dialog, setDialog] = useState(null);
  const [error, setError] = useState("");
  const done = (m) => (c) => { setDialog(null); if (c) { list.reload(); notify(m); } };
  const today = new Date().toISOString().slice(0, 10);
  const fields = [
    { name: "disease", label: "Disease", as: "select", required: true, options: (diseases.data?.results || []).filter((d) => d.is_active).map((d) => [d.id, d.name]).concat(diseases.data?.results.length ? [] : [["", "No diseases configured"]]) },
    { name: "report_date", label: "Date of cases", type: "date", required: true, max: today },
    { name: "case_count", label: "Number of cases", type: "number", required: true, min: 0, hint: "Counts only. Do not enter patient names." },
  ];
  const accept = async (row) => { setError(""); try { await api.post(`/surveillance/reports/${row.id}/accept/`); list.reload(); notify("Report accepted."); } catch (e) { setError(e.message); } };
  const cols = [
    { label: "Report", render: (r) => `DR-${r.id}` }, { label: "Facility", key: "facility_name" },
    { label: "Disease", key: "disease_name" }, { label: "Date", key: "report_date" },
    { label: "Cases", render: (r) => <span className="num">{r.case_count}</span> }, { label: "Area", key: "area" },
    { label: "Status", render: (r) => <StatusPill status={r.status} /> },
    { label: "Actions", render: (r) => (
      <div className="actions">
        {analyst && r.status === "submitted" && <button className="btn small primary" onClick={() => accept(r)}>Accept</button>}
        {analyst && r.status === "submitted" && <button className="btn small" onClick={() => setDialog({ type: "return", row: r })}>Return for correction</button>}
        {!analyst && r.status !== "accepted" && <button className="btn small" onClick={() => setDialog({ type: "edit", row: r })}>{r.status === "returned" ? "Correct and resubmit" : "Edit"}</button>}
        {!analyst && r.status !== "accepted" && <button className="btn small" onClick={() => setDialog({ type: "delete", row: r })}>Delete</button>}
        <button className="btn small" onClick={() => setDialog({ type: "history", row: r })}>History</button>
      </div>) },
  ];
  return (
    <>
      <div className="toolbar">
        <div className="field" style={{ margin: 0, minWidth: 200 }}>
          <label htmlFor="rep-status" className="sr-only">Filter by status</label>
          <select id="rep-status" value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">All statuses</option>
            {["submitted", "returned", "accepted"].map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
        </div>
        <span className="grow" />
        {!analyst && <button className="btn primary" onClick={() => setDialog({ type: "add" })}>Submit disease report</button>}
      </div>
      <Notice>{error || list.error}</Notice>
      <Table columns={cols} rows={list.rows} loading={list.loading}
        empty={analyst ? "No reports in this view." : "No reports yet. Submit your first disease report."} pager={<Pager {...list} count={list.count} />} />
      {dialog?.type === "add" && <FormModal title="Submit disease report" fields={fields} submitLabel="Submit report" onClose={done("Report submitted for review.")} onSubmit={(b) => api.post("/surveillance/reports/", b)} />}
      {dialog?.type === "edit" && <FormModal title={`Edit report DR-${dialog.row.id}`} fields={fields} initial={dialog.row} submitLabel="Save and resubmit" onClose={done("Report resubmitted for review.")} onSubmit={(b) => api.patch(`/surveillance/reports/${dialog.row.id}/`, b)} />}
      {dialog?.type === "return" && <FormModal title={`Return DR-${dialog.row.id}`} submitLabel="Return report" onClose={done("Report returned to the facility.")}
        fields={[{ name: "note", label: "What must be corrected", as: "textarea", required: true }]} onSubmit={(b) => api.post(`/surveillance/reports/${dialog.row.id}/return/`, b)} />}
      {dialog?.type === "delete" && <ConfirmModal title={`Delete report DR-${dialog.row.id}?`} confirmLabel="Delete report" message={`${dialog.row.disease_name}, ${dialog.row.report_date}. Accepted reports cannot be deleted.`}
        onConfirm={() => api.del(`/surveillance/reports/${dialog.row.id}/`)} onClose={done("Report deleted.")} />}
      {dialog?.type === "history" && <ReportHistory row={dialog.row} onClose={() => setDialog(null)} />}
    </>
  );
}

function Alerts({ notify }) {
  const [status, setStatus] = useState("");
  const list = useList("/surveillance/alerts/", { params: status ? { status } : {} });
  const [dialog, setDialog] = useState(null);
  const done = (c) => { setDialog(null); if (c) { list.reload(); notify("Investigation recorded."); } };
  const cols = [
    { label: "Disease", key: "disease_name" }, { label: "Area", key: "area" },
    { label: "Cases", render: (r) => <>{r.observed_cases} in {r.window_days} days <span className="muted">(threshold {r.threshold_cases})</span></> },
    { label: "Raised", render: (r) => when(r.created_at) },
    { label: "Status", render: (r) => <StatusPill status={r.status} /> },
    { label: "Actions", render: (r) => (
      <div className="actions">
        {r.status !== "closed" && <button className="btn small primary" onClick={() => setDialog({ type: "investigate", row: r })}>Record investigation</button>}
        <button className="btn small" onClick={() => setDialog({ type: "history", row: r })}>Investigations ({r.investigations.length})</button>
      </div>) },
  ];
  return (
    <>
      <Notice tone="info">{SIGNAL}</Notice>
      <div className="toolbar">
        <div className="field" style={{ margin: 0, minWidth: 200 }}>
          <label htmlFor="al-status" className="sr-only">Filter by status</label>
          <select id="al-status" value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">All statuses</option>
            {["open", "under_investigation", "closed"].map((s) => <option key={s} value={s}>{s.replace(/_/g, " ")}</option>)}
          </select>
        </div>
      </div>
      <Table columns={cols} rows={list.rows} loading={list.loading} empty="No signals. One appears when accepted cases in an area reach a disease's threshold." pager={<Pager {...list} count={list.count} />} />
      {dialog?.type === "investigate" && <FormModal title={`Investigate: ${dialog.row.disease_name}, ${dialog.row.area}`} submitLabel="Save investigation" onClose={done}
        intro="Choose Monitoring to keep the signal open. Any other outcome closes it."
        fields={[{ name: "findings", label: "Findings", as: "textarea", required: true },
          { name: "outcome", label: "Outcome", as: "select", options: [["monitoring", "Continue monitoring"], ["false_signal", "False signal"], ["escalated_to_authorities", "Escalated to authorities"]] }]}
        onSubmit={(b) => api.post(`/surveillance/alerts/${dialog.row.id}/investigate/`, b)} />}
      {dialog?.type === "history" && <Modal title="Investigations" onClose={() => setDialog(null)} wide>
        {dialog.row.investigations.length === 0 ? <p className="empty">None recorded yet.</p> : (
          <ul className="list">{dialog.row.investigations.map((i) => (
            <li key={i.id}><span>{i.findings}<br /><Pill>{i.outcome.replace(/_/g, " ")}</Pill></span><span className="muted">{i.investigator} · {when(i.created_at)}</span></li>))}</ul>)}
      </Modal>}
    </>
  );
}

function Summary({ authority }) {
  const [form, setForm] = useState({ group_by: "disease", date_from: "", date_to: "" });
  const query = new URLSearchParams(Object.entries(form).filter(([, v]) => v)).toString();
  const data = useData(`/surveillance/summary/?${query}`);
  const [error, setError] = useState("");
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });
  const rows = (data.data?.results || []).map((r, i) => ({ ...r, id: i }));
  return (
    <>
      <div className="toolbar">
        <Field id="sum-group" as="select" label="Group by" value={form.group_by} onChange={set("group_by")}
          options={[["disease", "Disease"], ["area", "Area"], ["facility", "Facility"], ["week", "Week"], ["month", "Month"]]} />
        <Field id="sum-from" type="date" label="From" value={form.date_from} onChange={set("date_from")} />
        <Field id="sum-to" type="date" label="To" value={form.date_to} onChange={set("date_to")} />
        <button className="btn" style={{ marginBottom: 16 }} onClick={() => openPdf(`/surveillance/summary/pdf/?${query}`).catch((e) => setError(e.message))}>Download PDF</button>
      </div>
      <Notice>{error || data.error?.message}</Notice>
      <p className="muted" style={{ marginBottom: 12 }}>Accepted reports only. {authority ? "All facilities." : "Your facility."}</p>
      <Table columns={[{ label: "Group", render: (r) => String(r.group) }, { label: "Accepted reports", render: (r) => <span className="num">{r.reports}</span> }, { label: "Cases", render: (r) => <span className="num">{r.cases}</span> }]}
        rows={rows} loading={data.loading} empty="No accepted reports in this period." />
    </>
  );
}

function Setup({ notify }) {
  const diseases = useList("/surveillance/diseases/", { pageSize: 100 });
  const thresholds = useList("/surveillance/thresholds/", { pageSize: 100 });
  const [dialog, setDialog] = useState(null);
  const done = (m) => (c) => { setDialog(null); if (c) { diseases.reload(); thresholds.reload(); notify(m); } };
  const dFields = [{ name: "name", label: "Disease name", required: true }, { name: "code", label: "Code", required: true, hint: "For example an ICD-10 code such as A00." },
    { name: "is_active", label: "Facilities can report this disease", type: "checkbox" }];
  const tFields = [{ name: "disease", label: "Disease", as: "select", required: true, options: (diseases.rows || []).map((d) => [d.id, d.name]) },
    { name: "threshold_cases", label: "Raise a signal at this many cases", type: "number", required: true, min: 1 },
    { name: "window_days", label: "Within this many days", type: "number", required: true, min: 1, max: 90 }];
  return (
    <>
      <div className="toolbar"><h2 className="grow">Diseases</h2><button className="btn primary" onClick={() => setDialog({ type: "d-add" })}>Add disease</button></div>
      <Table rows={diseases.rows} loading={diseases.loading} empty="No diseases yet. Add the diseases facilities may report."
        columns={[{ label: "Disease", key: "name" }, { label: "Code", key: "code" }, { label: "Reporting", render: (r) => <Pill tone={r.is_active ? "ok" : "neutral"}>{r.is_active ? "open" : "closed"}</Pill> },
          { label: "Actions", render: (r) => <button className="btn small" onClick={() => setDialog({ type: "d-edit", row: r })}>Edit</button> }]} />
      <div className="toolbar" style={{ marginTop: 32 }}><h2 className="grow">Alert thresholds</h2><button className="btn primary" onClick={() => setDialog({ type: "t-add" })}>Add threshold</button></div>
      <Table rows={thresholds.rows} loading={thresholds.loading} empty="No thresholds yet. Without one, a disease never raises a signal."
        columns={[{ label: "Disease", key: "disease_name" }, { label: "Signal at", render: (r) => `${r.threshold_cases} cases` }, { label: "Within", render: (r) => `${r.window_days} days` },
          { label: "Actions", render: (r) => (
            <div className="actions"><button className="btn small" onClick={() => setDialog({ type: "t-edit", row: r })}>Edit</button>
              <button className="btn small" onClick={() => setDialog({ type: "t-del", row: r })}>Delete</button></div>) }]} />
      {dialog?.type === "d-add" && <FormModal title="Add disease" fields={dFields} initial={{ is_active: true }} onClose={done("Disease added.")} onSubmit={(b) => api.post("/surveillance/diseases/", b)} />}
      {dialog?.type === "d-edit" && <FormModal title="Edit disease" fields={dFields} initial={dialog.row} onClose={done("Disease updated.")} onSubmit={(b) => api.patch(`/surveillance/diseases/${dialog.row.id}/`, b)} />}
      {dialog?.type === "t-add" && <FormModal title="Add threshold" fields={tFields} initial={{ window_days: 7 }} onClose={done("Threshold added.")} onSubmit={(b) => api.post("/surveillance/thresholds/", b)} />}
      {dialog?.type === "t-edit" && <FormModal title="Edit threshold" fields={tFields} initial={dialog.row} onClose={done("Threshold updated.")} onSubmit={(b) => api.patch(`/surveillance/thresholds/${dialog.row.id}/`, b)} />}
      {dialog?.type === "t-del" && <ConfirmModal title={`Delete threshold for ${dialog.row.disease_name}?`} confirmLabel="Delete threshold" message="This disease will stop raising signals."
        onConfirm={() => api.del(`/surveillance/thresholds/${dialog.row.id}/`)} onClose={done("Threshold deleted.")} />}
    </>
  );
}

export default function Surveillance() {
  const { user } = useAuth();
  const analyst = can.analyst(user);
  const tabs = analyst ? [["reports", "Review reports"], ["alerts", "Signals"], ["summary", "Summary"], ["setup", "Diseases and thresholds"]] : [["reports", "My reports"], ["summary", "Summary"]];
  const [tab, setTab] = useState("reports");
  const [message, setMessage] = useState("");
  const notify = (m) => { setMessage(m); setTimeout(() => setMessage(""), 5000); };
  return (
    <>
      <PageHead title="Disease surveillance">{analyst ? "Review facility reports and follow up signals." : "Submit counts of notifiable diseases for your facility. Reports hold numbers only, never patient details."}</PageHead>
      <Notice tone="success" onClose={() => setMessage("")}>{message}</Notice>
      <Tabs value={tab} onChange={setTab} tabs={tabs} />
      {tab === "reports" && <Reports user={user} analyst={analyst} notify={notify} />}
      {tab === "alerts" && <Alerts notify={notify} />}
      {tab === "summary" && <Summary authority={isAuthority(user)} />}
      {tab === "setup" && <Setup notify={notify} />}
    </>
  );
}
