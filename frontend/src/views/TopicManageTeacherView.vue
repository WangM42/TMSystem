<template>
  <section>
    <div class="page-head">
      <h2>{{ pageTitle }}</h2>
      <p>{{ pageDesc }}</p>
    </div>
    <div v-if="showPublish" class="card box">
      <h3>发布新课题</h3>
      <div class="form-grid">
        <div class="form-item">
          <label>课题标题</label>
          <input v-model="form.title" placeholder="请输入课题标题" />
        </div>
        <div class="form-item">
          <label>分类</label>
          <select v-model="form.category">
            <option value="">请选择分类</option>
            <option value="Web开发">Web开发</option>
            <option value="人工智能">人工智能</option>
            <option value="Python">Python</option>
            <option value="Java">Java</option>
            <option value="__custom__">自定义</option>
          </select>
        </div>
        <div class="form-item" v-if="form.category === '__custom__'">
          <label>自定义分类</label>
          <input v-model="form.custom_category" placeholder="请输入自定义分类" />
        </div>
        <div class="form-item">
          <label>难度</label>
          <select v-model="form.difficulty">
            <option value="">请选择难度</option>
            <option value="easy">easy</option>
            <option value="medium">medium</option>
            <option value="hard">hard</option>
          </select>
        </div>
        <div class="form-item">
          <label>课程名称</label>
          <select v-model="form.outline_id">
            <option value="">请选择课程名称</option>
            <option v-for="o in outlines" :key="o.id" :value="o.id">
              {{ o.course_name || o.title }}
            </option>
          </select>
        </div>
        <div class="form-item">
          <label>人数上限（队）</label>
          <input v-model.number="form.max_teams" type="number" placeholder="如：2" />
        </div>
        <div class="form-item full">
          <label>截止时间</label>
          <input v-model="form.deadline" type="datetime-local" />
        </div>
      </div>
      <label>课题描述</label>
      <textarea v-model="form.description" rows="3" placeholder="请输入课题描述"></textarea>
      <div class="actions">
        <button class="btn-primary" @click="publishTopic">发布课题</button>
      </div>
    </div>

    <div v-if="showList" class="card box">
      <div class="list-head">
        <h3>已发布课题</h3>
        <span class="count-tag">共 {{ topicTotal }} 条</span>
      </div>
      <div class="list-toolbar">
        <input v-model="listFilters.keyword" placeholder="搜索课题标题/课程名称" @change="handleTopicFilterChange" />
        <select v-model="listFilters.category" @change="handleTopicFilterChange">
          <option value="">全部分类</option>
          <option v-for="c in categoryOptions" :key="c" :value="c">{{ c }}</option>
        </select>
        <select v-model="listFilters.difficulty" @change="handleTopicFilterChange">
          <option value="">全部难度</option>
          <option value="easy">easy</option>
          <option value="medium">medium</option>
          <option value="hard">hard</option>
        </select>
        <button class="op-btn" @click="resetListFilters">重置</button>
        <button class="op-btn" @click="downloadAllTopicData">数据导出</button>
      </div>
      <table>
        <thead>
          <tr>
            <th>标题</th>
            <th>课程名称</th>
            <th>分类</th>
            <th>难度</th>
            <th>大纲指标点</th>
            <th>团队数</th>
            <th v-if="!isAdminViewer">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="t in topics" :key="t.id">
            <td class="title-cell">{{ t.title }}</td>
            <td>{{ t.outline_course_name || "-" }}</td>
            <td><span class="badge">{{ t.category || "-" }}</span></td>
            <td><span class="badge level">{{ t.difficulty || "-" }}</span></td>
            <td>{{ (t.indicator_names || []).join("、") || "-" }}</td>
            <td>{{ t.selected_count || 0 }}/{{ t.max_teams }}</td>
            <td v-if="!isAdminViewer">
              <div class="assign-row">
                <select v-model="assignTeamMap[t.id]">
                  <option value="">选择团队手动分配</option>
                  <option v-for="team in assignableTeams" :key="team.id" :value="team.id">
                    {{ team.team_name }}
                  </option>
                </select>
                <button class="op-btn assign-btn" @click="assignTeam(t.id)">分配</button>
              </div>
              <button class="op-btn" @click="openEdit(t)">编辑</button>
              <button class="op-btn danger" @click="removeTopic(t.id)">删除</button>
            </td>
          </tr>
          <tr v-if="topics.length === 0">
            <td :colspan="isAdminViewer ? 6 : 7" class="empty-row">暂无符合条件的课题</td>
          </tr>
        </tbody>
      </table>
      <div class="pager" v-if="topicTotal > topicPageSize">
        <button class="op-btn" :disabled="topicPage <= 1" @click="changeTopicPage(topicPage - 1)">上一页</button>
        <span>第 {{ topicPage }} / {{ topicPages }} 页，共 {{ topicTotal }} 条</span>
        <button class="op-btn" :disabled="topicPage >= topicPages" @click="changeTopicPage(topicPage + 1)">下一页</button>
        <select v-model.number="topicPageSize" @change="changeTopicPage(1)">
          <option :value="5">5 条/页</option>
          <option :value="10">10 条/页</option>
          <option :value="20">20 条/页</option>
          <option :value="50">50 条/页</option>
        </select>
      </div>
    </div>

    <div v-if="showReview" class="card box">
      <div class="list-head">
        <h3>选题审核</h3>
        <span class="count-tag">共 {{ selectionTotal }} 条</span>
      </div>
      <table>
        <thead>
          <tr>
            <th>团队</th>
            <th>课题</th>
            <th>状态</th>
            <th>驳回原因</th>
            <th v-if="!isAdminViewer">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="s in selections" :key="s.id">
            <td>{{ s.team_name }}</td><td>{{ s.topic_title }}</td><td>{{ s.status }}</td>
            <td>{{ s.reject_reason || "-" }}</td>
            <td v-if="!isAdminViewer">
              <button class="op-btn" v-if="s.status==='pending'" @click="review(s.id,'approve')">通过</button>
              <button class="op-btn danger" v-if="s.status==='pending'" @click="reject(s.id)">驳回</button>
            </td>
          </tr>
        </tbody>
      </table>
      <div class="pager" v-if="selectionTotal > selectionPageSize">
        <button class="op-btn" :disabled="selectionPage <= 1" @click="changeSelectionPage(selectionPage - 1)">
          上一页
        </button>
        <span>第 {{ selectionPage }} / {{ selectionPages }} 页，共 {{ selectionTotal }} 条</span>
        <button
          class="op-btn"
          :disabled="selectionPage >= selectionPages"
          @click="changeSelectionPage(selectionPage + 1)"
        >
          下一页
        </button>
        <select v-model.number="selectionPageSize" @change="changeSelectionPage(1)">
          <option :value="5">5 条/页</option>
          <option :value="10">10 条/页</option>
          <option :value="20">20 条/页</option>
          <option :value="50">50 条/页</option>
        </select>
      </div>
    </div>

    <div v-if="showEdit && !isAdminViewer" class="mask" @click.self="showEdit = false">
      <div class="card modal">
        <h3>编辑课题</h3>
        <div class="form-grid">
          <div class="form-item">
            <label>课题标题</label>
            <input v-model="editForm.title" placeholder="请输入课题标题" />
          </div>
          <div class="form-item">
            <label>分类</label>
            <select v-model="editForm.category">
              <option value="">请选择分类</option>
              <option value="Web开发">Web开发</option>
              <option value="人工智能">人工智能</option>
              <option value="Python">Python</option>
              <option value="Java">Java</option>
              <option value="__custom__">自定义</option>
            </select>
          </div>
          <div class="form-item" v-if="editForm.category === '__custom__'">
            <label>自定义分类</label>
            <input v-model="editForm.custom_category" placeholder="请输入自定义分类" />
          </div>
          <div class="form-item">
            <label>难度</label>
            <select v-model="editForm.difficulty">
              <option value="">请选择难度</option>
              <option value="easy">easy</option>
              <option value="medium">medium</option>
              <option value="hard">hard</option>
            </select>
          </div>
          <div class="form-item">
            <label>课程名称</label>
            <select v-model="editForm.outline_id">
              <option value="">请选择课程名称</option>
              <option v-for="o in outlines" :key="o.id" :value="o.id">
                {{ o.course_name || o.title }}
              </option>
            </select>
          </div>
          <div class="form-item">
            <label>人数上限（队）</label>
            <input v-model.number="editForm.max_teams" type="number" />
          </div>
          <div class="form-item full">
            <label>截止时间</label>
            <input v-model="editForm.deadline" type="datetime-local" />
          </div>
        </div>
        <label>课题描述</label>
        <textarea v-model="editForm.description" rows="3" placeholder="请输入课题描述"></textarea>
        <div class="actions">
          <button class="btn-primary" @click="saveEdit">保存修改</button>
          <button class="op-btn" @click="showEdit = false">取消</button>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from "vue";
import { useAuthStore } from "../store/auth";
import {
  createTopicApi,
  assignTopicToTeamApi,
  deleteTopicApi,
  exportAllTopicDataApi,
  listOutlinesApi,
  listSelectionsApi,
  listTopicsApi,
  updateTopicApi,
  reviewSelectionApi
} from "../api/topic";
import { reviewTeamsApi } from "../api/team";

const props = defineProps({
  mode: {
    type: String,
    default: "publish"
  }
});

const authStore = useAuthStore();
const isAdminViewer = computed(() => authStore.role === "admin");

const form = reactive({
  title: "",
  description: "",
  category: "",
  custom_category: "",
  difficulty: "",
  outline_id: "",
  max_teams: 1,
  deadline: "",
});
const topics = ref([]);
const selections = ref([]);
const outlines = ref([]);
const assignableTeams = ref([]);
const assignTeamMap = reactive({});
const topicPage = ref(1);
const topicPageSize = ref(5);
const topicTotal = ref(0);
const selectionPage = ref(1);
const selectionPageSize = ref(5);
const selectionTotal = ref(0);
const listFilters = reactive({
  keyword: "",
  category: "",
  difficulty: ""
});
const showEdit = ref(false);
const editForm = reactive({
  id: null,
  title: "",
  description: "",
  category: "",
  custom_category: "",
  difficulty: "",
  outline_id: "",
  max_teams: 1,
  deadline: "",
});
const builtInCategories = ["Web开发", "人工智能", "Python", "Java"];
const topicPages = computed(() => Math.max(1, Math.ceil(topicTotal.value / topicPageSize.value)));
const selectionPages = computed(() => Math.max(1, Math.ceil(selectionTotal.value / selectionPageSize.value)));

function resolveCategory(category, customCategory) {
  return category === "__custom__" ? (customCategory || "").trim() : category;
}
const showPublish = computed(() => props.mode === "publish");
const showList = computed(() => props.mode === "list");
const showReview = computed(() => props.mode === "review");
const categoryOptions = computed(() => {
  const values = topics.value.map((t) => (t.category || "").trim()).filter(Boolean);
  return [...new Set([...builtInCategories, ...values])];
});
const pageTitle = computed(() => {
  if (props.mode === "list") return "课题列表";
  if (props.mode === "review") return "课题审核";
  return "发布课题";
});
const pageDesc = computed(() => {
  if (isAdminViewer.value && props.mode === "list") {
    return "管理员可查看全校课题列表并使用数据导出；不可编辑、删除或分配。";
  }
  if (isAdminViewer.value && props.mode === "review") {
    return "管理员仅可查看选题审核记录，不可通过或驳回。";
  }
  if (props.mode === "list") return "查看并维护已发布课题信息。";
  if (props.mode === "review") return "对团队提交的选题申请进行审核。";
  return "填写课题信息并发布；课题须选择课程大纲，成果审核将按该大纲下的指标点评分。";
});

function unwrapList(payload) {
  if (Array.isArray(payload)) return payload;
  return payload?.items || payload?.list || payload?.rows || payload?.data || [];
}

async function loadTopics() {
  const res = await listTopicsApi({
    keyword: listFilters.keyword.trim(),
    category: listFilters.category,
    difficulty: listFilters.difficulty,
    page: topicPage.value,
    page_size: topicPageSize.value
  });
  const payload = res.data || {};
  topics.value = unwrapList(payload);
  topicPage.value = payload.page || topicPage.value;
  topicPageSize.value = payload.page_size || topicPageSize.value;
  topicTotal.value = payload.total ?? topics.value.length;
  if (!topics.value.length && topicTotal.value > 0 && topicPage.value > 1) {
    topicPage.value = Math.max(1, topicPages.value);
    await loadTopics();
  }
}

async function loadSelections() {
  const res = await listSelectionsApi({
    page: selectionPage.value,
    page_size: selectionPageSize.value
  });
  const payload = res.data || {};
  selections.value = unwrapList(payload);
  selectionPage.value = payload.page || selectionPage.value;
  selectionPageSize.value = payload.page_size || selectionPageSize.value;
  selectionTotal.value = payload.total ?? selections.value.length;
  if (!selections.value.length && selectionTotal.value > 0 && selectionPage.value > 1) {
    selectionPage.value = Math.max(1, selectionPages.value);
    await loadSelections();
  }
}

async function loadData() {
  await loadTopics();
  await loadSelections();
  if (isAdminViewer.value) {
    outlines.value = [];
    assignableTeams.value = [];
    return;
  }
  outlines.value = (await listOutlinesApi()).data || [];
  assignableTeams.value = unwrapList((await reviewTeamsApi("approved", 1, 100)).data);
}
async function publishTopic() {
  await createTopicApi({
    ...form,
    category: resolveCategory(form.category, form.custom_category)
  });
  Object.assign(form, {
    title: "",
    description: "",
    category: "",
    custom_category: "",
    difficulty: "",
    outline_id: "",
    max_teams: 1,
    deadline: "",
  });
  topicPage.value = 1;
  await loadData();
}
async function removeTopic(id) {
  await deleteTopicApi(id);
  await loadTopics();
}
async function assignTeam(topicId) {
  const teamId = Number(assignTeamMap[topicId] || 0);
  if (!teamId) {
    window.alert("请先选择团队");
    return;
  }
  await assignTopicToTeamApi(topicId, teamId);
  window.alert("课题分配成功");
  await loadTopics();
}
function resetListFilters() {
  listFilters.keyword = "";
  listFilters.category = "";
  listFilters.difficulty = "";
  topicPage.value = 1;
  loadTopics();
}
function handleTopicFilterChange() {
  topicPage.value = 1;
  loadTopics();
}
function changeTopicPage(nextPage) {
  topicPage.value = Math.min(Math.max(1, nextPage), topicPages.value);
  loadTopics();
}
function changeSelectionPage(nextPage) {
  selectionPage.value = Math.min(Math.max(1, nextPage), selectionPages.value);
  loadSelections();
}
function triggerDownload(blob, filename) {
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.URL.revokeObjectURL(url);
}
async function downloadAllTopicData() {
  const blob = await exportAllTopicDataApi();
  triggerDownload(blob, "课题数据汇总.xlsx");
}
function toDatetimeLocalValue(raw) {
  if (!raw) return "";
  const d = new Date(raw);
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(
    d.getHours()
  )}:${pad(d.getMinutes())}`;
}
function openEdit(topic) {
  editForm.id = topic.id;
  editForm.title = topic.title || "";
  editForm.description = topic.description || "";
  const category = topic.category || "";
  if (category && !builtInCategories.includes(category)) {
    editForm.category = "__custom__";
    editForm.custom_category = category;
  } else {
    editForm.category = category;
    editForm.custom_category = "";
  }
  editForm.difficulty = topic.difficulty || "";
  editForm.outline_id = topic.outline_id || "";
  editForm.max_teams = topic.max_teams || 1;
  editForm.deadline = toDatetimeLocalValue(topic.deadline);
  showEdit.value = true;
}
async function saveEdit() {
  await updateTopicApi(editForm.id, {
    title: editForm.title,
    description: editForm.description,
    category: resolveCategory(editForm.category, editForm.custom_category),
    difficulty: editForm.difficulty,
    outline_id: editForm.outline_id,
    max_teams: editForm.max_teams,
    deadline: editForm.deadline ? new Date(editForm.deadline).toISOString() : "",
  });
  showEdit.value = false;
  await loadTopics();
}
async function review(id, action, reason = "") {
  await reviewSelectionApi(id, action, reason);
  await loadSelections();
}
async function reject(id) {
  const reason = window.prompt("请输入驳回原因", "不符合要求");
  if (reason === null) return;
  await review(id, "reject", reason);
}
onMounted(loadData);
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
.box h3 {
  margin: 0 0 12px;
}
.list-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}
.count-tag {
  padding: 4px 10px;
  border-radius: 999px;
  background: #e0e7ff;
  color: #3730a3;
  font-size: 12px;
}
.list-toolbar {
  display: flex;
  gap: 8px;
  margin-bottom: 10px;
  flex-wrap: wrap;
}
.list-toolbar input,
.list-toolbar select {
  min-width: 180px;
}
.form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(180px, 1fr));
  gap: 10px;
}
.form-item {
  display: flex;
  flex-direction: column;
}
.hint {
  color: #64748b;
  font-size: 12px;
  margin-top: 4px;
}
.full {
  grid-column: 1 / -1;
}
label {
  font-size: 13px;
  color: #475569;
  margin-bottom: 6px;
}
input, select, textarea {
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  padding: 8px 10px;
}
textarea {
  width: 100%;
  margin-top: 8px;
}
.actions {
  margin-top: 10px;
  display: flex;
  justify-content: flex-end;
}
table { width: 100%; border-collapse: collapse; }
th, td { border-bottom: 1px solid #e2e8f0; padding: 10px; text-align: left; }
th { background: #f8fafc; color: #475569; font-weight: 600; }
.op-btn { border: 1px solid #cbd5e1; border-radius: 8px; background: #fff; padding: 4px 8px; }
.assign-btn {
  color: #1d4ed8;
  border-color: #bfdbfe;
  background: #eff6ff;
}
.danger { color: #b91c1c; }
.assign-row {
  display: flex;
  gap: 6px;
  margin-bottom: 8px;
}
.assign-row select {
  min-width: 180px;
}
.badge {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 12px;
  background: #f1f5f9;
  color: #334155;
}
.badge.level {
  background: #fef3c7;
  color: #92400e;
}
.title-cell {
  font-weight: 600;
  color: #0f172a;
}
.empty-row {
  text-align: center;
  color: #64748b;
  padding: 22px 10px;
}
.pager {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  gap: 8px;
  margin-top: 10px;
  color: #475569;
  font-size: 13px;
  flex-wrap: wrap;
}
.pager select {
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  padding: 5px 8px;
  color: #334155;
  background: #fff;
}
.mask {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.35);
  display: flex;
  align-items: center;
  justify-content: center;
}
.modal {
  width: 760px;
  padding: 16px;
}
@media (max-width: 920px) {
  .form-grid {
    grid-template-columns: 1fr;
  }
  .modal {
    width: min(92vw, 760px);
  }
}
</style>
