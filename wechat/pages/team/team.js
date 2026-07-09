const teamApi = require("../../api/team");
const { ensureStudent, getUser } = require("../../utils/auth");
const { teamReviewText } = require("../../utils/format");

Page({
  data: {
    team: null,
    createName: "",
    createSlogan: "",
    inviteCode: "",
    isLeader: false,
    reviewText: ""
  },
  onShow() {
    if (!ensureStudent()) return;
    this.loadTeam();
  },
  async loadTeam() {
    try {
      const res = await teamApi.myTeam();
      const team = res.data || null;
      const user = getUser();
      const isLeader = !!(team && team.members && team.members.find(function (m) {
        return m.user_id === (user && user.id) && m.is_leader;
      }));
      this.setData({
        team,
        isLeader,
        reviewText: team ? teamReviewText(team.review_status) : ""
      });
    } catch (error) {
      wx.showToast({ title: error.message || "加载失败", icon: "none" });
    }
  },
  onCreateName(e) {
    this.setData({ createName: e.detail.value });
  },
  onCreateSlogan(e) {
    this.setData({ createSlogan: e.detail.value });
  },
  onInviteCode(e) {
    this.setData({ inviteCode: e.detail.value });
  },
  async handleCreate() {
    try {
      await teamApi.createTeam({
        team_name: this.data.createName,
        slogan: this.data.createSlogan
      });
      wx.showToast({ title: "创建成功" });
      this.loadTeam();
    } catch (error) {
      wx.showToast({ title: error.message || "创建失败", icon: "none" });
    }
  },
  async handleJoin() {
    if (!this.data.inviteCode.trim()) {
      wx.showToast({ title: "请输入邀请码", icon: "none" });
      return;
    }
    try {
      await teamApi.joinTeam(this.data.inviteCode.trim());
      wx.showToast({ title: "加入成功" });
      this.loadTeam();
    } catch (error) {
      wx.showToast({ title: error.message || "加入失败", icon: "none" });
    }
  },
  async handleSubmitReview() {
    try {
      await teamApi.submitReview(this.data.team.id);
      wx.showToast({ title: "已提交审核" });
      this.loadTeam();
    } catch (error) {
      wx.showToast({ title: error.message || "提交失败", icon: "none" });
    }
  }
});
