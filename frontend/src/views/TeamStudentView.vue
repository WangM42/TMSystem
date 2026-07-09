<template>
  <section>
    <div class="head">
      <div>
        <h2>我的团队</h2>
      </div>
    </div>

    <div v-if="!team" class="grid">
      <article class="card box">
        <h3>创建团队</h3>
        <input v-model="createForm.team_name" placeholder="团队名称" />
        <input v-model="createForm.slogan" placeholder="团队口号" />
        <button class="btn-primary" @click="handleCreate">创建</button>
      </article>
      <article class="card box">
        <h3>邀请码加入</h3>
        <input v-model="inviteCode" placeholder="输入邀请码" />
        <button class="btn-primary" @click="handleJoin">加入团队</button>
      </article>
    </div>

    <div v-else class="card panel">
      <div class="row">
        <div>
          <h3>{{ team.team_name }}</h3>
          <p class="sub">
            {{ team.slogan || "暂无口号" }} | 审核状态：{{ mapStatus(team.review_status) }}
          </p>
          <p class="sub">邀请码：{{ team.invite_code }}</p>
          <p class="sub" v-if="isLeader">
            邀请链接：
            <span class="link">{{ inviteLink }}</span>
            <button class="op-btn" @click="copyInviteLink">复制链接</button>
          </p>
        </div>
      </div>

      <div class="actions" v-if="!team.is_locked && isLeader">
        <button class="btn-primary" @click="showEdit = true">修改信息</button>
        <button class="btn-primary" @click="handleSubmitReview">提交审核</button>
      </div>

      <table>
        <thead>
          <tr>
            <th>姓名</th>
            <th>学号</th>
            <th>队长</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="m in team.members" :key="m.user_id">
            <td>{{ m.name || m.username }}</td>
            <td>{{ m.student_no }}</td>
            <td>{{ m.is_leader ? "是" : "-" }}</td>
            <td>
              <button
                v-if="!m.is_leader && isLeader && !team.is_locked"
                class="op-btn"
                @click="handleSetLeader(m.user_id)"
              >
                设为队长
              </button>
              <button
                v-if="!m.is_leader && isLeader && !team.is_locked"
                class="op-btn danger"
                @click="handleRemove(m.user_id)"
              >
                移除
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <div v-if="showEdit" class="mask" @click.self="showEdit = false">
      <div class="card modal">
        <h3>修改团队</h3>
        <input v-model="editForm.team_name" placeholder="团队名称" />
        <input v-model="editForm.slogan" placeholder="团队口号" />
        <div class="actions">
          <button class="btn-primary" @click="handleUpdate">保存</button>
          <button @click="showEdit = false">取消</button>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from "vue";
import { useRoute } from "vue-router";
import { useAuthStore } from "../store/auth";
import {
  changeTeamLeaderApi,
  createTeamApi,
  joinTeamApi,
  myTeamApi,
  removeTeamMemberApi,
  submitTeamReviewApi,
  updateTeamApi
} from "../api/team";

const authStore = useAuthStore();
const route = useRoute();
const team = ref(null);
const inviteCode = ref("");
const showEdit = ref(false);

const createForm = reactive({ team_name: "", slogan: "" });
const editForm = reactive({ team_name: "", slogan: "" });

const isLeader = computed(
  () => !!team.value?.members?.find((m) => m.user_id === authStore.user?.id && m.is_leader)
);
const inviteLink = computed(() => {
  if (!team.value?.invite_code) return "";
  return `${window.location.origin}/team?code=${team.value.invite_code}`;
});

function mapStatus(status) {
  if (status === "approved") return "通过";
  if (status === "rejected") return "驳回";
  return "待审核";
}

async function fetchMyTeam() {
  const res = await myTeamApi();
  team.value = res.data;
  if (team.value) {
    editForm.team_name = team.value.team_name;
    editForm.slogan = team.value.slogan || "";
  }
}

async function copyInviteLink() {
  if (!inviteLink.value) return;
  await navigator.clipboard.writeText(inviteLink.value);
  window.alert("邀请链接已复制");
}

async function handleCreate() {
  try {
    await createTeamApi(createForm);
    await fetchMyTeam();
  } catch (error) {
    window.alert(error?.response?.data?.message || "创建团队失败");
  }
}

async function handleJoin() {
  if (!inviteCode.value.trim()) {
    window.alert("请输入邀请码");
    return;
  }
  try {
    await joinTeamApi(inviteCode.value.trim());
    await fetchMyTeam();
  } catch (error) {
    window.alert(error?.response?.data?.message || "加入团队失败");
  }
}

async function handleUpdate() {
  try {
    await updateTeamApi(team.value.id, editForm);
    showEdit.value = false;
    await fetchMyTeam();
  } catch (error) {
    window.alert(error?.response?.data?.message || "修改团队失败");
  }
}

async function handleSetLeader(uid) {
  try {
    await changeTeamLeaderApi(team.value.id, uid);
    await fetchMyTeam();
  } catch (error) {
    window.alert(error?.response?.data?.message || "更换队长失败");
  }
}

async function handleRemove(uid) {
  try {
    await removeTeamMemberApi(team.value.id, uid);
    await fetchMyTeam();
  } catch (error) {
    window.alert(error?.response?.data?.message || "移除成员失败");
  }
}

async function handleSubmitReview() {
  try {
    await submitTeamReviewApi(team.value.id);
    await fetchMyTeam();
  } catch (error) {
    window.alert(error?.response?.data?.message || "提交审核失败");
  }
}

onMounted(fetchMyTeam);
onMounted(() => {
  const code = (route.query.code || "").toString().trim();
  if (code) inviteCode.value = code;
});
</script>

<style scoped>
.sub { color: #64748b; }
.grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-top: 12px; }
.box { padding: 14px; display: flex; flex-direction: column; gap: 10px; }
input { border: 1px solid #cbd5e1; border-radius: 8px; padding: 8px 10px; }
.panel { margin-top: 12px; padding: 14px; }
.actions { margin: 10px 0; display: flex; gap: 8px; }
table { width: 100%; border-collapse: collapse; }
th, td { border-bottom: 1px solid #e2e8f0; padding: 8px 10px; text-align: left; }
.op-btn { border: 1px solid #cbd5e1; border-radius: 8px; padding: 4px 8px; background: #fff; }
.danger { color: #b91c1c; }
.link { color: #1d4ed8; margin-right: 8px; word-break: break-all; }
.mask { position: fixed; inset: 0; background: rgba(15,23,42,.35); display: flex; align-items: center; justify-content: center; }
.modal { width: 520px; padding: 16px; display: flex; flex-direction: column; gap: 10px; }
</style>
