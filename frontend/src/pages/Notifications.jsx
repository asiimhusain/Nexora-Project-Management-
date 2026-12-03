import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Loading, Notice } from "../components/Feedback.jsx";
import { errorMessage } from "../services/api.js";
import {
  getNotifications,
  markAllNotificationsRead,
  markNotificationRead,
} from "../services/collaboration.js";

export default function Notifications() {
  const [data, setData] = useState({ items: [], unread_count: 0 });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setError("");
    try {
      const { data: response } = await getNotifications({ limit: 50 });
      setData(response);
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const markRead = async (id) => {
    setSaving(true);
    setError("");
    try {
      await markNotificationRead(id);
      window.dispatchEvent(new Event("nexora:notifications-updated"));
      await load();
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setSaving(false);
    }
  };

  const markAllRead = async () => {
    setSaving(true);
    setError("");
    try {
      await markAllNotificationsRead();
      window.dispatchEvent(new Event("nexora:notifications-updated"));
      await load();
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setSaving(false);
    }
  };

  return (
    <section>
      <div className="page-heading">
        <div><div className="eyebrow">TEAM UPDATES</div><h1>Notifications</h1><p>Stay up to date with activity in the projects you belong to.</p></div>
        <button className="button button-quiet" disabled={!data.unread_count || saving} onClick={markAllRead}>Mark all as read</button>
      </div>
      <Notice>{error}</Notice>
      <section className="panel notification-panel">
        {loading ? <Loading label="Loading notifications..." /> : data.items.length ? data.items.map((item) => {
          const activity = item.activity;
          return (
            <article className={`notification-row ${item.read_at ? "is-read" : "is-unread"}`} key={item.id}>
              <span className="notification-avatar">{activity.actor?.name?.slice(0, 1).toUpperCase() || "N"}</span>
              <div className="notification-copy">
                <strong>{activity.actor?.name || "A teammate"} <span>{activity.summary}</span></strong>
                <small>{new Date(activity.created_at).toLocaleString()}</small>
              </div>
              <Link className="notification-open" to={activity.task_id ? `/tasks/${activity.task_id}` : `/projects/${activity.project_id}`}>Open <span>↗</span></Link>
              {!item.read_at && <button className="mark-read-button" disabled={saving} onClick={() => markRead(item.id)}>Mark read</button>}
              {!item.read_at && <span className="unread-dot" aria-label="Unread" />}
            </article>
          );
        }) : <div className="empty-state"><div className="empty-mark">◉</div><h3>You’re all caught up</h3><p>New project and task updates will appear here.</p></div>}
      </section>
    </section>
  );
}
