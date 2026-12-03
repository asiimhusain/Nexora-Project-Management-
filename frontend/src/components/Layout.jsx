import { useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";
import { getNotifications } from "../services/collaboration.js";
import { errorMessage } from "../services/api.js";
import { getProjects } from "../services/projects.js";
import { createTask } from "../services/tasks.js";
import { Notice } from "./Feedback.jsx";

function BrandMark() {
  return (
    <span className="brand-mark" aria-hidden="true">
      <svg viewBox="0 0 32 32" role="img">
        <path d="M16 3 19.7 12.3 29 16l-9.3 3.7L16 29l-3.7-9.3L3 16l9.3-3.7L16 3Z" />
        <circle cx="24.8" cy="7.2" r="2.2" />
      </svg>
    </span>
  );
}

function NavigationIcon({ name }) {
  const paths = {
    overview: <><rect x="4" y="4" width="6" height="6" rx="1" /><rect x="14" y="4" width="6" height="6" rx="1" /><rect x="4" y="14" width="6" height="6" rx="1" /><rect x="14" y="14" width="6" height="6" rx="1" /></>,
    work: <><path d="M8 5H5v15h14V5h-3" /><path d="M9 3h6v4H9zM8 12h8M8 16h5" /></>,
    projects: <><path d="M3.5 7.5h7l2 2H20a1.5 1.5 0 0 1 1.5 1.5v7a1.5 1.5 0 0 1-1.5 1.5H4a1.5 1.5 0 0 1-1.5-1.5v-9A1.5 1.5 0 0 1 4 7.5Z" /><path d="M2.5 11h19" /></>,
    notifications: <><path d="M18 9a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4" /></>,
    search: <><circle cx="10.8" cy="10.8" r="6.8" /><path d="m16 16 5 5" /></>,
  };
  return <svg className="nav-icon" viewBox="0 0 24 24" aria-hidden="true">{paths[name]}</svg>;
}

const pageTitles = [
  ["/dashboard", "Overview"],
  ["/my-work", "My work"],
  ["/projects", "Projects"],
  ["/search", "Issue search"],
  ["/notifications", "Notifications"],
];

export default function Layout() {
  const { user, signOut } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [unreadCount, setUnreadCount] = useState(0);
  const [notificationError, setNotificationError] = useState("");
  const [projects, setProjects] = useState([]);
  const [projectError, setProjectError] = useState("");
  const [search, setSearch] = useState("");
  const [sidebarCollapsed, setSidebarCollapsed] = useState(() => localStorage.getItem("nexora-sidebar-collapsed") === "true");
  const [showQuickCreate, setShowQuickCreate] = useState(false);
  const [quickCreate, setQuickCreate] = useState({ project_id: "", title: "", description: "", issue_type: "Task", priority: "Medium" });
  const [quickCreateError, setQuickCreateError] = useState("");
  const [creating, setCreating] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const searchInput = useRef(null);

  useEffect(() => {
    const params = new URLSearchParams(location.search);
    setSearch(location.pathname === "/search" ? params.get("q") || "" : "");
  }, [location.pathname, location.search]);

  useEffect(() => {
    localStorage.setItem("nexora-sidebar-collapsed", String(sidebarCollapsed));
  }, [sidebarCollapsed]);

  useEffect(() => {
    const handleShortcut = (event) => {
      if (event.altKey || event.ctrlKey || event.metaKey) return;
      if (event.key === "Escape") {
        setShowQuickCreate(false);
        setProfileOpen(false);
        return;
      }
      const target = event.target;
      if (target instanceof HTMLElement && (
        target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName)
      )) return;
      if (event.key.toLowerCase() === "c") {
        event.preventDefault();
        setShowQuickCreate(true);
      }
      if (event.key === "/") {
        event.preventDefault();
        searchInput.current?.focus();
      }
    };
    window.addEventListener("keydown", handleShortcut);
    return () => window.removeEventListener("keydown", handleShortcut);
  }, []);

  useEffect(() => {
    let active = true;
    const refresh = () => {
      getNotifications()
        .then(({ data }) => {
          if (active) {
            setUnreadCount(data.unread_count);
            setNotificationError("");
          }
        })
        .catch((requestError) => {
          if (active) setNotificationError(errorMessage(requestError));
        });
    };
    refresh();
    window.addEventListener("nexora:notifications-updated", refresh);
    return () => {
      active = false;
      window.removeEventListener("nexora:notifications-updated", refresh);
    };
  }, [location.pathname]);

  useEffect(() => {
    let active = true;
    const refresh = () => {
      getProjects()
        .then(({ data }) => {
          if (active) {
            setProjects(data);
            setProjectError("");
          }
        })
        .catch((requestError) => {
          if (active) setProjectError(errorMessage(requestError));
        });
    };
    refresh();
    window.addEventListener("nexora:projects-updated", refresh);
    return () => {
      active = false;
      window.removeEventListener("nexora:projects-updated", refresh);
    };
  }, [location.pathname]);

  const agileTitle = location.pathname.includes("/agile/backlog") ? "Project backlog"
    : location.pathname.includes("/agile/active") ? "Active sprint"
      : location.pathname.includes("/agile/reports") ? "Sprint reports"
        : location.pathname.includes("/agile/settings") ? "Project settings" : "";
  const currentTitle = agileTitle ||
    pageTitles.find(([path]) => path !== "/projects" && location.pathname.startsWith(path))?.[1] ||
    (location.pathname === "/projects" ? "Projects" :
      location.pathname.startsWith("/tasks/") ? "Issue details" :
      location.pathname.startsWith("/projects/") ? "Project workspace" : "Workspace");

  const handleSearch = (event) => {
    event.preventDefault();
    const query = search.trim();
    if (!query) {
      navigate("/search");
      return;
    }
    const directQuery = /^(project|projectkey|status|priority|issuetype|type|assignee|component|sprint|labels|key|text|summary)\s*(=|!=|~|\bIN\b)/i.test(query);
    const jql = directQuery ? query : `text ~ "${query.replace(/\\/g, "\\\\").replace(/"/g, '\\"')}"`;
    navigate(`/search?q=${encodeURIComponent(jql)}`);
  };

  const submitQuickCreate = async (event) => {
    event.preventDefault();
    setCreating(true);
    setQuickCreateError("");
    try {
      const { data } = await createTask({
        ...quickCreate,
        project_id: Number(quickCreate.project_id),
      });
      setShowQuickCreate(false);
      setQuickCreate({ project_id: "", title: "", description: "", issue_type: "Task", priority: "Medium" });
      navigate(`/tasks/${data.id}`);
    } catch (requestError) {
      setQuickCreateError(errorMessage(requestError));
    } finally {
      setCreating(false);
    }
  };

  const handleSignOut = async () => {
    let message = "You have signed out.";
    try {
      await signOut();
    } catch {
      message = "Signed out on this device; the server could not revoke the session.";
    } finally {
      navigate("/login", { replace: true, state: { message } });
    }
  };

  return (
    <div className={`app-shell ${sidebarCollapsed ? "is-collapsed" : ""}`}>
      <aside className="sidebar">
        <div className="brand-row">
          <Link className="brand" to="/dashboard" aria-label="Nexora home">
            <BrandMark />
            <span>Nexora</span>
          </Link>
          <button className="sidebar-toggle" type="button" aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"} title={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"} onClick={() => setSidebarCollapsed((value) => !value)}>{sidebarCollapsed ? "›" : "‹"}</button>
        </div>
        <Link className="workspace-switcher" to="/projects">
          <span className="workspace-avatar">N</span>
          <span><strong>Your projects</strong><small>Shared team spaces</small></span>
          <span className="workspace-chevron" aria-hidden="true">↗</span>
        </Link>
        <div className="nav-caption">WORKSPACE</div>
        <nav className="main-nav" aria-label="Workspace navigation">
          <NavLink to="/dashboard"><NavigationIcon name="overview" />Overview</NavLink>
          <NavLink to="/my-work"><NavigationIcon name="work" />My work</NavLink>
          <NavLink to="/projects"><NavigationIcon name="projects" />Projects</NavLink>
          <NavLink to="/search"><NavigationIcon name="search" />Issue search</NavLink>
          <NavLink to="/notifications">
            <NavigationIcon name="notifications" />Notifications
            {unreadCount > 0 && <span className="nav-count">{unreadCount > 9 ? "9+" : unreadCount}</span>}
          </NavLink>
        </nav>
        <div className="sidebar-section-heading">
          <span>RECENT PROJECTS</span>
          <Link to="/projects" aria-label="Create a project">+</Link>
        </div>
        <nav className="sidebar-projects" aria-label="Recent projects">
          {projects.slice(0, 5).map((project) => (
            <NavLink className="sidebar-project-link" to={`/projects/${project.id}`} key={project.id} title={project.name}>
              <span className="project-dot">{project.name.trim().slice(0, 1).toUpperCase()}</span>
              <span className="sidebar-project-name">{project.name}</span>
            </NavLink>
          ))}
          {!projects.length && <span className="sidebar-project-empty">No projects yet</span>}
          <Link className="sidebar-project-link sidebar-all-projects" to="/projects">View all projects <span aria-hidden="true">→</span></Link>
        </nav>
        <div className="sidebar-spacer" />
        <div className="profile-menu-wrap">
          {profileOpen && <div className="profile-menu"><strong>{user?.name}</strong><span>{user?.email}</span><Link to="/my-work" onClick={() => setProfileOpen(false)}>My work</Link><button type="button" onClick={handleSignOut}>Sign out</button></div>}
          <button className="user-card" type="button" aria-expanded={profileOpen} onClick={() => setProfileOpen((value) => !value)}>
            <span className="avatar">{user?.name?.slice(0, 1).toUpperCase()}</span>
            <span className="user-meta"><strong>{user?.name}</strong><span>{user?.email}</span></span>
            <span className="profile-chevron">⌄</span>
          </button>
        </div>
      </aside>
      <main className="main-area">
        <header className="topbar">
          <div className="topbar-breadcrumb"><span>Workspace</span><span>/</span><strong>{currentTitle}</strong></div>
          <div className="topbar-actions">
            <form className="global-search" role="search" onSubmit={handleSearch}>
              <span aria-hidden="true">⌕</span>
              <input ref={searchInput} aria-label="Search all your issues" placeholder="Search issues..." value={search} onChange={(event) => setSearch(event.target.value)} />
              <kbd>/</kbd>
            </form>
            <Link className="icon-button notification-button" to="/notifications" aria-label={`Notifications${unreadCount ? `, ${unreadCount} unread` : ""}`}>
              <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M18 9a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4" /></svg>
              {unreadCount > 0 && <i />}
            </Link>
            <button className="button button-primary topbar-create" type="button" onClick={() => {
              setQuickCreate((current) => ({ ...current, project_id: current.project_id || String(projects[0]?.id || "") }));
              setQuickCreateError("");
              setShowQuickCreate(true);
            }}>Create issue <span>+</span></button>
          </div>
        </header>
        <div className="page-content"><Notice>{projectError}</Notice><Notice>{notificationError}</Notice><Outlet /></div>
      </main>
      {showQuickCreate && <div className="quick-create-backdrop" role="presentation" onMouseDown={(event) => {
        if (event.target === event.currentTarget) setShowQuickCreate(false);
      }}>
        <form className="quick-create-dialog panel" role="dialog" aria-modal="true" aria-labelledby="quick-create-title" onSubmit={submitQuickCreate}>
          <div className="section-title-row"><div><div className="eyebrow">QUICK CREATE · PRESS C ANYTIME</div><h2 id="quick-create-title">Create issue</h2></div><button type="button" className="icon-button" aria-label="Close create issue dialog" onClick={() => setShowQuickCreate(false)}>×</button></div>
          {quickCreateError && <Notice>{quickCreateError}</Notice>}
          {projects.length ? <>
            <label>Project<select required value={quickCreate.project_id} onChange={(event) => setQuickCreate({ ...quickCreate, project_id: event.target.value })}>{projects.map((project) => <option value={project.id} key={project.id}>{project.key} · {project.name}</option>)}</select></label>
            <label>Issue type<select value={quickCreate.issue_type} onChange={(event) => setQuickCreate({ ...quickCreate, issue_type: event.target.value })}><option>Task</option><option>Bug</option><option>Story</option><option>Epic</option></select></label>
            <label>Summary<input autoFocus required maxLength={200} value={quickCreate.title} onChange={(event) => setQuickCreate({ ...quickCreate, title: event.target.value })} placeholder="What needs to be done?" /></label>
            <label>Description<textarea rows="3" maxLength={10000} value={quickCreate.description} onChange={(event) => setQuickCreate({ ...quickCreate, description: event.target.value })} placeholder="Add context or acceptance criteria..." /></label>
            <label>Priority<select value={quickCreate.priority} onChange={(event) => setQuickCreate({ ...quickCreate, priority: event.target.value })}><option>Low</option><option>Medium</option><option>High</option></select></label>
            <div className="quick-create-footer"><span className="helper-text">Shortcuts: C to create, / to search.</span><button className="button button-primary" disabled={creating || !quickCreate.project_id || !quickCreate.title.trim()}>Create issue</button></div>
          </> : <div><p className="muted">Create a project before adding issues.</p><Link className="button button-primary" to="/projects" onClick={() => setShowQuickCreate(false)}>Open projects</Link></div>}
        </form>
      </div>}
    </div>
  );
}
