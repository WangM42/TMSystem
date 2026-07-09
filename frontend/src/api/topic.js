import http from "./http";

const extractList = (payload) => {
  if (Array.isArray(payload)) return payload;
  return payload?.items || payload?.list || payload?.rows || payload?.data || [];
};

export const listOutlinesApi = async (params = {}) => {
  const res = await http.get("/api/topic/outlines", { params });
  return {
    ...res,
    data: extractList(res.data),
    pagination: Array.isArray(res.data) ? null : res.data
  };
};
export const mySelectedOutlineApi = () => http.get("/api/topic/outlines/my-selected");
export const saveOutlineApi = (payload) => http.post("/api/topic/outlines", payload);
export const deleteOutlineApi = (id) => http.delete(`/api/topic/outlines/${id}`);
export const importOutlineExcelApi = (file) => {
  const fd = new FormData();
  fd.append("file", file);
  return http.post("/api/topic/outlines/import-excel", fd, {
    headers: { "Content-Type": "multipart/form-data" }
  });
};
export const previewOutlineWordApi = (file) => {
  const fd = new FormData();
  fd.append("file", file);
  return http.post("/api/topic/outlines/import-word", fd, {
    headers: { "Content-Type": "multipart/form-data" },
    timeout: 120000
  });
};
export const commitOutlineWordImportApi = (token) =>
  http.post("/api/topic/outlines/import-word/commit", { token });
export const commitOutlineImportApi = (token) =>
  http.post("/api/topic/outlines/import-excel/commit", { token });
export const downloadOutlineTemplateApi = () =>
  http.get("/api/topic/outlines/template", { responseType: "blob" });

export const listIndicatorsApi = (params) => http.get("/api/topic/indicators", { params });
export const addIndicatorApi = (payload) => http.post("/api/topic/indicators", payload);
export const editIndicatorApi = (id, payload) => http.put(`/api/topic/indicators/${id}`, payload);
export const delIndicatorApi = (id) => http.delete(`/api/topic/indicators/${id}`);
export const importIndicatorExcelApi = (file, outlineId) => {
  const fd = new FormData();
  fd.append("file", file);
  fd.append("outline_id", String(outlineId));
  return http.post("/api/topic/indicators/import-excel", fd, {
    headers: { "Content-Type": "multipart/form-data" }
  });
};
export const previewIndicatorExcelApi = (file, outlineId) => {
  const fd = new FormData();
  fd.append("file", file);
  fd.append("outline_id", String(outlineId));
  return http.post("/api/topic/indicators/import-excel/preview", fd, {
    headers: { "Content-Type": "multipart/form-data" }
  });
};
export const commitIndicatorImportApi = (token) =>
  http.post("/api/topic/indicators/import-excel/commit", { token });
export const downloadIndicatorTemplateApi = () =>
  http.get("/api/topic/indicators/template", { responseType: "blob" });

export const listTopicsApi = (params) => http.get("/api/topic/topics", { params });
export const exportTopicsApi = () => http.get("/api/topic/topics/export", { responseType: "blob" });
export const exportSelectionStatsApi = () =>
  http.get("/api/topic/selections/export", { responseType: "blob" });
export const exportOutlineIndicatorsApi = () =>
  http.get("/api/topic/outlines-indicators/export", { responseType: "blob" });
export const exportAllTopicDataApi = () =>
  http.get("/api/topic/export-all", { responseType: "blob" });
export const createTopicApi = (payload) => http.post("/api/topic/topics", payload);
export const assignTopicToTeamApi = (topicId, team_id) =>
  http.post(`/api/topic/topics/${topicId}/assign-team`, { team_id });
export const updateTopicApi = (id, payload) => http.put(`/api/topic/topics/${id}`, payload);
export const deleteTopicApi = (id) => http.delete(`/api/topic/topics/${id}`);

export const submitSelectionApi = (topic_id) => http.post("/api/topic/selections", { topic_id });
export const cancelSelectionApi = () => http.post("/api/topic/selections/cancel");
export const mySelectionApi = () => http.get("/api/topic/selections/my");
export const listSelectionsApi = (params = {}) => http.get("/api/topic/selections", { params });
export const reviewSelectionApi = (id, action, reason = "") =>
  http.post(`/api/topic/selections/${id}/review`, { action, reason });
