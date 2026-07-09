const { ensureStudent, getUser } = require("../../utils/auth");
const noticeApi = require("../../api/notice");

Page({
  data: {
    user: {},
    unreadCount: 0
  },
  onShow() {
    if (!ensureStudent()) return;
    this.setData({ user: getUser() || {} });
    this.loadUnread();
  },
  async loadUnread() {
    try {
      const res = await noticeApi.unreadCount();
      this.setData({ unreadCount: (res.data && res.data.count) || 0 });
    } catch (_e) {
      this.setData({ unreadCount: 0 });
    }
  },
  go(e) {
    const url = e.currentTarget.dataset.url;
    if (!url) return;
    const tabPages = ["/pages/task/task", "/pages/attendance/attendance", "/pages/profile/profile"];
    if (tabPages.includes(url)) {
      wx.switchTab({ url });
      return;
    }
    wx.navigateTo({ url });
  }
});
