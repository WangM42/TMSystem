const topicApi = require("../../api/topic");
const { ensureStudent } = require("../../utils/auth");
const { selectionStatusText } = require("../../utils/format");

Page({
  data: {
    topics: [],
    selection: null,
    selectionStatus: "",
    selectDisabled: false
  },
  onShow() {
    if (!ensureStudent()) return;
    this.loadData();
  },
  async loadData() {
    try {
      const [topicRes, selRes] = await Promise.all([
        topicApi.listTopics({ page: 1, page_size: 50 }),
        topicApi.mySelection()
      ]);
      const payload = topicRes.data;
      const topics = Array.isArray(payload) ? payload : (payload && payload.items) || [];
      const selection = selRes.data || null;
      this.setData({
        topics,
        selection,
        selectionStatus: selection ? selectionStatusText(selection.status) : "",
        selectDisabled: selection && selection.status === "approved"
      });
    } catch (error) {
      wx.showToast({ title: error.message || "加载失败", icon: "none" });
    }
  },
  async selectTopic(e) {
    const topicId = e.currentTarget.dataset.id;
    try {
      await topicApi.submitSelection(topicId);
      wx.showToast({ title: "选题已提交" });
      this.loadData();
    } catch (error) {
      wx.showToast({ title: error.message || "选题失败", icon: "none" });
    }
  },
  async cancelSelect() {
    try {
      await topicApi.cancelSelection();
      wx.showToast({ title: "已撤销" });
      this.loadData();
    } catch (error) {
      wx.showToast({ title: error.message || "撤销失败", icon: "none" });
    }
  }
});
