import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { EmptyState, Loading, Notice } from "../components/Feedback.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { errorMessage } from "../services/api.js";
import { getDashboard } from "../services/dashboard.js";

const metrics = [
  ["total_projects", "Projects", "▦", "violet"],
  ["active_projects", "Active projects", "↗", "blue"],
  ["total_tasks", "Tasks across projects", "☷", "amber"],
  ["completed_tasks", "Tasks completed", "✓", "green"],
  ["pending_tasks", "Pending tasks", "◷", "amber"],
];

const initials = (name = "") => name.trim().slice(0, 1).toUpperCase() || "?";

export default function Dashboard() {
  const { user } = useAuth();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    getDashboard()
      .then(({ data: response }) => { if (active) setData(response); })
      .catch((requestError) => { if (active) setError(errorMessage(requestError)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  if (loading) return <Loading label="Loading your workspace..." />;
  return (
    <section className="dashboard-page">
      <div className="dashboard-welcome">
        <div><div className="eyebrow">YOUR WORKSPACE</div><h1>Good morning, {user?.name?.split(" ")[0] || "there"}.</h1><p>Here’s the pulse of your projects and the work moving forward.</p></div>
        <div className="welcome-actions"><Link className="button button-quiet" to="/my-work">View my work</Link><Link className="button button-primary" to="/projects">Explore projects <span>→</span></Link></div>
      </div>
      <Notice>{error}</Notice>
      {data && <>
        <div className="metrics-grid">
          {metrics.map(([key, label, icon, color]) => <article className="metric-card" key={key}>
            <div className={`metric-icon ${color}`}>{icon}</div><div className="metric-label">{label}</div><div className="metric-value">{data[key]}</div>
          </article>)}
          <Link className="metric-card metric-notification" to="/notifications">
            <div className="metric-icon rose">◉</div><div className="metric-label">Unread updates</div><div className="metric-value">{data.unread_notifications}</div>
            <span className="metric-link">Open notifications →</span>
          </Link>
        </div>
        <div className="dashboard-grid">
          <section className="panel dashboard-panel">
            <div className="panel-heading"><div><div className="eyebrow">YOUR WORKSPACE</div><h2>Projects</h2><p>Spaces where your team gets work done.</p></div><Link to="/projects">All projects <span>→</span></Link></div>
            {data.recent_projects.length ? <div className="recent-list">
              {data.recent_projects.map((project, index) => <Link className="recent-row" to={`/projects/${project.id}`} key={project.id}>
                <span className={`project-symbol project-color-${index % 5}`}>{initials(project.name)}</span>
                <span className="recent-main"><strong>{project.name}</strong><small>{project.key} · {project.task_count} issues · {project.members.length} teammates</small><span className="mini-progress"><i style={{ width: `${project.completion_percent}%` }} /></span></span>
                <span className="project-percent">{project.completion_percent}%</span><span className="row-arrow">↗</span>
              </Link>)}
            </div> : <EmptyState title="Start with a project">Create a shared workspace for your next piece of work.</EmptyState>}
            <Link className="panel-footer-link" to="/projects">Browse all projects <span>→</span></Link>
          </section>
          <section className="panel dashboard-panel">
            <div className="panel-heading"><div><div className="eyebrow">LATEST ACTIVITY</div><h2>Team updates</h2><p>Recent changes across your projects.</p></div><Link to="/notifications">Notifications <span>→</span></Link></div>
            {data.recent_activity.length ? <div className="activity-list dashboard-activity">{data.recent_activity.map((event) => (
              <Link className="activity-row" to={event.task_id ? `/tasks/${event.task_id}` : `/projects/${event.project_id}`} key={event.id}>
                <span className="activity-avatar">{initials(event.actor?.name || "N")}</span>
                <span><p><strong>{event.actor?.name || "A teammate"}</strong> {event.summary}</p><small>{new Date(event.created_at).toLocaleString()}</small></span>
              </Link>
            ))}</div> : <EmptyState title="A fresh start">Project and task updates will appear here as your team collaborates.</EmptyState>}
          </section>
          <section className="panel dashboard-panel dashboard-tasks">
            <div className="panel-heading"><div><div className="eyebrow">RECENT WORK</div><h2>Recently updated tasks</h2><p>Pick up where your team left off.</p></div><Link to="/my-work">My work <span>→</span></Link></div>
            {data.recent_tasks.length ? <div className="recent-list">
              {data.recent_tasks.map((task) => <Link className="task-recent-row" to={`/tasks/${task.id}`} key={task.id}>
                <span className={`priority-mark ${task.priority.toLowerCase()}`} />
                <span className="recent-main"><strong>{task.title}</strong><small>{task.issue_key} · {task.assignee?.name || "Unassigned"} · {task.status}</small></span>
                <span className={`status-pill ${task.status.toLowerCase().replace(" ", "-")}`}>{task.status}</span><span className="row-arrow">↗</span>
              </Link>)}
            </div> : <EmptyState title="No tasks yet">Create a task inside one of your projects to get started.</EmptyState>}
          </section>
        </div>
      </>}
    </section>
  );
}
