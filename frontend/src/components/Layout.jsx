import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";

export default function Layout() {
  const { user, signOut } = useAuth();
  const navigate = useNavigate();

  const handleSignOut = async () => {
    try {
      await signOut();
    } catch {
      window.alert("You were signed out on this device, but the server could not revoke the session.");
    } finally {
      navigate("/login", { replace: true });
    }
  };

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <NavLink className="brand" to="/dashboard">
          <span className="brand-icon">T</span>
          <span>taskflow</span>
        </NavLink>
        <div className="nav-caption">WORKSPACE</div>
        <nav className="main-nav" aria-label="Main navigation">
          <NavLink to="/dashboard"><span className="nav-icon">⌂</span> Overview</NavLink>
          <NavLink to="/projects"><span className="nav-icon">▦</span> Projects</NavLink>
        </nav>
        <div className="sidebar-bottom">
          <div className="user-card">
            <div className="avatar">{user?.name?.slice(0, 1).toUpperCase()}</div>
            <div className="user-meta">
              <strong>{user?.name}</strong>
              <span>{user?.email}</span>
            </div>
          </div>
          <button className="signout-button" onClick={handleSignOut} type="button">
            ↪ <span>Sign out</span>
          </button>
        </div>
      </aside>
      <main className="main-area">
        <header className="topbar">
          <span className="topbar-label">Workspace / <strong>Projects</strong></span>
          <div className="topbar-right">
            <span className="online-dot" /> All systems operational
          </div>
        </header>
        <div className="page-content"><Outlet /></div>
      </main>
    </div>
  );
}
