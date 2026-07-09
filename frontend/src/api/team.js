import http from "./http";

export const createTeamApi = (payload) => http.post("/api/teams", payload);
export const myTeamApi = () => http.get("/api/teams/my");
export const joinTeamApi = (invite_code) => http.post("/api/teams/join", { invite_code });
export const updateTeamApi = (id, payload) => http.put(`/api/teams/${id}`, payload);
export const removeTeamMemberApi = (id, member_user_id) =>
  http.post(`/api/teams/${id}/remove-member`, { member_user_id });
export const changeTeamLeaderApi = (id, new_leader_user_id) =>
  http.post(`/api/teams/${id}/change-leader`, { new_leader_user_id });
export const submitTeamReviewApi = (id) => http.post(`/api/teams/${id}/submit-review`);

export const reviewTeamsApi = (status = "", page = 1, page_size = 5) =>
  http.get("/api/teams/review", { params: { status, page, page_size } });
export const reviewTeamGroupsApi = (group_by = "class", status = "", page = 1, page_size = 5) =>
  http.get("/api/teams/review/groups", { params: { group_by, status, page, page_size } });
export const reviewTeamApi = (id, action, reason = "") =>
  http.post(`/api/teams/${id}/review`, { action, reason });
export const teamMembersApi = (id) => http.get(`/api/teams/${id}/members`);
export const adjustTeamMemberApi = (id, user_id, target_team_id) =>
  http.post(`/api/teams/${id}/adjust-member`, { user_id, target_team_id });
export const unassignedStudentsApi = (page = 1, page_size = 5) =>
  http.get("/api/teams/review/unassigned-students", { params: { page, page_size } });
export const assignUnassignedStudentApi = (id, user_id) =>
  http.post(`/api/teams/${id}/assign-unassigned-student`, { user_id });
export const listAdminTeamsApi = (status = "") =>
  http.get("/api/teams/admin/list", { params: { status } });
export const teamStatisticsApi = () => http.get("/api/teams/admin/statistics");
export const exportTeamsApi = () =>
  http.get("/api/teams/admin/export", {
    responseType: "blob"
  });
export const forceDissolveTeamApi = (teamId, reason) =>
  http.post(`/api/teams/admin/${teamId}/force-dissolve`, { reason });
