const achievementApi = require("../../api/achievement");
const teamApi = require("../../api/team");
const { ensureStudent, getUser } = require("../../utils/auth");

const STATUS_MAP = {
  draft: "草稿",
  pending: "待审核",
  approved: "已通过",
  rejected: "已驳回",
  leader_received: "队长已接收"
};

Page({
  data: {
    achievement: null,
    statusText: "未上传",
    isLeader: false,
    filePath: "",
    fileName: ""
  },
  onShow() {
    if (!ensureStudent()) return;
    this.loadData();
  },
  async loadData() {
    try {
      const [achRes, teamRes] = await Promise.all([
        achievementApi.myAchievement(),
        teamApi.myTeam()
      ]);
      const achievement = achRes.data || null;
      const user = getUser();
      const team = teamRes.data;
      const isLeader = !!(team && team.members && team.members.find(function (m) {
        return m.user_id === (user && user.id) && m.is_leader;
      }));
      this.setData({
        achievement,
        isLeader,
        statusText: achievement ? STATUS_MAP[achievement.status] || achievement.status : "未上传"
      });
    } catch (error) {
      wx.showToast({ title: error.message || "加载失败", icon: "none" });
    }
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
  async upload() {
    try {
      await achievementApi.uploadFile(this.data.filePath);
      wx.showToast({ title: "上传成功" });
      this.setData({ filePath: "", fileName: "" });
      this.loadData();
    } catch (error) {
      wx.showToast({ title: error.message || "上传失败", icon: "none" });
    }
  },
  async submitToTeacher() {
    try {
      await achievementApi.submitAchievement();
      wx.showToast({ title: "已提交教师" });
      this.loadData();
    } catch (error) {
      wx.showToast({ title: error.message || "提交失败", icon: "none" });
    }
  },
  async submitToLeader() {
    try {
      await achievementApi.submitToLeader();
      wx.showToast({ title: "已提交队长" });
      this.loadData();
    } catch (error) {
      wx.showToast({ title: error.message || "提交失败", icon: "none" });
    }
  }
});
