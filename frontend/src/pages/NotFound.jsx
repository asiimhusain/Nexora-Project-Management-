import { Link } from "react-router-dom";

export default function NotFound() {
  return <main className="not-found"><span>404</span><h1>This page wandered off.</h1><p>The page you’re looking for doesn’t exist or you may not have access.</p><Link className="button button-primary" to="/dashboard">Back to dashboard</Link></main>;
}
