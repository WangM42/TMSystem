function formatScore(value) {
  if (value === null || value === undefined || value === "") return "-";
  const n = Number(value);
  if (!Number.isFinite(n)) return String(value);
  return String(Math.round(n * 100) / 100);
}

function taskStatusText(status) {
  const map = {
    completed: "已完成",
    rejected: "已驳回",
    withdrawn: "已撤回",
    pending: "待完成"
  };
  return map[status] || status || "待完成";
}

function selectionStatusText(status) {
  const map = {
    approved: "已通过",
    rejected: "已驳回",
    pending: "待审核"
  };
  return map[status] || status || "-";
}

function teamReviewText(status) {
  const map = {
    approved: "通过",
    rejected: "驳回",
    pending: "待审核"
  };
  return map[status] || status || "待审核";
}

module.exports = {
  formatScore,
  taskStatusText,
  selectionStatusText,
  teamReviewText
};
