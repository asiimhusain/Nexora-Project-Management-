import api from "./api.js";

export const getProjects = () => api.get("/projects");
export const createProject = (data) => api.post("/projects", data);
export const getProject = (id) => api.get(`/projects/${id}`);
export const updateProject = (id, data) => api.patch(`/projects/${id}`, data);
export const deleteProject = (id) => api.delete(`/projects/${id}`);
export const addMember = (id, email) => api.post(`/projects/${id}/members`, { email });
export const removeMember = (projectId, userId) =>
  api.delete(`/projects/${projectId}/members/${userId}`);
