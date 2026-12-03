import api from "./api.js";

export const getProjectComponents = (projectId) =>
  api.get(`/projects/${projectId}/components`);
export const createProjectComponent = (projectId, data) =>
  api.post(`/projects/${projectId}/components`, data);
export const deleteProjectComponent = (projectId, componentId) =>
  api.delete(`/projects/${projectId}/components/${componentId}`);
export const getSprints = (projectId) => api.get(`/projects/${projectId}/sprints`);
export const createSprint = (projectId, data) =>
  api.post(`/projects/${projectId}/sprints`, data);
export const getBacklog = (projectId) =>
  api.get(`/projects/${projectId}/backlog`);
export const getSprintIssues = (sprintId) =>
  api.get(`/sprints/${sprintId}/issues`);
export const startSprint = (sprintId) => api.post(`/sprints/${sprintId}/start`);
export const completeSprint = (sprintId) =>
  api.post(`/sprints/${sprintId}/complete`);
export const getSprintBurndown = (sprintId) =>
  api.get(`/sprints/${sprintId}/burndown`);
export const searchIssues = (jql, params = {}) =>
  api.get("/issues/search", { params: { jql, ...params } });
export const getSavedFilters = () => api.get("/filters");
export const createSavedFilter = (data) => api.post("/filters", data);
export const deleteSavedFilter = (filterId) => api.delete(`/filters/${filterId}`);
export const getTaskLinks = (taskId) => api.get(`/tasks/${taskId}/links`);
export const createTaskLink = (taskId, data) =>
  api.post(`/tasks/${taskId}/links`, data);
export const deleteTaskLink = (linkId) => api.delete(`/task-links/${linkId}`);
