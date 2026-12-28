import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { api } from "../api";
import { can } from "../access";
import { useAuth } from "../auth";

const ROLE_LABELS = {
  admin: "System Administrator", facility_manager: "Facility Manager",
  inventory_officer: "Inventory Officer", safety_officer: "Drug Safety Officer",
  surveillance_officer: "Surveillance Officer", clinician: "Clinician",
  lab_personnel: "Laboratory Personnel", auditor: "Auditor",
};

// Menu entries are added here as each module's screens are built.
function menuFor(user) {
  return [
    { to: "/", label: "Dashboard", show: true, end: true },
    { to: "/inventory", label: "Inventory", show: can.inventory(user) },
    { to: "/safety", label: "Drug safety", show: can.recalls(user) },
    { to: "/patients", label: "Patients and lab", show: can.patients(user) || can.billing(user) },
    { to: "/surveillance", label: "Disease surveillance", show: can.surveillance(user) },
    { to: "/admin", label: "Administration", show: can.administration(user) },
    { to: "/notifications", label: "Notifications", show: true, badge: true },
  ].filter((item) => item.show);
}

export default function Layout() {
  const { user, logout } = useAuth();
  const [open, setOpen] = useState(false);
  const [unread, setUnread] = useState(0);
  const location = useLocation();

  useEffect(() => setOpen(false), [location.pathname]);

  useEffect(() => {
    let alive = true;
    const load = () =>
      api.get("/notifications/").then((d) => alive && setUnread(d.results.filter((n) => !n.is_read).length)).catch(() => {});
    load();
    const timer = setInterval(load, 60000);
    return () => { alive = false; clearInterval(timer); };
  }, [location.pathname]);

  return (
    <div className="app">
      <header className="topbar">
        <button className="btn" aria-label="Open menu" aria-expanded={open} onClick={() => setOpen(true)}>☰</button>
        <span className="brand">Health<span>Connect</span></span>
      </header>
      <aside className={`sidebar ${open ? "open" : ""}`}>
        <div className="brand">Health<span>Connect</span></div>
        <nav className="nav" aria-label="Main">
          {menuFor(user).map((item) => (
            <NavLink key={item.to} to={item.to} end={item.end}>
              {item.label}
              {item.badge && unread > 0 && <span className="badge" aria-label={`${unread} unread`}>{unread > 9 ? "9+" : unread}</span>}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-footer">
          <div className="who">
            <strong>{user.facility}</strong>
            <span className="muted">{user.username} · {ROLE_LABELS[user.role] || user.role}</span>
          </div>
          <button className="btn" onClick={logout}>Sign out</button>
          {open && <button className="btn" onClick={() => setOpen(false)}>Close menu</button>}
        </div>
      </aside>
      <div className="content">
        <main className="page"><Outlet /></main>
      </div>
    </div>
  );
}
