import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { EmptyState, Loading, Notice } from "../components/Feedback.jsx";
import { errorMessage } from "../services/api.js";
import { createProject, getProjects } from "../services/projects.js";

const initials = (name = "") => name.trim().slice(0, 1).toUpperCase() || "?";

export default function Projects() {
  const [projects, setProjects] = useState([]);
  const [form, setForm] = useState({ name: "", description: "" });
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("Active");
  const [sortBy, setSortBy] = useState("updated");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const refresh = useCallback(async () => {
    const { data } = await getProjects();
    setProjects(data);
  }, []);

  useEffect(() => {
    let active = true;
    refresh().catch((requestError) => { if (active) setError(errorMessage(requestError)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [refresh]);

  const visibleProjects = useMemo(() => {
    const normalizedQuery = query.trim().toLowerCase();
    return projects
      .filter((project) => statusFilter === "All" || project.status === statusFilter)
      .filter((project) => !normalizedQuery || `${project.name} ${project.description}`.toLowerCase().includes(normalizedQuery))
      .sort((a, b) => sortBy === "name" ? a.name.localeCompare(b.name) : new Date(b.updated_at) - new Date(a.updated_at));
  }, [projects, query, sortBy, statusFilter]);

  const submit = async (event) => {
    event.preventDefault();
    setError("");
    setNotice("");
    setSaving(true);
    try {
      await createProject(form);
      setForm({ name: "", description: "" });
      setNotice("Project created. Your workspace is ready.");
      await refresh();
      window.dispatchEvent(new Event("nexora:projects-updated"));
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <Loading label="Loading projects..." />;
  return (
    <section>
      <div className="page-heading">
        <div><div className="eyebrow">WORKSPACES</div><h1>Projects</h1><p>Bring plans, people, and progress together in one shared space.</p></div>
        <span className="heading-count">{projects.length} {projects.length === 1 ? "project" : "projects"}</span>
      </div>
      <Notice>{error}</Notice><Notice kind="success">{notice}</Notice>
      <div className="projects-toolbar panel">
        <label className="board-search"><span>⌕</span><input aria-label="Search projects" placeholder="Search projects..." value={query} onChange={(event) => setQuery(event.target.value)} /></label>
        <div className="filter-chips">
          <label><span>Project status</span><select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}><option>Active</option><option>Archived</option><option>All</option></select></label>
          <label><span>Sort by</span><select value={sortBy} onChange={(event) => setSortBy(event.target.value)}><option value="updated">Recently updated</option><option value="name">Name</option></select></label>
        </div>
      </div>
      <div className="projects-layout">
        <div className="project-grid">
          {visibleProjects.length ? visibleProjects.map((project, index) => (
            <article className="project-card" key={project.id}>
              <div className="project-card-top"><span className={`project-symbol project-color-${index % 5}`}>{initials(project.name)}</span><span className={`status-pill ${project.status.toLowerCase()}`}>{project.status}</span></div>
              <Link to={`/projects/${project.id}`} className="project-card-title">{project.name}</Link>
              <span className="project-key-label">{project.key} · {project.board_mode.toUpperCase()}</span>
              <p>{project.description || "A shared place to plan and deliver team work."}</p>
              <div className="project-card-progress"><div><span>Progress</span><strong>{project.completion_percent}%</strong></div><div className="progress-track"><span style={{ width: `${project.completion_percent}%` }} /></div></div>
              <div className="project-card-footer">
                <span className="member-stack">{project.members.slice(0, 4).map((member) => <span className="avatar tiny" title={member.name} key={member.id}>{initials(member.name)}</span>)}{project.members.length > 4 && <span className="avatar tiny more">+{project.members.length - 4}</span>}</span>
                <span>{project.task_count} tasks · {project.members.length} teammates</span><span className="card-arrow">↗</span>
              </div>
            </article>
          )) : <div className="panel projects-empty"><EmptyState title={query || statusFilter !== "Active" ? "No matching projects" : "Your first project starts here"}>{query || statusFilter !== "Active" ? "Adjust your search or project status filter." : "Create a shared workspace and bring your team together."}</EmptyState></div>}
        </div>
        <aside className="create-panel">
          <div className="create-panel-icon">＋</div>
          <div className="eyebrow">NEW WORKSPACE</div>
          <h2>Create a project</h2>
          <p>Set up a focused space for a goal, launch, or ongoing initiative.</p>
          <form className="form-stack compact" onSubmit={submit}>
            <label>Project name<input required minLength={2} maxLength={120} placeholder="e.g. Website refresh" value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} /></label>
            <label>Description <span className="optional">Optional</span><textarea rows="3" maxLength={3000} placeholder="What are you building together?" value={form.description} onChange={(event) => setForm({ ...form, description: event.target.value })} /></label>
            <button className="button button-primary button-full" disabled={saving}>{saving ? "Creating..." : "Create project"} <span>→</span></button>
          </form>
          <div className="create-tip"><span>✓</span> You’ll become the project owner and first member.</div>
        </aside>
      </div>
    </section>
  );
}
