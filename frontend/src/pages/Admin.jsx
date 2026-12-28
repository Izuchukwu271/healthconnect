import { useState } from "react";
import { api } from "../api";
import { can } from "../access";
import { useAuth } from "../auth";
import { FormModal, Kpi, Notice, PageHead, Pager, Pill, Table, Tabs, when } from "../components/ui";
import { useData } from "../useData";
import { useList } from "../useList";

export const ROLE_LABELS = {
  admin: "System Administrator", facility_manager: "Facility Manager", inventory_officer: "Inventory Officer / Pharmacist",
  safety_officer: "Drug Safety Officer", surveillance_officer: "Surveillance Officer", clinician: "Clinician",
  lab_personnel: "Laboratory Personnel", auditor: "Auditor",
};

function Users({ notify }) {
  const list = useList("/users/");
  const [dialog, setDialog] = useState(null);
  const done = (c) => { setDialog(null); if (c) { list.reload(); notify("User created."); } };
  return (
    <>
      <div className="toolbar"><span className="grow muted">Staff accounts for your facility. Each role sees only what it needs.</span>
        <button className="btn primary" onClick={() => setDialog(true)}>Add user</button></div>
      <Notice>{list.error}</Notice>
      <Table rows={list.rows} loading={list.loading} empty="No users." pager={<Pager {...list} count={list.count} />}
        columns={[{ label: "Username", key: "username" }, { label: "E-mail", render: (r) => r.email || "–" }, { label: "Role", render: (r) => ROLE_LABELS[r.role] || r.role }]} />
      {dialog && <FormModal title="Add user" submitLabel="Create user" onClose={done}
        intro="Choose a password of at least 10 characters. Share it with the person privately."
        fields={[{ name: "username", label: "Username", required: true }, { name: "email", label: "E-mail", type: "email", hint: "Used for notifications." },
          { name: "role", label: "Role", as: "select", options: Object.entries(ROLE_LABELS) },
          { name: "password", label: "Temporary password", type: "password", required: true }]}
        onSubmit={(b) => api.post("/users/", b)} />}
    </>
  );
}

function Audit() {
  const list = useList("/audit-logs/");
  return (
    <>
      <Notice>{list.error}</Notice>
      <Table rows={list.rows} loading={list.loading} empty="No audit events yet." pager={<Pager {...list} count={list.count} />}
        columns={[{ label: "When", render: (r) => when(r.created_at) }, { label: "User", key: "actor" }, { label: "Action", key: "action" }, { label: "Record", key: "target" }]} />
    </>
  );
}

function SignIns() {
  const list = useList("/security-events/");
  return (
    <>
      <Notice>{list.error}</Notice>
      <Table rows={list.rows} loading={list.loading} empty="No sign-in events yet." pager={<Pager {...list} count={list.count} />}
        columns={[{ label: "When", render: (r) => when(r.created_at) }, { label: "Username", key: "username" },
          { label: "Result", render: (r) => <Pill tone={r.event === "login_success" ? "ok" : "danger"}>{r.event === "login_success" ? "signed in" : "failed"}</Pill> },
          { label: "IP address", render: (r) => r.ip_address || "–" }]} />
    </>
  );
}

function Health({ notify }) {
  const health = useData("/health/");
  const facility = useData("/facility/");
  const [edit, setEdit] = useState(false);
  const h = health.data;
  return (
    <>
      <Notice>{health.error?.status === 503 ? "The database is not responding." : health.error?.message}</Notice>
      <section className="kpis">
        <Kpi label="System status" value={h?.status} tone={h && h.status !== "ok" ? "danger" : ""} />
        <Kpi label="Active users" value={h?.active_users} />
        <Kpi label="Failed sign-ins (24 h)" value={h?.failed_logins_24h} tone={h?.failed_logins_24h ? "warn" : ""} />
        <Kpi label="Audit events (24 h)" value={h?.audit_events_24h} />
      </section>
      <h2 className="section-title">Facility profile</h2>
      <section className="panel"><div className="panel-body">
        {facility.data && <dl className="detail-grid"><dt>Name</dt><dd>{facility.data.name}</dd><dt>Type</dt><dd>{facility.data.kind}</dd><dt>Surveillance area</dt><dd>{facility.data.area || "Not set"}</dd></dl>}
        <div style={{ marginTop: 16 }}><button className="btn" onClick={() => setEdit(true)}>Change area</button></div>
      </div></section>
      {edit && <FormModal title="Surveillance area" initial={facility.data} fields={[{ name: "area", label: "Area or district", hint: "Disease reports from this facility are grouped under this name." }]}
        onClose={(c) => { setEdit(false); if (c) { facility.reload(); notify("Area saved."); } }} onSubmit={(b) => api.patch("/facility/", b)} />}
    </>
  );
}

export default function Admin() {
  const { user } = useAuth();
  const admin = can.manageUsers(user);
  const tabs = [...(admin ? [["users", "Users"]] : []), ["audit", "Audit log"], ["signins", "Sign-in activity"], ...(admin ? [["health", "System and facility"]] : [])];
  const [tab, setTab] = useState(tabs[0][0]);
  const [message, setMessage] = useState("");
  const notify = (m) => { setMessage(m); setTimeout(() => setMessage(""), 5000); };
  return (
    <>
      <PageHead title="Administration">{admin ? "Users, audit trail and system status for your facility." : "Read-only access to your facility's audit trail."}</PageHead>
      <Notice tone="success" onClose={() => setMessage("")}>{message}</Notice>
      <Tabs value={tab} onChange={setTab} tabs={tabs} />
      {tab === "users" && <Users notify={notify} />}
      {tab === "audit" && <Audit />}
      {tab === "signins" && <SignIns />}
      {tab === "health" && <Health notify={notify} />}
    </>
  );
}
