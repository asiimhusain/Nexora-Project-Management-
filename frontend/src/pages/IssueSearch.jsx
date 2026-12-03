import { useCallback, useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { EmptyState, Loading, Notice } from "../components/Feedback.jsx";
import { errorMessage } from "../services/api.js";
import {
  createSavedFilter,
  deleteSavedFilter,
  getSavedFilters,
  searchIssues,
} from "../services/agile.js";

export default function IssueSearch() {
  const location = useLocation();
  const [query, setQuery] = useState("");
  const [appliedQuery, setAppliedQuery] = useState("");
  const [results, setResults] = useState({ items: [], total: 0, page: 1, pages: 0 });
  const [filters, setFilters] = useState([]);
  const [filterName, setFilterName] = useState("");
  const [page, setPage] = useState(1);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const runSearch = useCallback(async (nextQuery = query, nextPage = page) => {
    setLoading(true);
    setError("");
    try {
      const { data } = await searchIssues(nextQuery, { page: nextPage, page_size: 25 });
      setResults(data);
      setAppliedQuery(nextQuery);
    } catch (requestError) {
      setError(errorMessage(requestError));
      setResults({ items: [], total: 0, page: nextPage, pages: 0 });
    } finally {
      setLoading(false);
    }
  }, [page, query]);

  useEffect(() => {
    const params = new URLSearchParams(location.search);
    const initialQuery = params.get("q") || "";
    setQuery(initialQuery);
    setPage(1);
    let active = true;
    Promise.all([searchIssues(initialQuery, { page: 1, page_size: 25 }), getSavedFilters()])
      .then(([searchResponse, filtersResponse]) => {
        if (!active) return;
        setResults(searchResponse.data);
        setAppliedQuery(initialQuery);
        setFilters(filtersResponse.data);
        setError("");
      })
      .catch((requestError) => {
        if (active) setError(errorMessage(requestError));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, [location.search]);

  const submitSearch = async (event) => {
    event.preventDefault();
    setPage(1);
    await runSearch(query, 1);
  };

  const saveFilter = async (event) => {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      const { data } = await createSavedFilter({ name: filterName, jql: appliedQuery });
      setFilters((current) => [data, ...current.filter((item) => item.id !== data.id)]);
      setFilterName("");
      setNotice("Search saved to your filters.");
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setSaving(false);
    }
  };

  const removeFilter = async (filter) => {
    setSaving(true);
    setError("");
    try {
      await deleteSavedFilter(filter.id);
      setFilters((current) => current.filter((item) => item.id !== filter.id));
      setNotice("Saved filter deleted.");
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setSaving(false);
    }
  };

  const chooseFilter = (filter) => {
    setQuery(filter.jql);
    setPage(1);
    runSearch(filter.jql, 1);
  };

  const changePage = (nextPage) => {
    setPage(nextPage);
    runSearch(appliedQuery, nextPage);
  };

  return (
    <section className="issue-search-page">
      <div className="page-heading-row">
        <div><div className="eyebrow">ISSUE SEARCH</div><h1>Find work</h1><p>Search your accessible projects with a focused query.</p></div>
      </div>
      <Notice>{error}</Notice><Notice kind="success">{notice}</Notice>
      <div className="issue-search-layout">
        <main>
          <form className="panel issue-search-form" onSubmit={submitSearch}>
            <label htmlFor="issue-query">Query</label>
            <textarea id="issue-query" rows="3" maxLength={1000} value={query} onChange={(event) => setQuery(event.target.value)} placeholder="project = NEX AND status = 'In Progress' ORDER BY updated DESC" />
            <div className="search-query-help">Supported clauses: project, status, priority, issueType, assignee, component, sprint, labels, key, text, summary, and ORDER BY.</div>
            <div className="issue-search-form-actions">
              <button className="button button-primary" disabled={loading}>Search issues</button>
              <span>{results.total} matching issues</span>
            </div>
          </form>
          <form className="panel save-filter-form" onSubmit={saveFilter}>
            <label htmlFor="saved-filter-name">Save this search</label>
            <div><input id="saved-filter-name" maxLength={100} placeholder="Filter name" value={filterName} onChange={(event) => setFilterName(event.target.value)} /><button className="button button-quiet" disabled={saving || !filterName.trim() || !appliedQuery.trim()}>Save filter</button></div>
          </form>
          <section className="panel issue-search-results">
            <div className="section-title-row"><div><div className="eyebrow">RESULTS</div><h2>{results.total} issues</h2></div><span className="muted">{appliedQuery || "All accessible issues"}</span></div>
            {loading ? <Loading label="Searching issues..." /> : results.items.length ? <div className="table-scroll"><table className="task-table issue-search-table"><thead><tr><th>Key / summary</th><th>Type</th><th>Status</th><th>Priority</th><th>Assignee</th><th>Project</th></tr></thead><tbody>
              {results.items.map((issue) => <tr key={issue.id}><td><Link className="task-key" to={`/tasks/${issue.id}`}>{issue.issue_key}</Link><Link className="table-task-title" to={`/tasks/${issue.id}`}>{issue.title}</Link></td><td><span className={`issue-type-badge ${issue.issue_type.toLowerCase()}`}>{issue.issue_type}</span></td><td><span className={`status-pill ${issue.status.toLowerCase().replace(" ", "-")}`}>{issue.status}</span></td><td><span className={`priority-label ${issue.priority.toLowerCase()}`}>{issue.priority}</span></td><td className="table-muted">{issue.assignee?.name || "Unassigned"}</td><td><Link to={`/projects/${issue.project_id}`}>{issue.project_name}</Link></td></tr>)}
            </tbody></table></div> : <EmptyState title="No issues found">Try a different query, or remove some filters.</EmptyState>}
            {results.pages > 1 && <div className="pagination"><span>Page {results.page} of {results.pages}</span><div><button disabled={page <= 1 || loading} onClick={() => changePage(page - 1)}>← Previous</button><button disabled={page >= results.pages || loading} onClick={() => changePage(page + 1)}>Next →</button></div></div>}
          </section>
        </main>
        <aside className="panel saved-filters-panel">
          <div className="panel-heading"><div><div className="eyebrow">PERSONAL</div><h2>Saved filters</h2></div></div>
          {filters.length ? <div className="saved-filter-list">{filters.map((filter) => <div key={filter.id}><button className="saved-filter-select" onClick={() => chooseFilter(filter)}><strong>{filter.name}</strong><small>{filter.jql}</small></button><button className="icon-button" disabled={saving} onClick={() => removeFilter(filter)} aria-label={`Delete ${filter.name}`}>×</button></div>)}</div> : <p className="muted">Save a query to reuse it later.</p>}
        </aside>
      </div>
    </section>
  );
}
