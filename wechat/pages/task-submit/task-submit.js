const taskApi = require("../../api/task");
const { ensureStudent } = require("../../utils/auth");

Page({
  data: {
    taskId: 0,
    task: {},
    content: "",
    filePath: "",
    fileName: "",
    loading: false
  },
  onLoad(query) {
    this.setData({ taskId: Number(query.id || 0) });
  },
  onShow() {
    if (!ensureStudent()) return;
    this.loadTask();
  },
  async loadTask() {
    try {
      const res = await taskApi.listTasks();
      const task = (res.data || []).find((t) => t.id === this.data.taskId) || {};
      this.setData({ task });
    } catch (_e) {}
  },
  onContent(e) {
    this.setData({ content: e.detail.value });
  },
  chooseFile() {
    wx.chooseMessageFile({
      count: 1,
      success: (res) => {
        const file = res.tempFiles[0];
        this.setData({ filePath: file.path, fileName: file.name });
      }
    });
  },
  async handleSubmit() {
    this.setData({ loading: true });
    try {
      const { taskId, content, filePath } = this.data;
      if (filePath) {
        await taskApi.submitTask(taskId, content, filePath);
      } else {
        await taskApi.submitTask(taskId, content, "");
      }
      wx.showToast({ title: "提交成功" });
      setTimeout(() => wx.navigateBack(), 500);
    } catch (error) {
      wx.showToast({ title: error.message || "提交失败", icon: "none" });
    } finally {
      this.setData({ loading: false });
    }
  }
});
