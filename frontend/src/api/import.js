import http from "./http";

export const previewImportApi = (file) => {
  const formData = new FormData();
  formData.append("file", file);
  return http.post("/api/users/import/preview", formData, {
    headers: { "Content-Type": "multipart/form-data" }
  });
};

export const commitImportApi = (payload) => http.post("/api/users/import/commit", payload);

export const getErrorExportUrl = (token) => `/api/users/import/errors/${token}`;

export const downloadImportTemplateApi = () =>
  http.get("/api/users/import/template", { responseType: "blob" });
