const gradeApi = require("../../api/grade");
const { ensureStudent } = require("../../utils/auth");
const { formatScore } = require("../../utils/format");

Page({
  data: { grade: null },
  onShow() {
    if (!ensureStudent()) return;
    this.loadGrade();
  },
  mapGrade(g) {
    if (!g) return null;
    const details = (g.stage_task_details || []).map((d) => ({
      ...d,
      final_scoreText: formatScore(d.final_score)
    }));
    return {
      ...g,
      achievement_scoreText: formatScore(g.achievement_score),
      process_scoreText: formatScore(g.process_score),
      total_scoreText: formatScore(g.total_score),
      stage_task_details: details
    };
  },
  async loadGrade() {
    try {
      const res = await gradeApi.myGrade();
      this.setData({ grade: this.mapGrade(res.data) });
    } catch (error) {
      wx.showToast({ title: error.message || "加载失败", icon: "none" });
    }
  }
});
