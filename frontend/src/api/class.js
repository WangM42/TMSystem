import http from "./http";

export const listClassesApi = () => http.get("/api/classes");
export const createClassApi = (payload) => http.post("/api/classes", payload);
export const updateClassApi = (id, payload) => http.put(`/api/classes/${id}`, payload);
export const deleteClassApi = (id) => http.delete(`/api/classes/${id}`);
export const classMembersApi = (id) => http.get(`/api/classes/${id}/members`);
