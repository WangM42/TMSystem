var DEFAULT_API_BASE = "http://127.0.0.1:5000";

Page({
  data: {
    username: "",
    password: "",
    loading: false,
    errorMsg: "",
    apiBase: DEFAULT_API_BASE
  },

  onLoad: function () {
    try {
      var config = require("../../config/index");
      if (config && config.baseUrl) {
        this.setData({ apiBase: config.baseUrl });
      }
    } catch (_e) {}
  },

  onShow: function () {
    try {
      var auth = require("../../utils/auth");
      var user = auth.getUser();
      if (auth.isLoggedIn() && user && user.role === "student") {
        wx.switchTab({ url: "/pages/index/index" });
      }
    } catch (_e) {}
  },

  onUsername: function (e) {
    this.setData({ username: e.detail.value });
  },

  onPassword: function (e) {
    this.setData({ password: e.detail.value });
  },

  handleLogin: function () {
    var that = this;
    var username = this.data.username;
    var password = this.data.password;
    if (!username || !password) {
      this.setData({ errorMsg: "请输入用户名和密码" });
      return;
    }
    this.setData({ loading: true, errorMsg: "" });
    var authApi = require("../../api/auth");
    var saveSession = require("../../utils/auth").saveSession;
    authApi
      .login(username.trim(), password)
      .then(function (res) {
        var payload = res.data || {};
        if (!payload.user || payload.user.role !== "student") {
          throw new Error("仅学生账号可登录小程序");
        }
        saveSession(payload.token, payload.user);
        wx.switchTab({ url: "/pages/index/index" });
      })
      .catch(function (error) {
        that.setData({ errorMsg: (error && error.message) || "登录失败" });
      })
      .then(function () {
        that.setData({ loading: false });
      });
  }
});
