import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Loading, Notice } from "../components/Feedback.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { errorMessage } from "../services/api.js";
import {
  createTaskLink,
  deleteTaskLink,
  getProjectComponents,
  getSprints,
  getTaskLinks,
} from "../services/agile.js";
import {
  addChecklistItem,
  addTaskComment,
  deleteAttachment,
  deleteChecklistItem,
  fetchAttachment,
  getAttachments,
  getChecklist,
  getProjectActivity,
  getTaskComments,
  uploadAttachment,
  updateChecklistItem,
} from "../services/collaboration.js";
import { getProject } from "../services/projects.js";
import { deleteTask, getTask, getTasks, updateTask } from "../services/tasks.js";

const formatDate = (value) => new Date(value).toLocaleString(undefined, {
  month: "short", day: "numeric", year: "numeric", hour: "numeric", minute: "2-digit",
});

export default function TaskDetails() {
  const { taskId } = useParams();
  const { user } = useAuth();
  const navigate = useNavigate();
  const [task, setTask] = useState(null);
  const [project, setProject] = useState(null);
  const [form, setForm] = useState(null);
  const [comments, setComments] = useState([]);
  const [checklist, setChecklist] = useState([]);
  const [attachments, setAttachments] = useState([]);
  const [activity, setActivity] = useState([]);
  const [components, setComponents] = useState([]);
  const [sprints, setSprints] = useState([]);
  const [projectIssues, setProjectIssues] = useState([]);
  const [links, setLinks] = useState([]);
  const [commentText, setCommentText] = useState("");
  const [checklistText, setChecklistText] = useState("");
  const [linkTargetKey, setLinkTargetKey] = useState("");
  const [linkType, setLinkType] = useState("relates to");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const canEdit = task && (task.creator_id === user?.id || task.assignee_id === user?.id);
  const canDelete = project?.owner_id === user?.id && task?.status === "Todo";
  const checklistProgress = useMemo(() => ({
    completed: checklist.filter((item) => item.is_completed).length,
    total: checklist.length,
  }), [checklist]);

  const load = useCallback(async () => {
    setError("");
    const taskResponse = await getTask(taskId);
    const projectResponse = await getProject(taskResponse.data.project_id);
    const [commentsResponse, checklistResponse, attachmentResponse, activityResponse, componentResponse, sprintResponse, linksResponse, issuesResponse] = await Promise.all([
      getTaskComments(taskId),
      getChecklist(taskId),
      getAttachments(taskId),
      getProjectActivity(projectResponse.data.id),
      getProjectComponents(projectResponse.data.id),
      getSprints(projectResponse.data.id),
      getTaskLinks(taskId),
      getTasks({ project_id: projectResponse.data.id, page_size: 100 }),
    ]);
    setTask(taskResponse.data);
    setProject(projectResponse.data);
    setComments(commentsResponse.data);
    setChecklist(checklistResponse.data);
    setAttachments(attachmentResponse.data);
    setActivity(activityResponse.data);
    setComponents(componentResponse.data);
    setSprints(sprintResponse.data);
    setLinks(linksResponse.data);
    setProjectIssues(issuesResponse.data.items);
    const dueDate = taskResponse.data.due_date || "";
    setForm({
      title: taskResponse.data.title,
      description: taskResponse.data.description,
      status: taskResponse.data.status,
      priority: taskResponse.data.priority,
      issue_type: taskResponse.data.issue_type,
      assignee_id: taskResponse.data.assignee_id || "",
      due_date: dueDate,
      labels: taskResponse.data.labels || [],
      story_points: taskResponse.data.story_points ?? "",
      component_id: taskResponse.data.component_id || "",
      sprint_id: taskResponse.data.sprint_id || "",
      parent_task_id: taskResponse.data.parent_task_id || "",
    });
  }, [taskId]);

  useEffect(() => {
    let active = true;
    load().catch((requestError) => {
      if (active) setError(errorMessage(requestError));
    }).finally(() => {
      if (active) setLoading(false);
    });
    return () => { active = false; };
  }, [load]);

  const refresh = async (message) => {
    setSaving(true);
    setError("");
    try {
      await load();
      if (message) setNotice(message);
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setSaving(false);
    }
  };

  const save = async (event) => {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      const { data } = await updateTask(taskId, {
        ...form,
        assignee_id: form.assignee_id ? Number(form.assignee_id) : null,
        due_date: form.due_date || null,
        labels: form.labels,
        issue_type: form.issue_type,
        story_points: form.story_points === "" ? null : Number(form.story_points),
        component_id: form.component_id ? Number(form.component_id) : null,
        sprint_id: form.sprint_id ? Number(form.sprint_id) : null,
        parent_task_id: form.parent_task_id ? Number(form.parent_task_id) : null,
      });
      setTask(data);
      setNotice("Task changes saved.");
      await load();
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setSaving(false);
    }
  };

  const submitComment = async (event) => {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      await addTaskComment(taskId, commentText);
      setCommentText("");
      await refresh("Comment added.");
    } catch (requestError) {
      setError(errorMessage(requestError));
      setSaving(false);
    }
  };

  const submitChecklistItem = async (event) => {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      await addChecklistItem(taskId, checklistText);
      setChecklistText("");
      await refresh("Checklist item added.");
    } catch (requestError) {
      setError(errorMessage(requestError));
      setSaving(false);
    }
  };

  const toggleChecklistItem = async (item) => {
    setSaving(true);
    setError("");
    try {
      await updateChecklistItem(taskId, item.id, { is_completed: !item.is_completed });
      await refresh();
    } catch (requestError) {
      setError(errorMessage(requestError));
      setSaving(false);
    }
  };

  const removeChecklistItem = async (item) => {
    setSaving(true);
    setError("");
    try {
      await deleteChecklistItem(taskId, item.id);
      await refresh("Checklist item removed.");
    } catch (requestError) {
      setError(errorMessage(requestError));
      setSaving(false);
    }
  };

  const attachFile = async (event) => {
    const file = event.target.files?.[0];
    if (!file) return;
    setSaving(true);
    setError("");
    try {
      await uploadAttachment(taskId, file);
      await refresh("Attachment uploaded.");
    } catch (requestError) {
      setError(errorMessage(requestError));
      setSaving(false);
    } finally {
      event.target.value = "";
    }
  };

  const downloadFile = async (attachment) => {
    setError("");
    try {
      const { data } = await fetchAttachment(taskId, attachment.id);
      const url = URL.createObjectURL(data);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = attachment.filename;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (requestError) {
      setError(errorMessage(requestError));
    }
  };

  const removeFile = async (attachment) => {
    setSaving(true);
    setError("");
    try {
      await deleteAttachment(taskId, attachment.id);
      await refresh("Attachment removed.");
    } catch (requestError) {
      setError(errorMessage(requestError));
      setSaving(false);
    }
  };

  const removeTask = async () => {
    if (!window.confirm("Delete this Todo task? This cannot be undone.")) return;
    setSaving(true);
    setError("");
    try {
      await deleteTask(taskId);
      navigate(`/projects/${task.project_id}`);
    } catch (requestError) {
      setError(errorMessage(requestError));
      setSaving(false);
    }
  };

  const addLink = async (event) => {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      await createTaskLink(taskId, { target_issue_key: linkTargetKey, link_type: linkType });
      setLinkTargetKey("");
      await refresh("Issue link added.");
    } catch (requestError) {
      setError(errorMessage(requestError));
      setSaving(false);
    }
  };

  const removeLink = async (link) => {
    setSaving(true);
    setError("");
    try {
      await deleteTaskLink(link.id);
      await refresh("Issue link removed.");
    } catch (requestError) {
      setError(errorMessage(requestError));
      setSaving(false);
    }
  };

  if (loading) return <Loading label="Loading task workspace..." />;
  if (!task || !form || !project) {
    return <section><Notice>{error || "Task could not be found."}</Notice><Link to="/projects">← Projects</Link></section>;
  }

  const taskActivity = activity.filter((event) => event.task_id === task.id);
  const allowedStatuses = (project.workflow_transitions || [])
    .filter(([source]) => source === form.status)
    .map(([, target]) => target)
    .filter((target) => target !== "Completed" || (
      form.assignee_id && form.title.trim() && form.description.trim()
    ));

  return (
    <section className="task-detail-page">
      <div className="breadcrumbs">
        <Link to="/projects">Projects</Link><span>/</span>
        <Link to={`/projects/${task.project_id}`}>{project.name}</Link><span>/</span><span>{task.issue_key}</span>
      </div>
      <div className="task-detail-heading">
        <div className="task-detail-title">
          <span className="task-key">{task.issue_key}</span>
          <h1>{task.title}</h1>
          <p>{task.issue_type} · Reported by {task.reporter.name} · Updated {formatDate(task.updated_at)}</p>
          {task.parent_issue_key && <p>Parent issue: <Link to={`/tasks/${task.parent_task_id}`}>{task.parent_issue_key}</Link></p>}
        </div>
        <span className={`status-pill ${task.status.toLowerCase().replace(" ", "-")}`}>{task.status}</span>
      </div>
      <Notice>{error}</Notice><Notice kind="success">{notice}</Notice>

      <div className="task-detail-grid">
        <div className="task-detail-main">
          <form className="panel task-edit-panel" onSubmit={save}>
            <div className="section-title-row"><div><div className="eyebrow">ISSUE DETAILS</div><h2>Task information</h2></div>{canEdit && <button className="button button-primary" disabled={saving}>Save changes</button>}</div>
            <div className="form-stack">
              <label>Summary<input required maxLength={200} disabled={!canEdit} value={form.title} onChange={(event) => setForm({ ...form, title: event.target.value })} /></label>
              <label>Description<textarea rows="5" maxLength={10000} disabled={!canEdit} placeholder="Add context, acceptance criteria, or useful links..." value={form.description} onChange={(event) => setForm({ ...form, description: event.target.value })} /></label>
              <label>Issue type<select disabled={!canEdit} value={form.issue_type} onChange={(event) => setForm({ ...form, issue_type: event.target.value, parent_task_id: "" })}><option>Task</option><option>Bug</option><option>Story</option><option>Epic</option><option>Sub-task</option></select></label>
              {form.issue_type === "Sub-task" && <label>Parent issue<select required disabled={!canEdit} value={form.parent_task_id} onChange={(event) => setForm({ ...form, parent_task_id: event.target.value })}><option value="">Select a parent issue</option>{projectIssues.filter((issue) => issue.id !== task.id && issue.issue_type !== "Sub-task").map((issue) => <option value={issue.id} key={issue.id}>{issue.issue_key} · {issue.title}</option>)}</select></label>}
              <label>Labels<input disabled={!canEdit} placeholder="Add labels separated by commas" value={form.labels.join(", ")} onChange={(event) => setForm({ ...form, labels: event.target.value.split(",").map((label) => label.trim()).filter(Boolean) })} /></label>
              {!canEdit && <p className="muted">Only the task creator or current assignee can edit task details.</p>}
            </div>
          </form>

          {projectIssues.some((issue) => issue.parent_task_id === task.id) && <section className="panel">
            <div className="section-title-row"><div><div className="eyebrow">CHILD ISSUES</div><h2>Sub-tasks</h2></div></div>
            <ul>{projectIssues.filter((issue) => issue.parent_task_id === task.id).map((issue) => <li key={issue.id}><Link to={`/tasks/${issue.id}`}>{issue.issue_key} · {issue.title}</Link> — {issue.status}</li>)}</ul>
          </section>}

          <section className="panel checklist-panel">
            <div className="section-title-row"><div><div className="eyebrow">TASK PLAN</div><h2>Checklist <span className="section-count">{checklistProgress.completed}/{checklistProgress.total}</span></h2></div></div>
            {checklistProgress.total > 0 && <div className="progress-track"><span style={{ width: `${checklistProgress.completed / checklistProgress.total * 100}%` }} /></div>}
            <div className="checklist-items">
              {checklist.map((item) => <div className={`checklist-row ${item.is_completed ? "is-complete" : ""}`} key={item.id}>
                <input type="checkbox" checked={item.is_completed} disabled={saving} onChange={() => toggleChecklistItem(item)} aria-label={`Mark ${item.text} ${item.is_completed ? "incomplete" : "complete"}`} />
                <span>{item.text}</span>
                <button className="icon-button" disabled={saving} onClick={() => removeChecklistItem(item)} aria-label={`Remove ${item.text}`}>×</button>
              </div>)}
            </div>
            <form className="inline-add-form" onSubmit={submitChecklistItem}>
              <input aria-label="New checklist item" maxLength={300} placeholder="Add a checklist item..." value={checklistText} onChange={(event) => setChecklistText(event.target.value)} />
              <button className="button button-quiet" disabled={saving || !checklistText.trim()}>Add item</button>
            </form>
          </section>

          <section className="panel attachments-panel">
            <div className="section-title-row"><div><div className="eyebrow">REFERENCE FILES</div><h2>Attachments <span className="section-count">{attachments.length}</span></h2></div>
              <label className="button button-quiet file-select-button">Upload file<input type="file" onChange={attachFile} disabled={saving} /></label>
            </div>
            <p className="helper-text">Files are stored with this task. Maximum size: 10 MB.</p>
            {attachments.length ? <div className="attachment-list">{attachments.map((attachment) => (
              <div className="attachment-row" key={attachment.id}>
                <span className="attachment-icon">↥</span>
                <span className="attachment-name"><strong>{attachment.filename}</strong><small>{(attachment.size / 1024).toFixed(1)} KB · {attachment.uploader.name}</small></span>
                <button className="text-button" onClick={() => downloadFile(attachment)}>Download</button>
                {(attachment.uploader_id === user?.id || project.owner_id === user?.id) && <button className="icon-button" disabled={saving} onClick={() => removeFile(attachment)} aria-label={`Remove ${attachment.filename}`}>×</button>}
              </div>
            ))}</div> : <p className="muted">No files attached yet.</p>}
          </section>

          <section className="panel comments-panel">
            <div className="section-title-row"><div><div className="eyebrow">TEAM DISCUSSION</div><h2>Comments <span className="section-count">{comments.length}</span></h2></div></div>
            <form className="comment-composer" onSubmit={submitComment}>
              <span className="avatar">{user?.name?.slice(0, 1).toUpperCase()}</span>
              <div><textarea required maxLength={5000} rows="3" placeholder="Share an update or ask a question..." value={commentText} onChange={(event) => setCommentText(event.target.value)} /><button className="button button-primary" disabled={saving || !commentText.trim()}>Add comment</button></div>
            </form>
            {comments.length ? <div className="comment-list">{comments.map((comment) => (
              <article className="comment-row" key={comment.id}>
                <span className="avatar">{comment.author.name.slice(0, 1).toUpperCase()}</span>
                <div><div className="comment-meta"><strong>{comment.author.name}</strong><time>{formatDate(comment.created_at)}</time></div><p>{comment.body}</p></div>
              </article>
            ))}</div> : <p className="muted comments-empty">No comments yet. Start the conversation with your team.</p>}
          </section>
        </div>

        <aside className="task-detail-aside">
          <section className="panel task-properties">
            <div className="eyebrow">PROPERTIES</div>
            <label>Status<select disabled={!canEdit} value={form.status} onChange={(event) => setForm({ ...form, status: event.target.value })}><option>{form.status}</option>{allowedStatuses.map((target) => <option key={target}>{target}</option>)}</select></label>
            <label>Priority<select disabled={!canEdit} value={form.priority} onChange={(event) => setForm({ ...form, priority: event.target.value })}><option>Low</option><option>Medium</option><option>High</option></select></label>
            <label>Story points<input type="number" min="0" max="100" disabled={!canEdit} value={form.story_points} onChange={(event) => setForm({ ...form, story_points: event.target.value })} /></label>
            <label>Component<select disabled={!canEdit} value={form.component_id} onChange={(event) => setForm({ ...form, component_id: event.target.value })}><option value="">No component</option>{components.map((component) => <option value={component.id} key={component.id}>{component.name}</option>)}</select></label>
            <label>Sprint<select disabled={!canEdit} value={form.sprint_id} onChange={(event) => setForm({ ...form, sprint_id: event.target.value })}><option value="">Backlog</option>{sprints.filter((sprint) => sprint.status !== "Completed").map((sprint) => <option value={sprint.id} key={sprint.id}>{sprint.name} · {sprint.status}</option>)}</select></label>
            <label>Assignee<select disabled={!canEdit} value={form.assignee_id} onChange={(event) => setForm({ ...form, assignee_id: event.target.value })}><option value="">Unassigned</option>{project.members.map((member) => <option value={member.id} key={member.id}>{member.name}</option>)}</select></label>
            <label>Due date<input type="date" disabled={!canEdit} value={form.due_date} onChange={(event) => setForm({ ...form, due_date: event.target.value })} /></label>
            <div className="property-value"><span>Reporter</span><strong>{task.reporter.name}</strong></div>
            <div className="property-value"><span>Created</span><strong>{new Date(task.created_at).toLocaleDateString()}</strong></div>
            {canEdit && <button className="button button-primary button-full" disabled={saving} onClick={save}>Update properties</button>}
            {canDelete && <button className="button button-danger-quiet button-full" disabled={saving} onClick={removeTask}>Delete Todo task</button>}
            {!canEdit && <p className="helper-text">Creator and assignee can update this task.</p>}
          </section>
          <section className="panel issue-links-panel">
            <div className="section-title-row"><div><div className="eyebrow">ISSUE RELATIONSHIPS</div><h2>Linked issues <span className="section-count">{links.length}</span></h2></div></div>
            {links.length > 0 && <div className="issue-link-list">{links.map((link) => {
              const outgoing = link.source_task_id === task.id;
              const relatedKey = outgoing ? link.target_issue_key : link.source_issue_key;
              const relatedTitle = outgoing ? link.target_title : link.source_title;
              const relationship = outgoing ? link.link_type
                : link.link_type === "blocks" ? "is blocked by"
                  : link.link_type === "duplicates" ? "is duplicated by" : "relates to";
              return <div key={link.id}><span>{relationship}</span><Link to={`/tasks/${outgoing ? link.target_task_id : link.source_task_id}`}><strong>{relatedKey}</strong> {relatedTitle}</Link><button className="icon-button" disabled={saving} onClick={() => removeLink(link)} aria-label={`Remove link to ${relatedKey}`}>×</button></div>;
            })}</div>}
            <form className="issue-link-form" onSubmit={addLink}>
              <input aria-label="Issue key to link" maxLength={32} placeholder="Issue key, e.g. ABC-12" value={linkTargetKey} onChange={(event) => setLinkTargetKey(event.target.value)} />
              <select aria-label="Link relationship" value={linkType} onChange={(event) => setLinkType(event.target.value)}><option>relates to</option><option>blocks</option><option>duplicates</option></select>
              <button className="button button-quiet" disabled={saving || !linkTargetKey.trim()}>Link issue</button>
            </form>
          </section>
          <section className="panel activity-panel">
            <div className="section-title-row"><div><div className="eyebrow">HISTORY</div><h2>Activity</h2></div></div>
            {taskActivity.length ? <div className="activity-list">{taskActivity.slice(0, 12).map((event) => (
              <div className="activity-row" key={event.id}><span className="activity-avatar">{event.actor?.name?.slice(0, 1).toUpperCase() || "N"}</span><div><p><strong>{event.actor?.name || "A teammate"}</strong> {event.summary.replace(`${event.actor?.name || ""} `, "")}</p><small>{formatDate(event.created_at)}</small></div></div>
            ))}</div> : <p className="muted">Task history will appear here as work progresses.</p>}
            <Link className="back-link" to={`/projects/${task.project_id}`}>← Back to {project.name}</Link>
          </section>
        </aside>
      </div>
    </section>
  );
}
