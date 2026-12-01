import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { EmptyState, Loading, Notice } from "../components/Feedback.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { errorMessage } from "../services/api.js";
import { createProject, getProjects } from "../services/projects.js";

export default function Projects() {
  const { user } = useAuth();
  const [projects, setProjects] = useState([]);
  const [form, setForm] = useState({ name: "", description: "" });
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const refresh = () => getProjects().then(({ data }) => setProjects(data));
  useEffect(() => {
    refresh().catch((requestError) => setError(errorMessage(requestError))).finally(() => setLoading(false));
  }, []);

  const submit = async (event) => {
    event.preventDefault();
    setError("");
    setNotice("");
    setSaving(true);
    try {
      await createProject(form);
      setForm({ name: "", description: "" });
      setNotice("Project created successfully.");
      await refresh();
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
        <div><div className="eyebrow">WORKSPACE</div><h1>Projects</h1><p>Plan the work, bring your team together, and keep moving forward.</p></div>
        <span className="heading-count">{projects.length} {projects.length === 1 ? "project" : "projects"}</span>
      </div>
      <Notice>{error}</Notice><Notice kind="success">{notice}</Notice>
      <div className="projects-layout">
        <div className="project-grid">
          {projects.length ? projects.map((project, index) => (
            <article className="project-card" key={project.id}>
              <div className="project-card-top">
                <span className={`project-symbol project-color-${index % 5}`}>{project.name.slice(0, 1).toUpperCase()}</span>
                <span className={`status-pill ${project.status.toLowerCase()}`}>{project.status}</span>
              </div>
              <Link to={`/projects/${project.id}`} className="project-card-title">{project.name}</Link>
              <p>{project.description || "A shared space for the team’s work."}</p>
              <div className="project-card-footer">
                <span className="member-stack">
                  {project.members.slice(0, 4).map((member) => <span className="avatar tiny" title={member.name} key={member.id}>{member.name.slice(0, 1).toUpperCase()}</span>)}
                  {project.members.length > 4 && <span className="avatar tiny more">+{project.members.length - 4}</span>}
                </span>
                <span>{project.members.length} members</span>
                <span className="card-arrow">↗</span>
              </div>
            </article>
          )) : <EmptyState title="Your next big thing starts here">Create your first project and invite your collaborators.</EmptyState>}
        </div>
        <aside className="create-panel">
          <div className="create-panel-icon">✳</div>
          <h2>Start a project</h2>
          <p>Give your team a shared space to organize work and make progress visible.</p>
          <form className="form-stack compact" onSubmit={submit}>
            <label>Project name<input required minLength={2} maxLength={120} placeholder="e.g. Website refresh" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></label>
            <label>Description <span className="optional">Optional</span><textarea rows="3" maxLength={3000} placeholder="What are you building together?" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></label>
            <button className="button button-primary button-full" disabled={saving}>{saving ? "Creating..." : "Create project"} <span>→</span></button>
          </form>
          <div className="create-tip"><span>✦</span> You’ll be added as the project owner and first member.</div>
        </aside>
      </div>
    </section>
  );
}
