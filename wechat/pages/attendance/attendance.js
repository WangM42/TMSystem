const attendanceApi = require("../../api/attendance");
const { ensureStudent } = require("../../utils/auth");

Page({
  data: {
    rules: [],
    checkedCount: 0,
    activeCount: 0,
    showModal: false,
    checkinCode: "",
    currentRuleId: 0
  },
  onShow() {
    if (!ensureStudent()) return;
    this.loadRules();
  },
  ruleStatus(rule) {
    if (rule.checked_in) return "done";
    const now = Date.now();
    const start = new Date(`${rule.start_date}T00:00:00`).getTime();
    const end = new Date(`${rule.end_date}T23:59:59`).getTime();
    if (now < start) return "future";
    if (now > end) return "ended";
    return "active";
  },
  mapRule(rule) {
    const st = this.ruleStatus(rule);
    const map = {
      done: { text: "已签到", class: "ok", disabled: true, label: "已完成" },
      active: { text: "待签到", class: "active", disabled: false, label: "立即签到" },
      future: { text: "未开始", class: "pending", disabled: true, label: "不可签到" },
      ended: { text: "已结束", class: "pending", disabled: true, label: "不可签到" }
    };
    const cfg = map[st];
    return {
      ...rule,
      statusText: cfg.text,
      statusClass: cfg.class,
      checkinDisabled: cfg.disabled,
      checkinLabel: cfg.label
    };
  },
  async loadRules() {
    try {
      const res = await attendanceApi.listRules();
      const rules = (res.data || []).map((r) => this.mapRule(r));
      this.setData({
        rules,
        checkedCount: rules.filter((r) => r.checked_in).length,
        activeCount: rules.filter((r) => this.ruleStatus(r) === "active").length
      });
    } catch (error) {
      wx.showToast({ title: error.message || "加载失败", icon: "none" });
    }
  },
  openCheckin(e) {
    this.setData({
      showModal: true,
      currentRuleId: e.currentTarget.dataset.id,
      checkinCode: ""
    });
  },
  closeModal() {
    this.setData({ showModal: false, checkinCode: "", currentRuleId: 0 });
  },
  noop() {},
  onCode(e) {
    this.setData({ checkinCode: e.detail.value });
  },
  async submitCheckin() {
    try {
      await attendanceApi.checkin(this.data.currentRuleId, this.data.checkinCode.trim());
      wx.showToast({ title: "签到成功" });
      this.closeModal();
      this.loadRules();
    } catch (error) {
      wx.showToast({ title: error.message || "签到失败", icon: "none" });
    }
  }
});
