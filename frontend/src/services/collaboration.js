import api from "./api.js";

export const getProjectActivity = (projectId, limit = 30) =>
  api.get(`/projects/${projectId}/activity`, { params: { limit } });
export const getTaskComments = (taskId) => api.get(`/tasks/${taskId}/comments`);
export const addTaskComment = (taskId, body) =>
  api.post(`/tasks/${taskId}/comments`, { body });
export const getChecklist = (taskId) => api.get(`/tasks/${taskId}/checklist`);
export const addChecklistItem = (taskId, text) =>
  api.post(`/tasks/${taskId}/checklist`, { text });
export const updateChecklistItem = (taskId, itemId, data) =>
  api.patch(`/tasks/${taskId}/checklist/${itemId}`, data);
export const deleteChecklistItem = (taskId, itemId) =>
  api.delete(`/tasks/${taskId}/checklist/${itemId}`);
export const getAttachments = (taskId) => api.get(`/tasks/${taskId}/attachments`);
export const uploadAttachment = (taskId, file) => {
  const form = new FormData();
  form.append("file", file);
  return api.post(`/tasks/${taskId}/attachments`, form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
};
export const fetchAttachment = (taskId, attachmentId) =>
  api.get(`/tasks/${taskId}/attachments/${attachmentId}/download`, {
    responseType: "blob",
  });
export const deleteAttachment = (taskId, attachmentId) =>
  api.delete(`/tasks/${taskId}/attachments/${attachmentId}`);
export const getNotifications = (params = {}) =>
  api.get("/notifications", { params });
export const markNotificationRead = (id) => api.patch(`/notifications/${id}/read`);
export const markAllNotificationsRead = () => api.patch("/notifications/read-all");
