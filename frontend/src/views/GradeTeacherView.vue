<template>
  <section>
    <div class="page-head">
      <h2>{{ isAdminViewer ? "成绩管理（查看）" : "成绩管理（教师）" }}</h2>
      <p v-if="isAdminViewer">
        管理员可查看全校成绩；可通过下方多维度导出获取 Excel。
      </p>
      <p v-else>
        综合评分按课程指标点计算：每个阶段任务按关联指标点权重计入；同一指标点关联多个阶段任务时先取平均；成果分按其关联指标点权重计入。
      </p>
    </div>
    <div class="card box">
      <table>
        <thead>
          <tr>
            <th>学生姓名</th>
            <th>所属团队</th>
            <th v-for="task in taskColumns" :key="task.task_id">
              {{ task.task_title }}
            </th>
            <th>成果得分</th>
            <th>综合评分</th>
            <th>等级</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in rows" :key="`${row.team_id}-${row.user_id}`">
            <td>{{ row.name || "-" }}</td>
            <td>{{ row.team_name }}</td>
            <td v-for="task in taskColumns" :key="`${row.team_id}-${row.user_id}-${task.task_id}`">
              {{ stageTaskScore(row, task.task_id) }}
            </td>
            <td>{{ row.achievement_member_score ?? 0 }}</td>
            <td>{{ formatScore(row.total_score) }}</td>
            <td>{{ row.level || previewLevel(row.total_score) }}</td>
          </tr>
          <tr v-if="rows.length === 0">
            <td :colspan="5 + taskColumns.length">暂无可评分学生</td>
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
      <div class="legend">
        <span>等级规则：</span>
        <span>≥90 优秀</span>
        <span>≥80 良好</span>
        <span>≥70 中等</span>
        <span>≥60 及格</span>
        <span>&lt;60 不及格</span>
      </div>
    </div>

    <div class="card box export-dimensions">
      <h3>多维度导出（Excel）</h3>
      <p class="dim-hint">
        教师导出<strong>本班</strong>已通过审核团队的数据；管理员导出<strong>全校</strong>数据。
      </p>
      <div class="dim-grid">
        <button
          v-for="dim in exportDims"
          :key="dim.kind"
          type="button"
          class="op-btn dim-btn"
          :title="dim.desc"
          @click="exportDimension(dim.kind)"
        >
          {{ dim.label }}
        </button>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import { exportGradesDimensionApi, listGradesApi } from "../api/grade";
import { useAuthStore } from "../store/auth";

const authStore = useAuthStore();
const isAdminViewer = computed(() => authStore.role === "admin");

const rows = ref([]);
const page = ref(1);
const pageSize = ref(5);
const total = ref(0);
const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize.value)));
const taskColumns = computed(() => {
  const map = new Map();
  for (const row of rows.value) {
    for (const task of row.stage_task_scores || []) {
      if (!map.has(task.task_id)) {
        map.set(task.task_id, {
          task_id: task.task_id,
          task_title: task.task_title,
          indicator_weight: task.indicator_weight
        });
      }
    }
  }
  return [...map.values()];
});

function unwrapList(payload) {
  if (Array.isArray(payload)) return payload;
  return payload?.items || payload?.list || payload?.rows || payload?.data || [];
}

async function loadData() {
  const res = await listGradesApi({
    page: page.value,
    page_size: pageSize.value
  });
  const payload = res.data || {};
  rows.value = unwrapList(payload);
  page.value = payload.page || page.value;
  pageSize.value = payload.page_size || pageSize.value;
  total.value = payload.total ?? rows.value.length;
  if (!rows.value.length && total.value > 0 && page.value > 1) {
    page.value = Math.max(1, totalPages.value);
    await loadData();
    return;
  }
}

function changePage(nextPage) {
  page.value = Math.min(Math.max(1, nextPage), totalPages.value);
  loadData();
}

function formatScore(value) {
  const n = Number(value);
  return Number.isNaN(n) ? "—" : n.toFixed(2);
}

function stageTaskScore(row, taskId) {
  const task = (row.stage_task_scores || []).find((item) => Number(item.task_id) === Number(taskId));
  if (!task || task.score === null || task.score === undefined) return "—";
  return formatScore(task.score);
}

function previewLevel(value) {
  const n = Number(value);
  if (Number.isNaN(n)) return "-";
  if (n >= 90) return "优秀";
  if (n >= 80) return "良好";
  if (n >= 70) return "中等";
  if (n >= 60) return "及格";
  return "不及格";
}

const exportDims = [
  { kind: "team", label: "团队成绩表", desc: "班级、团队名、课题、各阶段任务分、成果分" },
  { kind: "personal", label: "个人成绩表", desc: "学号、姓名、团队名、各阶段任务分、成果分、综合分、等级" },
  { kind: "class_summary", label: "班级成绩汇总", desc: "按班级+课题汇总：含团队名列表、团队数、平均分、各等级占比等" },
  { kind: "course", label: "按课程导出", desc: "课程、课题、团队名、指导教师、团队数、平均分、成绩分布" }
];

async function exportDimension(kind) {
  try {
    const blob = await exportGradesDimensionApi(kind);
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    const scope = isAdminViewer.value ? "全校" : "本班";
    const label = exportDims.find((d) => d.kind === kind)?.label || kind;
    a.download = `实训成绩_${label}_${scope}.xlsx`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  } catch (error) {
    window.alert(error?.response?.data?.message || "导出失败");
  }
}

onMounted(loadData);
</script>

<style scoped>
.page-head p { color: #64748b; }
.box { margin-top: 12px; padding: 16px; }
.actions { margin-bottom: 10px; }
.top-actions { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.weight-panel { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; color: #334155; }
table { width: 100%; border-collapse: collapse; }
th, td { border-bottom: 1px solid #e2e8f0; padding: 10px; text-align: left; }
th { background: #f8fafc; }
.score-input { width: 100px; border: 1px solid #cbd5e1; border-radius: 8px; padding: 6px 8px; }
.op-btn { border: 1px solid #cbd5e1; border-radius: 8px; background: #fff; padding: 4px 8px; }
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
.legend { margin-top: 12px; color: #475569; display: flex; gap: 10px; flex-wrap: wrap; font-size: 13px; }
.export-dimensions h3 { margin: 0 0 8px; font-size: 16px; }
.dim-hint { margin: 0 0 12px; color: #64748b; font-size: 13px; line-height: 1.5; }
.dim-grid { display: flex; flex-wrap: wrap; gap: 8px; }
.dim-btn { min-width: 140px; text-align: center; }
</style>
