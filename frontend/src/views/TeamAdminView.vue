<template>
  <section>
    <div class="head">
      <h2>团队管理</h2>
      <p class="sub">
        查看全校团队组建统计、导出团队信息；可对团队执行强制解散。
      </p>
      <div class="filters">
        <select v-model="status" @change="loadList">
          <option value="">全部状态</option>
          <option value="pending">待审核</option>
          <option value="approved">已通过</option>
          <option value="rejected">已驳回</option>
        </select>
        <button class="btn-primary" type="button" @click="exportExcel">导出所有团队（Excel）</button>
      </div>
    </div>

    <div v-if="statistics" class="card panel">
      <h3>团队组建统计</h3>
      <div class="stats-grid">
        <div class="stat-item">团队总数：{{ statistics.total_teams }}</div>
        <div class="stat-item">成员总数：{{ statistics.total_members }}</div>
        <div class="stat-item">平均每队人数：{{ statistics.avg_members_per_team }}</div>
        <div class="stat-item">
          审核状态：待审核 {{ statistics.status_counts?.pending || 0 }} / 通过
          {{ statistics.status_counts?.approved || 0 }} / 驳回
          {{ statistics.status_counts?.rejected || 0 }}
        </div>
      </div>
    </div>

    <div class="card panel">
      <table>
        <thead>
          <tr>
            <th>ID</th>
            <th>团队名</th>
            <th>口号</th>
            <th>状态</th>
            <th>成员数</th>
            <th>驳回原因</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="t in list" :key="t.id">
            <td>{{ t.id }}</td>
            <td>{{ t.team_name }}</td>
            <td>{{ t.slogan || "-" }}</td>
            <td>{{ mapStatus(t.review_status) }}</td>
            <td>{{ t.member_count }}</td>
            <td>{{ t.reject_reason || "-" }}</td>
            <td>
              <button class="op-btn danger" type="button" @click="forceDissolve(t.id)">强制解散</button>
            </td>
          </tr>
          <tr v-if="list.length === 0">
            <td colspan="7" class="empty">暂无团队数据</td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<script setup>
import { onMounted, ref } from "vue";
import {
  exportTeamsApi,
  forceDissolveTeamApi,
  listAdminTeamsApi,
  teamStatisticsApi
} from "../api/team";

const list = ref([]);
const status = ref("");
const statistics = ref(null);

function mapStatus(s) {
  if (s === "approved") return "通过";
  if (s === "rejected") return "驳回";
  return "待审核";
}

function extractList(payload) {
  if (Array.isArray(payload)) return payload;
  return payload?.items || payload?.list || payload?.rows || payload?.data || [];
}

async function loadList() {
  const res = await listAdminTeamsApi(status.value);
  list.value = extractList(res.data);
}

async function loadStatistics() {
  statistics.value = (await teamStatisticsApi()).data || null;
}

async function exportExcel() {
  try {
    const blob = await exportTeamsApi();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "teams_export.xlsx";
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  } catch (error) {
    window.alert(error?.response?.data?.message || "导出失败");
  }
}

async function forceDissolve(teamId) {
  try {
    const reason = window.prompt("请输入强制解散原因", "违规团队，管理员强制解散");
    if (reason === null) return;
    if (!window.confirm("确认强制解散该团队？该操作不可恢复。")) return;
    await forceDissolveTeamApi(teamId, reason);
    await loadAll();
    window.alert("已强制解散");
  } catch (error) {
    window.alert(error?.response?.data?.message || "强制解散失败");
  }
}

async function loadAll() {
  await loadStatistics();
  await loadList();
}

onMounted(loadAll);
</script>

<style scoped>
.head {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.head h2 {
  margin: 0;
}
.sub {
  margin: 0;
  font-size: 14px;
  color: #64748b;
  line-height: 1.5;
}
.filters {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
}
select {
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  padding: 6px 10px;
  color: #0f172a;
  background: #fff;
}
.panel {
  margin-top: 12px;
  padding: 14px;
  overflow-x: auto;
}
.stats-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(220px, 1fr));
  gap: 8px;
}
.stat-item {
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  padding: 8px;
  color: #334155;
}
table {
  width: 100%;
  border-collapse: collapse;
}
th,
td {
  border-bottom: 1px solid #e2e8f0;
  padding: 8px 10px;
  text-align: left;
}
th {
  background: #f8fafc;
  color: #475569;
  font-weight: 600;
}
.op-btn {
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  padding: 4px 8px;
  background: #fff;
  color: #334155;
  cursor: pointer;
}
.danger {
  color: #b91c1c;
  border-color: #fecaca;
}
.empty {
  text-align: center;
  color: #64748b;
}
.btn-primary {
  border: none;
  border-radius: 8px;
  padding: 8px 14px;
  color: #fff;
  background: linear-gradient(135deg, #2563eb, #1d4ed8);
  cursor: pointer;
}
</style>
