<template>
  <section>
    <div class="head">
      <h2>团队审核</h2>
      <div class="filters">
        <select v-model="status" @change="handleStatusChange">
          <option value="">全部</option>
          <option value="pending">待审核</option>
          <option value="approved">通过</option>
          <option value="rejected">驳回</option>
        </select>
        <select v-model="groupBy" @change="handleGroupChange">
          <option value="class">按班级分组</option>
          <option value="topic_category">按课题类型分组</option>
        </select>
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
            <td class="ops">
              <button class="op-btn" @click="viewMembers(t.id)">查看成员</button>
              <button
                class="op-btn"
                v-if="t.review_status === 'pending'"
                @click="doReview(t.id, 'approve')"
              >
                通过
              </button>
              <button
                class="op-btn danger"
                v-if="t.review_status === 'pending'"
                @click="reject(t.id)"
              >
                驳回
              </button>
            </td>
          </tr>
        </tbody>
      </table>
      <div class="pager" v-if="total > pageSize">
        <button class="op-btn" :disabled="page <= 1" @click="changePage(page - 1)">上一页</button>
        <span>第 {{ page }} / {{ totalPages }} 页，共 {{ total }} 条</span>
        <button class="op-btn" :disabled="page >= totalPages" @click="changePage(page + 1)">下一页</button>
        <select v-model.number="pageSize" @change="changePage(1)">
          <option :value="5">5 条/页</option>
          <option :value="10">10 条/页</option>
          <option :value="20">20 条/页</option>
          <option :value="50">50 条/页</option>
        </select>
      </div>
    </div>

    <div class="card panel">
      <div class="group-head">
        <h3>未加入团队学生分配</h3>
        <span>未入队学生：{{ unassignedTotal }}</span>
      </div>
      <table>
        <thead>
          <tr>
            <th>姓名</th>
            <th>学号</th>
            <th>目标团队</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="s in unassignedStudents" :key="s.id">
            <td>{{ s.name || s.username }}</td>
            <td>{{ s.student_no || s.username }}</td>
            <td>
              <select v-model.number="assignTeamMap[s.id]">
                <option value="">选择团队</option>
                <option v-for="t in assignableTeams" :key="t.id" :value="t.id">
                  {{ t.team_name }}
                </option>
              </select>
            </td>
            <td>
              <button class="op-btn" :disabled="!assignTeamMap[s.id]" @click="handleAssignStudent(s.id)">
                指定
              </button>
            </td>
          </tr>
          <tr v-if="unassignedStudents.length === 0">
            <td colspan="4" class="empty">暂无未加入团队的学生</td>
          </tr>
        </tbody>
      </table>
      <div class="pager" v-if="unassignedTotal > unassignedPageSize">
        <button class="op-btn" :disabled="unassignedPage <= 1" @click="changeUnassignedPage(unassignedPage - 1)">
          上一页
        </button>
        <span>第 {{ unassignedPage }} / {{ unassignedPages }} 页，共 {{ unassignedTotal }} 条</span>
        <button
          class="op-btn"
          :disabled="unassignedPage >= unassignedPages"
          @click="changeUnassignedPage(unassignedPage + 1)"
        >
          下一页
        </button>
        <select v-model.number="unassignedPageSize" @change="changeUnassignedPage(1)">
          <option :value="5">5 条/页</option>
          <option :value="10">10 条/页</option>
          <option :value="20">20 条/页</option>
          <option :value="50">50 条/页</option>
        </select>
      </div>
    </div>

    <div class="card panel">
      <h3>分组管理</h3>
      <div v-for="g in groups" :key="g.group_name" class="group-box">
        <div class="group-head">
          <strong>{{ g.group_name }}</strong>
          <span>团队数：{{ g.teams.length }}，待审核：{{ g.pending_count }}</span>
          <div class="ops">
            <button class="op-btn" :disabled="g.pending_count===0" @click="bulkReview(g, 'approve')">
              本组待审核全部通过
            </button>
            <button class="op-btn danger" :disabled="g.pending_count===0" @click="bulkReject(g)">
              本组待审核全部驳回
            </button>
          </div>
        </div>
        <table>
          <thead><tr><th>ID</th><th>团队名</th><th>状态</th><th>成员数</th></tr></thead>
          <tbody>
            <tr v-for="t in g.teams" :key="`g-${g.group_name}-${t.id}`">
              <td>{{ t.id }}</td>
              <td>{{ t.team_name }}</td>
              <td>{{ mapStatus(t.review_status) }}</td>
              <td>{{ t.member_count }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-if="groups.length===0" class="empty">暂无分组数据</div>
      <div class="pager" v-if="groupTotal > groupPageSize">
        <button class="op-btn" :disabled="groupPage <= 1" @click="changeGroupPage(groupPage - 1)">
          上一页
        </button>
        <span>第 {{ groupPage }} / {{ groupPages }} 页，共 {{ groupTotal }} 组</span>
        <button class="op-btn" :disabled="groupPage >= groupPages" @click="changeGroupPage(groupPage + 1)">
          下一页
        </button>
        <select v-model.number="groupPageSize" @change="changeGroupPage(1)">
          <option :value="5">5 组/页</option>
          <option :value="10">10 组/页</option>
          <option :value="20">20 组/页</option>
          <option :value="50">50 组/页</option>
        </select>
      </div>
    </div>

    <div v-if="showMembers" class="mask" @click.self="showMembers = false">
      <div class="card modal">
        <h3>团队成员</h3>
        <table>
          <thead><tr><th>姓名</th><th>学号</th><th>队长</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="m in members" :key="m.user_id">
              <td>{{ m.name || m.username }}</td>
              <td>{{ m.student_no }}</td>
              <td>{{ m.is_leader ? "是" : "-" }}</td>
              <td>
                <select
                  v-if="!m.is_leader"
                  :value="targetTeamMap[m.user_id] || ''"
                  @change="onSelectTarget(m.user_id, $event)"
                >
                  <option value="">选择目标团队</option>
                  <option v-for="t in moveTargets" :key="t.id" :value="t.id">
                    {{ t.team_name }}
                  </option>
                </select>
                <button
                  v-if="!m.is_leader"
                  class="op-btn"
                  @click="handleAdjustMember(m.user_id)"
                >
                  调整
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import {
  adjustTeamMemberApi,
  assignUnassignedStudentApi,
  reviewTeamGroupsApi,
  reviewTeamApi,
  reviewTeamsApi,
  teamMembersApi,
  unassignedStudentsApi
} from "../api/team";

const list = ref([]);
const status = ref("");
const showMembers = ref(false);
const members = ref([]);
const currentTeamId = ref(null);
const targetTeamMap = ref({});
const groupBy = ref("class");
const groups = ref([]);
const page = ref(1);
const pageSize = ref(5);
const total = ref(0);
const unassignedStudents = ref([]);
const assignableTeams = ref([]);
const assignTeamMap = ref({});
const unassignedPage = ref(1);
const unassignedPageSize = ref(5);
const unassignedTotal = ref(0);
const groupPage = ref(1);
const groupPageSize = ref(5);
const groupTotal = ref(0);

const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize.value)));
const unassignedPages = computed(() => Math.max(1, Math.ceil(unassignedTotal.value / unassignedPageSize.value)));
const groupPages = computed(() => Math.max(1, Math.ceil(groupTotal.value / groupPageSize.value)));

function mapStatus(s) {
  if (s === "approved") return "通过";
  if (s === "rejected") return "驳回";
  return "待审核";
}

function unwrapList(payload) {
  return payload?.items || payload?.data?.items || payload?.list || payload?.rows || payload?.data || [];
}

async function fetchList() {
  const res = await reviewTeamsApi(status.value, page.value, pageSize.value);
  const payload = res.data || {};
  list.value = unwrapList(payload);
  page.value = payload.page || page.value;
  pageSize.value = payload.page_size || pageSize.value;
  total.value = payload.total ?? list.value.length;
  if (!list.value.length && total.value > 0 && page.value > 1) {
    page.value = Math.max(1, totalPages.value);
    await fetchList();
  }
}
async function fetchGroups() {
  const res = await reviewTeamGroupsApi(groupBy.value, status.value, groupPage.value, groupPageSize.value);
  const payload = res.data || {};
  groups.value = unwrapList(payload);
  groupPage.value = payload.page || groupPage.value;
  groupPageSize.value = payload.page_size || groupPageSize.value;
  groupTotal.value = payload.total ?? groups.value.length;
  if (!groups.value.length && groupTotal.value > 0 && groupPage.value > 1) {
    groupPage.value = Math.max(1, groupPages.value);
    await fetchGroups();
  }
}

async function fetchAssignmentData() {
  const [studentRes, teamRes] = await Promise.all([
    unassignedStudentsApi(unassignedPage.value, unassignedPageSize.value),
    reviewTeamsApi("", 1, 100)
  ]);
  const studentPayload = studentRes.data || {};
  unassignedStudents.value = unwrapList(studentPayload);
  unassignedPage.value = studentPayload.page || unassignedPage.value;
  unassignedPageSize.value = studentPayload.page_size || unassignedPageSize.value;
  unassignedTotal.value = studentPayload.total ?? unassignedStudents.value.length;
  assignableTeams.value = unwrapList(teamRes.data);
  assignTeamMap.value = {};
  if (!unassignedStudents.value.length && unassignedTotal.value > 0 && unassignedPage.value > 1) {
    unassignedPage.value = Math.max(1, unassignedPages.value);
    await fetchAssignmentData();
  }
}

function changePage(nextPage) {
  page.value = Math.min(Math.max(1, nextPage), totalPages.value);
  refreshAll();
}

function handleStatusChange() {
  page.value = 1;
  groupPage.value = 1;
  refreshAll();
}

function handleGroupChange() {
  groupPage.value = 1;
  fetchGroups();
}

function changeGroupPage(nextPage) {
  groupPage.value = Math.min(Math.max(1, nextPage), groupPages.value);
  fetchGroups();
}

function changeUnassignedPage(nextPage) {
  unassignedPage.value = Math.min(Math.max(1, nextPage), unassignedPages.value);
  fetchAssignmentData();
}

const moveTargets = ref([]);

async function doReview(id, action, reason = "") {
  await reviewTeamApi(id, action, reason);
  await refreshAll();
}

async function reject(id) {
  const reason = window.prompt("请输入驳回原因", "信息不完整");
  if (reason === null) return;
  await doReview(id, "reject", reason);
}

async function viewMembers(id) {
  try {
    const res = await teamMembersApi(id);
    members.value = unwrapList(res.data);
    currentTeamId.value = id;
    moveTargets.value = list.value.filter((t) => t.id !== id);
    targetTeamMap.value = {};
    showMembers.value = true;
  } catch (error) {
    window.alert(error?.response?.data?.message || "获取成员失败");
  }
}

function onSelectTarget(userId, event) {
  targetTeamMap.value[userId] = Number(event.target.value);
}

async function handleAdjustMember(userId) {
  const targetTeamId = targetTeamMap.value[userId];
  if (!targetTeamId) {
    window.alert("请选择目标团队");
    return;
  }
  try {
    await adjustTeamMemberApi(currentTeamId.value, userId, targetTeamId);
    await viewMembers(currentTeamId.value);
    await refreshAll();
  } catch (error) {
    window.alert(error?.response?.data?.message || "调整成员失败");
  }
}

async function handleAssignStudent(userId) {
  const targetTeamId = assignTeamMap.value[userId];
  if (!targetTeamId) {
    window.alert("请选择目标团队");
    return;
  }
  try {
    await assignUnassignedStudentApi(targetTeamId, userId);
    await refreshAll();
    window.alert("指定成功");
  } catch (error) {
    window.alert(error?.response?.data?.message || "指定团队失败");
  }
}

async function bulkReview(group, action) {
  const pending = (group.teams || []).filter((t) => t.review_status === "pending");
  for (const t of pending) {
    await reviewTeamApi(t.id, action, "");
  }
  await refreshAll();
}

async function bulkReject(group) {
  const reason = window.prompt("请输入本组批量驳回原因", "信息不完整");
  if (reason === null) return;
  const pending = (group.teams || []).filter((t) => t.review_status === "pending");
  for (const t of pending) {
    await reviewTeamApi(t.id, "reject", reason);
  }
  await refreshAll();
}

async function refreshAll() {
  await fetchList();
  await fetchGroups();
  await fetchAssignmentData();
}

onMounted(refreshAll);
</script>

<style scoped>
.head { display: flex; justify-content: space-between; align-items: center; gap: 10px; }
.filters { display: flex; gap: 8px; }
select { border: 1px solid #cbd5e1; border-radius: 8px; padding: 6px 10px; color: #0f172a; background: #fff; }
.panel { margin-top: 12px; padding: 14px; overflow-x: auto; }
table { width: 100%; border-collapse: collapse; }
th, td { border-bottom: 1px solid #e2e8f0; padding: 8px 10px; text-align: left; }
.ops { display: flex; gap: 8px; flex-wrap: wrap; }
.op-btn { border: 1px solid #cbd5e1; border-radius: 8px; padding: 4px 8px; background: #fff; color: #334155; }
.danger { color: #b91c1c; }
.group-box { margin-top: 12px; border: 1px solid #e2e8f0; border-radius: 10px; padding: 10px; }
.group-head { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 8px; }
.empty { color: #64748b; padding: 8px 0; }
.mask { position: fixed; inset: 0; background: rgba(15,23,42,.35); display: flex; align-items: center; justify-content: center; z-index: 50; }
.modal { width: 620px; padding: 16px; }
.modal select { border: 1px solid #cbd5e1; border-radius: 8px; padding: 4px 8px; margin-right: 8px; color: #0f172a; background: #fff; }
</style>
