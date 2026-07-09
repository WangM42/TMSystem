const { getUser } = require("./utils/auth");

App({
  globalData: {
    user: null
  },
  onLaunch: function () {
    try {
      var user = getUser();
      if (user) {
        this.globalData.user = user;
      }
    } catch (_e) {}
  }
});
