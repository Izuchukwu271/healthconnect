import { useEffect, useState } from "react";
import { api } from "../api";
import { PageHead } from "../components/ui";

export default function Notifications() {
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [unreadOnly, setUnreadOnly] = useState(false);

  useEffect(() => {
    let alive = true;
    api.get(`/notifications/?page=${page}`)
      .then((d) => alive && (setData(d), setError("")))
      .catch(() => alive && setError("Couldn't load notifications. Refresh the page to try again."));
    return () => { alive = false; };
  }, [page]);

  const markRead = async (id) => {
    try {
      await api.post(`/notifications/${id}/read/`);
      setData((d) => ({ ...d, results: d.results.map((n) => (n.id === id ? { ...n, is_read: true } : n)) }));
    } catch {
      setError("Couldn't mark that notification as read. Try again.");
    }
  };

  const rows = (data?.results || []).filter((n) => !unreadOnly || !n.is_read);

  return (
    <>
      <PageHead title="Notifications">Messages from the modules you work in, newest first.</PageHead>
      <div className="tabs" role="group" aria-label="Filter">
        <button className="tab" aria-pressed={!unreadOnly} onClick={() => setUnreadOnly(false)}>All</button>
        <button className="tab" aria-pressed={unreadOnly} onClick={() => setUnreadOnly(true)}>Unread</button>
      </div>
      {error && <div className="alert error" role="alert">{error}</div>}
      <section className="panel" aria-label="Notifications">
        {!data ? (
          <p className="empty">Loading…</p>
        ) : rows.length === 0 ? (
          <p className="empty">{unreadOnly ? "You're all caught up." : "No notifications yet."}</p>
        ) : (
          rows.map((n) => (
            <div key={n.id} className={`inbox-row ${n.is_read ? "" : "unread"}`}>
              <div className="inbox-main">
                {n.message}
                <div className="inbox-time">{new Date(n.created_at).toLocaleString()}</div>
              </div>
              {!n.is_read && <button className="btn" onClick={() => markRead(n.id)}>Mark as read</button>}
            </div>
          ))
        )}
        <div className="pager">
          <button className="btn" disabled={!data?.previous} onClick={() => setPage(page - 1)}>Previous page</button>
          <span className="muted">Page {page}</span>
          <button className="btn" disabled={!data?.next} onClick={() => setPage(page + 1)}>Next page</button>
        </div>
      </section>
    </>
  );
}
