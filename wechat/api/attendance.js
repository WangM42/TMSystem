const { request } = require("../utils/request");

module.exports = {
  listRules: () => request({ url: "/api/attendance/rules/student" }),
  checkin: (ruleId, checkin_code) =>
    request({
      url: `/api/attendance/rules/${ruleId}/checkin`,
      method: "POST",
      data: { checkin_code }
    })
};
