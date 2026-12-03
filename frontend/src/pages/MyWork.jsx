import { useCallback, useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Loading, Notice } from "../components/Feedback.jsx";
import { errorMessage } from "../services/api.js";
import { getMyTasks } from "../services/tasks.js";

const statuses = ["Todo", "In Progress", "Completed"];

function formatDate(value) {
  return value
    ? new Date(`${value}T00:00:00`).toLocaleDateString(undefined, {
        month: "short",
        day: "numeric",
      })
    : "No due date";
}

export default function MyWork() {
  const [searchParams] = useSearchParams();
  const search = searchParams.get("search") || "";
  const [filters, setFilters] = useState({ status: "", priority: "", sort_by: "updated_at" });
  const [page, setPage] = useState({ items: [], total: 0, pages: 0, page: 1 });
  const [pageNumber, setPageNumber] = useState(1);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setError("");
    try {
      const { data } = await getMyTasks({
        search: search || undefined,
        status: filters.status || undefined,
        priority: filters.priority || undefined,
        sort_by: filters.sort_by,
        sort_order: filters.sort_by === "title" || filters.sort_by === "due_date" ? "asc" : "desc",
        page: pageNumber,
        page_size: 20,
      });
      setPage(data);
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setLoading(false);
    }
  }, [filters, pageNumber, search]);

  useEffect(() => {
    setPageNumber(1);
  }, [search, filters.status, filters.priority, filters.sort_by]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <section>
      <div className="page-heading">
        <div>
          <div className="eyebrow">PERSONAL WORKSPACE</div>
          <h1>My work</h1>
          <p>Tasks assigned to you or created by you, across all your projects.</p>
        </div>
        <span className="heading-count">{page.total} tasks</span>
      </div>
      <Notice>{error}</Notice>
      <section className="panel work-panel">
        <div className="work-toolbar">
          <div className="filter-chips">
            <label>
              <span>Status</span>
              <select value={filters.status} onChange={(event) => setFilters({ ...filters, status: event.target.value })}>
                <option value="">All statuses</option>
                {statuses.map((status) => <option key={status}>{status}</option>)}
              </select>
            </label>
            <label>
              <span>Priority</span>
              <select value={filters.priority} onChange={(event) => setFilters({ ...filters, priority: event.target.value })}>
                <option value="">All priorities</option>
                <option>High</option><option>Medium</option><option>Low</option>
              </select>
            </label>
            <label>
              <span>Sort by</span>
              <select value={filters.sort_by} onChange={(event) => setFilters({ ...filters, sort_by: event.target.value })}>
                <option value="updated_at">Recently updated</option>
                <option value="created_at">Recently created</option>
                <option value="due_date">Due date</option>
                <option value="priority">Priority</option>
                <option value="title">Title</option>
              </select>
            </label>
          </div>
          {search && <span className="search-context">Results for <strong>“{search}”</strong></span>}
        </div>
        {loading ? <Loading label="Loading your tasks..." /> : page.items.length ? (
          <div className="table-scroll">
            <table className="task-table">
              <thead><tr><th>Task</th><th>Project</th><th>Status</th><th>Priority</th><th>Due date</th><th>Assignee</th></tr></thead>
              <tbody>
                {page.items.map((task) => (
                  <tr key={task.id}>
                    <td><Link className="task-key" to={`/tasks/${task.id}`}>{task.issue_key}</Link><Link className="table-task-title" to={`/tasks/${task.id}`}>{task.title}</Link><span className="table-task-labels">{task.labels?.map((label) => <i key={label}>{label}</i>)}</span></td>
                    <td><Link className="table-project" to={`/projects/${task.project_id}`}>{task.project_name}</Link></td>
                    <td><span className={`status-pill ${task.status.toLowerCase().replace(" ", "-")}`}>{task.status}</span></td>
                    <td><span className={`priority-label ${task.priority.toLowerCase()}`}>{task.priority}</span></td>
                    <td className="table-muted">{formatDate(task.due_date)}</td>
                    <td className="table-muted">{task.assignee?.name || "Unassigned"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : <div className="empty-state"><div className="empty-mark">✓</div><h3>Nothing on your plate</h3><p>Tasks assigned to you or created by you will show up here.</p><Link className="button button-quiet" to="/projects">Explore projects</Link></div>}
        {!loading && page.pages > 1 && <div className="pagination"><span>Page {page.page} of {page.pages}</span><div><button disabled={pageNumber <= 1} onClick={() => setPageNumber((current) => current - 1)}>← Previous</button><button disabled={pageNumber >= page.pages} onClick={() => setPageNumber((current) => current + 1)}>Next →</button></div></div>}
      </section>
    </section>
  );
}
