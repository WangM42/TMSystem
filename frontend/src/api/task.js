import http from "./http";

export const createTaskApi = (payload) => http.post("/api/tasks", payload);
export const listTasksApi = (params = {}) => http.get("/api/tasks", { params });
export const updateTaskApi = (id, payload) => http.put(`/api/tasks/${id}`, payload);
export const deleteTaskApi = (id) => http.delete(`/api/tasks/${id}`);
export const submitTaskApi = (taskId, payload) => {
  const fd = new FormData();
  fd.append("content", payload.content || "");
  (payload.files || []).forEach((f) => fd.append("files", f));
  return http.post(`/api/tasks/${taskId}/submit`, fd, {
    headers: { "Content-Type": "multipart/form-data" }
  });
};
export const withdrawTaskApi = (taskId) => http.post(`/api/tasks/${taskId}/withdraw`);
export const overdueRemindersApi = () => http.get("/api/tasks/reminders/overdue");
export const taskProgressApi = (taskId) => http.get(`/api/tasks/${taskId}/progress`);
export const teamTaskPanelApi = (params = {}) => http.get("/api/tasks/team-panel", { params });
export const replySubmissionApi = (submissionId, payload) =>
  http.post(`/api/tasks/submissions/${submissionId}/reply`, payload);
export const rejectSubmissionApi = (submissionId, feedback) =>
  http.post(`/api/tasks/submissions/${submissionId}/reject`, { feedback });
export const completeFeedbackApi = (submissionId) =>
  http.post(`/api/tasks/submissions/${submissionId}/feedback-complete`);
export const getSubmissionFileUrl = (submissionId, fileIndex) =>
  `/api/tasks/submissions/${submissionId}/files/${fileIndex}`;
export const downloadSubmissionFileApi = (submissionId, fileIndex) =>
  http.get(`/api/tasks/submissions/${submissionId}/files/${fileIndex}`, {
    responseType: "blob"
  });
export const checkSubmissionFileApi = (submissionId, fileIndex) =>
  http.get(`/api/tasks/submissions/${submissionId}/files/${fileIndex}/doc-check`);
export const createTeamMemberTaskApi = (payload) => http.post("/api/tasks/team-member", payload);
export const listTeamMemberTasksApi = () => http.get("/api/tasks/team-member");
export const submitTeamMemberTaskApi = (taskId, payload) => {
  const fd = new FormData();
  fd.append("content", payload.content || "");
  (payload.files || []).forEach((f) => fd.append("files", f));
  return http.post(`/api/tasks/team-member/${taskId}/submit`, fd, {
    headers: { "Content-Type": "multipart/form-data" }
  });
};
export const withdrawTeamMemberTaskApi = (taskId) =>
  http.post(`/api/tasks/team-member/${taskId}/withdraw`);
export const reviewTeamMemberTaskApi = (taskId, action, feedback = "") =>
  http.post(`/api/tasks/team-member/${taskId}/review`, { action, feedback });
export const downloadTeamMemberTaskFileApi = (taskId, fileIndex) =>
  http.get(`/api/tasks/team-member/${taskId}/files/${fileIndex}`, { responseType: "blob" });
export const deleteTeamMemberTaskApi = (taskId) => http.delete(`/api/tasks/team-member/${taskId}`);
