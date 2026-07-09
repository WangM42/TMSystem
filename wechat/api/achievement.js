const { request, uploadFile } = require("../utils/request");

module.exports = {
  myAchievement: () => request({ url: "/api/achievements/me" }),
  submitAchievement: () => request({ url: "/api/achievements/submit", method: "POST" }),
  submitToLeader: () => request({ url: "/api/achievements/submit-to-leader", method: "POST" }),
  uploadFile: (filePath) => uploadFile("/api/achievements/upload", filePath, {}, "file")
};
