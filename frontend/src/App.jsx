import { Navigate, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout.jsx";
import ProtectedRoute from "./components/ProtectedRoute.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import { LoginPage, RegisterPage } from "./pages/AuthPages.jsx";
import NotFound from "./pages/NotFound.jsx";
import ProjectDetails from "./pages/ProjectDetails.jsx";
import Projects from "./pages/Projects.jsx";
import TaskDetails from "./pages/TaskDetails.jsx";
import MyWork from "./pages/MyWork.jsx";
import Notifications from "./pages/Notifications.jsx";
import ProjectAgile from "./pages/ProjectAgile.jsx";
import IssueSearch from "./pages/IssueSearch.jsx";

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route element={<ProtectedRoute />}>
        <Route element={<Layout />}>
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/my-work" element={<MyWork />} />
          <Route path="/projects" element={<Projects />} />
          <Route path="/projects/:projectId" element={<ProjectDetails />} />
          <Route path="/projects/:projectId/agile/:view" element={<ProjectAgile />} />
          <Route path="/tasks/:taskId" element={<TaskDetails />} />
          <Route path="/search" element={<IssueSearch />} />
          <Route path="/notifications" element={<Notifications />} />
          <Route path="/" element={<Navigate to="/dashboard" replace />} />
        </Route>
      </Route>
      <Route path="*" element={<NotFound />} />
    </Routes>
  );
}
