<template>
  <section>
    <h2>课题浏览与选题（学生）</h2>
    <div v-if="mySelection" class="card box status-box">
      <h3>我的选题信息</h3>
      <p>
        当前状态：
        <span :class="statusClass(mySelection.status)">{{ statusText(mySelection.status) }}</span>
      </p>
      <p>课题标题：{{ mySelection.topic_title || "-" }}</p>
      <p>课程名称：{{ mySelection.outline_course_name || "-" }}</p>
      <p>分类/难度：{{ mySelection.topic_category || "-" }} / {{ mySelection.topic_difficulty || "-" }}</p>
      <p>截止时间：{{ mySelection.topic_deadline || "-" }}</p>
      <p>课程大纲指标点：{{ (mySelection.indicator_names || []).join("、") || "-" }}</p>
      <p v-if="mySelection.status === 'rejected'" class="reject-reason">
        驳回原因：{{ mySelection.reject_reason || "无" }}
      </p>
    </div>
    <div class="card box">
      <div class="row">
        <select v-model="filters.category">
          <option value="">全部分类</option>
          <option v-for="c in categories" :key="c" :value="c">{{ c }}</option>
        </select>
        <select v-model="filters.difficulty">
          <option value="">全部难度</option>
          <option value="easy">easy</option>
          <option value="medium">medium</option>
          <option value="hard">hard</option>
        </select>
        <select v-model="filters.outline_id">
          <option value="">全部课程</option>
          <option v-for="c in courseOptions" :key="c.id" :value="String(c.id)">{{ c.label }}</option>
        </select>
        <button class="btn-primary" @click="applyFilters">筛选</button>
        <button class="op-btn" @click="cancelSelect">撤销选题</button>
      </div>
      <table>
        <thead><tr><th>标题</th><th>课程</th><th>分类</th><th>难度</th><th>人数</th><th>截止</th><th>大纲指标点</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="t in topics" :key="t.id">
            <td>{{ t.title }}</td>
            <td>{{ t.outline_course_name || "-" }}</td>
            <td>{{ t.category || "-" }}</td>
            <td>{{ t.difficulty || "-" }}</td>
            <td>{{ t.selected_count }}/{{ t.max_teams }}</td>
            <td>{{ t.deadline || "-" }}</td>
            <td>{{ (t.indicator_names || []).join("、") || "-" }}</td>
            <td>
              <button class="btn-primary" :disabled="isSubmitDisabled" @click="selectTopic(t.id)">
                {{ isSubmitDisabled ? "已通过审核" : "提交选题" }}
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
  </section>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from "vue";
import { listTopicsApi, cancelSelectionApi, submitSelectionApi, mySelectionApi } from "../api/topic";

const filters = reactive({ category: "", difficulty: "", outline_id: "" });
const topics = ref([]);
const courseOptions = ref([]);
const categories = ref([]);
const mySelection = ref(null);
const page = ref(1);
const pageSize = ref(5);
const total = ref(0);
const isSubmitDisabled = computed(() => mySelection.value?.status === "approved");
const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize.value)));

function unwrapList(payload) {
  if (Array.isArray(payload)) return payload;
  return payload?.items || payload?.list || payload?.rows || payload?.data || [];
}

async function loadTopics() {
  const res = await listTopicsApi({
    ...filters,
    page: page.value,
    page_size: pageSize.value
  });
  const payload = res.data || {};
  topics.value = unwrapList(payload);
  page.value = payload.page || page.value;
  pageSize.value = payload.page_size || pageSize.value;
  total.value = payload.total ?? topics.value.length;
}
async function loadDerivedFromAllTopics() {
  const payload = (await listTopicsApi({ page: 1, page_size: 100 })).data || {};
  const allTopics = unwrapList(payload);
  categories.value = [...new Set(allTopics.map((t) => t.category).filter(Boolean))];
  const byOutline = new Map();
  for (const t of allTopics) {
    if (t.outline_id == null) continue;
    if (!byOutline.has(t.outline_id)) {
      const name = (t.outline_course_name || "").trim();
      byOutline.set(t.outline_id, {
        id: t.outline_id,
        label: name || `课程大纲 #${t.outline_id}`
      });
    }
  }
  courseOptions.value = [...byOutline.values()].sort((a, b) =>
    a.label.localeCompare(b.label, "zh-Hans-CN")
  );
}
async function loadMySelection() {
  mySelection.value = (await mySelectionApi()).data || null;
}
function applyFilters() {
  page.value = 1;
  loadTopics();
}
function changePage(nextPage) {
  page.value = Math.min(Math.max(1, nextPage), totalPages.value);
  loadTopics();
}
async function selectTopic(id) {
  try {
    await submitSelectionApi(id);
    window.alert("提交选题成功");
    await loadMySelection();
    await loadTopics();
  } catch (error) {
    window.alert(error?.response?.data?.message || "提交失败");
  }
}
async function cancelSelect() {
  try {
    await cancelSelectionApi();
    window.alert("撤销成功");
    await loadMySelection();
    await loadTopics();
  } catch (error) {
    window.alert(error?.response?.data?.message || "撤销失败");
  }
}
function statusText(status) {
  if (status === "approved") return "已通过";
  if (status === "pending") return "待审核";
  if (status === "rejected") return "已驳回";
  if (status === "cancelled") return "已撤销";
  return status || "-";
}
function statusClass(status) {
  if (status === "approved") return "ok";
  if (status === "pending") return "pending";
  if (status === "rejected") return "bad";
  return "";
}
onMounted(() => {
  loadMySelection();
  loadDerivedFromAllTopics();
  loadTopics();
});
</script>

<style scoped>
.box { margin-top: 12px; padding: 14px; overflow-x: auto; }
.status-box h3 { margin: 0 0 8px; }
.status-box p { margin: 6px 0; color: #334155; }
.row { display: flex; gap: 8px; margin-bottom: 8px; flex-wrap: wrap; }
select { border: 1px solid #cbd5e1; border-radius: 8px; padding: 8px 10px; }
table { width: 100%; border-collapse: collapse; }
th, td { border-bottom: 1px solid #e2e8f0; padding: 8px 10px; text-align: left; }
.op-btn { border: 1px solid #cbd5e1; border-radius: 8px; padding: 6px 10px; background: #fff; }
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
  padding: 5px 8px;
}
.ok { color: #15803d; font-weight: 600; }
.pending { color: #b45309; font-weight: 600; }
.bad { color: #b91c1c; font-weight: 600; }
.reject-reason { color: #b91c1c; }
</style>
