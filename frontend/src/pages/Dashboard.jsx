import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { EmptyState, Loading, Notice } from "../components/Feedback.jsx";
import { errorMessage } from "../services/api.js";
import { getDashboard } from "../services/dashboard.js";

const metrics = [
  ["total_projects", "Total projects", "◫", "violet"],
  ["active_projects", "Active projects", "↗", "blue"],
  ["total_tasks", "Total tasks", "▤", "amber"],
  ["completed_tasks", "Completed tasks", "✓", "green"],
  ["pending_tasks", "Pending tasks", "◷", "rose"],
];

export default function Dashboard() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getDashboard()
      .then((response) => setData(response.data))
      .catch((requestError) => setError(errorMessage(requestError)))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <Loading label="Loading your workspace..." />;
  return (
    <section>
      <div className="page-heading">
        <div><div className="eyebrow">YOUR WORKSPACE</div><h1>Good work starts here.</h1><p>Here’s what’s happening across your projects.</p></div>
        <Link className="button button-primary" to="/projects">Explore projects <span>→</span></Link>
      </div>
      <Notice>{error}</Notice>
      {data && <>
        <div className="metrics-grid">
          {metrics.map(([key, label, icon, color]) => (
            <article className="metric-card" key={key}>
              <div className={`metric-icon ${color}`}>{icon}</div>
              <div className="metric-value">{data[key]}</div>
              <div className="metric-label">{label}</div>
            </article>
          ))}
        </div>
        <div className="dashboard-grid">
          <section className="panel">
            <div className="panel-heading"><div><h2>Recent projects</h2><p>Your latest project activity</p></div><Link to="/projects">View all <span>→</span></Link></div>
            {data.recent_projects.length ? <div className="recent-list">
              {data.recent_projects.map((project) => <Link className="recent-row" to={`/projects/${project.id}`} key={project.id}>
                <span className="project-symbol">{project.name.slice(0, 1).toUpperCase()}</span>
                <span className="recent-main"><strong>{project.name}</strong><small>{project.members.length} members · {project.status}</small></span>
                <span className={`status-pill ${project.status.toLowerCase()}`}>{project.status}</span><span className="row-arrow">→</span>
              </Link>)}
            </div> : <EmptyState title="No projects yet">Create a project to give your team a home for its work.</EmptyState>}
          </section>
          <section className="panel">
            <div className="panel-heading"><div><h2>Recent tasks</h2><p>Keep an eye on what’s next</p></div><Link to="/projects">Browse <span>→</span></Link></div>
            {data.recent_tasks.length ? <div className="recent-list">
              {data.recent_tasks.map((task) => <Link className="task-recent-row" to={`/tasks/${task.id}`} key={task.id}>
                <span className={`priority-mark ${task.priority.toLowerCase()}`} />
                <span className="recent-main"><strong>{task.title}</strong><small>{task.assignee?.name || "Unassigned"} · {task.status}</small></span>
                <span className="row-arrow">→</span>
              </Link>)}
            </div> : <EmptyState title="A clear runway">Tasks from your projects will appear here.</EmptyState>}
          </section>
        </div>
      </>}
    </section>
  );
}
