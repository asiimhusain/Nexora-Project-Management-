import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { EmptyState, Loading, Notice } from "../components/Feedback.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { errorMessage } from "../services/api.js";
import { addMember, deleteProject, getProject, removeMember, updateProject } from "../services/projects.js";
import { createTask, getTasks, updateTask } from "../services/tasks.js";

const statuses = ["Todo", "In Progress", "Completed"];

export default function ProjectDetails() {
  const { projectId } = useParams();
  const { user } = useAuth();
  const navigate = useNavigate();
  const [project, setProject] = useState(null);
  const [page, setPage] = useState({ items: [], total: 0, pages: 0 });
  const [filters, setFilters] = useState({ search: "", status: "", priority: "" });
  const [searchInput, setSearchInput] = useState("");
  const [taskForm, setTaskForm] = useState({ title: "", description: "", priority: "Medium", assignee_id: "", due_date: "" });
  const [memberEmail, setMemberEmail] = useState("");
  const [editingProject, setEditingProject] = useState(false);
  const [projectForm, setProjectForm] = useState({ name: "", description: "", status: "Active" });
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(true);
  const [taskPage, setTaskPage] = useState(1);
  const isOwner = project?.owner_id === user?.id;

  const load = useCallback(async () => {
    const [projectResponse, taskResponse] = await Promise.all([
      getProject(projectId),
      getTasks({ project_id: projectId, search: filters.search || undefined, status: filters.status || undefined, priority: filters.priority || undefined, page: taskPage, page_size: 30 }),
    ]);
    setProject(projectResponse.data);
    setPage(taskResponse.data);
  }, [projectId, filters, taskPage]);

  useEffect(() => {
    load().catch((requestError) => setError(errorMessage(requestError))).finally(() => setLoading(false));
  }, [load]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setTaskPage(1);
      setFilters((current) =>
        current.search === searchInput ? current : { ...current, search: searchInput },
      );
    }, 300);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  const board = useMemo(
    () => Object.fromEntries(statuses.map((status) => [status, page.items.filter((task) => task.status === status)])),
    [page.items],
  );

  const submitTask = async (event) => {
    event.preventDefault();
    setError("");
    try {
      await createTask({
        project_id: Number(projectId),
        title: taskForm.title,
        description: taskForm.description,
        priority: taskForm.priority,
        assignee_id: taskForm.assignee_id ? Number(taskForm.assignee_id) : null,
        due_date: taskForm.due_date || null,
      });
      setTaskForm({ title: "", description: "", priority: "Medium", assignee_id: "", due_date: "" });
      setNotice("Task created successfully.");
      await load();
    } catch (requestError) {
      setError(errorMessage(requestError));
    }
  };

  const changeStatus = async (task, status) => {
    setError("");
    try {
      await updateTask(task.id, { status });
      await load();
    } catch (requestError) {
      setError(errorMessage(requestError));
    }
  };

  const invite = async (event) => {
    event.preventDefault();
    setError("");
    try {
      await addMember(projectId, memberEmail);
      setMemberEmail("");
      setNotice("Project member added.");
      await load();
    } catch (requestError) {
      setError(errorMessage(requestError));
    }
  };

  const remove = async (member) => {
    if (!window.confirm(`Remove ${member.name} from this project?`)) return;
    setError("");
    try {
      await removeMember(projectId, member.id);
      setNotice("Project member removed.");
      await load();
    } catch (requestError) {
      setError(errorMessage(requestError));
    }
  };

  const startEditingProject = () => {
    setProjectForm({ name: project.name, description: project.description, status: project.status });
    setEditingProject(true);
  };

  const saveProject = async (event) => {
    event.preventDefault();
    setError("");
    try {
      await updateProject(projectId, projectForm);
      setEditingProject(false);
      setNotice("Project details updated.");
      await load();
    } catch (requestError) {
      setError(errorMessage(requestError));
    }
  };

  const removeProject = async () => {
    if (!window.confirm(`Delete "${project.name}" and all its tasks? This cannot be undone.`)) return;
    try {
      await deleteProject(projectId);
      navigate("/projects", { replace: true });
    } catch (requestError) {
      setError(errorMessage(requestError));
    }
  };

  if (loading) return <Loading label="Loading project..." />;
  if (!project) return <section><Notice>{error || "Project could not be found."}</Notice><Link to="/projects">← Back to projects</Link></section>;

  return (
    <section>
      <div className="breadcrumbs"><Link to="/projects">Projects</Link><span>/</span><span>{project.name}</span></div>
      <div className="page-heading project-title-heading">
        <div><div className="eyebrow">PROJECT OVERVIEW</div><h1>{project.name}</h1><p>{project.description || "A shared space for the team’s work."}</p></div>
        <div className="heading-actions">
          <span className={`status-pill ${project.status.toLowerCase()}`}>{project.status}</span>
          {isOwner && <><button className="button button-quiet" onClick={startEditingProject}>Edit project</button><button className="button button-danger-quiet" onClick={removeProject}>Delete</button></>}
        </div>
      </div>
      <Notice>{error}</Notice><Notice kind="success">{notice}</Notice>
      {editingProject && <form className="panel project-edit-form" onSubmit={saveProject}>
        <label>Project name<input required minLength={2} maxLength={120} value={projectForm.name} onChange={(e) => setProjectForm({ ...projectForm, name: e.target.value })} /></label>
        <label>Description<textarea rows="3" maxLength={3000} value={projectForm.description} onChange={(e) => setProjectForm({ ...projectForm, description: e.target.value })} /></label>
        <label>Status<select value={projectForm.status} onChange={(e) => setProjectForm({ ...projectForm, status: e.target.value })}><option>Active</option><option>Archived</option></select></label>
        <div className="heading-actions"><button className="button button-primary">Save project</button><button type="button" className="button button-quiet" onClick={() => setEditingProject(false)}>Cancel</button></div>
      </form>}

      <div className="project-details-grid">
        <div className="board-main">
          <section className="panel create-task-panel">
            <div className="panel-heading"><div><h2>Add a task</h2><p>Capture the next step for your team.</p></div></div>
            <form className="task-create-form" onSubmit={submitTask}>
              <label className="task-title-input">Task title<input required maxLength={200} placeholder="What needs to get done?" value={taskForm.title} onChange={(e) => setTaskForm({ ...taskForm, title: e.target.value })} /></label>
              <label>Description<textarea rows="2" maxLength={10000} placeholder="Add helpful context..." value={taskForm.description} onChange={(e) => setTaskForm({ ...taskForm, description: e.target.value })} /></label>
              <div className="form-row">
                <label>Priority<select value={taskForm.priority} onChange={(e) => setTaskForm({ ...taskForm, priority: e.target.value })}><option>Low</option><option>Medium</option><option>High</option></select></label>
                <label>Assignee<select value={taskForm.assignee_id} onChange={(e) => setTaskForm({ ...taskForm, assignee_id: e.target.value })}><option value="">Unassigned</option>{project.members.map((member) => <option value={member.id} key={member.id}>{member.name}</option>)}</select></label>
                <label>Due date<input type="date" value={taskForm.due_date} onChange={(e) => setTaskForm({ ...taskForm, due_date: e.target.value })} /></label>
                <button className="button button-primary create-task-button">Add task <span>+</span></button>
              </div>
            </form>
          </section>

          <div className="board-toolbar">
            <div><h2>Task board</h2><span className="board-count">{page.total} tasks</span></div>
            <div className="board-filters">
              <input aria-label="Search tasks" placeholder="Search tasks..." value={searchInput} onChange={(e) => setSearchInput(e.target.value)} />
              <select aria-label="Filter by status" value={filters.status} onChange={(e) => { setTaskPage(1); setFilters({ ...filters, status: e.target.value }); }}><option value="">All statuses</option>{statuses.map((status) => <option key={status}>{status}</option>)}</select>
              <select aria-label="Filter by priority" value={filters.priority} onChange={(e) => { setTaskPage(1); setFilters({ ...filters, priority: e.target.value }); }}><option value="">All priorities</option><option>Low</option><option>Medium</option><option>High</option></select>
            </div>
          </div>

          <div className="kanban-board">
            {statuses.map((status) => <section className="kanban-column" key={status}>
              <header className={`column-heading ${status.toLowerCase().replace(" ", "-")}`}><span className="column-dot" /><strong>{status}</strong><span className="column-total">{board[status].length}</span></header>
              <div className="column-cards">
                {board[status].length ? board[status].map((task) => <article className="task-card" key={task.id}>
                  <div className="task-card-top"><span className={`priority-label ${task.priority.toLowerCase()}`}>{task.priority}</span><Link to={`/tasks/${task.id}`} aria-label={`View ${task.title}`}>↗</Link></div>
                  <Link className="task-card-title" to={`/tasks/${task.id}`}>{task.title}</Link>
                  {task.description && <p>{task.description}</p>}
                  <div className="task-card-meta">
                    <span className="assignee-chip">{task.assignee ? <><span className="avatar tiny">{task.assignee.name.slice(0, 1).toUpperCase()}</span>{task.assignee.name}</> : "Unassigned"}</span>
                    {task.due_date && <span className="due-date">{new Date(`${task.due_date}T00:00:00`).toLocaleDateString(undefined, { month: "short", day: "numeric" })}</span>}
                  </div>
                  {(task.creator_id === user?.id || task.assignee_id === user?.id) && <label className="status-control">Move to<select value={task.status} onChange={(e) => changeStatus(task, e.target.value)}>{statuses.map((option) => <option key={option}>{option}</option>)}</select></label>}
                </article>) : <div className="column-empty">No tasks here yet</div>}
              </div>
            </section>)}
          </div>
          {page.pages > 1 && <div className="pagination"><span>Page {page.page} of {page.pages}</span><div><button disabled={taskPage <= 1} onClick={() => setTaskPage((value) => value - 1)}>← Previous</button><button disabled={taskPage >= page.pages} onClick={() => setTaskPage((value) => value + 1)}>Next →</button></div></div>}
        </div>

        <aside className="project-sidebar">
          <section className="panel project-info-panel">
            <div className="panel-heading"><div><h2>People</h2><p>{project.members.length} project members</p></div></div>
            <div className="people-list">{project.members.map((member) => <div className="person-row" key={member.id}>
              <span className="avatar">{member.name.slice(0, 1).toUpperCase()}</span><span className="person-meta"><strong>{member.name}</strong><small>{member.email}{member.id === project.owner_id ? " · Owner" : ""}</small></span>
              {isOwner && member.id !== project.owner_id && <button className="icon-button" title={`Remove ${member.name}`} onClick={() => remove(member)}>×</button>}
            </div>)}</div>
            {isOwner && <form className="invite-form" onSubmit={invite}><label htmlFor="member-email">Invite by email</label><div><input id="member-email" type="email" required placeholder="teammate@example.com" value={memberEmail} onChange={(e) => setMemberEmail(e.target.value)} /><button className="button button-primary" aria-label="Add member">+</button></div></form>}
          </section>
          <section className="panel project-info-panel project-about">
            <div className="panel-heading"><div><h2>About</h2><p>Project details</p></div></div>
            <dl><dt>Created</dt><dd>{new Date(project.created_at).toLocaleDateString()}</dd><dt>Project owner</dt><dd>{project.owner.name}</dd><dt>Tasks in view</dt><dd>{page.total}</dd></dl>
          </section>
        </aside>
      </div>
    </section>
  );
}
