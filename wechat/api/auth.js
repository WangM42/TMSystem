const { request } = require("../utils/request");

module.exports = {
  login: (username, password) =>
    request({ url: "/api/auth/login", method: "POST", data: { username, password } }),
  profile: () => request({ url: "/api/auth/me" }),
  logout: () => request({ url: "/api/auth/logout", method: "POST" })
};
