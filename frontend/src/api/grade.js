import http from "./http";

export const listGradesApi = (params = {}) => http.get("/api/grades", { params });
export const exportGradesDimensionApi = (kind) =>
  http.get("/api/grades/export-dimension", {
    params: { kind },
    responseType: "blob"
  });
export const upsertGradeApi = (teamId, payload) => http.post(`/api/grades/team/${teamId}/scores`, payload);
export const upsertMemberGradeApi = (teamId, userId, payload) =>
  http.post(`/api/grades/team/${teamId}/member/${userId}/score`, payload);
export const recalculateGradesApi = () => http.post("/api/grades/recalculate");
export const myGradeApi = () => http.get("/api/grades/my");

export const getGradeAnalysisDashboardApi = (outlineId) =>
  http.get("/api/grades/analysis/dashboard", {
    params: outlineId != null && outlineId !== "" ? { outline_id: outlineId } : {}
  });

export const downloadGradeAnalysisReportApi = (outlineId, achieveExpect) => {
  const params = {};
  if (outlineId != null && outlineId !== "") {
    params.outline_id = outlineId;
  }
  if (achieveExpect != null && achieveExpect !== "") {
    params.achieve_expect = achieveExpect;
  }
  return http.get("/api/grades/analysis/report.xlsx", {
    params,
    responseType: "blob"
  });
};
