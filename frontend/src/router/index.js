/**
 * 应用路由表：公开页（登录、无权限）、主布局子路由按角色 meta.roles 控制访问。
 * 守卫逻辑见 ../permission/index.js。
 */
import { createRouter, createWebHistory } from "vue-router";

import MainLayout from "../layout/MainLayout.vue";
import AchievementStudentView from "../views/AchievementStudentView.vue";
import AchievementTeacherView from "../views/AchievementTeacherView.vue";
import DocCheckTeacherView from "../views/DocCheckTeacherView.vue";
import GradeStudentView from "../views/GradeStudentView.vue";
import GradeTeacherView from "../views/GradeTeacherView.vue";
import GradeAnalysisView from "../views/GradeAnalysisView.vue";
import LoginView from "../views/LoginView.vue";
import MessageCenterView from "../views/MessageCenterView.vue";
import NoticeManageView from "../views/NoticeManageView.vue";
import NoticeListView from "../views/NoticeListView.vue";
import UnauthorizedView from "../views/UnauthorizedView.vue";
import ClassManageView from "../views/ClassManageView.vue";
import OutlineIndicatorView from "../views/OutlineIndicatorView.vue";
import StudentImportView from "../views/StudentImportView.vue";
import TaskStudentView from "../views/TaskStudentView.vue";
import TaskTeacherView from "../views/TaskTeacherView.vue";
import TopicBrowseStudentView from "../views/TopicBrowseStudentView.vue";
import TopicManageTeacherView from "../views/TopicManageTeacherView.vue";
import TeamReviewView from "../views/TeamReviewView.vue";
import TeamAdminView from "../views/TeamAdminView.vue";
import TeamStudentView from "../views/TeamStudentView.vue";
import UserManageView from "../views/UserManageView.vue";
import AttendanceTeacherView from "../views/AttendanceTeacherView.vue";
import AttendanceStudentView from "../views/AttendanceStudentView.vue";
import ProfileView from "../views/ProfileView.vue";
import ChatPanelView from "../views/ChatPanelView.vue";
import { setupRouterGuards } from "../permission";

/** @type {import("vue-router").RouteRecordRaw[]} */
const routes = [
  {
    path: "/login",
    name: "login",
    component: LoginView,
    meta: { public: true, title: "登录" }
  },
  {
    path: "/unauthorized",
    name: "unauthorized",
    component: UnauthorizedView,
    meta: { public: true, title: "无权限" }
  },
  {
    path: "/",
    component: MainLayout,
    meta: { title: "首页" },
    children: [
      {
        path: "",
        redirect: "/profile"
      },
      {
        path: "admin",
        redirect: "/profile"
      },
      {
        path: "teacher",
        redirect: "/profile"
      },
      {
        path: "users",
        name: "users",
        component: UserManageView,
        meta: { roles: ["admin"], title: "用户管理" }
      },
      {
        path: "classes",
        name: "classes",
        component: ClassManageView,
        meta: { roles: ["admin"], title: "班级管理" }
      },
      {
        path: "student-import",
        name: "student-import",
        component: StudentImportView,
        meta: { roles: ["admin"], title: "Excel学生导入" }
      },
      {
        path: "team",
        name: "team",
        component: TeamStudentView,
        meta: { roles: ["student"], title: "我的团队" }
      },
      {
        path: "team-admin",
        name: "team-admin",
        component: TeamAdminView,
        meta: { roles: ["admin"], title: "团队组建管理" }
      },
      {
        path: "team-review",
        name: "team-review",
        component: TeamReviewView,
        meta: { roles: ["teacher"], title: "团队审核" }
      },
      {
        path: "outline-manage",
        name: "outline-manage",
        component: OutlineIndicatorView,
        props: { mode: "outline" },
        meta: { roles: ["teacher"], title: "课程大纲" }
      },
      {
        path: "outline-list",
        name: "outline-list",
        component: OutlineIndicatorView,
        props: { mode: "outline-list" },
        meta: { roles: ["teacher", "admin"], title: "课程大纲列表" }
      },
      {
        path: "outline-view",
        name: "outline-view",
        component: OutlineIndicatorView,
        props: { mode: "outline", readonly: true },
        meta: { roles: ["student"], title: "课程大纲" }
      },
      {
        path: "indicator-manage",
        name: "indicator-manage",
        component: OutlineIndicatorView,
        props: { mode: "indicator" },
        meta: { roles: ["teacher", "admin"], title: "课程指标" }
      },
      {
        path: "course-manage/publish",
        name: "course-manage-publish",
        component: TopicManageTeacherView,
        props: { mode: "publish" },
        meta: { roles: ["teacher"], title: "发布课题" }
      },
      {
        path: "course-manage/list",
        name: "course-manage-list",
        component: TopicManageTeacherView,
        props: { mode: "list" },
        meta: { roles: ["teacher", "admin"], title: "课题列表" }
      },
      {
        path: "course-manage/review",
        name: "course-manage-review",
        component: TopicManageTeacherView,
        props: { mode: "review" },
        meta: { roles: ["teacher", "admin"], title: "课题审核" }
      },
      {
        path: "topic-browse",
        name: "topic-browse",
        component: TopicBrowseStudentView,
        meta: { roles: ["student"], title: "课题浏览与选题" }
      },
      {
        path: "notice-manage",
        name: "notice-manage",
        component: NoticeManageView,
        meta: { roles: ["teacher", "admin"], title: "发布公告" }
      },
      {
        path: "notice-list",
        name: "notice-list",
        component: NoticeListView,
        meta: { roles: ["teacher", "admin"], title: "公告列表" }
      },
      {
        path: "messages",
        name: "messages",
        component: MessageCenterView,
        meta: { roles: ["admin", "teacher", "student"], title: "站内消息" }
      },
      {
        path: "achievement-manage/review",
        name: "achievement-manage-review",
        component: AchievementTeacherView,
        props: { mode: "review" },
        meta: { roles: ["teacher"], title: "成果审核" }
      },
      {
        path: "achievement-manage/library",
        name: "achievement-manage-library",
        component: AchievementTeacherView,
        props: { mode: "library" },
        meta: { roles: ["teacher", "admin"], title: "成果库" }
      },
      {
        path: "achievement-manage/showcase",
        name: "achievement-manage-showcase",
        component: AchievementTeacherView,
        props: { mode: "showcase" },
        meta: { roles: ["teacher", "admin", "student"], title: "优秀成果展示" }
      },
      {
        path: "achievement-manage/doc-library",
        name: "achievement-manage-doc-library",
        component: DocCheckTeacherView,
        props: { mode: "library" },
        meta: { roles: ["teacher", "admin"], title: "文档库" }
      },
      {
        path: "achievement-manage/doc-check",
        name: "achievement-manage-doc-check",
        component: DocCheckTeacherView,
        props: { mode: "check" },
        meta: { roles: ["teacher", "admin"], title: "文档查重" }
      },
      {
        path: "achievement-teacher",
        redirect: "/achievement-manage/review"
      },
      {
        path: "achievement-student",
        name: "achievement-student",
        component: AchievementStudentView,
        props: { mode: "submit" },
        meta: { roles: ["student"], title: "成果提交" }
      },
      {
        path: "achievement-member-review",
        name: "achievement-member-review",
        component: AchievementStudentView,
        props: { mode: "member-review" },
        meta: { roles: ["student"], title: "队员成果审核" }
      },
      {
        path: "grades-analysis",
        name: "grades-analysis",
        component: GradeAnalysisView,
        meta: { roles: ["teacher", "admin"], title: "成绩分析" }
      },
      {
        path: "grades-teacher",
        name: "grades-teacher",
        component: GradeTeacherView,
        meta: { roles: ["teacher", "admin"], title: "成绩管理" }
      },
      {
        path: "grades-student",
        name: "grades-student",
        component: GradeStudentView,
        meta: { roles: ["student"], title: "我的成绩" }
      },
      {
        path: "task-manage/create",
        name: "task-manage-create",
        component: TaskTeacherView,
        props: { mode: "create" },
        meta: { roles: ["teacher"], title: "创建任务" }
      },
      {
        path: "task-manage/list",
        name: "task-manage-list",
        component: TaskTeacherView,
        props: { mode: "list" },
        meta: { roles: ["teacher"], title: "任务列表" }
      },
      {
        path: "task-manage/reminders",
        name: "task-manage-reminders",
        component: TaskTeacherView,
        props: { mode: "reminders" },
        meta: { roles: ["teacher"], title: "逾期提醒" }
      },
      {
        path: "task-student",
        name: "task-student",
        component: TaskStudentView,
        meta: { roles: ["student"], title: "阶段任务" }
      },
      {
        path: "attendance-manage/create",
        name: "attendance-manage-create",
        component: AttendanceTeacherView,
        props: { mode: "create" },
        meta: { roles: ["teacher"], title: "新建签到规则" }
      },
      {
        path: "attendance-manage/list",
        name: "attendance-manage-list",
        component: AttendanceTeacherView,
        props: { mode: "list" },
        meta: { roles: ["teacher"], title: "签到规则列表" }
      },
      {
        path: "attendance-manage/stats",
        name: "attendance-manage-stats",
        component: AttendanceTeacherView,
        props: { mode: "stats" },
        meta: { roles: ["teacher"], title: "签到数据统计" }
      },
      {
        path: "attendance-teacher",
        redirect: "/attendance-manage/create"
      },
      {
        path: "attendance-student",
        name: "attendance-student",
        component: AttendanceStudentView,
        meta: { roles: ["student"], title: "日常管理" }
      },
      {
        path: "profile",
        name: "profile",
        component: ProfileView,
        meta: { roles: ["admin", "teacher", "student"], title: "个人信息" }
      },
      {
        path: "chat/all",
        name: "chat-all",
        component: ChatPanelView,
        props: { mode: "all" },
        meta: { roles: ["admin", "teacher", "student"], title: "全员交流" }
      },
      {
        path: "chat/team",
        name: "chat-team",
        component: ChatPanelView,
        props: { mode: "team" },
        meta: { roles: ["student"], title: "团队交流" }
      }
    ]
  }
];

const router = createRouter({
  history: createWebHistory(),
  routes
});

setupRouterGuards(router);

export default router;
