const noticeApi = require("../../api/notice");
const { ensureStudent } = require("../../utils/auth");

Page({
  data: { messages: [] },
  onShow() {
    if (!ensureStudent()) return;
    this.loadMessages();
  },
  async loadMessages() {
    try {
      const res = await noticeApi.listMessages();
      const payload = res.data;
      const messages = Array.isArray(payload) ? payload : (payload && payload.items) || [];
      this.setData({ messages });
    } catch (error) {
      wx.showToast({ title: error.message || "加载失败", icon: "none" });
    }
  },
  async markRead(e) {
    const id = e.currentTarget.dataset.id;
    try {
      await noticeApi.markRead(id);
      this.loadMessages();
    } catch (_e) {}
  }
});
