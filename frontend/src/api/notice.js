import http from "./http";

export const publishNoticeApi = (payload) => http.post("/api/notices", payload);
export const listNoticesApi = () => http.get("/api/notices");
export const listMyMessagesApi = () => http.get("/api/notices/messages");
export const unreadMessageCountApi = () => http.get("/api/notices/messages/unread-count");
export const markMessageReadApi = (messageId) => http.post(`/api/notices/messages/${messageId}/read`);
export const deleteMessageApi = (messageId) => http.delete(`/api/notices/messages/${messageId}`);
