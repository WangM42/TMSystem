const authApi = require("../../api/auth");
const { ensureStudent, getUser, clearSession } = require("../../utils/auth");

Page({
  data: { user: {} },
  onShow() {
    if (!ensureStudent()) return;
    this.setData({ user: getUser() || {} });
  },
  go(e) {
    wx.navigateTo({ url: e.currentTarget.dataset.url });
  },
  async handleLogout() {
    try {
      await authApi.logout();
    } catch (_e) {}
    clearSession();
    wx.reLaunch({ url: "/pages/login/login" });
  }
});
