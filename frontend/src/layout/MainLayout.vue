<template>
  <div
    class="admin-shell"
    :class="{
      'student-theme': isStudent,
      'teacher-theme': isTeacher,
      'admin-role-theme': isAdmin
    }"
  >
    <aside class="sidebar">
      <div class="brand">
        <h1>TMSystem</h1>
        <p>实训项目管理系统</p>
      </div>
      <nav class="menu">
        <router-link v-if="authStore.token" to="/profile" class="menu-item">个人信息</router-link>
        <template v-if="authStore.token">
          <button class="menu-item menu-toggle" @click="toggleChatMenu">
            交流面板
            <span>{{ chatMenuOpen ? "▾" : "▸" }}</span>
          </button>
          <div v-if="chatMenuOpen" class="submenu">
            <router-link to="/chat/all" class="menu-item sub-item">全员交流</router-link>
            <router-link v-if="authStore.role === 'student'" to="/chat/team" class="menu-item sub-item">
              团队交流
            </router-link>
          </div>
        </template>
        <router-link v-if="authStore.role === 'admin'" to="/users" class="menu-item">
          用户管理
        </router-link>
        <router-link v-if="authStore.role === 'admin'" to="/classes" class="menu-item">
          班级管理
        </router-link>
        <router-link
          v-if="authStore.role === 'admin'"
          to="/student-import"
          class="menu-item"
        >
          Excel导入
        </router-link>
        <router-link v-if="authStore.role === 'admin'" to="/team-admin" class="menu-item">
          团队管理
        </router-link>
        <router-link v-if="authStore.role === 'student'" to="/team" class="menu-item">
          我的团队
        </router-link>
        <router-link
          v-if="authStore.role === 'teacher'"
          to="/team-review"
          class="menu-item"
        >
          团队审核
        </router-link>
        <template v-if="authStore.role === 'teacher' || authStore.role === 'admin'">
          <button class="menu-item menu-toggle" @click="toggleCourseManageMenu">
            课程管理
            <span>{{ courseManageMenuOpen ? "▾" : "▸" }}</span>
          </button>
          <div v-if="courseManageMenuOpen" class="submenu">
            <router-link v-if="authStore.role === 'teacher'" to="/outline-manage" class="menu-item sub-item">
              课程大纲
            </router-link>
            <router-link to="/outline-list" class="menu-item sub-item">课程大纲列表</router-link>
            <router-link to="/indicator-manage" class="menu-item sub-item">课程指标</router-link>
          </div>
        </template>
        <template v-if="authStore.role === 'teacher' || authStore.role === 'admin'">
          <button class="menu-item menu-toggle" @click="toggleTopicMenu">
            课题管理
            <span>{{ topicMenuOpen ? "▾" : "▸" }}</span>
          </button>
          <div v-if="topicMenuOpen" class="submenu">
            <router-link v-if="authStore.role === 'teacher'" to="/course-manage/publish" class="menu-item sub-item">
              发布课题
            </router-link>
            <router-link to="/course-manage/list" class="menu-item sub-item">课题列表</router-link>
            <router-link to="/course-manage/review" class="menu-item sub-item">课题审核</router-link>
          </div>
        </template>
        <template v-if="authStore.role === 'teacher' || authStore.role === 'admin'">
          <button class="menu-item menu-toggle" @click="toggleNoticeMenu">
            公告通知
            <span>{{ noticeMenuOpen ? "▾" : "▸" }}</span>
          </button>
          <div v-if="noticeMenuOpen" class="submenu">
            <router-link to="/notice-manage" class="menu-item sub-item">发布公告</router-link>
            <router-link to="/notice-list" class="menu-item sub-item">公告列表</router-link>
            <router-link to="/messages" class="menu-item sub-item">
              站内消息
              <span v-if="unreadCount > 0" class="badge">{{ unreadCount }}</span>
            </router-link>
          </div>
        </template>
        <router-link v-else to="/messages" class="menu-item">
          站内消息
          <span v-if="unreadCount > 0" class="badge">{{ unreadCount }}</span>
        </router-link>
        <template v-if="authStore.role === 'teacher' || authStore.role === 'admin'">
          <button class="menu-item menu-toggle" @click="toggleAchievementMenu">
            成果管理
            <span>{{ achievementMenuOpen ? "▾" : "▸" }}</span>
          </button>
          <div v-if="achievementMenuOpen" class="submenu">
            <router-link v-if="authStore.role !== 'admin'" to="/achievement-manage/review" class="menu-item sub-item">
              成果审核
            </router-link>
            <router-link to="/achievement-manage/library" class="menu-item sub-item">成果库</router-link>
            <router-link to="/achievement-manage/showcase" class="menu-item sub-item">优秀成果展示</router-link>
            <router-link to="/achievement-manage/doc-library" class="menu-item sub-item">文档库</router-link>
            <router-link to="/achievement-manage/doc-check" class="menu-item sub-item">文档查重</router-link>
          </div>
        </template>
        <router-link
          v-if="authStore.role === 'teacher' || authStore.role === 'admin'"
          to="/grades-teacher"
          class="menu-item"
        >
          成绩管理
        </router-link>
        <router-link
          v-if="authStore.role === 'teacher' || authStore.role === 'admin'"
          to="/grades-analysis"
          class="menu-item"
        >
          成绩分析
        </router-link>
        <template v-if="authStore.role === 'teacher'">
          <button class="menu-item menu-toggle" @click="toggleTaskMenu">
            阶段任务管理
            <span>{{ taskMenuOpen ? "▾" : "▸" }}</span>
          </button>
          <div v-if="taskMenuOpen" class="submenu">
            <router-link to="/task-manage/create" class="menu-item sub-item">创建任务</router-link>
            <router-link to="/task-manage/list" class="menu-item sub-item">任务列表</router-link>
            <router-link to="/task-manage/reminders" class="menu-item sub-item">逾期提醒</router-link>
          </div>
        </template>
        <template v-if="authStore.role === 'teacher'">
          <button class="menu-item menu-toggle" @click="toggleAttendanceMenu">
            日常管理
            <span>{{ attendanceMenuOpen ? "▾" : "▸" }}</span>
          </button>
          <div v-if="attendanceMenuOpen" class="submenu">
            <router-link to="/attendance-manage/create" class="menu-item sub-item">新建签到规则</router-link>
            <router-link to="/attendance-manage/list" class="menu-item sub-item">签到规则列表</router-link>
            <router-link to="/attendance-manage/stats" class="menu-item sub-item">签到数据统计</router-link>
          </div>
        </template>
        <router-link v-if="authStore.role === 'student'" to="/topic-browse" class="menu-item">
          我的课题
        </router-link>
        <router-link v-if="authStore.role === 'student'" to="/outline-view" class="menu-item">
          课程大纲
        </router-link>
        <router-link v-if="authStore.role === 'student'" to="/task-student" class="menu-item">
          阶段任务
        </router-link>
        <router-link v-if="authStore.role === 'student'" to="/attendance-student" class="menu-item">
          签到
        </router-link>
        <router-link v-if="authStore.role === 'student'" to="/achievement-student" class="menu-item">
          成果提交
        </router-link>
        <router-link v-if="authStore.role === 'student'" to="/achievement-member-review" class="menu-item">
          队员成果审核
        </router-link>
        <router-link v-if="authStore.role === 'student'" to="/achievement-manage/showcase" class="menu-item">
          优秀成果展示
        </router-link>
        <router-link v-if="authStore.role === 'student'" to="/grades-student" class="menu-item">
          我的成绩
        </router-link>
      </nav>
    </aside>

    <section class="main">
      <header class="topbar card">
        <div>
          <div class="breadcrumb">
            <span>首页</span>
            <span>/</span>
            <span>{{ currentTitle }}</span>
          </div>
          <strong class="page-title">{{ currentTitle }}</strong>
        </div>
        <div class="right">
          <img v-if="avatarSrc" :src="avatarSrc" class="top-avatar" alt="avatar" />
          <div v-else class="top-avatar placeholder">无</div>
          <span class="role">{{ authStore.user?.role || "-" }}</span>
          <strong>{{ authStore.user?.username || "未登录" }}</strong>
          <button class="btn-primary" @click="handleLogout">退出登录</button>
        </div>
      </header>

      <div class="content">
        <router-view />
      </div>
    </section>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { unreadMessageCountApi } from "../api/notice";
import { getAvatarApi } from "../api/auth";
import { logoutApi } from "../api/auth";
import { useAuthStore } from "../store/auth";

const router = useRouter();
const route = useRoute();
const authStore = useAuthStore();
const isStudent = computed(() => authStore.role === "student");
const isTeacher = computed(() => authStore.role === "teacher");
const isAdmin = computed(() => authStore.role === "admin");
const currentTitle = computed(() => route.meta?.title || "首页");
const unreadCount = ref(0);
const courseManageMenuOpen = ref(false);
const topicMenuOpen = ref(false);
const noticeMenuOpen = ref(false);
const taskMenuOpen = ref(false);
const attendanceMenuOpen = ref(false);
const achievementMenuOpen = ref(false);
const chatMenuOpen = ref(false);
const avatarSrc = ref("");

async function loadUnreadCount() {
  if (!authStore.token) return;
  try {
    const res = await unreadMessageCountApi();
    unreadCount.value = res?.data?.count || 0;
  } catch (_e) {
    unreadCount.value = 0;
  }
}

async function handleLogout() {
  try {
    await logoutApi();
  } catch (_e) {
    // Token 失效也应允许前端继续清理本地登录态。
  } finally {
    if (avatarSrc.value) {
      window.URL.revokeObjectURL(avatarSrc.value);
      avatarSrc.value = "";
    }
    authStore.logout();
    router.push("/login");
  }
}

async function loadAvatar() {
  const userId = Number(authStore.user?.id || 0);
  const hasAvatar = !!authStore.user?.avatar_url;
  if (!userId || !hasAvatar) {
    if (avatarSrc.value) {
      window.URL.revokeObjectURL(avatarSrc.value);
      avatarSrc.value = "";
    }
    return;
  }
  try {
    const blob = await getAvatarApi(userId);
    if (avatarSrc.value) {
      window.URL.revokeObjectURL(avatarSrc.value);
    }
    avatarSrc.value = window.URL.createObjectURL(blob);
  } catch (_e) {
    if (avatarSrc.value) {
      window.URL.revokeObjectURL(avatarSrc.value);
      avatarSrc.value = "";
    }
  }
}

function syncBodyTheme() {
  const role = authStore.role;
  document.body.classList.toggle("student-theme", role === "student");
  document.body.classList.toggle("teacher-theme", role === "teacher");
  document.body.classList.toggle("admin-role-theme", role === "admin");
}

watch(() => authStore.role, syncBodyTheme, { immediate: true });

watch(
  () => route.fullPath,
  () => {
    loadUnreadCount();
  }
);

watch(
  () => [authStore.user?.id, authStore.user?.avatar_url],
  () => {
    loadAvatar();
  },
  { immediate: true }
);

onMounted(loadUnreadCount);
onUnmounted(() => {
  document.body.classList.remove("student-theme");
  document.body.classList.remove("teacher-theme");
  document.body.classList.remove("admin-role-theme");
  if (avatarSrc.value) {
    window.URL.revokeObjectURL(avatarSrc.value);
  }
});

function toggleCourseManageMenu() {
  courseManageMenuOpen.value = !courseManageMenuOpen.value;
}

function toggleTopicMenu() {
  topicMenuOpen.value = !topicMenuOpen.value;
}

function toggleNoticeMenu() {
  noticeMenuOpen.value = !noticeMenuOpen.value;
}

function toggleTaskMenu() {
  taskMenuOpen.value = !taskMenuOpen.value;
}

function toggleAttendanceMenu() {
  attendanceMenuOpen.value = !attendanceMenuOpen.value;
}

function toggleAchievementMenu() {
  achievementMenuOpen.value = !achievementMenuOpen.value;
}

function toggleChatMenu() {
  chatMenuOpen.value = !chatMenuOpen.value;
}
</script>

<style scoped>
.admin-shell {
  min-height: 100vh;
  display: grid;
  grid-template-columns: 240px 1fr;
  background: #eef2ff;
}

.sidebar {
  background: linear-gradient(180deg, #0f172a, #1e293b);
  color: #e2e8f0;
  padding: 22px 16px;
}

.brand h1 {
  margin: 0;
  font-size: 22px;
}

.brand p {
  margin: 8px 0 0;
  color: #94a3b8;
}

.menu {
  margin-top: 26px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.menu-item {
  padding: 10px 12px;
  border-radius: 8px;
  color: #cbd5e1;
  display: flex;
  justify-content: space-between;
  align-items: center;
  border: 0;
  background: transparent;
  width: 100%;
  text-align: left;
  cursor: pointer;
}

.menu-item.router-link-active {
  background: rgba(59, 130, 246, 0.25);
  color: #fff;
}

.menu-toggle {
  color: #cbd5e1;
}

.submenu {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-left: 8px;
}

.sub-item {
  padding-left: 20px;
}

.badge {
  min-width: 18px;
  height: 18px;
  border-radius: 999px;
  background: #ef4444;
  color: #fff;
  font-size: 12px;
  line-height: 18px;
  text-align: center;
  padding: 0 4px;
}

.main {
  padding: 18px;
}

.topbar {
  padding: 16px 20px;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.breadcrumb {
  display: flex;
  gap: 8px;
  color: #64748b;
  font-size: 13px;
}

.page-title {
  display: inline-block;
  margin-top: 6px;
  font-size: 18px;
}

.right {
  display: flex;
  align-items: center;
  gap: 10px;
}

.top-avatar {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  object-fit: cover;
  border: 1px solid #cbd5e1;
}

.top-avatar.placeholder {
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  color: #64748b;
  background: #f8fafc;
}

.role {
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 12px;
  color: #1d4ed8;
  background: #dbeafe;
  text-transform: uppercase;
}

.content {
  margin-top: 14px;
  background: #fff;
  border-radius: 14px;
  padding: 20px;
  box-shadow: 0 12px 30px rgba(15, 23, 42, 0.08);
  min-height: calc(100vh - 100px);
}

@media (max-width: 960px) {
  .admin-shell {
    grid-template-columns: 1fr;
  }
  .sidebar {
    padding-bottom: 10px;
  }
  .menu {
    margin-top: 16px;
    flex-direction: row;
    flex-wrap: wrap;
  }
}
</style>
