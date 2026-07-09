const taskApi = require("../../api/task");
const { ensureStudent } = require("../../utils/auth");
const { taskStatusText } = require("../../utils/format");

Page({
  data: { tasks: [] },
  onShow() {
    if (!ensureStudent()) return;
    this.loadTasks();
  },
  mapTask(t) {
    const status = t.task_status || "pending";
    const statusText = taskStatusText(status);
    let statusClass = "pending";
    if (status === "completed") statusClass = "done";
    if (status === "rejected") statusClass = "rejected";
    const submitDisabled = status === "completed" || t.is_overdue;
    const withdrawDisabled = t.is_overdue || !t.allow_withdraw;
    let submitLabel = "提交任务";
    if (status === "completed") submitLabel = "已提交";
    else if (t.is_overdue) submitLabel = "已截止";
    return {
      ...t,
      statusText,
      statusClass,
      submitDisabled,
      withdrawDisabled,
      submitLabel
    };
  },
  async loadTasks() {
    try {
      const res = await taskApi.listTasks();
      const tasks = (res.data || []).map((t) => this.mapTask(t));
      this.setData({ tasks });
    } catch (error) {
      wx.showToast({ title: error.message || "加载失败", icon: "none" });
    }
  },
  goSubmit(e) {
    const id = e.currentTarget.dataset.id;
    wx.navigateTo({ url: `/pages/task-submit/task-submit?id=${id}` });
  },
  async withdraw(e) {
    const id = e.currentTarget.dataset.id;
    try {
      await taskApi.withdrawTask(id);
      wx.showToast({ title: "已撤回" });
      this.loadTasks();
    } catch (error) {
      wx.showToast({ title: error.message || "撤回失败", icon: "none" });
    }
  }
});
