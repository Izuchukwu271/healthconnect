import { Link } from "react-router-dom";
import { can, isAuthority } from "../access";
import { useAuth } from "../auth";
import { Kpi, PageHead } from "../components/ui";
import { useData } from "../useData";

const OPEN_LAB = ["requested", "specimen_received", "specimen_rejected", "resulted"];

export default function Dashboard() {
  const { user } = useAuth();
  const authority = isAuthority(user);
  const alerts = useData("/inventory/alerts/", can.inventory(user));
  const actions = useData("/safety/actions/", !authority);
  const recalls = useData("/safety/recalls/", authority);
  const patients = useData("/patients/summary/", can.summaryPatients(user) && !authority);
  const surveillance = useData("/surveillance/summary/", authority && can.surveillance(user));
  const notes = useData("/notifications/");

  const kpis = [];
  if (can.inventory(user)) {
    kpis.push({ label: "Batches expiring or expired", value: alerts.data?.expiry.length, tone: alerts.data?.expiry.length ? "warn" : "" });
    kpis.push({ label: "Medicines low on stock", value: alerts.data?.low_stock.length, tone: alerts.data?.low_stock.length ? "warn" : "" });
  }
  if (!authority) {
    const waiting = actions.data?.results.filter((a) => a.status !== "completed").length;
    kpis.push({ label: "Recalls needing action", value: waiting, tone: waiting ? "danger" : "" });
  } else {
    kpis.push({ label: "Active recalls", value: recalls.data?.results.filter((r) => r.status === "active").length });
  }
  if (patients.data) {
    kpis.push({ label: "Patients registered", value: patients.data.patients });
    const open = Object.entries(patients.data.requests_by_status).filter(([s]) => OPEN_LAB.includes(s)).reduce((n, [, c]) => n + c, 0);
    kpis.push({ label: "Lab requests in progress", value: open });
  }
  if (surveillance.data?.open_alerts !== undefined) {
    kpis.push({ label: "Open disease signals", value: surveillance.data.open_alerts, tone: surveillance.data.open_alerts ? "danger" : "" });
    kpis.push({ label: "Reports awaiting review", value: surveillance.data.pending_reports });
  }

  return (
    <>
      <PageHead title="Dashboard">A quick view of {user.facility}. Open a module from the menu to take action.</PageHead>

      <section className="kpis" aria-label="Key figures">
        {kpis.slice(0, 5).map((k) => <Kpi key={k.label} {...k} />)}
      </section>

      <section className="panel" aria-labelledby="recent">
        <div className="panel-head">
          <h2 id="recent">Recent notifications</h2>
          <Link to="/notifications">View all notifications</Link>
        </div>
        {notes.loading ? (
          <p className="empty">Loading…</p>
        ) : notes.data?.results.length ? (
          <ul className="list">
            {notes.data.results.slice(0, 5).map((n) => (
              <li key={n.id}>
                <span style={{ fontWeight: n.is_read ? 400 : 600 }}>{n.message}</span>
                <span className="muted">{new Date(n.created_at).toLocaleDateString()}</span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="empty">No notifications yet. Alerts, recalls and lab results will appear here.</p>
        )}
      </section>
    </>
  );
}
