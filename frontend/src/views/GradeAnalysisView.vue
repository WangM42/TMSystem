<template>
  <section class="analysis-page">
    <div class="page-head">
      <h2>成绩分析</h2>
      <p class="sub">
        {{ isAdmin ? "管理员：分析全校已通过审核团队。" : "教师：分析本班学生所在团队数据。" }}
        阶段趋势按课程大纲分桶；切换大纲后请点击「刷新数据」。
      </p>
      <div class="toolbar">
        <label v-if="outlineOptions.length" class="field">
          <span>阶段趋势大纲</span>
          <select v-model.number="trendOutlineId">
            <option v-for="o in outlineOptions" :key="o.outline_id" :value="o.outline_id">{{ o.label }}</option>
          </select>
        </label>
        <label class="field">
          <span>达成期望值</span>
          <input
            v-model.number="achieveExpect"
            type="number"
            min="1"
            max="1000"
            step="1"
            title="导出 Excel 时第 5 行「达成期望值」及指标点达成值计算公式分母"
          />
        </label>
        <button type="button" class="btn-primary" @click="reload">刷新数据</button>
        <button type="button" class="op-btn" @click="downloadReport">下载成绩分析表（Excel）</button>
      </div>
    </div>

    <div v-if="errorMsg" class="card err">{{ errorMsg }}</div>
    <div v-else-if="!dash" class="card muted">加载中…</div>

    <template v-else>
      <div class="card stats">
        <h3>整体成绩概览</h3>
        <div class="stat-grid">
          <div><span>有分人数</span><strong>{{ dash.overview.student_count_with_score }}</strong></div>
          <div><span>平均分</span><strong>{{ dash.overview.mean ?? "—" }}</strong></div>
          <div><span>最高分</span><strong>{{ dash.overview.max ?? "—" }}</strong></div>
          <div><span>最低分</span><strong>{{ dash.overview.min ?? "—" }}</strong></div>
          <div><span>标准差</span><strong>{{ dash.overview.stdev ?? "—" }}</strong></div>
          <div><span>过程-成果相关</span><strong>{{ dash.correlation_process_achievement ?? "—" }}</strong></div>
        </div>
        <div class="chart-row">
          <div ref="pieEl" class="chart-box" />
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <h3>课题对比（成员综合均分）</h3>
          <div ref="topicBarEl" class="chart-box tall" />
        </div>
        <div class="card">
          <h3>班级对比排名</h3>
          <div ref="classBarEl" class="chart-box tall" />
        </div>
      </div>

      <div class="card">
        <h3>过程分 vs 成果分（团队）</h3>
        <div ref="scatterEl" class="chart-box tall" />
      </div>

      <div class="card">
        <h3>阶段任务得分趋势</h3>
        <p v-if="stageTrendStatus === 'no_outline'" class="muted">暂无可分析的大纲数据。</p>
        <p v-else-if="stageTrendStatus === 'no_tasks'" class="muted">当前大纲下尚未创建阶段任务。</p>
        <p v-else-if="stageTrendStatus === 'no_scores'" class="muted">
          当前大纲已有 {{ stageTaskCount }} 个阶段任务，但暂无任何评审分数；
          请教师在「实训管理 - 阶段任务」中完成提交评审打分后再查看趋势。
        </p>
        <div v-else ref="lineEl" class="chart-box tall" />
      </div>

      <div class="card">
        <h3>指标点与课程目标（按大纲）</h3>
        <label v-if="outlineKeys.length" class="field inline">
          <span>当前大纲</span>
          <select v-model="chartOutlineKey">
            <option v-for="k in outlineKeys" :key="k" :value="k">{{ heatLabel(k) }}</option>
          </select>
        </label>
        <p v-if="!chartOutlineKey" class="muted">暂无大纲数据。</p>
        <template v-else>
          <div class="grid-2">
            <div>
              <h4>指标点平均达成度（雷达）</h4>
              <div ref="radarEl" class="chart-box tall" />
            </div>
            <div>
              <h4>团队 × 指标点热力图</h4>
              <p class="hint">仅展示前 35 个团队以免过密。</p>
              <div ref="heatEl" class="chart-box heat" />
            </div>
          </div>
          <div class="mt">
            <h4>课程目标达成度（团队内指标加权后再跨团队平均）</h4>
            <table v-if="courseRows.length" class="data-table">
              <thead><tr><th>课程目标</th><th>团队间均值</th><th>团队数</th></tr></thead>
              <tbody>
                <tr v-for="(r, i) in courseRows" :key="i">
                  <td>{{ r.objective }}</td>
                  <td>{{ r.avg_across_teams }}</td>
                  <td>{{ r.team_count }}</td>
                </tr>
              </tbody>
            </table>
            <p v-else class="muted">无成果分项或未填课程目标。</p>
          </div>
        </template>
      </div>

      <div class="card">
        <h3>预警分析</h3>
        <h4>低分 / 不及格</h4>
        <table v-if="dash.alerts.low_score_members.length" class="data-table">
          <thead><tr><th>学号</th><th>姓名</th><th>班级</th><th>团队</th><th>综合分</th><th>等级</th></tr></thead>
          <tbody>
            <tr v-for="(r, i) in dash.alerts.low_score_members.slice(0, 50)" :key="i">
              <td>{{ r.student_no }}</td><td>{{ r.name }}</td><td>{{ r.class_name }}</td>
              <td>{{ r.team_name }}</td><td>{{ r.total_score }}</td><td>{{ r.level }}</td>
            </tr>
          </tbody>
        </table>
        <p v-else class="muted">无</p>
        <h4>成员评分分歧较大团队</h4>
        <table v-if="dash.alerts.high_member_variance_teams.length" class="data-table">
          <thead><tr><th>团队</th><th>课题</th><th>标准差</th><th>人数</th></tr></thead>
          <tbody>
            <tr v-for="(r, i) in dash.alerts.high_member_variance_teams" :key="i">
              <td>{{ r.team_name }}</td><td>{{ r.topic_title }}</td><td>{{ r.std_dev }}</td><td>{{ r.member_count }}</td>
            </tr>
          </tbody>
        </table>
        <p v-else class="muted">无</p>
        <h4>风险团队（成果低于课题均值且过程分不低）</h4>
        <table v-if="dash.alerts.risk_teams.length" class="data-table">
          <thead><tr><th>团队</th><th>课题</th><th>成果</th><th>过程</th><th>课题成果均值</th></tr></thead>
          <tbody>
            <tr v-for="(r, i) in dash.alerts.risk_teams" :key="i">
              <td>{{ r.team_name }}</td><td>{{ r.topic_title }}</td><td>{{ r.achievement }}</td>
              <td>{{ r.process }}</td><td>{{ r.topic_avg_achievement }}</td>
            </tr>
          </tbody>
        </table>
        <p v-else class="muted">无</p>
      </div>

      <div class="card pdf-hint">
        <h3>导出 PDF</h3>
        <p>使用浏览器 <kbd>Ctrl</kbd>+<kbd>P</kbd>（Mac：<kbd>⌘</kbd>+<kbd>P</kbd>）打开打印对话框，目标打印机选择「另存为 PDF」或「Microsoft Print to PDF」，可保存本页为 PDF。</p>
      </div>
    </template>
  </section>
</template>

<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from "vue";
import * as echarts from "echarts/core";
import {
  BarChart,
  HeatmapChart,
  LineChart,
  PieChart,
  RadarChart,
  ScatterChart
} from "echarts/charts";
import {
  GridComponent,
  LegendComponent,
  TitleComponent,
  TooltipComponent,
  VisualMapComponent,
  RadarComponent
} from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import { useAuthStore } from "../store/auth";
import { getGradeAnalysisDashboardApi, downloadGradeAnalysisReportApi } from "../api/grade";

echarts.use([
  TitleComponent,
  TooltipComponent,
  LegendComponent,
  GridComponent,
  VisualMapComponent,
  RadarComponent,
  BarChart,
  LineChart,
  PieChart,
  ScatterChart,
  RadarChart,
  HeatmapChart,
  CanvasRenderer
]);

const authStore = useAuthStore();
const isAdmin = computed(() => authStore.role === "admin");

const dash = ref(null);
const errorMsg = ref("");
const trendOutlineId = ref(null);
const chartOutlineKey = ref("");
/** 导出成绩分析表时的达成期望值（默认 75，与原先固定值一致） */
const achieveExpect = ref(75);

const pieEl = ref(null);
const topicBarEl = ref(null);
const classBarEl = ref(null);
const scatterEl = ref(null);
const lineEl = ref(null);
const radarEl = ref(null);
const heatEl = ref(null);

/** @type {Record<string, import('echarts/core').ECharts>} */
const charts = {};

function disposeAll() {
  Object.values(charts).forEach((c) => {
    try {
      c.dispose();
    } catch {
      /* ignore */
    }
  });
  Object.keys(charts).forEach((k) => delete charts[k]);
}

function ensureChart(key, el) {
  if (!el) return null;
  const existing = charts[key];
  if (existing) {
    const dom = typeof existing.getDom === "function" ? existing.getDom() : null;
    if (dom === el && document.body.contains(dom)) {
      return existing;
    }
    try { existing.dispose(); } catch { /* ignore */ }
    delete charts[key];
  }
  charts[key] = echarts.init(el);
  return charts[key];
}

const outlineOptions = computed(() => dash.value?.outlines_for_trend || []);

const outlineKeys = computed(() => {
  const h = dash.value?.heatmaps_by_outline || {};
  return Object.keys(h);
});

function heatLabel(k) {
  const meta = outlineOptions.value.find((o) => String(o.outline_id) === String(k));
  return meta?.label || `大纲 ${k}`;
}

const courseRows = computed(() => {
  const block = dash.value?.course_objectives_by_outline?.[chartOutlineKey.value];
  return block?.items || [];
});

const stageTaskCount = computed(
  () => dash.value?.stage_trend_selected?.task_labels?.length || 0
);

const stageTrendStatus = computed(() => {
  const st = dash.value?.stage_trend_selected;
  if (!st) return "no_outline";
  if (!st.task_labels?.length) return "no_tasks";
  const classAvg = st.class_avg_per_task || [];
  const teamSeries = st.team_series || [];
  const hasClassAvg = classAvg.some((v) => v != null);
  const hasTeamScore = teamSeries.some((ts) => (ts.scores || []).some((v) => v != null));
  if (!hasClassAvg && !hasTeamScore) return "no_scores";
  return "ok";
});

async function reload() {
  errorMsg.value = "";
  try {
    const oid = trendOutlineId.value != null ? trendOutlineId.value : undefined;
    const res = await getGradeAnalysisDashboardApi(oid);
    dash.value = res.data;
    if (dash.value?.selected_outline_id_for_trend != null) {
      trendOutlineId.value = dash.value.selected_outline_id_for_trend;
    }
    const keys = Object.keys(dash.value?.heatmaps_by_outline || {});
    if (keys.length && !keys.includes(chartOutlineKey.value)) {
      chartOutlineKey.value = keys[0];
    }
    await nextTick();
    renderCharts();
  } catch (e) {
    errorMsg.value = e?.response?.data?.message || e?.message || "加载失败";
    dash.value = null;
  }
}

function renderCharts() {
  if (!dash.value) return;
  const d = dash.value;

  const pie = ensureChart("pie", pieEl.value);
  if (pie) {
    const dist = d.overview.level_distribution || {};
    pie.setOption(
      {
        tooltip: { trigger: "item" },
        series: [
          {
            type: "pie",
            radius: ["35%", "65%"],
            data: Object.keys(dist).map((name) => ({ name, value: dist[name] }))
          }
        ]
      },
      true
    );
  }

  const topicBar = ensureChart("topicBar", topicBarEl.value);
  if (topicBar) {
    const topics = (d.topic_comparison || []).slice(0, 15);
    topicBar.setOption(
      {
        tooltip: { trigger: "axis" },
        grid: { left: 48, right: 16, bottom: 80, top: 24 },
        xAxis: { type: "category", data: topics.map((t) => t.topic_title || ""), axisLabel: { rotate: 35 } },
        yAxis: { type: "value", max: 100 },
        series: [
          {
            type: "bar",
            name: "均分",
            data: topics.map((t) => t.avg_total),
            barCategoryGap: "45%",
            barMaxWidth: 36
          }
        ]
      },
      true
    );
  }

  const classBar = ensureChart("classBar", classBarEl.value);
  if (classBar) {
    const rows = (d.class_ranking || []).slice(0, 20);
    classBar.setOption(
      {
        tooltip: { trigger: "axis" },
        grid: { left: 100, right: 24, bottom: 24, top: 24 },
        xAxis: { type: "value", max: 100 },
        yAxis: { type: "category", data: rows.map((r) => r.class_name) },
        series: [
          {
            type: "bar",
            name: "班均分",
            data: rows.map((r) => r.avg_total),
            barCategoryGap: "45%",
            barMaxWidth: 36
          }
        ]
      },
      true
    );
  }

  const sc = ensureChart("scatter", scatterEl.value);
  if (sc) {
    const pts = d.scatter_process_vs_achievement || [];
    sc.setOption(
      {
        tooltip: {
          formatter: (p) => {
            const row = p.data || [];
            return `${row[2] || ""}<br/>过程: ${row[0]}<br/>成果: ${row[1]}`;
          }
        },
        grid: { left: 48, right: 24, bottom: 48, top: 24 },
        xAxis: { name: "过程分", type: "value", max: 100 },
        yAxis: { name: "成果分", type: "value", max: 100 },
        series: [
          {
            type: "scatter",
            symbolSize: 5,
            data: pts.map((x) => [x.process, x.achievement, x.team_name])
          }
        ]
      },
      true
    );
  }

  const line = ensureChart("line", lineEl.value);
  if (line) {
    if (stageTrendStatus.value === "ok") {
      const st = d.stage_trend_selected;
      const teamSeries = (st.team_series || [])
        .filter((ts) => (ts.scores || []).some((v) => v != null))
        .slice(0, 10)
        .map((ts) => ({
          type: "line",
          name: ts.team_name,
          data: ts.scores,
          connectNulls: false,
          symbolSize: 6,
          lineStyle: { width: 1, opacity: 0.6 }
        }));
      const series = [
        {
          type: "line",
          name: "班级均分",
          data: st.class_avg_per_task,
          connectNulls: false,
          symbolSize: 8,
          lineStyle: { width: 3 },
          z: 5
        },
        ...teamSeries
      ];
      line.setOption(
        {
          tooltip: { trigger: "axis" },
          legend: { top: 0, type: "scroll" },
          grid: { left: 48, right: 24, bottom: 72, top: 56 },
          xAxis: { type: "category", data: st.task_labels, axisLabel: { rotate: 30 } },
          yAxis: { type: "value", max: 100 },
          series
        },
        true
      );
    } else {
      line.clear();
    }
  }

  const rad = ensureChart("radar", radarEl.value);
  const radBlock = d.indicator_radar_by_outline?.[chartOutlineKey.value];
  if (rad) {
    if (radBlock?.indicator_labels?.length) {
      const indicators = radBlock.indicator_labels.map((n) => ({ name: n, max: 100 }));
      const vals = (radBlock.avg_scores || []).map((v) => (v == null ? 0 : v));
      rad.setOption(
        {
          tooltip: {},
          radar: { indicator: indicators, radius: "62%" },
          series: [{ type: "radar", data: [{ value: vals, name: "平均" }] }]
        },
        true
      );
    } else {
      rad.clear();
    }
  }

  const heat = ensureChart("heat", heatEl.value);
  const hm = d.heatmaps_by_outline?.[chartOutlineKey.value];
  if (heat && hm?.rows?.length && hm.indicator_labels?.length) {
    const teams = hm.rows.slice(0, 35);
    const yCats = teams.map((r) => r.team_name);
    const xCats = hm.indicator_labels;
    const data = [];
    teams.forEach((row, yi) => {
      (row.scores || []).forEach((v, xi) => {
        if (v != null) data.push([xi, yi, v]);
      });
    });
    heat.setOption(
      {
        tooltip: { position: "top" },
        grid: { left: 120, right: 80, top: 24, bottom: 120 },
        xAxis: { type: "category", data: xCats, splitArea: { show: true }, axisLabel: { rotate: 45 } },
        yAxis: { type: "category", data: yCats, splitArea: { show: true } },
        visualMap: { min: 0, max: 100, calculable: true, orient: "vertical", right: 8, bottom: 40 },
        series: [{ type: "heatmap", data, progressive: 0, label: { show: false } }]
      },
      true
    );
  } else if (heat) {
    heat.clear();
  }

  Object.keys(charts).forEach((k) => charts[k]?.resize());
}

function onResize() {
  Object.values(charts).forEach((c) => c?.resize());
}

watch(chartOutlineKey, async () => {
  await nextTick();
  renderCharts();
});

onMounted(async () => {
  window.addEventListener("resize", onResize);
  await reload();
});

onUnmounted(() => {
  window.removeEventListener("resize", onResize);
  disposeAll();
});

async function downloadReport() {
  const expect = Number(achieveExpect.value);
  if (!Number.isFinite(expect) || expect <= 0 || expect > 1000) {
    window.alert("达成期望值须在 1～100 之间");
    return;
  }
  try {
    const oid = trendOutlineId.value != null ? trendOutlineId.value : undefined;
    const blob = await downloadGradeAnalysisReportApi(oid, expect);
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    const course =
      outlineOptions.value.find((o) => o.outline_id === trendOutlineId.value)?.label || "课程";
    a.download = `${course}_成绩分析表.xlsx`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  } catch (e) {
    window.alert(e?.response?.data?.message || e?.message || "下载失败");
  }
}
</script>

<style scoped>
.analysis-page { max-width: 1200px; margin: 0 auto; }
.page-head h2 { margin: 0; }
.sub { color: #64748b; margin: 8px 0 12px; line-height: 1.5; }
.toolbar { display: flex; flex-wrap: wrap; gap: 12px; align-items: flex-end; margin-bottom: 12px; }
.field { display: flex; flex-direction: column; gap: 4px; font-size: 13px; color: #475569; }
.field.inline { flex-direction: row; align-items: center; gap: 8px; margin-bottom: 12px; }
.field select,
.field input[type="number"] {
  min-width: 100px;
  padding: 6px 10px;
  border-radius: 8px;
  border: 1px solid #cbd5e1;
}
.field select { min-width: 220px; }
.btn-primary {
  border: none; border-radius: 8px; background: #2563eb; color: #fff;
  padding: 8px 16px; cursor: pointer;
}
.op-btn {
  border: 1px solid #cbd5e1; border-radius: 8px; background: #fff;
  padding: 8px 14px; cursor: pointer; color: #334155;
}
.card {
  background: #fff; border: 1px solid #e2e8f0; border-radius: 12px;
  padding: 16px; margin-bottom: 14px;
}
.card h3 { margin: 0 0 12px; font-size: 16px; color: #0f172a; }
.card h4 { margin: 16px 0 8px; font-size: 14px; color: #334155; }
.stats .stat-grid {
  display: grid; grid-template-columns: repeat(auto-fill, minmax(140px, 1fr));
  gap: 10px; margin-bottom: 12px;
}
.stats .stat-grid span { display: block; font-size: 12px; color: #64748b; }
.stats .stat-grid strong { font-size: 20px; color: #0f172a; }
.chart-row { display: flex; flex-wrap: wrap; gap: 12px; }
.chart-box { width: 100%; height: 280px; }
.chart-box.tall { height: 360px; }
.chart-box.heat { height: 420px; }
.grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 14px; }
.muted { color: #64748b; }
.err { color: #b91c1c; }
.hint { font-size: 12px; color: #64748b; margin: 0 0 8px; }
.mt { margin-top: 16px; }
.data-table { width: 100%; border-collapse: collapse; font-size: 13px; }
.data-table th, .data-table td { border-bottom: 1px solid #e2e8f0; padding: 8px; text-align: left; }
.data-table th { background: #f8fafc; color: #475569; }
.pdf-hint kbd {
  display: inline-block; padding: 2px 6px; border: 1px solid #cbd5e1;
  border-radius: 4px; font-size: 12px; background: #f1f5f9;
}
</style>
