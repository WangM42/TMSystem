<template>
  <section>
    <div class="page-head">
      <h2>{{ pageTitle }}</h2>
      <p>{{ pageDesc }}</p>
    </div>
    <div v-if="showCreate" class="card box">
      <h3>创建阶段任务</h3>
      <div class="form-grid">
        <div class="form-item">
          <label>任务标题</label>
          <input v-model="form.title" placeholder="例如：阶段一需求分析报告" />
        </div>
        <div class="form-item">
          <label>截止时间</label>
          <input v-model="form.deadline" type="datetime-local" />
        </div>
        <div class="form-item">
          <label>任务分值</label>
          <input v-model.number="form.score" type="number" placeholder="默认 100" />
        </div>
        <label class="check-item">
          <input v-model="form.allow_withdraw" type="checkbox" />
          <span>允许学生撤回提交</span>
        </label>
        <div class="form-item full">
          <label>关联课程（课程大纲）</label>
          <select v-model="form.outline_id">
            <option value="">不关联</option>
            <option v-for="o in outlines" :key="o.id" :value="o.id">{{ o.course_name || o.title }}</option>
          </select>
        </div>
        <div class="form-item full" v-if="form.outline_id">
          <label>关联指标点（单选，须属于上述课程）</label>
          <select v-model="form.indicator_id">
            <option value="">不指定指标点</option>
            <option v-for="i in createIndicators" :key="i.id" :value="i.id">
              {{ i.name }}
            </option>
          </select>
        </div>
      </div>
      <label>任务描述</label>
      <textarea v-model="form.description" rows="3" placeholder="请输入任务要求、提交格式等说明"></textarea>
      <div class="actions">
        <button class="btn-primary" @click="createTask">创建任务</button>
      </div>
    </div>
    <div v-if="showList" class="card box">
      <div class="list-head">
        <h3>任务列表</h3>
        <div class="course-filter">
          <label>按课程查看</label>
          <select v-model="outlineFilter" @change="loadTasks">
            <option value="">全部课程</option>
            <option v-for="o in outlines" :key="o.id" :value="String(o.id)">
              {{ o.course_name || o.title }}
            </option>
          </select>
        </div>
      </div>
      <div class="team-panel">
        <div class="team-panel-head">
          <h4>小组任务面板</h4>
          <div class="team-filter">
            <label>选择小组</label>
            <select v-model="panelTeamId" @change="loadTeamPanel">
              <option value="">请选择小组</option>
              <option v-for="t in teamOptions" :key="t.id" :value="String(t.id)">
                {{ t.team_name }}
              </option>
            </select>
          </div>
        </div>
        <div v-if="panelTeamId" class="team-chart-wrap" :style="{ height: teamChartLayout.height }">
          <div ref="teamChartRef" class="team-chart" :style="teamChartStyle"></div>
        </div>
      </div>
      <table>
        <thead>
          <tr>
            <th>标题</th>
            <th>课程</th>
            <th>指标点</th>
            <th>截止时间</th>
            <th>分值</th>
            <th>撤回设置</th>
            <th>状态</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="t in tasks" :key="t.id">
            <td>{{ t.title }}</td>
            <td>{{ t.outline_course_name || "—" }}</td>
            <td class="ind-cell">{{ (t.indicator_names || []).join("、") || "—" }}</td>
            <td>{{ t.deadline }}</td>
            <td>{{ t.score }}</td>
            <td>{{ t.allow_withdraw ? "允许撤回" : "禁止撤回" }}</td>
            <td>
              <span class="tag active">进行中</span>
            </td>
            <td>
              <button class="op-btn" @click="openProgress(t)">查看提交情况</button>
              <button class="op-btn" @click="openEdit(t)">修改</button>
              <button class="op-btn danger" @click="removeTask(t.id)">删除</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <div v-if="showReminders" class="card box">
      <h3>逾期提醒</h3>
      <ul>
        <li v-for="r in reminders" :key="`${r.task_id}-${r.team_id}`">{{ r.message }}</li>
        <li v-if="reminders.length===0">暂无逾期提醒</li>
      </ul>
    </div>

    <div v-if="showEdit" class="mask" @click.self="showEdit = false">
      <div class="card modal">
        <h3>修改阶段任务</h3>
        <div class="form-grid">
          <div class="form-item">
            <label>任务标题</label>
            <input v-model="editForm.title" placeholder="任务标题" />
          </div>
          <div class="form-item">
            <label>截止时间</label>
            <input v-model="editForm.deadline" type="datetime-local" />
          </div>
          <div class="form-item">
            <label>任务分值</label>
            <input v-model.number="editForm.score" type="number" />
          </div>
          <label class="check-item">
            <input v-model="editForm.allow_withdraw" type="checkbox" />
            <span>允许学生撤回提交</span>
          </label>
          <div class="form-item full">
            <label>关联课程（课程大纲）</label>
            <select v-model="editForm.outline_id" @change="onEditOutlineChange">
              <option value="">不关联</option>
              <option v-for="o in outlines" :key="`e-${o.id}`" :value="o.id">{{ o.course_name || o.title }}</option>
            </select>
          </div>
          <div class="form-item full" v-if="editForm.outline_id">
            <label>关联指标点（单选）</label>
            <select v-model="editForm.indicator_id">
              <option value="">不指定指标点</option>
              <option v-for="i in editIndicators" :key="i.id" :value="i.id">
                {{ i.name }}
              </option>
            </select>
          </div>
        </div>
        <label>任务描述</label>
        <textarea v-model="editForm.description" rows="3" placeholder="任务描述"></textarea>
        <div class="actions">
          <button class="btn-primary" @click="saveEdit">保存</button>
          <button class="op-btn" @click="showEdit = false">取消</button>
        </div>
      </div>
    </div>

    <div v-if="showProgress" class="mask" @click.self="showProgress = false">
      <div class="card modal progress-modal">
        <h3>任务提交情况：{{ currentTask?.title }}</h3>
        <table>
          <thead>
            <tr><th>团队</th><th>状态</th><th>提交时间</th><th>附件</th><th>评语/打分</th></tr>
          </thead>
          <tbody>
            <tr v-for="row in progressRows" :key="row.team_id">
              <td>{{ row.team_name }}</td>
              <td>
                <span class="tag active" v-if="row.status === 'completed'">已上交</span>
                <span class="tag rejected" v-else-if="row.status === 'rejected'">已驳回</span>
                <span class="tag withdrawn" v-else-if="row.status === 'withdrawn'">已撤回</span>
                <span class="tag pending" v-else>未上交</span>
              </td>
              <td>{{ row.submitted_at || "-" }}</td>
              <td>
                <template v-if="row.files?.length">
                  <span v-for="f in row.files" :key="`${row.submission_id}-${f.index}`" class="file-actions">
                    <button
                      class="file-link op-btn"
                      @click="downloadFile(row.submission_id, f.index, f.name)"
                    >
                      {{ f.name }}
                    </button>
                    <button class="op-btn" @click="checkSubmissionFile(row, f)">查重</button>
                  </span>
                </template>
                <span v-else>-</span>
              </td>
              <td>
                <div v-if="row.status === 'completed' || row.status === 'rejected'" class="reply-box">
                  <textarea
                    :value="replyMap[row.submission_id] ?? row.feedback"
                    @input="onReplyInput(row.submission_id, $event)"
                    rows="2"
                    placeholder="输入回复意见"
                  />
                  <div class="team-score-row">
                    <span>团队分</span>
                    <input
                      type="number"
                      class="score-input"
                      :value="scoreMap[row.submission_id] ?? row.review_score ?? ''"
                      @input="onScoreInput(row.submission_id, $event)"
                      placeholder="团队评分 0–100"
                    />
                  </div>
                  <div class="member-score-box" v-if="(row.members || []).length">
                    <div class="mini">队员个人评分</div>
                    <div
                      v-for="m in row.members"
                      :key="`${row.submission_id}-${m.user_id}`"
                      class="member-score-row"
                    >
                      <span>{{ m.name || m.username || m.student_no || m.user_id }}</span>
                      <input
                        type="number"
                        class="score-input"
                        :value="memberScoreMap[memberScoreKey(row.submission_id, m.user_id)] ?? row.member_scores?.[String(m.user_id)]?.individual_score ?? ''"
                        @input="onMemberScoreInput(row.submission_id, m.user_id, $event)"
                        placeholder="个人分"
                      />
                      <em>
                        本次分：{{
                          previewMemberFinalScore(row, m.user_id) ?? row.member_scores?.[String(m.user_id)]?.final_score ?? "-"
                        }}
                      </em>
                    </div>
                  </div>
                  <button class="op-btn" @click="saveReply(row)">提交反馈</button>
                  <button
                    v-if="row.status === 'completed'"
                    class="op-btn danger"
                    @click="rejectRow(row)"
                  >
                    驳回
                  </button>
                </div>
                <span v-else>-</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
    <div v-if="docCheckState.visible" class="mask" @click.self="closeDocCheck">
      <div class="card modal doc-check-modal">
        <div class="modal-head">
          <h3>任务提交查重结果</h3>
          <button class="op-btn" @click="closeDocCheck">关闭</button>
        </div>
        <p v-if="docCheckState.loading" class="empty-tip">查重中，请稍候...</p>
        <p v-else-if="docCheckState.error" class="empty-tip">{{ docCheckState.error }}</p>
        <template v-else-if="docCheckState.result">
          <div class="doc-summary">
            <span>待查文档：{{ docCheckState.result.summary.query_original_name }}</span>
            <span>字数：{{ docCheckState.result.summary.query_word_count }}</span>
            <span>命中文档：{{ docCheckState.result.summary.matched_count }} / {{ docCheckState.result.summary.library_total }}</span>
            <span>最高相似度：{{ docCheckState.result.summary.max_similarity_pct }}%</span>
          </div>
          <table>
            <thead>
              <tr><th>库文档</th><th>原文件名</th><th>相似度</th><th>覆盖待查文档</th><th>覆盖库文档</th><th>命中片段</th></tr>
            </thead>
            <tbody>
              <tr v-for="m in docCheckState.result.matches" :key="m.doc_id">
                <td>{{ m.title }}</td>
                <td>{{ m.original_name }}</td>
                <td>{{ m.similarity_pct }}%</td>
                <td>{{ m.query_overlap_pct }}%</td>
                <td>{{ m.doc_overlap_pct }}%</td>
                <td>{{ m.common_count }} / {{ m.shingle_count }}</td>
              </tr>
              <tr v-if="!docCheckState.result.matches.length">
                <td colspan="6" class="empty-tip">未与库中任意文档有重叠</td>
              </tr>
            </tbody>
          </table>
        </template>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, nextTick, onMounted, onUnmounted, reactive, ref, watch } from "vue";
import * as echarts from "echarts/core";
import { BarChart } from "echarts/charts";
import { GridComponent, LegendComponent, TooltipComponent } from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import { listIndicatorsApi, listOutlinesApi } from "../api/topic";
import { reviewTeamsApi } from "../api/team";
import {
  createTaskApi,
  checkSubmissionFileApi,
  deleteTaskApi,
  downloadSubmissionFileApi,
  listTasksApi,
  overdueRemindersApi,
  rejectSubmissionApi,
  replySubmissionApi,
  taskProgressApi,
  teamTaskPanelApi,
  updateTaskApi
} from "../api/task";

echarts.use([GridComponent, LegendComponent, TooltipComponent, BarChart, CanvasRenderer]);

const props = defineProps({
  mode: {
    type: String,
    default: "create"
  }
});

const form = reactive({
  title: "",
  description: "",
  deadline: "",
  score: 100,
  allow_withdraw: true,
  outline_id: "",
  indicator_id: ""
});
const outlines = ref([]);
const createIndicators = ref([]);
const editIndicators = ref([]);
const outlineFilter = ref("");
const panelTeamId = ref("");
const teamOptions = ref([]);
const teamPanel = ref(null);
const teamPanelLoading = ref(false);
const teamChartRef = ref(null);
const TEAM_CHART_HEIGHT = 460;
const teamChartLayout = ref({
  width: "1100px",
  height: `${TEAM_CHART_HEIGHT}px`,
  bottom: 56,
  labelRotate: 0,
  yMax: 2
});
const teamChartStyle = computed(() => ({
  width: teamChartLayout.value.width,
  minWidth: teamChartLayout.value.width,
  height: teamChartLayout.value.height,
  minHeight: teamChartLayout.value.height
}));
let teamChart = null;
const tasks = ref([]);
const reminders = ref([]);
const showEdit = ref(false);
const showProgress = ref(false);
const currentTask = ref(null);
const progressRows = ref([]);
const replyMap = reactive({});
const scoreMap = reactive({});
const memberScoreMap = reactive({});
const docCheckState = reactive({
  visible: false,
  loading: false,
  result: null,
  error: ""
});
const editForm = reactive({
  id: null,
  title: "",
  description: "",
  deadline: "",
  score: 100,
  allow_withdraw: true,
  outline_id: "",
  indicator_id: ""
});
const showCreate = computed(() => props.mode === "create");
const showList = computed(() => props.mode === "list");
const showReminders = computed(() => props.mode === "reminders");
const pageTitle = computed(() => {
  if (props.mode === "list") return "任务列表";
  if (props.mode === "reminders") return "逾期提醒";
  return "创建任务";
});
const pageDesc = computed(() => {
  if (props.mode === "list") return "可按关联课程筛选任务，选择小组查看任务布置与完成情况。";
  if (props.mode === "reminders") return "查看各团队任务逾期未提交提醒。";
  return "创建新的阶段任务；可选关联课程大纲及一个指标点。默认任务分值 100；团队阶段任务分为各任务得分的平均分。";
});

watch(
  () => outlineFilter.value,
  () => {
    if (panelTeamId.value) loadTeamPanel();
  }
);

watch(
  () => form.outline_id,
  async (oid) => {
    form.indicator_id = "";
    if (!oid) {
      createIndicators.value = [];
      return;
    }
    createIndicators.value = (await listIndicatorsApi({ outline_id: oid })).data || [];
  }
);

async function loadEditIndicators() {
  if (!editForm.outline_id) {
    editIndicators.value = [];
    return;
  }
  editIndicators.value = (await listIndicatorsApi({ outline_id: editForm.outline_id })).data || [];
}

async function onEditOutlineChange() {
  editForm.indicator_id = "";
  await loadEditIndicators();
}

async function loadTasks() {
  const params = {};
  if (outlineFilter.value) {
    params.outline_id = Number(outlineFilter.value);
  }
  tasks.value = (await listTasksApi(params)).data || [];
  updateTeamChartLayout();
  if (panelTeamId.value && teamPanel.value) {
    await nextTick();
    await renderTeamChart();
  }
}

async function loadTeams() {
  const res = await reviewTeamsApi("approved", 1, 500);
  const payload = res.data;
  teamOptions.value = Array.isArray(payload) ? payload : payload?.items || [];
}

async function loadTeamPanel() {
  if (!panelTeamId.value) {
    teamPanel.value = null;
    renderTeamChart();
    return;
  }
  teamPanelLoading.value = true;
  try {
    const params = { team_id: Number(panelTeamId.value) };
    if (outlineFilter.value) {
      params.outline_id = Number(outlineFilter.value);
    }
    teamPanel.value = (await teamTaskPanelApi(params)).data || null;
    await nextTick();
    renderTeamChart();
  } finally {
    teamPanelLoading.value = false;
  }
}

function updateTeamChartLayout() {
  const taskCount = tasks.value.length;
  const columnCount = Math.max(taskCount, 1) + 1;
  teamChartLayout.value = {
    width: `${Math.max(1100, columnCount * 180)}px`,
    height: `${TEAM_CHART_HEIGHT}px`,
    bottom: taskCount > 4 ? 88 : 56,
    labelRotate: taskCount > 5 ? 24 : 0,
    yMax: Math.max(taskCount, 1) + 1
  };
}

function buildChartTaskItems(panel) {
  const panelMap = new Map((panel?.tasks || []).map((item) => [item.task_id, item]));
  return (tasks.value || []).map((task) => {
    const row = panelMap.get(task.id);
    if (row) {
      return row;
    }
    return {
      task_id: task.id,
      title: task.title,
      applicable: false,
      completed: false,
      status: "na"
    };
  });
}

function buildBarGradient(topColor, bottomColor) {
  return new echarts.graphic.LinearGradient(0, 0, 0, 1, [
    { offset: 0, color: topColor },
    { offset: 1, color: bottomColor }
  ]);
}

function buildBarItemStyle(gradient, shadowColor, shadowBlur = 8, shadowOffsetY = 3) {
  return {
    color: gradient,
    borderRadius: [8, 8, 0, 0],
    shadowColor,
    shadowBlur,
    shadowOffsetY
  };
}

async function renderTeamChart() {
  const el = teamChartRef.value;
  if (!el) {
    if (teamChart) {
      teamChart.dispose();
      teamChart = null;
    }
    return;
  }
  if (!teamChart) {
    teamChart = echarts.init(el);
  }
  const panel = teamPanel.value;
  if (!panel) {
    teamChart.clear();
    return;
  }
  const layout = teamChartLayout.value;
  const taskItems = buildChartTaskItems(panel);
  const categories = [...taskItems.map((item) => item.title), "总结"];
  const assignedGradient = buildBarGradient("#94a3b8", "#64748b");
  const completedGradient = buildBarGradient("#60a5fa", "#2563eb");
  const inactiveGradient = buildBarGradient("#e2e8f0", "#cbd5e1");
  const assignedData = [
    ...taskItems.map((item) => ({
      value: item.applicable ? 1 : 0,
      itemStyle: item.applicable
        ? buildBarItemStyle(assignedGradient, "rgba(100, 116, 139, 0.18)")
        : buildBarItemStyle(inactiveGradient, "rgba(148, 163, 184, 0.08)", 4, 2)
    })),
    {
      value: panel.total_task_count,
      itemStyle: buildBarItemStyle(assignedGradient, "rgba(100, 116, 139, 0.22)", 10, 4)
    }
  ];
  const completedData = [
    ...taskItems.map((item) => {
      if (!item.applicable) {
        return {
          value: 0,
          itemStyle: buildBarItemStyle(inactiveGradient, "rgba(148, 163, 184, 0.08)", 4, 2)
        };
      }
      return {
        value: item.completed ? 1 : 0,
        itemStyle: item.completed
          ? buildBarItemStyle(completedGradient, "rgba(37, 99, 235, 0.22)")
          : buildBarItemStyle(inactiveGradient, "rgba(148, 163, 184, 0.12)", 4, 2)
      };
    }),
    {
      value: panel.completed_task_count,
      itemStyle: buildBarItemStyle(completedGradient, "rgba(37, 99, 235, 0.22)", 10, 4)
    }
  ];
  const formatBarLabel = (params) => {
    if (params.dataIndex >= taskItems.length) {
      return params.value;
    }
    const item = taskItems[params.dataIndex];
    if (!item.applicable) {
      return "—";
    }
    return params.value;
  };
  teamChart.setOption(
    {
      animationDuration: 650,
      animationEasing: "cubicOut",
      tooltip: {
        trigger: "axis",
        axisPointer: {
          type: "shadow",
          shadowStyle: { color: "rgba(37, 99, 235, 0.06)" }
        },
        backgroundColor: "rgba(255, 255, 255, 0.98)",
        borderColor: "#e2e8f0",
        borderWidth: 1,
        padding: [10, 14],
        textStyle: { color: "#334155", fontSize: 13 },
        extraCssText: "box-shadow: 0 8px 24px rgba(15, 23, 42, 0.08); border-radius: 10px;",
        formatter(params) {
          const lines = [`<strong>${params[0].axisValue}</strong>`];
          params.forEach((item) => {
            const idx = item.dataIndex;
            const notApplicable = idx < taskItems.length && !taskItems[idx].applicable;
            const valueText = notApplicable ? "不适用" : item.value;
            lines.push(`${item.marker}${item.seriesName}：${valueText}`);
          });
          return lines.join("<br/>");
        }
      },
      legend: {
        data: ["布置任务数", "完成任务数"],
        top: 4,
        right: 8,
        itemWidth: 14,
        itemHeight: 8,
        itemGap: 18,
        textStyle: { color: "#64748b", fontSize: 13 }
      },
      grid: {
        left: 52,
        right: 28,
        top: 52,
        bottom: layout.bottom,
        containLabel: false
      },
      xAxis: {
        type: "category",
        data: categories,
        axisLine: { lineStyle: { color: "#cbd5e1" } },
        axisTick: { show: false },
        axisLabel: {
          interval: 0,
          rotate: layout.labelRotate,
          color: "#64748b",
          fontSize: 12,
          margin: 12,
          formatter: (value) => (value === "总结" ? `{summary|${value}}` : value),
          rich: {
            summary: {
              color: "#0f172a",
              fontWeight: 700,
              fontSize: 13
            }
          }
        }
      },
      yAxis: {
        type: "value",
        min: 0,
        max: layout.yMax,
        minInterval: 1,
        name: "任务数",
        nameTextStyle: { color: "#94a3b8", fontSize: 12, padding: [0, 0, 8, 0] },
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: { color: "#94a3b8", fontSize: 12 },
        splitLine: { lineStyle: { color: "#f1f5f9", type: "dashed" } }
      },
      series: [
        {
          name: "布置任务数",
          type: "bar",
          data: assignedData,
          itemStyle: { color: assignedGradient, borderRadius: [8, 8, 0, 0] },
          barWidth: 48,
          barGap: "30%",
          barCategoryGap: "40%",
          emphasis: {
            focus: "series",
            itemStyle: { shadowBlur: 14, shadowOffsetY: 6 }
          },
          label: {
            show: true,
            position: "top",
            color: "#475569",
            fontSize: 12,
            fontWeight: 600,
            distance: 6,
            formatter: formatBarLabel
          }
        },
        {
          name: "完成任务数",
          type: "bar",
          data: completedData,
          itemStyle: { color: completedGradient, borderRadius: [8, 8, 0, 0] },
          barWidth: 48,
          emphasis: {
            focus: "series",
            itemStyle: { shadowBlur: 14, shadowOffsetY: 6 }
          },
          label: {
            show: true,
            position: "top",
            color: "#2563eb",
            fontSize: 12,
            fontWeight: 600,
            distance: 6,
            formatter: formatBarLabel
          }
        }
      ]
    },
    true
  );
  await nextTick();
  teamChart.resize();
}

function handleResize() {
  teamChart?.resize();
}

async function loadData() {
  outlines.value = (await listOutlinesApi()).data || [];
  if (showList.value) {
    await loadTeams();
  }
  await loadTasks();
  reminders.value = (await overdueRemindersApi()).data || [];
}

async function createTask() {
  const payload = {
    title: form.title,
    description: form.description,
    deadline: form.deadline ? new Date(form.deadline).toISOString() : "",
    score: form.score,
    allow_withdraw: form.allow_withdraw,
    outline_id: form.outline_id || null,
    indicator_id: form.indicator_id || null
  };
  await createTaskApi(payload);
  Object.assign(form, {
    title: "",
    description: "",
    deadline: "",
    score: 100,
    allow_withdraw: true,
    outline_id: "",
    indicator_id: ""
  });
  createIndicators.value = [];
  loadData();
}
function toDatetimeLocalValue(raw) {
  if (!raw) return "";
  const d = new Date(raw);
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(
    d.getHours()
  )}:${pad(d.getMinutes())}`;
}
async function openEdit(task) {
  editForm.id = task.id;
  editForm.title = task.title || "";
  editForm.description = task.description || "";
  editForm.deadline = toDatetimeLocalValue(task.deadline);
  editForm.score = task.score ?? 100;
  editForm.allow_withdraw = task.allow_withdraw !== false;
  editForm.outline_id = task.outline_id || "";
  await loadEditIndicators();
  const ids = task.indicator_ids || [];
  editForm.indicator_id = ids.length ? ids[0] : "";
  showEdit.value = true;
}
async function saveEdit() {
  await updateTaskApi(editForm.id, {
    title: editForm.title,
    description: editForm.description,
    deadline: editForm.deadline ? new Date(editForm.deadline).toISOString() : "",
    score: editForm.score,
    allow_withdraw: editForm.allow_withdraw,
    outline_id: editForm.outline_id || null,
    indicator_id: editForm.indicator_id || null
  });
  showEdit.value = false;
  await loadData();
}
async function removeTask(id) {
  if (!window.confirm("确认删除该任务吗？")) return;
  await deleteTaskApi(id);
  await loadData();
}
function normalizeProgressPayload(payload) {
  if (!payload) return { rows: [] };
  if (Array.isArray(payload)) return { rows: payload };
  return { rows: payload.rows || [] };
}

async function openProgress(task) {
  currentTask.value = task;
  const res = await taskProgressApi(task.id);
  const { rows } = normalizeProgressPayload(res.data);
  progressRows.value = rows;
  Object.keys(replyMap).forEach((k) => delete replyMap[k]);
  Object.keys(scoreMap).forEach((k) => delete scoreMap[k]);
  Object.keys(memberScoreMap).forEach((k) => delete memberScoreMap[k]);
  showProgress.value = true;
}
function onReplyInput(submissionId, event) {
  replyMap[submissionId] = event.target.value;
}
function onScoreInput(submissionId, event) {
  scoreMap[submissionId] = event.target.value;
}
function memberScoreKey(submissionId, userId) {
  return `${submissionId}-${userId}`;
}
function onMemberScoreInput(submissionId, userId, event) {
  memberScoreMap[memberScoreKey(submissionId, userId)] = event.target.value;
}
function currentTeamScore(row) {
  const raw = scoreMap[row.submission_id] ?? row.review_score;
  if (raw === undefined || raw === null || raw === "") return null;
  const score = Number(raw);
  return Number.isFinite(score) ? score : null;
}
function currentMemberScore(row, userId) {
  const key = memberScoreKey(row.submission_id, userId);
  const raw = memberScoreMap[key] ?? row.member_scores?.[String(userId)]?.individual_score;
  if (raw === undefined || raw === null || raw === "") return null;
  const score = Number(raw);
  return Number.isFinite(score) ? score : null;
}
function previewMemberFinalScore(row, userId) {
  const teamScore = currentTeamScore(row);
  const memberScore = currentMemberScore(row, userId);
  if (teamScore === null || memberScore === null) return null;
  return Math.round((teamScore * 0.5 + memberScore * 0.5) * 100) / 100;
}
function buildMemberScores(row) {
  const scores = {};
  let hasAny = false;
  for (const m of row.members || []) {
    const key = memberScoreKey(row.submission_id, m.user_id);
    const raw = memberScoreMap[key] ?? row.member_scores?.[String(m.user_id)]?.individual_score;
    if (raw !== undefined && raw !== null && raw !== "") {
      scores[m.user_id] = raw;
      hasAny = true;
    }
  }
  return hasAny ? scores : null;
}
async function saveReply(row) {
  const submissionId = row.submission_id;
  if (!submissionId) return;
  const feedback = replyMap[submissionId] ?? row.feedback ?? "";
  const rs = scoreMap[submissionId];
  const memberScores = buildMemberScores(row);
  const payload = {
    feedback,
    review_score: rs !== undefined && rs !== "" ? rs : row.review_score ?? null
  };
  if (memberScores) payload.member_scores = memberScores;
  await replySubmissionApi(submissionId, payload);
  if (currentTask.value) {
    const res = await taskProgressApi(currentTask.value.id);
    progressRows.value = normalizeProgressPayload(res.data).rows;
  }
}
async function rejectRow(row) {
  if (!row.submission_id) return;
  const feedback = replyMap[row.submission_id] ?? row.feedback ?? "";
  await rejectSubmissionApi(row.submission_id, feedback);
  if (currentTask.value) {
    const res = await taskProgressApi(currentTask.value.id);
    progressRows.value = normalizeProgressPayload(res.data).rows;
  }
  window.alert("已驳回该提交");
}
async function downloadFile(submissionId, fileIndex, fileName) {
  const blob = await downloadSubmissionFileApi(submissionId, fileIndex);
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = fileName || "task_file";
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.URL.revokeObjectURL(url);
}

async function checkSubmissionFile(row, file) {
  if (!row.submission_id) return;
  docCheckState.visible = true;
  docCheckState.loading = true;
  docCheckState.result = null;
  docCheckState.error = "";
  try {
    const res = await checkSubmissionFileApi(row.submission_id, file.index);
    docCheckState.result = res.data || null;
  } catch (error) {
    docCheckState.error = error?.response?.data?.message || "查重失败";
  } finally {
    docCheckState.loading = false;
  }
}

function closeDocCheck() {
  docCheckState.visible = false;
  docCheckState.loading = false;
  docCheckState.result = null;
  docCheckState.error = "";
}
onMounted(() => {
  loadData();
  window.addEventListener("resize", handleResize);
});
onUnmounted(() => {
  window.removeEventListener("resize", handleResize);
  if (teamChart) {
    teamChart.dispose();
    teamChart = null;
  }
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
.box h3 {
  margin: 0 0 12px;
}
.list-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 12px;
}
.list-head h3 {
  margin: 0;
}
.course-filter {
  display: flex;
  align-items: center;
  gap: 8px;
  color: #475569;
  font-size: 14px;
}
.course-filter select {
  min-width: 180px;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  padding: 6px 10px;
  color: #334155;
  background: #fff;
}
.team-panel {
  margin-bottom: 16px;
  padding: 16px 16px 8px;
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  background: linear-gradient(180deg, #ffffff 0%, #f8fafc 100%);
  box-shadow: 0 4px 18px rgba(15, 23, 42, 0.04);
}
.team-panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 12px;
}
.team-panel-head h4 {
  margin: 0;
  color: #0f172a;
}
.team-filter {
  display: flex;
  align-items: center;
  gap: 8px;
  color: #475569;
  font-size: 14px;
}
.team-filter select {
  min-width: 200px;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  padding: 6px 10px;
  color: #334155;
  background: #fff;
}
.team-chart-wrap {
  width: 100%;
  overflow-x: auto;
  margin-top: 4px;
  border-radius: 12px;
  flex-shrink: 0;
}
.team-chart {
  box-sizing: border-box;
  margin-top: 4px;
  padding: 8px 4px 0;
  border-radius: 12px;
  background: #fff;
  border: 1px solid #eef2f7;
  flex-shrink: 0;
}
.form-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(180px, 1fr));
  gap: 10px;
}
.form-item.full {
  grid-column: 1 / -1;
}
.multi-select {
  width: 100%;
  min-height: 120px;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  padding: 6px;
}
.hint {
  display: block;
  margin-top: 4px;
  color: #64748b;
  font-size: 12px;
}
.ind-cell {
  max-width: 260px;
  font-size: 13px;
  color: #475569;
}
.form-item {
  display: flex;
  flex-direction: column;
}
.check-item {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 24px;
}
.check-item input {
  width: auto;
  margin: 0;
}
label {
  font-size: 13px;
  color: #475569;
  margin-bottom: 6px;
}
input, textarea {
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
ul {
  margin: 0;
  padding-left: 18px;
}
li {
  line-height: 1.8;
  color: #475569;
}
.tag {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 12px;
}
.active {
  background: #dbeafe;
  color: #1e3a8a;
}
.tag.pending {
  background: #f1f5f9;
  color: #64748b;
}
.empty-tip {
  color: #94a3b8;
  font-size: 14px;
}
.op-btn {
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  background: #fff;
  padding: 4px 8px;
  margin-right: 6px;
}
.danger {
  color: #b91c1c;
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
  width: 720px;
  padding: 16px;
}
.progress-modal {
  width: min(1200px, 94vw);
  max-height: 82vh;
  overflow: auto;
}
.doc-check-modal {
  width: min(1000px, 94vw);
  max-height: 82vh;
  overflow: auto;
}
.modal-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 10px;
}
.modal-head h3 {
  margin: 0;
}
.doc-summary {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 10px;
  color: #334155;
}
.doc-summary span {
  padding: 6px 8px;
  border-radius: 8px;
  background: #f8fafc;
}
.pending {
  background: #fef3c7;
  color: #92400e;
}
.rejected {
  background: #fee2e2;
  color: #991b1b;
}
.withdrawn {
  background: #e2e8f0;
  color: #334155;
}
.file-link {
  display: inline-block;
  margin-right: 8px;
  color: #1d4ed8;
}
.file-actions {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin: 0 8px 6px 0;
}
.file-actions .op-btn {
  margin-right: 0;
}
.reply-box textarea {
  width: 100%;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  padding: 6px 8px;
  margin-bottom: 6px;
}
.score-input {
  width: 120px;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  padding: 6px 8px;
  margin: 0 8px 6px 0;
}
.team-score-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
}
.team-score-row span {
  color: #475569;
  font-size: 13px;
}
.member-score-box {
  margin: 4px 0 8px;
  padding: 8px;
  border: 1px dashed #cbd5e1;
  border-radius: 8px;
  background: #f8fafc;
}
.member-score-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 6px;
}
.member-score-row span {
  min-width: 110px;
  color: #475569;
}
.member-score-row em {
  color: #1e40af;
  font-style: normal;
  font-size: 12px;
}
.indicator-scores {
  margin: 6px 0;
  padding: 8px 0;
  border-top: 1px dashed #e2e8f0;
}
.ind-score-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px 10px;
  margin-bottom: 6px;
}
.ind-score-row label {
  margin: 0;
  min-width: 140px;
  font-size: 12px;
  color: #475569;
}
.weighted-preview {
  font-size: 12px;
  color: #1e40af;
  margin-top: 4px;
}
@media (max-width: 960px) {
  .form-grid {
    grid-template-columns: 1fr;
  }
  .modal {
    width: min(92vw, 720px);
  }
}
</style>
