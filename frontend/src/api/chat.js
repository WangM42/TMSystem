import http from "./http";

export const listChatMessagesApi = (scope, limit = 100) =>
  http.get("/api/chat/messages", { params: { scope, limit } });

export const postChatMessageApi = (scope, content) =>
  http.post("/api/chat/messages", { scope, content });
