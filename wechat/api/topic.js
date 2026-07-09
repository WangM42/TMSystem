const { request } = require("../utils/request");

module.exports = {
  listTopics: (params) => request({ url: "/api/topic/topics", data: params }),
  mySelection: () => request({ url: "/api/topic/selections/my" }),
  submitSelection: (topic_id) =>
    request({ url: "/api/topic/selections", method: "POST", data: { topic_id } }),
  cancelSelection: () => request({ url: "/api/topic/selections/cancel", method: "POST" }),
  mySelectedOutline: () => request({ url: "/api/topic/outlines/my-selected" })
};
