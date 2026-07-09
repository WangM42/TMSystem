import http from "./http";

export const uploadAchievementApi = (file, onUploadProgress) => {
  const fd = new FormData();
  fd.append("file", file);
  return http.post("/api/achievements/upload", fd, {
    headers: { "Content-Type": "multipart/form-data" },
    onUploadProgress
  });
};

export const uploadAchievementPackageApi = (payload, onUploadProgress) => {
  const fd = new FormData();
  fd.append("document", payload.document);
  fd.append("source", payload.source);
  fd.append("video", payload.video);
  fd.append("ppt", payload.ppt);
  return http.post("/api/achievements/upload-package", fd, {
    headers: { "Content-Type": "multipart/form-data" },
    onUploadProgress
  });
};

export const reuploadAchievementApi = (file, onUploadProgress) => {
  const fd = new FormData();
  fd.append("file", file);
  return http.put("/api/achievements/reupload", fd, {
    headers: { "Content-Type": "multipart/form-data" },
    onUploadProgress
  });
};

export const submitAchievementApi = () => http.post("/api/achievements/submit");
export const submitAchievementToLeaderApi = () => http.post("/api/achievements/submit-to-leader");
export const leaderReceiveAchievementApi = (versionId) =>
  http.post("/api/achievements/leader-receive", { version_id: versionId });
export const leaderMemberSubmissionsApi = () => http.get("/api/achievements/leader/member-submissions");
export const leaderRejectMemberSubmissionApi = (versionId) =>
  http.post(`/api/achievements/leader/member-submissions/${versionId}/reject`);
export const myAchievementApi = () => http.get("/api/achievements/me");
export const deleteAchievementApi = (id) => http.delete(`/api/achievements/${id}`);
export const deleteAchievementVersionApi = (versionId) =>
  http.delete(`/api/achievements/versions/${versionId}`);

export const reviewListAchievementApi = (params = {}) =>
  http.get("/api/achievements/review-list", { params });
export const reviewAchievementApi = (id, payload) => http.post(`/api/achievements/${id}/review`, payload);
export const receiveAchievementApi = (id) => http.post(`/api/achievements/${id}/receive`);
export const rejectAchievementApi = (id, comment) =>
  http.post(`/api/achievements/${id}/reject`, { comment });
export const archiveAchievementApi = (id, category) =>
  http.post(`/api/achievements/${id}/archive`, { category });
export const achievementLibraryApi = () => http.get("/api/achievements/library");
export const deleteAchievementFromLibraryApi = (id) =>
  http.delete(`/api/achievements/library/${id}`);
export const setAchievementShowcaseApi = (id, payload) =>
  http.post(`/api/achievements/${id}/showcase`, payload);
export const achievementShowcaseApi = () => http.get("/api/achievements/showcase");

export const downloadAchievementApi = (id, fileKey) =>
  http.get(`/api/achievements/${id}/download`, {
    responseType: "blob",
    params: fileKey ? { file_key: fileKey } : undefined
  });
export const downloadAchievementVersionApi = (versionId) =>
  http.get(`/api/achievements/versions/${versionId}/download`, { responseType: "blob" });
export const previewAchievementVersionApi = (versionId) =>
  http.get(`/api/achievements/versions/${versionId}/preview`, { responseType: "blob" });
export const previewAchievementApi = (id, fileKey) =>
  http.get(`/api/achievements/${id}/preview`, {
    responseType: "blob",
    params: fileKey ? { file_key: fileKey } : undefined
  });
export const checkAchievementDocumentApi = (id) => http.get(`/api/achievements/${id}/doc-check`);
