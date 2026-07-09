import http from "./http";

export const listUsersApi = (params) => http.get("/api/users", { params });
export const createUserApi = (payload) => http.post("/api/users", payload);
export const updateUserApi = (id, payload) => http.put(`/api/users/${id}`, payload);
export const deleteUserApi = (id) => http.delete(`/api/users/${id}`);
export const resetPasswordApi = (id, password) =>
  http.post(`/api/users/${id}/reset-password`, { password });
export const setUserActiveApi = (id, is_active) =>
  http.post(`/api/users/${id}/set-active`, { is_active });
