import http from "./http";

export const createAttendanceRuleApi = (payload) => http.post("/api/attendance/rules", payload);
export const updateAttendanceRuleApi = (ruleId, payload) =>
  http.put(`/api/attendance/rules/${ruleId}`, payload);
export const deleteAttendanceRuleApi = (ruleId) => http.delete(`/api/attendance/rules/${ruleId}`);
export const listAttendanceRulesApi = () => http.get("/api/attendance/rules");
export const listAttendanceRulesForStudentApi = () => http.get("/api/attendance/rules/student");
export const checkinAttendanceApi = (ruleId, checkinCode) =>
  http.post(`/api/attendance/rules/${ruleId}/checkin`, { checkin_code: checkinCode });
export const listAttendanceRecordsApi = (ruleId) => http.get(`/api/attendance/rules/${ruleId}/records`);
export const attendanceStatsApi = (period, date) =>
  http.get("/api/attendance/stats", { params: { period, date } });
export const exportAttendanceStatsApi = (period, date) =>
  http.get("/api/attendance/stats/export", {
    params: { period, date },
    responseType: "blob"
  });
