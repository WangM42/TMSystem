<template>
  <section>
    <div class="page-head">
      <h2>阶段任务</h2>
      <p>
        按任务要求提交内容与附件；<strong>超过截止时间后不可提交、不可撤回</strong>，教师也可单独设置任务是否允许撤回。<br />
        仅展示您团队选题课题所关联<strong>课程</strong>下的阶段任务（选题待审核或已通过且课题已关联课程大纲时生效）。
      </p>
    </div>
    <div class="card box">
      <table>
        <thead>
          <tr>
            <th>任务</th>
            <th>课程</th>
            <th>指标点</th>
            <th>截止时间</th>
            <th>分值</th>
            <th>状态</th>
            <th>教师反馈</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="tasks.length === 0">
            <td colspan="8" class="empty-tip">暂无阶段任务（请先完成选题，且教师需将任务关联到与课题相同的课程大纲）</td>
          </tr>
          <tr v-for="t in tasks" :key="t.id">
            <td>{{ t.title }}</td>
            <td>{{ t.outline_course_name || "—" }}</td>
            <td class="ind-cell">{{ (t.indicator_names || []).join("、") || "—" }}</td>
            <td>{{ t.deadline }}</td>
            <td>{{ t.score }}</td>
            <td>
              <span class="tag done" v-if="t.task_status === 'completed'">完成</span>
              <span class="tag rejected" v-else-if="t.task_status === 'rejected'">已驳回</span>
              <span class="tag withdrawn" v-else-if="t.task_status === 'withdrawn'">已撤回</span>
              <span class="tag pending" v-else>待完成</span>
              <span class="tag overdue" v-if="t.is_overdue">逾期</span>
              <span class="tag locked" v-if="!t.allow_withdraw">不可撤回</span>
            </td>
            <td class="feedback-cell">
              <div>{{ t.submission?.feedback || "-" }}</div>
              <div class="mini" v-if="t.submission">
                <template v-if="scoreBreakdownLines(t).length">
                  <div>团队评分：{{ t.submission?.review_score ?? "-" }}</div>
                  <div class="breakdown">{{ scoreBreakdownLines(t).join("；") }}</div>
                </template>
                <template v-else>团队评分：{{ t.submission?.review_score ?? "-" }}</template>
                <div v-if="t.submission?.member_task_score">
                  本次任务分：{{ t.submission.member_task_score.final_score }}
                  <span class="breakdown">
                    （个人评分：{{ t.submission.member_task_score.individual_score }}）
                  </span>
                </div>
              </div>
            </td>
            <td>
              <button
                class="btn-primary"
                @click="openSubmit(t)"
                :disabled="t.task_status === 'completed' || t.is_overdue"
              >
                {{
                  t.task_status === "completed"
                    ? "已提交"
                    : t.is_overdue
                      ? "已截止"
                      : "提交任务"
                }}
              </button>
              <button
                v-if="t.task_status === 'completed'"
                class="op-btn"
                :disabled="t.is_overdue || !t.allow_withdraw"
                @click="withdrawTask(t)"
              >
                {{ t.allow_withdraw ? "撤回" : "不可撤回" }}
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <div class="card box">
      <div class="team-task-head">
        <h3>队内任务分配</h3>
        <span class="mini">{{ isLeader ? "队长视角（可发布）" : "队员视角（查看分配给我的任务）" }}</span>
      </div>
      <div v-if="isLeader" class="team-task-form">
        <input v-model="teamTaskForm.title" placeholder="任务标题" />
        <select v-model.number="teamTaskForm.assignee_user_id">
          <option :value="0">请选择队员</option>
          <option v-for="m in membersForAssign" :key="m.user_id" :value="m.user_id">
            {{ m.name || m.username }}
          </option>
        </select>
        <input v-model="teamTaskForm.deadline" type="datetime-local" />
        <textarea v-model="teamTaskForm.description" rows="2" placeholder="任务说明（可选）"></textarea>
        <div class="actions">
          <button class="btn-primary" @click="publishTeamTask">发布给队员</button>
        </div>
      </div>
      <table>
        <thead>
          <tr>
            <th>任务</th>
            <th>接收人</th>
            <th>发布人</th>
            <th>截止时间</th>
            <th>状态</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="t in teamMemberTasks" :key="`tm-${t.id}`">
            <td>{{ t.title }}</td>
            <td>{{ t.assignee_name || "-" }}</td>
            <td>{{ t.creator_name || "-" }}</td>
            <td>{{ t.deadline || "-" }}</td>
            <td>
              <span class="tag done" v-if="t.status === 'confirmed'">已确认</span>
              <span class="tag pending" v-else-if="t.status === 'pending'">待提交</span>
              <span class="tag pending" v-else-if="t.status === 'submitted'">已提交</span>
              <span class="tag withdrawn" v-else-if="t.status === 'withdrawn'">已撤回</span>
              <span class="tag rejected" v-else-if="t.status === 'rejected'">已驳回</span>
              <span class="tag pending" v-else>{{ teamTaskStatusText(t.status) }}</span>
              <div class="mini" v-if="t.feedback">队长意见：{{ t.feedback }}</div>
              <div class="mini" v-if="(t.files || []).length">
                附件：
                <button
                  v-for="f in t.files"
                  :key="`f-${t.id}-${f.index}`"
                  class="link-btn"
                  @click="downloadTeamTaskFile(t, f)"
                >
                  {{ f.name }}
                </button>
              </div>
            </td>
            <td>
              <button v-if="isAssignee(t)" class="op-btn" :disabled="t.status === 'confirmed'" @click="openTeamTaskSubmit(t)">
                {{ t.status === "submitted" ? "重新提交" : "提交" }}
              </button>
              <button v-if="isAssignee(t) && t.status === 'submitted'" class="op-btn" @click="withdrawTeamTask(t)">撤回</button>
              <button v-if="isLeader && t.status === 'submitted'" class="op-btn" @click="reviewTeamTask(t, 'confirm')">确认</button>
              <button v-if="isLeader && t.status === 'submitted'" class="op-btn danger" @click="reviewTeamTask(t, 'reject')">驳回</button>
              <button v-if="isLeader && t.status !== 'confirmed'" class="op-btn danger" @click="removeTeamTask(t)">删除</button>
            </td>
          </tr>
          <tr v-if="teamMemberTasks.length === 0">
            <td colspan="6" class="empty-tip">暂无队内任务</td>
          </tr>
        </tbody>
      </table>
    </div>

    <div v-if="showSubmit" class="mask" @click.self="showSubmit = false">
      <div class="card modal">
        <h3>提交任务：{{ currentTask?.title }}</h3>
        <p v-if="currentTask?.outline_course_name" class="hint">
          关联课程：{{ currentTask.outline_course_name }}
        </p>
        <p v-if="(currentTask?.indicator_names || []).length" class="hint">
          关联指标点：{{ (currentTask.indicator_names || []).join("、") }}
        </p>
        <p class="hint">支持多文件上传（可上传报告、压缩包、截图等附件）</p>
        <textarea v-model="submitForm.content" rows="4" placeholder="提交说明"></textarea>
        <input type="file" multiple @change="pickFiles" />
        <div class="actions">
          <button class="btn-primary" @click="submitTask">提交</button>
          <button class="op-btn" @click="showSubmit = false">取消</button>
        </div>
      </div>
    </div>
    <div v-if="showTeamTaskSubmit" class="mask" @click.self="showTeamTaskSubmit = false">
      <div class="card modal">
        <h3>队内任务提交：{{ currentTeamTask?.title }}</h3>
        <textarea v-model="teamTaskSubmitForm.content" rows="4" placeholder="提交说明"></textarea>
        <input type="file" multiple @change="pickTeamTaskFiles" />
        <div class="actions">
          <button class="btn-primary" @click="submitTeamTask">提交给队长</button>
          <button class="op-btn" @click="showTeamTaskSubmit = false">取消</button>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup>
import { onMounted, reactive, ref } from "vue";
import { useAuthStore } from "../store/auth";
import { myTeamApi } from "../api/team";
import {
  createTeamMemberTaskApi,
  deleteTeamMemberTaskApi,
  downloadTeamMemberTaskFileApi,
  listTasksApi,
  listTeamMemberTasksApi,
  reviewTeamMemberTaskApi,
  submitTaskApi,
  submitTeamMemberTaskApi,
  withdrawTeamMemberTaskApi,
  withdrawTaskApi
} from "../api/task";

const tasks = ref([]);
const showSubmit = ref(false);
const currentTask = ref(null);
const submitForm = reactive({ content: "", files: [] });
const teamMemberTasks = ref([]);
const myTeam = ref(null);
const isLeader = ref(false);
const membersForAssign = ref([]);
const teamTaskForm = reactive({
  title: "",
  description: "",
  assignee_user_id: 0,
  deadline: ""
});
const authStore = useAuthStore();
const meId = ref(0);
const showTeamTaskSubmit = ref(false);
const currentTeamTask = ref(null);
const teamTaskSubmitForm = reactive({
  content: "",
  files: []
});

async function loadTasks() {
  tasks.value = (await listTasksApi()).data || [];
}

function scoreBreakdownLines(t) {
  const sub = t.submission;
  const raw = sub?.review_indicator_scores;
  const indicators = t.review_indicators || [];
  if (!raw || typeof raw !== "object" || indicators.length < 2) return [];
  const parts = [];
  for (const ind of indicators) {
    const v = raw[ind.id] ?? raw[String(ind.id)];
    if (v == null || v === "") continue;
    parts.push(`${ind.name || ind.id}：${v}`);
  }
  return parts.length >= 2 ? parts : [];
}

async function loadMyTeam() {
  const team = (await myTeamApi()).data || null;
  myTeam.value = team;
  meId.value = Number(authStore.user?.id || 0);
  const members = team?.members || [];
  isLeader.value = members.some((m) => Number(m.user_id) === meId.value && m.is_leader);
  membersForAssign.value = members.filter((m) => !m.is_leader);
}
async function loadTeamMemberTasks() {
  teamMemberTasks.value = (await listTeamMemberTasksApi()).data || [];
}
function openSubmit(task) {
  if (task.is_overdue || task.task_status === "completed") return;
  currentTask.value = task;
  submitForm.content = "";
  submitForm.files = [];
  showSubmit.value = true;
}
function pickFiles(e) {
  submitForm.files = Array.from(e.target.files || []);
}
async function submitTask() {
  try {
    await submitTaskApi(currentTask.value.id, submitForm);
    showSubmit.value = false;
    await loadTasks();
    window.alert("任务提交成功");
  } catch (error) {
    window.alert(error?.response?.data?.message || "提交失败");
  }
}
async function withdrawTask(task) {
  if (task.is_overdue) return;
  if (!task.allow_withdraw) {
    window.alert("教师已设置该任务不可撤回");
    return;
  }
  try {
    if (!window.confirm("确认撤回该任务提交吗？")) return;
    await withdrawTaskApi(task.id);
    await loadTasks();
    window.alert("任务已撤回，可重新提交");
  } catch (error) {
    window.alert(error?.response?.data?.message || "撤回失败");
  }
}
async function publishTeamTask() {
  try {
    await createTeamMemberTaskApi({
      title: teamTaskForm.title,
      description: teamTaskForm.description,
      assignee_user_id: teamTaskForm.assignee_user_id,
      deadline: teamTaskForm.deadline ? new Date(teamTaskForm.deadline).toISOString() : ""
    });
    teamTaskForm.title = "";
    teamTaskForm.description = "";
    teamTaskForm.assignee_user_id = 0;
    teamTaskForm.deadline = "";
    await loadTeamMemberTasks();
    window.alert("队内任务已发布");
  } catch (error) {
    window.alert(error?.response?.data?.message || "发布失败");
  }
}
function isAssignee(task) {
  return Number(task.assignee_user_id) === Number(meId.value || 0);
}
function teamTaskStatusText(status) {
  if (status === "submitted") return "已提交";
  if (status === "withdrawn") return "已撤回";
  if (status === "rejected") return "已驳回";
  if (status === "confirmed") return "已确认";
  return "待提交";
}
function openTeamTaskSubmit(task) {
  currentTeamTask.value = task;
  teamTaskSubmitForm.content = task.submit_content || "";
  teamTaskSubmitForm.files = [];
  showTeamTaskSubmit.value = true;
}
function pickTeamTaskFiles(e) {
  teamTaskSubmitForm.files = Array.from(e.target.files || []);
}
async function submitTeamTask() {
  try {
    await submitTeamMemberTaskApi(currentTeamTask.value.id, {
      content: teamTaskSubmitForm.content,
      files: teamTaskSubmitForm.files
    });
    showTeamTaskSubmit.value = false;
    await loadTeamMemberTasks();
    window.alert("队内任务已提交给队长");
  } catch (error) {
    window.alert(error?.response?.data?.message || "提交失败");
  }
}
async function withdrawTeamTask(task) {
  try {
    if (!window.confirm("确认撤回该队内任务提交吗？")) return;
    await withdrawTeamMemberTaskApi(task.id);
    await loadTeamMemberTasks();
    window.alert("已撤回，可重新提交");
  } catch (error) {
    window.alert(error?.response?.data?.message || "撤回失败");
  }
}
async function reviewTeamTask(task, action) {
  try {
    let feedback = "";
    if (action === "reject") {
      feedback = window.prompt("请输入驳回意见", "请补充材料后重新提交") || "";
    }
    await reviewTeamMemberTaskApi(task.id, action, feedback);
    await loadTeamMemberTasks();
    window.alert(action === "confirm" ? "已确认" : "已驳回");
  } catch (error) {
    window.alert(error?.response?.data?.message || "审核失败");
  }
}
async function downloadTeamTaskFile(task, file) {
  try {
    const blob = await downloadTeamMemberTaskFileApi(task.id, file.index);
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = file.name || "附件";
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  } catch (error) {
    window.alert(error?.response?.data?.message || "下载失败");
  }
}
async function removeTeamTask(task) {
  try {
    if (!window.confirm("确认删除该队内任务吗？")) return;
    await deleteTeamMemberTaskApi(task.id);
    await loadTeamMemberTasks();
    window.alert("删除成功");
  } catch (error) {
    window.alert(error?.response?.data?.message || "删除失败");
  }
}
onMounted(async () => {
  await loadTasks();
  await loadMyTeam();
  await loadTeamMemberTasks();
});
</script>

<style scoped>
.page-head h2 {
  margin: 0;
}
.page-head p {
  margin: 6px 0 0;
  color: #64748b;
}
.box {
  margin-top: 12px;
  padding: 16px;
}
table { width: 100%; border-collapse: collapse; }
th, td { border-bottom: 1px solid #e2e8f0; padding: 10px; text-align: left; }
th { background: #f8fafc; color: #475569; font-weight: 600; }
.feedback-cell {
  max-width: 280px;
  white-space: pre-wrap;
  word-break: break-word;
}
.ind-cell {
  max-width: 220px;
  font-size: 13px;
  color: #475569;
}
.mask { position: fixed; inset: 0; background: rgba(15,23,42,.35); display: flex; align-items: center; justify-content: center; }
.modal { width: 560px; padding: 16px; }
textarea, input { width: 100%; border: 1px solid #cbd5e1; border-radius: 8px; padding: 8px 10px; margin-bottom: 10px; }
.actions { display: flex; justify-content: flex-end; gap: 8px; }
.op-btn { border: 1px solid #cbd5e1; border-radius: 8px; background: #fff; padding: 6px 10px; }
.danger { color: #b91c1c; }
.link-btn {
  border: none;
  background: transparent;
  color: #1d4ed8;
  cursor: pointer;
  padding: 0 4px;
}
.btn-primary:disabled {
  opacity: 0.65;
  cursor: not-allowed;
}
.hint {
  margin: 4px 0 8px;
  color: #64748b;
  font-size: 13px;
}
.team-task-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}
.team-task-form {
  margin-bottom: 10px;
}
.empty-tip {
  text-align: center;
  color: #64748b;
}
.tag {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 12px;
  margin-right: 6px;
}
.done { background: #dcfce7; color: #166534; }
.pending { background: #fef3c7; color: #92400e; }
.overdue { background: #fee2e2; color: #991b1b; }
.rejected { background: #fee2e2; color: #991b1b; }
.withdrawn { background: #e2e8f0; color: #334155; }
.locked { background: #f1f5f9; color: #475569; }
</style>
