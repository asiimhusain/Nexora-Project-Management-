import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { EmptyState, Loading, Notice } from "../components/Feedback.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { errorMessage } from "../services/api.js";
import { getProjectComponents } from "../services/agile.js";
import { getProjectActivity } from "../services/collaboration.js";
import {
  addMember,
  deleteProject,
  getProject,
  removeMember,
  updateProject,
} from "../services/projects.js";
import { createTask, getTasks, updateTask } from "../services/tasks.js";

const statuses = ["Todo", "In Progress", "Completed"];
const initials = (name = "") => name.trim().slice(0, 1).toUpperCase() || "?";
const formatDate = (value) => value
  ? new Date(`${value}T00:00:00`).toLocaleDateString(undefined, { month: "short", day: "numeric" })
  : "No date";

export default function ProjectDetails() {
  const { projectId } = useParams();
  const { user } = useAuth();
  const navigate = useNavigate();
  const [project, setProject] = useState(null);
  const [tasksPage, setTasksPage] = useState({ items: [], total: 0, pages: 0, page: 1, status_counts: {} });
  const [activity, setActivity] = useState([]);
  const [components, setComponents] = useState([]);
  const [filters, setFilters] = useState({ search: "", status: "", priority: "", sort_by: "updated_at" });
  const [pageNumber, setPageNumber] = useState(1);
  const [view, setView] = useState("board");
  const [taskForm, setTaskForm] = useState({ title: "", description: "", issue_type: "Task", priority: "Medium", assignee_id: "", due_date: "", labels: "", story_points: "", component_id: "", parent_task_id: "" });
  const [memberEmail, setMemberEmail] = useState("");
  const [editingProject, setEditingProject] = useState(false);
  const [projectForm, setProjectForm] = useState({ name: "", description: "", status: "Active" });
  const [showTaskForm, setShowTaskForm] = useState(false);
  const [draggedTaskId, setDraggedTaskId] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const isOwner = project?.owner_id === user?.id;

  const load = useCallback(async () => {
    setError("");
    const [projectResponse, taskResponse, activityResponse, componentResponse] = await Promise.all([
      getProject(projectId),
      getTasks({
        project_id: projectId,
        search: filters.search || undefined,
        status: filters.status || undefined,
        priority: filters.priority || undefined,
        sort_by: filters.sort_by,
        sort_order: filters.sort_by === "title" || filters.sort_by === "due_date" ? "asc" : "desc",
        page: pageNumber,
        page_size: 20,
      }),
      getProjectActivity(projectId, 12),
      getProjectComponents(projectId),
    ]);
    setProject(projectResponse.data);
    setTasksPage(taskResponse.data);
    setActivity(activityResponse.data);
    setComponents(componentResponse.data);
  }, [filters, pageNumber, projectId]);

  useEffect(() => {
    let active = true;
    load().catch((requestError) => {
      if (active) setError(errorMessage(requestError));
    }).finally(() => {
      if (active) setLoading(false);
    });
    return () => { active = false; };
  }, [load]);

  useEffect(() => {
    setPageNumber(1);
  }, [filters.search, filters.status, filters.priority, filters.sort_by]);

  const board = useMemo(() => Object.fromEntries(
    statuses.map((status) => [status, tasksPage.items.filter((task) => task.status === status)]),
  ), [tasksPage.items]);

  const runAction = async (action, message) => {
    setSaving(true);
    setError("");
    try {
      await action();
      await load();
      if (message) setNotice(message);
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setSaving(false);
    }
  };

  const submitTask = async (event) => {
    event.preventDefault();
    const labels = taskForm.labels.split(",").map((label) => label.trim()).filter(Boolean);
    await runAction(async () => {
      await createTask({
        project_id: Number(projectId),
        title: taskForm.title,
        description: taskForm.description,
        issue_type: taskForm.issue_type,
        priority: taskForm.priority,
        assignee_id: taskForm.assignee_id ? Number(taskForm.assignee_id) : null,
        due_date: taskForm.due_date || null,
        story_points: taskForm.story_points === "" ? null : Number(taskForm.story_points),
        component_id: taskForm.component_id ? Number(taskForm.component_id) : null,
        parent_task_id: taskForm.parent_task_id ? Number(taskForm.parent_task_id) : null,
        labels,
      });
      setTaskForm({ title: "", description: "", issue_type: "Task", priority: "Medium", assignee_id: "", due_date: "", labels: "", story_points: "", component_id: "", parent_task_id: "" });
      setShowTaskForm(false);
    }, "Task created.");
  };

  const changeStatus = async (task, status) => {
    if (task.status === status) return;
    await runAction(() => updateTask(task.id, { status }), `Moved task to ${status}.`);
  };

  const invite = async (event) => {
    event.preventDefault();
    await runAction(async () => {
      await addMember(projectId, memberEmail);
      setMemberEmail("");
    }, "Project member added.");
  };

  const remove = async (member) => {
    if (!window.confirm(`Remove ${member.name} from this project?`)) return;
    await runAction(() => removeMember(projectId, member.id), "Project member removed.");
  };

  const startEditingProject = () => {
    setProjectForm({ name: project.name, description: project.description, status: project.status });
    setEditingProject(true);
  };

  const saveProject = async (event) => {
    event.preventDefault();
    await runAction(async () => {
      await updateProject(projectId, projectForm);
      window.dispatchEvent(new Event("nexora:projects-updated"));
      setEditingProject(false);
    }, "Project details updated.");
  };

  const removeProject = async () => {
    if (!window.confirm(`Delete "${project.name}" and all its tasks? This cannot be undone.`)) return;
    setSaving(true);
    try {
      await deleteProject(projectId);
      navigate("/projects", { replace: true });
    } catch (requestError) {
      setError(errorMessage(requestError));
      setSaving(false);
    }
  };

  const dropTask = async (event, status) => {
    event.preventDefault();
    const task = tasksPage.items.find((item) => item.id === draggedTaskId);
    setDraggedTaskId(null);
    if (task) await changeStatus(task, status);
  };

  const canEditTask = (task) => task.creator_id === user?.id || task.assignee_id === user?.id;
  const taskTransitions = (task) => (project.workflow_transitions || [])
    .filter(([source]) => source === task.status)
    .map(([, target]) => target)
    .filter((target) => target !== "Completed" || (
      task.assignee_id && task.title?.trim() && task.description?.trim()
    ));

  if (loading) return <Loading label="Loading project workspace..." />;
  if (!project) return <section><Notice>{error || "Project could not be found."}</Notice><Link to="/projects">← Back to projects</Link></section>;

  return (
    <section className="project-workspace">
      <div className="breadcrumbs"><Link to="/projects">Projects</Link><span>/</span><span>{project.name}</span></div>
      <div className="project-page-heading">
        <div className="project-heading-identity">
          <span className="project-symbol project-symbol-large">{initials(project.name)}</span>
          <div><div className="eyebrow">{project.key} · PROJECT WORKSPACE</div><h1>{project.name}</h1><p>{project.description || "A shared place to plan and deliver team work."}</p></div>
        </div>
        <div className="heading-actions">
          <span className={`status-pill ${project.status.toLowerCase()}`}>{project.status}</span>
          {isOwner && <><button className="button button-quiet" onClick={startEditingProject}>Edit project</button><button className="button button-danger-quiet" disabled={saving} onClick={removeProject}>Delete</button></>}
        </div>
      </div>
      <Notice>{error}</Notice><Notice kind="success">{notice}</Notice>

      <section className="project-progress-panel panel">
        <div className="progress-summary"><span><strong>{project.completion_percent}%</strong> complete</span><span>{project.completed_task_count} of {project.task_count} tasks completed</span></div>
        <div className="progress-track"><span style={{ width: `${project.completion_percent}%` }} /></div>
        <div className="project-progress-stats"><span><i className="stat-dot todo-dot" />{tasksPage.status_counts?.Todo ?? 0} To do</span><span><i className="stat-dot progress-dot" />{tasksPage.status_counts?.["In Progress"] ?? 0} In progress</span><span><i className="stat-dot complete-dot" />{tasksPage.status_counts?.Completed ?? 0} Completed</span><span>{project.members.length} teammates</span></div>
      </section>

      {editingProject && <form className="panel project-edit-form" onSubmit={saveProject}>
        <label>Project name<input required minLength={2} maxLength={120} value={projectForm.name} onChange={(event) => setProjectForm({ ...projectForm, name: event.target.value })} /></label>
        <label>Description<textarea rows="2" maxLength={3000} value={projectForm.description} onChange={(event) => setProjectForm({ ...projectForm, description: event.target.value })} /></label>
        <label>Status<select value={projectForm.status} onChange={(event) => setProjectForm({ ...projectForm, status: event.target.value })}><option>Active</option><option>Archived</option></select></label>
        <div className="heading-actions"><button className="button button-primary" disabled={saving}>Save</button><button type="button" className="button button-quiet" onClick={() => setEditingProject(false)}>Cancel</button></div>
      </form>}

      <div className="project-content-grid">
        <div className="project-board-area">
          <div className="project-toolbar">
            <div className="project-view-navigation">
              <div className="view-switch" role="tablist" aria-label="Task view">
                <button role="tab" aria-selected={view === "board"} className={view === "board" ? "active" : ""} onClick={() => setView("board")}>▦ Board</button>
                <button role="tab" aria-selected={view === "list"} className={view === "list" ? "active" : ""} onClick={() => setView("list")}>☷ List</button>
              </div>
              <Link to={`/projects/${project.id}/agile/backlog`}>Backlog</Link>
              <Link to={`/projects/${project.id}/agile/active`}>Active sprint</Link>
              <Link to={`/projects/${project.id}/agile/reports`}>Reports</Link>
              {isOwner && <Link to={`/projects/${project.id}/agile/settings`}>Settings</Link>}
            </div>
            <div className="toolbar-actions">
              <label className="board-search"><span>⌕</span><input aria-label="Search tasks" placeholder="Find a task..." value={filters.search} onChange={(event) => setFilters({ ...filters, search: event.target.value })} /></label>
              <select aria-label="Filter by status" value={filters.status} onChange={(event) => setFilters({ ...filters, status: event.target.value })}><option value="">All statuses</option>{statuses.map((status) => <option key={status}>{status}</option>)}</select>
              <select aria-label="Filter by priority" value={filters.priority} onChange={(event) => setFilters({ ...filters, priority: event.target.value })}><option value="">All priorities</option><option>High</option><option>Medium</option><option>Low</option></select>
              <select aria-label="Sort tasks" value={filters.sort_by} onChange={(event) => setFilters({ ...filters, sort_by: event.target.value })}><option value="updated_at">Recently updated</option><option value="created_at">Recently created</option><option value="due_date">Due date</option><option value="priority">Priority</option><option value="title">Title</option></select>
              <button className="button button-primary" onClick={() => setShowTaskForm((visible) => !visible)}>＋ Create issue</button>
            </div>
          </div>

          {showTaskForm && <form className="panel task-create-panel" onSubmit={submitTask}>
            <div className="section-title-row"><div><div className="eyebrow">CREATE AN ISSUE</div><h2>New issue</h2></div><button type="button" className="icon-button" onClick={() => setShowTaskForm(false)} aria-label="Close task form">×</button></div>
            <div className="task-create-grid">
              <label className="task-create-summary">Summary<input autoFocus required maxLength={200} placeholder="What needs to be done?" value={taskForm.title} onChange={(event) => setTaskForm({ ...taskForm, title: event.target.value })} /></label>
              <label>Description<textarea rows="3" maxLength={10000} placeholder="Add context or acceptance criteria..." value={taskForm.description} onChange={(event) => setTaskForm({ ...taskForm, description: event.target.value })} /></label>
              <label>Issue type<select value={taskForm.issue_type} onChange={(event) => setTaskForm({ ...taskForm, issue_type: event.target.value, parent_task_id: "" })}><option>Task</option><option>Bug</option><option>Story</option><option>Epic</option><option>Sub-task</option></select></label>
              {taskForm.issue_type === "Sub-task" && <label>Parent issue<select required value={taskForm.parent_task_id} onChange={(event) => setTaskForm({ ...taskForm, parent_task_id: event.target.value })}><option value="">Select a parent issue</option>{tasksPage.items.filter((task) => task.issue_type !== "Sub-task").map((task) => <option value={task.id} key={task.id}>{task.issue_key} · {task.title}</option>)}</select></label>}
              <label>Priority<select value={taskForm.priority} onChange={(event) => setTaskForm({ ...taskForm, priority: event.target.value })}><option>Low</option><option>Medium</option><option>High</option></select></label>
              <label>Assignee<select value={taskForm.assignee_id} onChange={(event) => setTaskForm({ ...taskForm, assignee_id: event.target.value })}><option value="">Unassigned</option>{project.members.map((member) => <option value={member.id} key={member.id}>{member.name}</option>)}</select></label>
              <label>Due date<input type="date" value={taskForm.due_date} onChange={(event) => setTaskForm({ ...taskForm, due_date: event.target.value })} /></label>
              <label>Story points<input type="number" min="0" max="100" value={taskForm.story_points} onChange={(event) => setTaskForm({ ...taskForm, story_points: event.target.value })} /></label>
              <label>Component<select value={taskForm.component_id} onChange={(event) => setTaskForm({ ...taskForm, component_id: event.target.value })}><option value="">No component</option>{components.map((component) => <option value={component.id} key={component.id}>{component.name}</option>)}</select></label>
              <label>Labels<input maxLength={330} placeholder="design, launch, backend" value={taskForm.labels} onChange={(event) => setTaskForm({ ...taskForm, labels: event.target.value })} /></label>
            </div>
            <div className="task-form-footer"><span className="helper-text">Labels are comma-separated, up to 10 per issue.</span><button className="button button-primary" disabled={saving || !taskForm.title.trim()}>Create issue</button></div>
          </form>}

          <div className="board-statusline"><span>{tasksPage.total} tasks</span><span>Showing {tasksPage.items.length} on this page</span></div>
          {view === "board" ? (
            <div className="kanban-board">
              {statuses.map((status) => <section
                className={`kanban-column ${draggedTaskId ? "drop-ready" : ""}`}
                key={status}
                onDragOver={(event) => event.preventDefault()}
                onDrop={(event) => dropTask(event, status)}
              >
                <header className={`column-heading ${status.toLowerCase().replace(" ", "-")}`}><span className="column-dot" /><strong>{status}</strong><span className="column-total">{tasksPage.status_counts?.[status] ?? board[status].length}</span></header>
                <div className="column-cards">
                  {board[status].length ? board[status].map((task) => <article
                    className="task-card"
                    key={task.id}
                    draggable={canEditTask(task)}
                    onDragStart={(event) => {
                      setDraggedTaskId(task.id);
                      event.dataTransfer.effectAllowed = "move";
                      event.dataTransfer.setData("text/plain", String(task.id));
                    }}
                    onDragEnd={() => setDraggedTaskId(null)}
                  >
                    <div className="task-card-top"><span className="task-key">{task.issue_key}</span><span className={`priority-mark ${task.priority.toLowerCase()}`} title={`${task.priority} priority`} /></div>
                    <Link className="task-card-title" to={`/tasks/${task.id}`}>{task.title}</Link>
                    <span className={`issue-type-badge ${task.issue_type.toLowerCase()}`}>{task.issue_type}</span>
                    {task.description && <p>{task.description}</p>}
                    {task.labels?.length > 0 && <div className="task-labels">{task.labels.map((label) => <span key={label}>{label}</span>)}</div>}
                    <div className="task-card-meta"><span className="assignee-chip">{task.assignee ? <><span className="avatar tiny">{initials(task.assignee.name)}</span>{task.assignee.name}</> : "Unassigned"}</span><span className="due-date">{formatDate(task.due_date)}</span></div>
                    {canEditTask(task) && <label className="status-control">Move to<select value={task.status} disabled={saving} onChange={(event) => changeStatus(task, event.target.value)}><option>{task.status}</option>{taskTransitions(task).map((option) => <option key={option}>{option}</option>)}</select></label>}
                  </article>) : <div className="column-empty">{filters.status && filters.status !== status ? "Filtered out by status" : "Drop tasks here or create one"}</div>}
                </div>
              </section>)}
            </div>
          ) : tasksPage.items.length ? (
            <div className="panel table-scroll"><table className="task-table"><thead><tr><th>Task</th><th>Status</th><th>Priority</th><th>Assignee</th><th>Due date</th><th>Labels</th></tr></thead><tbody>
              {tasksPage.items.map((task) => <tr key={task.id}><td><span className="task-key">{task.issue_key}</span><span className={`issue-type-badge ${task.issue_type.toLowerCase()}`}>{task.issue_type}</span><Link className="table-task-title" to={`/tasks/${task.id}`}>{task.title}</Link></td><td><span className={`status-pill ${task.status.toLowerCase().replace(" ", "-")}`}>{task.status}</span></td><td><span className={`priority-label ${task.priority.toLowerCase()}`}>{task.priority}</span></td><td className="table-muted">{task.assignee?.name || "Unassigned"}</td><td className="table-muted">{formatDate(task.due_date)}</td><td><span className="table-task-labels">{task.labels?.map((label) => <i key={label}>{label}</i>)}</span></td></tr>)}
            </tbody></table></div>
          ) : <div className="panel"><EmptyState title="No tasks match these filters">Try adjusting your search, or create a task to get the board moving.</EmptyState></div>}

          {tasksPage.pages > 1 && <div className="pagination"><span>Page {tasksPage.page} of {tasksPage.pages}</span><div><button disabled={pageNumber <= 1 || saving} onClick={() => setPageNumber((value) => value - 1)}>← Previous</button><button disabled={pageNumber >= tasksPage.pages || saving} onClick={() => setPageNumber((value) => value + 1)}>Next →</button></div></div>}
        </div>

        <aside className="project-sidebar">
          <section className="panel project-info-panel">
            <div className="panel-heading"><div><div className="eyebrow">COLLABORATORS</div><h2>People <span className="section-count">{project.members.length}</span></h2></div></div>
            <div className="people-list">{project.members.map((member) => <div className="person-row" key={member.id}>
              <span className="avatar">{initials(member.name)}</span><span className="person-meta"><strong>{member.name}</strong><small>{member.id === project.owner_id ? "Project owner" : "Member"}</small></span>
              {isOwner && member.id !== project.owner_id && <button className="icon-button" title={`Remove ${member.name}`} disabled={saving} onClick={() => remove(member)}>×</button>}
            </div>)}</div>
            {isOwner && <form className="invite-form" onSubmit={invite}><label htmlFor="member-email">Invite teammate</label><div><input id="member-email" type="email" required placeholder="teammate@example.com" value={memberEmail} onChange={(event) => setMemberEmail(event.target.value)} /><button className="button button-primary" aria-label="Add member" disabled={saving}>+</button></div><small>They must already have an account.</small></form>}
          </section>
          <section className="panel project-info-panel">
            <div className="panel-heading"><div><div className="eyebrow">LATEST UPDATES</div><h2>Activity</h2></div><Link to="/notifications">See all</Link></div>
            {activity.length ? <div className="activity-list compact-activity">{activity.slice(0, 7).map((event) => <div className="activity-row" key={event.id}><span className="activity-avatar">{initials(event.actor?.name || "N")}</span><div><p><strong>{event.actor?.name || "A teammate"}</strong> {event.summary}</p><small>{new Date(event.created_at).toLocaleDateString(undefined, { month: "short", day: "numeric" })}</small></div></div>)}</div> : <p className="muted">Team updates will appear here.</p>}
          </section>
          <section className="panel project-info-panel project-about">
            <div className="panel-heading"><div><div className="eyebrow">OVERVIEW</div><h2>Project details</h2></div></div>
            <dl><dt>Created</dt><dd>{new Date(project.created_at).toLocaleDateString()}</dd><dt>Owner</dt><dd>{project.owner.name}</dd><dt>Tasks</dt><dd>{project.task_count}</dd><dt>Completion</dt><dd>{project.completion_percent}%</dd></dl>
          </section>
        </aside>
      </div>
    </section>
  );
}
