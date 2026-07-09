import http from "./http";

export const listDocCheckLibraryApi = (params) => http.get("/api/doc-check/library", { params });

export const uploadDocCheckLibraryApi = (file, title) => {
  const fd = new FormData();
  fd.append("file", file);
  if (title) fd.append("title", title);
  return http.post("/api/doc-check/library", fd, {
    headers: { "Content-Type": "multipart/form-data" }
  });
};

export const deleteDocCheckLibraryApi = (id) => http.delete(`/api/doc-check/library/${id}`);

export const runDocCheckApi = (file) => {
  const fd = new FormData();
  fd.append("file", file);
  return http.post("/api/doc-check/check", fd, {
    headers: { "Content-Type": "multipart/form-data" }
  });
};
