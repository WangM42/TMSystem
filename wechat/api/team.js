const { request } = require("../utils/request");

module.exports = {
  myTeam: () => request({ url: "/api/teams/my" }),
  createTeam: (data) => request({ url: "/api/teams", method: "POST", data }),
  joinTeam: (invite_code) => request({ url: "/api/teams/join", method: "POST", data: { invite_code } }),
  updateTeam: (id, data) => request({ url: `/api/teams/${id}`, method: "PUT", data }),
  submitReview: (id) => request({ url: `/api/teams/${id}/submit-review`, method: "POST" })
};
