const { request } = require("../utils/request");

module.exports = {
  myGrade: () => request({ url: "/api/grades/my" })
};
