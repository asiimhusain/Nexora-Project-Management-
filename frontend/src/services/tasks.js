import api from "./api.js";

export const getTasks = (params) => api.get("/tasks", { params });
export const getMyTasks = (params) => api.get("/tasks/mine", { params });
export const createTask = (data) => api.post("/tasks", data);
export const getTask = (id) => api.get(`/tasks/${id}`);
export const updateTask = (id, data) => api.patch(`/tasks/${id}`, data);
export const deleteTask = (id) => api.delete(`/tasks/${id}`);
