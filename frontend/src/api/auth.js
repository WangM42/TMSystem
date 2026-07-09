import http from "./http";

export const loginApi = (payload) => http.post("/api/auth/login", payload);
export const registerStudentApi = (payload) =>
  http.post("/api/auth/register/student", payload);
export const registerTeacherApi = (payload) =>
  http.post("/api/auth/register/teacher", payload);
export const profileApi = () => http.get("/api/auth/me");
export const updateProfileApi = (payload) => http.put("/api/auth/me", payload);
export const changePasswordApi = (payload) => http.post("/api/auth/change-password", payload);
export const uploadAvatarApi = (file) => {
  const fd = new FormData();
  fd.append("file", file);
  return http.post("/api/auth/avatar", fd, {
    headers: { "Content-Type": "multipart/form-data" }
  });
};
export const getAvatarApi = (userId) =>
  http.get(`/api/auth/avatar/${userId}`, { responseType: "blob" });
export const logoutApi = () => http.post("/api/auth/logout");
