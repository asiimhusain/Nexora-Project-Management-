import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Loading, Notice } from "../components/Feedback.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { errorMessage } from "../services/api.js";
import { getTask, updateTask, deleteTask } from "../services/tasks.js";
import { getProject } from "../services/projects.js";

export default function TaskDetails() {
  const { taskId } = useParams();
  const { user } = useAuth();
  const navigate = useNavigate();
  const [task, setTask] = useState(null);
  const [project, setProject] = useState(null);
  const [form, setForm] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const canEdit = task && (task.creator_id === user?.id || task.assignee_id === user?.id);

  useEffect(() => {
    let active = true;
    getTask(taskId)
      .then(async (taskResponse) => {
        const projectResponse = await getProject(taskResponse.data.project_id);
        return [taskResponse, projectResponse];
      })
      .then(([taskResponse, projectResponse]) => {
        if (!active) return;
        setTask(taskResponse.data);
        setProject(projectResponse.data);
        const dueDate = taskResponse.data.due_date || "";
        setForm({ title: taskResponse.data.title, description: taskResponse.data.description, status: taskResponse.data.status, priority: taskResponse.data.priority, assignee_id: taskResponse.data.assignee_id || "", due_date: dueDate });
      })
      .catch((requestError) => {
        if (active) setError(errorMessage(requestError));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, [taskId]);

  const save = async (event) => {
    event.preventDefault();
    setError("");
    try {
      const { data } = await updateTask(taskId, {
        ...form,
        assignee_id: form.assignee_id ? Number(form.assignee_id) : null,
        due_date: form.due_date || null,
      });
      setTask(data);
    } catch (requestError) {
      setError(errorMessage(requestError));
    }
  };

  const remove = async () => {
    if (!window.confirm("Delete this Todo task? This cannot be undone.")) return;
    try {
      await deleteTask(taskId);
      navigate(`/projects/${task.project_id}`);
    } catch (requestError) {
      setError(errorMessage(requestError));
    }
  };

  if (loading) return <Loading label="Loading task..." />;
  if (!task || !form) return <section><Notice>{error || "Task could not be found."}</Notice><Link to="/projects">← Projects</Link></section>;

  return (
    <section className="task-detail-page">
      <div className="breadcrumbs"><Link to="/projects">Projects</Link><span>/</span><Link to={`/projects/${task.project_id}`}>{project?.name || "Project"}</Link><span>/</span><span>Task details</span></div>
      <div className="page-heading"><div><div className="eyebrow">TASK DETAILS</div><h1>{task.title}</h1><p>Created by {task.creator.name} · Updated {new Date(task.updated_at).toLocaleDateString()}</p></div><span className={`status-pill ${task.status.toLowerCase().replace(" ", "-")}`}>{task.status}</span></div>
      <Notice>{error}</Notice>
      <div className="task-detail-grid">
        <form className="panel task-edit-panel" onSubmit={save}>
          <div className="panel-heading"><div><h2>Task information</h2><p>Update the details and keep everyone aligned.</p></div></div>
          <div className="form-stack">
            <label>Title<input required maxLength={200} disabled={!canEdit} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></label>
            <label>Description<textarea rows="6" disabled={!canEdit} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></label>
            <div className="form-row">
              <label>Status<select disabled={!canEdit} value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}><option>Todo</option><option>In Progress</option><option>Completed</option></select></label>
              <label>Priority<select disabled={!canEdit} value={form.priority} onChange={(e) => setForm({ ...form, priority: e.target.value })}><option>Low</option><option>Medium</option><option>High</option></select></label>
            </div>
            <div className="form-row">
              <label>Assignee<select disabled={!canEdit} value={form.assignee_id} onChange={(e) => setForm({ ...form, assignee_id: e.target.value })}><option value="">Unassigned</option>{project?.members.map((member) => <option value={member.id} key={member.id}>{member.name}</option>)}</select></label>
              <label>Due date<input type="date" disabled={!canEdit} value={form.due_date} onChange={(e) => setForm({ ...form, due_date: e.target.value })} /></label>
            </div>
            {canEdit && <button className="button button-primary">Save changes <span>→</span></button>}
            {!canEdit && <p className="muted">Only the task creator or assignee can edit this task.</p>}
          </div>
        </form>
        <aside className="panel task-meta-panel">
          <h2>Activity</h2><p className="muted">Task created {new Date(task.created_at).toLocaleString()}.</p>
          <div className="task-meta-item"><span>Assignee</span><strong>{task.assignee?.name || "Unassigned"}</strong></div>
          <div className="task-meta-item"><span>Priority</span><strong className={`priority-label ${task.priority.toLowerCase()}`}>{task.priority}</strong></div>
          <div className="task-meta-item"><span>Due date</span><strong>{task.due_date ? new Date(`${task.due_date}T00:00:00`).toLocaleDateString() : "Not set"}</strong></div>
          {project?.owner_id === user?.id && task.status === "Todo" && <button className="button button-danger-quiet button-full" onClick={remove}>Delete Todo task</button>}
          <Link className="back-link" to={`/projects/${task.project_id}`}>← Back to project board</Link>
        </aside>
      </div>
    </section>
  );
}
