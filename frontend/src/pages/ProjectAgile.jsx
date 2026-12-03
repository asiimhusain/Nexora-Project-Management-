import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { EmptyState, Loading, Notice } from "../components/Feedback.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { errorMessage } from "../services/api.js";
import {
  completeSprint,
  createProjectComponent,
  createSprint,
  deleteProjectComponent,
  getBacklog,
  getProjectComponents,
  getSprintBurndown,
  getSprintIssues,
  getSprints,
  startSprint,
} from "../services/agile.js";
import { getProject, updateProject } from "../services/projects.js";
import { updateTask } from "../services/tasks.js";

const statuses = ["Todo", "In Progress", "Completed"];
const initials = (name = "") => name.trim().slice(0, 1).toUpperCase() || "?";
const formatDate = (value) => value
  ? new Date(`${value}T00:00:00`).toLocaleDateString(undefined, { month: "short", day: "numeric" })
  : "Unscheduled";
const transitionKey = (source, target) => `${source}::${target}`;

function IssueCard({ issue, project, sprints, canEdit, dragEnabled = true, onMove, onStatusChange, onDragStart }) {
  const allowedStatuses = new Set(
    (project.workflow_transitions || [])
      .filter(([source]) => source === issue.status)
      .map(([, target]) => target),
  );
  if (!issue.assignee_id || !issue.title?.trim() || !issue.description?.trim()) {
    allowedStatuses.delete("Completed");
  }
  return (
    <article
      className="agile-issue-card"
      draggable={canEdit && dragEnabled}
      onDragStart={canEdit && dragEnabled ? (event) => onDragStart(event, issue) : undefined}
    >
      <div className="agile-issue-meta">
        <Link className="task-key" to={`/tasks/${issue.id}`}>{issue.issue_key}</Link>
        <span className={`priority-mark ${issue.priority.toLowerCase()}`} title={`${issue.priority} priority`} />
      </div>
      <Link className="agile-issue-title" to={`/tasks/${issue.id}`}>{issue.title}</Link>
      <div className="agile-issue-submeta">
        <span className={`issue-type-badge ${issue.issue_type.toLowerCase()}`}>{issue.issue_type}</span>
        {issue.story_points !== null && <span>{issue.story_points} pts</span>}
        <span>{issue.assignee?.name || "Unassigned"}</span>
      </div>
      {canEdit && <div className="agile-issue-actions">
        <select
          aria-label={`Move ${issue.issue_key} to sprint`}
          value={issue.sprint_id || ""}
          onChange={(event) => onMove(issue, event.target.value ? Number(event.target.value) : null)}
        >
          <option value="">Backlog</option>
          {sprints.filter((sprint) => sprint.status !== "Completed").map((sprint) => (
            <option value={sprint.id} key={sprint.id}>{sprint.name}</option>
          ))}
        </select>
        <select
          aria-label={`Change ${issue.issue_key} status`}
          value={issue.status}
          onChange={(event) => onStatusChange(issue, event.target.value)}
        >
          <option value={issue.status}>{issue.status}</option>
          {statuses.filter((status) => status !== issue.status && allowedStatuses.has(status)).map((status) => (
            <option key={status}>{status}</option>
          ))}
        </select>
      </div>}
    </article>
  );
}

function BurndownChart({ report }) {
  const points = report?.points || [];
  if (!points.length) return <p className="muted">No burndown data is available for this sprint yet.</p>;
  const width = 720;
  const height = 260;
  const padding = 32;
  const maxY = Math.max(report.initial_remaining_points, 1);
  const x = (index) => padding + (points.length <= 1 ? 0 : (index / (points.length - 1)) * (width - padding * 2));
  const y = (value) => height - padding - (value / maxY) * (height - padding * 2);
  const actualLine = points.map((point, index) => `${x(index)},${y(point.actual_remaining_points)}`).join(" ");
  const idealLine = points.map((point, index) => `${x(index)},${y(point.ideal_remaining_points)}`).join(" ");
  return (
    <div className="burndown-chart">
      <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Sprint remaining work burndown chart">
        <line x1={padding} y1={height - padding} x2={width - padding} y2={height - padding} />
        <line x1={padding} y1={padding} x2={padding} y2={height - padding} />
        <polyline className="burndown-ideal" points={idealLine} />
        <polyline className="burndown-actual" points={actualLine} />
        {points.map((point, index) => <circle
          className="burndown-point"
          key={point.date}
          cx={x(index)}
          cy={y(point.actual_remaining_points)}
          r="4"
        />)}
      </svg>
      <div className="burndown-legend"><span><i className="ideal-legend" />Ideal</span><span><i className="actual-legend" />Actual remaining</span></div>
      <div className="burndown-dates"><span>{points[0].date}</span><span>{points[points.length - 1].date}</span></div>
    </div>
  );
}

export default function ProjectAgile() {
  const { projectId, view } = useParams();
  const { user } = useAuth();
  const navigate = useNavigate();
  const [project, setProject] = useState(null);
  const [sprints, setSprints] = useState([]);
  const [backlog, setBacklog] = useState([]);
  const [components, setComponents] = useState([]);
  const [sprintIssues, setSprintIssues] = useState({});
  const [report, setReport] = useState(null);
  const [selectedSprintId, setSelectedSprintId] = useState("");
  const [sprintForm, setSprintForm] = useState({ name: "", goal: "", start_date: "", end_date: "" });
  const [componentName, setComponentName] = useState("");
  const [workflow, setWorkflow] = useState([]);
  const [boardMode, setBoardMode] = useState("kanban");
  const [showSprintForm, setShowSprintForm] = useState(false);
  const [draggedIssue, setDraggedIssue] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const isOwner = project?.owner_id === user?.id;
  const activeSprint = sprints.find((sprint) => sprint.status === "Active");
  const plannedSprints = sprints.filter((sprint) => sprint.status === "Planned");
  const reportableSprints = sprints.filter((sprint) => sprint.started_at);

  const load = useCallback(async () => {
    setError("");
    const [projectResponse, sprintResponse, backlogResponse, componentResponse] = await Promise.all([
      getProject(projectId),
      getSprints(projectId),
      getBacklog(projectId),
      getProjectComponents(projectId),
    ]);
    const projectData = projectResponse.data;
    const sprintData = sprintResponse.data;
    const relevantSprints = sprintData.filter((sprint) => sprint.status !== "Completed");
    const issueResponses = await Promise.all(
      relevantSprints.map(async (sprint) => [sprint.id, (await getSprintIssues(sprint.id)).data]),
    );
    setProject(projectData);
    setSprints(sprintData);
    setBacklog(backlogResponse.data);
    setComponents(componentResponse.data);
    setSprintIssues(Object.fromEntries(issueResponses));
    setWorkflow(projectData.workflow_transitions || []);
    setBoardMode(projectData.board_mode || "kanban");
    const reportSprints = sprintData.filter((sprint) => sprint.started_at);
    if (!reportSprints.some((sprint) => String(sprint.id) === selectedSprintId)) {
      const preferredSprint = reportSprints.find((sprint) => sprint.status === "Active") || reportSprints[0];
      setSelectedSprintId(preferredSprint ? String(preferredSprint.id) : "");
    }
  }, [projectId, selectedSprintId]);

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
    let active = true;
    if (view !== "reports" || !selectedSprintId) {
      setReport(null);
      return () => { active = false; };
    }
    getSprintBurndown(selectedSprintId).then(({ data }) => {
      if (active) {
        setReport(data);
        setError("");
      }
    }).catch((requestError) => {
      if (active) {
        setReport(null);
        setError(errorMessage(requestError));
      }
    });
    return () => { active = false; };
  }, [selectedSprintId, view]);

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

  const createNewSprint = async (event) => {
    event.preventDefault();
    await runAction(async () => {
      await createSprint(projectId, {
        ...sprintForm,
        start_date: sprintForm.start_date || null,
        end_date: sprintForm.end_date || null,
      });
      setSprintForm({ name: "", goal: "", start_date: "", end_date: "" });
      setShowSprintForm(false);
    }, "Sprint created.");
  };

  const moveIssue = async (issue, sprintId) => {
    if (issue.sprint_id === sprintId) return;
    await runAction(() => updateTask(issue.id, { sprint_id: sprintId }), sprintId ? "Issue added to sprint." : "Issue returned to backlog.");
  };

  const changeIssueStatus = async (issue, status) => {
    if (issue.status === status) return;
    await runAction(() => updateTask(issue.id, { status }), `Issue moved to ${status}.`);
  };

  const dropIssue = async (event, sprintId) => {
    event.preventDefault();
    const issue = draggedIssue;
    setDraggedIssue(null);
    if (issue) await moveIssue(issue, sprintId);
  };

  const saveSettings = async (event) => {
    event.preventDefault();
    await runAction(async () => {
      await updateProject(projectId, { board_mode: boardMode, workflow_transitions: workflow });
      window.dispatchEvent(new Event("nexora:projects-updated"));
    }, "Project settings saved.");
  };

  const toggleTransition = (source, target) => {
    const exists = workflow.some(([from, to]) => from === source && to === target);
    setWorkflow(exists
      ? workflow.filter(([from, to]) => from !== source || to !== target)
      : [...workflow, [source, target]]);
  };

  const addComponent = async (event) => {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      await createProjectComponent(projectId, { name: componentName });
      const { data } = await getProjectComponents(projectId);
      setComponents(data);
      setComponentName("");
      setNotice("Component added.");
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setSaving(false);
    }
  };

  const removeComponent = async (component) => {
    if (!window.confirm(`Delete component "${component.name}"? Issues using it will become unassigned.`)) return;
    setSaving(true);
    setError("");
    try {
      await deleteProjectComponent(projectId, component.id);
      const { data } = await getProjectComponents(projectId);
      setComponents(data);
      setNotice("Component removed.");
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setSaving(false);
    }
  };

  const orderedStatuses = useMemo(() => statuses, []);

  if (loading) return <Loading label="Loading agile workspace..." />;
  if (!project) return <section><Notice>{error || "Project could not be found."}</Notice><Link to="/projects">← Projects</Link></section>;

  const canEditIssue = (issue) => issue.creator_id === user?.id || issue.assignee_id === user?.id;
  const navigation = [
    ["backlog", "Backlog"],
    ["active", "Active sprint"],
    ["reports", "Reports"],
    ...(isOwner ? [["settings", "Project settings"]] : []),
  ];

  return (
    <section className="agile-workspace">
      <div className="breadcrumbs"><Link to="/projects">Projects</Link><span>/</span><Link to={`/projects/${project.id}`}>{project.name}</Link><span>/</span><span>Agile</span></div>
      <div className="agile-heading">
        <div><div className="eyebrow">{project.key} · {project.board_mode.toUpperCase()} WORKSPACE</div><h1>{project.name}</h1><p>Plan the backlog, run sprints, and track delivery.</p></div>
        <Link className="button button-quiet" to={`/projects/${project.id}`}>Open project board</Link>
      </div>
      <nav className="agile-tabs" aria-label="Agile project views">
        {navigation.map(([route, label]) => <Link className={view === route ? "active" : ""} key={route} to={`/projects/${project.id}/agile/${route}`}>{label}</Link>)}
      </nav>
      <Notice>{error}</Notice><Notice kind="success">{notice}</Notice>

      {view === "backlog" && <div className="agile-backlog-view">
        <div className="agile-section-heading">
          <div><div className="eyebrow">SPRINT PLANNING</div><h2>Backlog</h2><p>{backlog.length} unplanned issues · {plannedSprints.length} planned sprints</p></div>
          <button className="button button-primary" onClick={() => setShowSprintForm((visible) => !visible)}>＋ Create sprint</button>
        </div>
        {showSprintForm && <form className="panel sprint-create-form" onSubmit={createNewSprint}>
          <div className="section-title-row"><div><div className="eyebrow">PLAN ITERATION</div><h2>New sprint</h2></div><button type="button" className="icon-button" onClick={() => setShowSprintForm(false)} aria-label="Close sprint form">×</button></div>
          <div className="sprint-form-grid">
            <label>Sprint name<input autoFocus required maxLength={120} value={sprintForm.name} onChange={(event) => setSprintForm({ ...sprintForm, name: event.target.value })} placeholder={`Sprint ${sprints.length + 1}`} /></label>
            <label>Goal<input maxLength={1000} value={sprintForm.goal} onChange={(event) => setSprintForm({ ...sprintForm, goal: event.target.value })} placeholder="What outcome will this sprint deliver?" /></label>
            <label>Start date<input type="date" value={sprintForm.start_date} onChange={(event) => setSprintForm({ ...sprintForm, start_date: event.target.value })} /></label>
            <label>End date<input type="date" value={sprintForm.end_date} onChange={(event) => setSprintForm({ ...sprintForm, end_date: event.target.value })} /></label>
          </div>
          <button className="button button-primary" disabled={saving || !sprintForm.name.trim()}>Create sprint</button>
        </form>}

        {plannedSprints.map((sprint) => <section
          className="panel planned-sprint"
          key={sprint.id}
          onDragOver={(event) => event.preventDefault()}
          onDrop={(event) => dropIssue(event, sprint.id)}
        >
          <div className="planned-sprint-heading">
            <div><span className="sprint-status-dot planned" /><h3>{sprint.name}</h3><span className="section-count">{(sprintIssues[sprint.id] || []).length} issues</span></div>
            <div><span>{formatDate(sprint.start_date)} – {formatDate(sprint.end_date)}</span><button className="button button-quiet" disabled={saving} onClick={() => runAction(() => startSprint(sprint.id), "Sprint started.")}>Start sprint</button></div>
          </div>
          {sprint.goal && <p className="sprint-goal">{sprint.goal}</p>}
          <div className="sprint-issue-list">
            {(sprintIssues[sprint.id] || []).map((issue) => <IssueCard
              key={issue.id}
              issue={issue}
              project={project}
              sprints={sprints}
              canEdit={canEditIssue(issue)}
              onMove={moveIssue}
              onStatusChange={changeIssueStatus}
              onDragStart={(event, dragged) => { setDraggedIssue(dragged); event.dataTransfer.setData("text/plain", String(dragged.id)); }}
            />)}
            {!(sprintIssues[sprint.id] || []).length && <div className="drop-target-empty">Drag issues here or select a sprint from the backlog.</div>}
          </div>
        </section>)}

        <section
          className="panel backlog-panel"
          onDragOver={(event) => event.preventDefault()}
          onDrop={(event) => dropIssue(event, null)}
        >
          <div className="planned-sprint-heading"><div><span className="sprint-status-dot backlog" /><h3>Backlog</h3><span className="section-count">{backlog.length}</span></div><Link to={`/projects/${project.id}`} className="text-button">Create issue</Link></div>
          <div className="sprint-issue-list">
            {backlog.map((issue) => <IssueCard
              key={issue.id}
              issue={issue}
              project={project}
              sprints={plannedSprints}
              canEdit={canEditIssue(issue)}
              onMove={moveIssue}
              onStatusChange={changeIssueStatus}
              onDragStart={(event, dragged) => { setDraggedIssue(dragged); event.dataTransfer.setData("text/plain", String(dragged.id)); }}
            />)}
            {!backlog.length && <EmptyState title="Backlog is clear">New issues will appear here until they are planned into a sprint.</EmptyState>}
          </div>
        </section>
      </div>}

      {view === "active" && <div className="active-sprint-view">
        {activeSprint ? <>
          <section className="panel active-sprint-summary">
            <div><div className="eyebrow">ACTIVE SPRINT · {project.key}</div><h2>{activeSprint.name}</h2><p>{activeSprint.goal || "No sprint goal set."}</p><small>{formatDate(activeSprint.start_date)} – {formatDate(activeSprint.end_date)}</small></div>
            <div className="sprint-summary-stats"><strong>{(sprintIssues[activeSprint.id] || []).filter((issue) => issue.status === "Completed").length}<small>complete</small></strong><strong>{(sprintIssues[activeSprint.id] || []).length}<small>issues</small></strong><button className="button button-danger-quiet" disabled={saving} onClick={() => {
              if (window.confirm("Complete this sprint? Incomplete issues will return to the backlog.")) {
                runAction(() => completeSprint(activeSprint.id), "Sprint completed; incomplete issues are back in the backlog.");
              }
            }}>Complete sprint</button></div>
          </section>
          <div className="agile-sprint-columns">
            {orderedStatuses.map((status) => {
              const items = (sprintIssues[activeSprint.id] || []).filter((issue) => issue.status === status);
              return <section className="agile-sprint-column" key={status}>
                <header className={`column-heading ${status.toLowerCase().replace(" ", "-")}`}><span className="column-dot" /><strong>{status}</strong><span className="column-total">{items.length}</span></header>
                {items.map((issue) => <IssueCard
                  key={issue.id}
                  issue={issue}
                  project={project}
                  sprints={[activeSprint]}
                  canEdit={canEditIssue(issue)}
                  dragEnabled={false}
                  onMove={moveIssue}
                  onStatusChange={changeIssueStatus}
                  onDragStart={() => {}}
                />)}
                {!items.length && <div className="column-empty">No issues in this status.</div>}
              </section>;
            })}
          </div>
        </> : <section className="panel"><EmptyState title="No active sprint">Plan the backlog and start a sprint when the team is ready.</EmptyState><Link className="button button-primary" to={`/projects/${project.id}/agile/backlog`}>Open backlog</Link></section>}
      </div>}

      {view === "reports" && <section className="panel sprint-report-panel">
        <div className="agile-section-heading"><div><div className="eyebrow">DELIVERY INSIGHTS</div><h2>Sprint report</h2><p>Compare remaining work with the sprint’s planned pace.</p></div>
          {reportableSprints.length > 0 && <label className="report-sprint-select">Sprint<select value={selectedSprintId} onChange={(event) => setSelectedSprintId(event.target.value)}>{reportableSprints.map((sprint) => <option value={sprint.id} key={sprint.id}>{sprint.name} · {sprint.status}</option>)}</select></label>}
        </div>
        {report && <><div className="report-stat-row"><div><strong>{report.initial_remaining_points}</strong><span>initial points</span></div><div><strong>{report.points[report.points.length - 1]?.actual_remaining_points ?? report.initial_remaining_points}</strong><span>remaining now</span></div><div><strong>{report.points.length}</strong><span>tracked days</span></div></div><BurndownChart report={report} /></>}
        {!reportableSprints.length && <EmptyState title="No sprint reports yet">Start a sprint to collect progress data for this report.</EmptyState>}
      </section>}

      {view === "settings" && isOwner && <div className="project-settings-view">
        <form className="panel project-settings-form" onSubmit={saveSettings}>
          <div className="section-title-row"><div><div className="eyebrow">PROJECT CONFIGURATION</div><h2>Board and workflow</h2></div><button className="button button-primary" disabled={saving || !workflow.length}>Save settings</button></div>
          <label>Board type<select value={boardMode} onChange={(event) => setBoardMode(event.target.value)}><option value="kanban">Kanban</option><option value="scrum">Scrum</option></select></label>
          <p className="muted">Choose which workflow transitions issue editors may use. Changes apply to every issue in this project.</p>
          <div className="workflow-matrix">
            {statuses.map((source) => <div key={source}><strong>From {source}</strong>{statuses.filter((target) => target !== source).map((target) => <label key={target}><input type="checkbox" checked={workflow.some(([from, to]) => from === source && to === target)} onChange={() => toggleTransition(source, target)} />{target}</label>)}</div>)}
          </div>
        </form>
        <section className="panel components-panel">
          <div className="section-title-row"><div><div className="eyebrow">ISSUE ORGANIZATION</div><h2>Components</h2></div></div>
          <p className="muted">Components identify functional areas within this project.</p>
          <form className="inline-add-form" onSubmit={addComponent}><input required maxLength={80} aria-label="Component name" placeholder="Component name" value={componentName} onChange={(event) => setComponentName(event.target.value)} /><button className="button button-primary" disabled={saving || !componentName.trim()}>Add component</button></form>
          <div className="component-list">{components.map((component) => <div key={component.id}><span><strong>{component.name}</strong>{component.description && <small>{component.description}</small>}</span><button className="icon-button" aria-label={`Delete ${component.name}`} disabled={saving} onClick={() => removeComponent(component)}>×</button></div>)}</div>
          {!components.length && <p className="muted">No components have been created.</p>}
        </section>
      </div>}

      {!navigation.some(([route]) => route === view) && <section className="panel"><EmptyState title="Unknown project view">This view is not available for the current project.</EmptyState><Link to={`/projects/${project.id}/agile/backlog`}>Open backlog</Link></section>}
    </section>
  );
}
