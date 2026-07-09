const { request } = require("../utils/request");

module.exports = {
  listMessages: () => request({ url: "/api/notices/messages" }),
  unreadCount: () => request({ url: "/api/notices/messages/unread-count" }),
  markRead: (id) => request({ url: `/api/notices/messages/${id}/read`, method: "POST" })
};
