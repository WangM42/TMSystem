<template>
  <section>
    <div class="page-head">
      <h2>日常管理-签到配置</h2>
      <p>设置签到时间、地点、签到码和签到时段，并查看学生签到记录。</p>
    </div>
    <div v-if="showStats" class="stats">
      <div class="stat-item">
        <strong>{{ rules.length }}</strong>
        <span>签到规则</span>
      </div>
      <div class="stat-item">
        <strong>{{ activeCount }}</strong>
        <span>进行中</span>
      </div>
      <div class="stat-item">
        <strong>{{ records.length }}</strong>
        <span>当前记录数</span>
      </div>
    </div>
    <div v-if="showStats" class="card box">
      <h3>签到数据统计</h3>
      <p class="stats-hint">
        按<strong>教师配置的签到规则</strong>统计：查询日期区间与每条规则的有效期取交集；
        在交集内的每个<strong>上学日</strong>，任课班级内每位学生对<strong>每一条适用规则</strong>计应签 1 次。
      </p>
      <div class="toolbar">
        <select v-model="statsFilters.period" @change="loadStats">
          <option value="day">按日</option>
          <option value="week">按周</option>
          <option value="month">按月</option>
        </select>
        <input v-model="statsFilters.date" type="date" @change="loadStats" />
        <button class="op-btn" @click="loadStats">查询</button>
        <button class="op-btn" :disabled="exportingStats" @click="exportStats">
          {{ exportingStats ? "导出中..." : "导出 Excel" }}
        </button>
      </div>
      <div class="stats-inline">
        <span>区间：{{ stats.start_date || "-" }} ~ {{ stats.end_date || "-" }}</span>
        <span>本区间有效规则（与窗口有交集）：{{ stats.rule_count || 0 }}</span>
        <span>应签人次合计：{{ stats.expected_slot_count ?? 0 }}</span>
        <span>已对齐应签人次：{{ stats.completed_expected_count ?? 0 }}</span>
        <span>应签完成率：{{ statsRateText }}</span>
        <span>实际签到次数（明细条数）：{{ stats.total_records || 0 }}</span>
        <span>有签到行为学生数：{{ stats.unique_students || 0 }}</span>
      </div>
      <table>
        <thead><tr><th>日期</th><th>签到次数</th></tr></thead>
        <tbody>
          <tr v-for="item in stats.daily_counts || []" :key="item.date">
            <td>{{ item.date }}</td>
            <td>{{ item.count }}</td>
          </tr>
          <tr v-if="!(stats.daily_counts || []).length">
            <td colspan="2" class="empty">该时间范围暂无签到数据</td>
          </tr>
        </tbody>
      </table>
      <div class="name-lists">
        <div class="list-panel">
          <h4>全勤（应签已全部完成，{{ (stats.signed_students || []).length }}）</h4>
          <ul>
            <li v-for="s in stats.signed_students || []" :key="`signed-${s.student_id}`">
              {{ s.student_no || "-" }} {{ s.student_name || "-" }}
            </li>
            <li v-if="!(stats.signed_students || []).length" class="empty">暂无</li>
          </ul>
        </div>
        <div class="list-panel">
          <h4>存在缺签（至少缺 1 次应签，{{ (stats.unsigned_students || []).length }}）</h4>
          <ul>
            <li v-for="s in stats.unsigned_students || []" :key="`unsigned-${s.student_id}`">
              {{ s.student_no || "-" }} {{ s.student_name || "-" }}
            </li>
            <li v-if="!(stats.unsigned_students || []).length" class="empty">暂无</li>
          </ul>
        </div>
      </div>
    </div>
    <div v-if="showCreate" class="card box">
      <h3>新建签到规则</h3>
      <div class="grid">
        <div class="field">
          <label>签到主题</label>
          <input v-model="form.title" placeholder="如：上午实训签到" />
        </div>
        <div class="field">
          <label>开始日期</label>
          <input v-model="form.start_date" type="date" />
        </div>
        <div class="field">
          <label>结束日期</label>
          <input v-model="form.end_date" type="date" />
        </div>
        <div class="field">
          <label>每日签到截止时间</label>
          <input v-model="form.daily_deadline" type="time" />
        </div>
      </div>
      <div class="field">
        <label>签到地点</label>
        <input v-model="form.location" placeholder="如：实训楼A301" />
        <p class="field-hint">学生须填写与此处一致的地点才能签到成功（首尾空格、连续空格会自动规整后比对）。</p>
      </div>
      <div class="field">
        <label>签到码</label>
        <div class="code-row">
          <input v-model="form.checkin_code" placeholder="如：839261" autocomplete="off" />
          <button class="op-btn" type="button" @click="generateCheckinCode(form)">随机生成</button>
        </div>
        <p class="field-hint">学生签到时必须填写正确的签到码。</p>
      </div>
      <div class="actions">
        <button class="btn-primary" @click="createRule">发布签到规则</button>
      </div>
    </div>
    <div v-if="showList" class="card box">
      <h3>签到规则列表</h3>
      <table>
        <thead><tr><th>主题</th><th>日期范围</th><th>每日截止</th><th>地点</th><th>签到码</th><th>状态</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="r in rules" :key="r.id">
            <td>{{ r.title }}</td>
            <td>{{ r.start_date }} ~ {{ r.end_date }}</td>
            <td>{{ r.daily_deadline }}</td>
            <td>{{ r.location }}</td>
            <td>{{ r.checkin_code || "-" }}</td>
            <td>
              <span class="tag active" v-if="ruleStatus(r) === 'active'">进行中</span>
              <span class="tag future" v-else-if="ruleStatus(r) === 'future'">未开始</span>
              <span class="tag ended" v-else>已结束</span>
            </td>
            <td>
              <button class="op-btn" @click="loadRecords(r)">查看记录</button>
              <button class="op-btn" @click="openEdit(r)">编辑</button>
              <button class="op-btn danger" @click="removeRule(r)">删除</button>
            </td>
          </tr>
          <tr v-if="rules.length === 0">
            <td colspan="7" class="empty">暂无签到规则</td>
          </tr>
        </tbody>
      </table>
    </div>
    <div v-if="showList && currentRule" class="card box">
      <h3>签到记录：{{ currentRule.title }}</h3>
      <table>
        <thead><tr><th>学号</th><th>姓名</th><th>签到时间</th><th>签到地点</th></tr></thead>
        <tbody>
          <tr v-for="x in records" :key="x.id">
            <td>{{ x.student_no || "-" }}</td>
            <td>{{ x.student_name || "-" }}</td>
            <td>{{ x.checkin_time || "-" }}</td>
            <td>{{ x.checkin_location || "-" }}</td>
          </tr>
          <tr v-if="records.length === 0">
            <td colspan="4" class="empty">暂无签到记录</td>
          </tr>
        </tbody>
      </table>
    </div>

    <div v-if="showEdit" class="mask" @click.self="showEdit = false">
      <div class="card modal">
        <h3>编辑签到规则</h3>
        <div class="grid">
          <div class="field">
            <label>签到主题</label>
            <input v-model="editForm.title" placeholder="如：上午实训签到" />
          </div>
          <div class="field">
            <label>开始日期</label>
            <input v-model="editForm.start_date" type="date" />
          </div>
          <div class="field">
            <label>结束日期</label>
            <input v-model="editForm.end_date" type="date" />
          </div>
          <div class="field">
            <label>每日签到截止时间</label>
            <input v-model="editForm.daily_deadline" type="time" />
          </div>
        </div>
        <div class="field">
          <label>签到地点</label>
          <input v-model="editForm.location" placeholder="如：实训楼A301" />
          <p class="field-hint">学生须填写与此处一致的地点才能签到成功（首尾空格、连续空格会自动规整后比对）。</p>
        </div>
        <div class="field">
          <label>签到码</label>
          <div class="code-row">
            <input v-model="editForm.checkin_code" placeholder="如：839261" autocomplete="off" />
            <button class="op-btn" type="button" @click="generateCheckinCode(editForm)">随机生成</button>
          </div>
          <p class="field-hint">学生签到时必须填写正确的签到码。</p>
        </div>
        <div class="actions">
          <button class="btn-primary" @click="saveEdit">保存</button>
          <button class="op-btn" @click="showEdit = false">取消</button>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from "vue";
import {
  attendanceStatsApi,
  exportAttendanceStatsApi,
  createAttendanceRuleApi,
  deleteAttendanceRuleApi,
  listAttendanceRecordsApi,
  listAttendanceRulesApi,
  updateAttendanceRuleApi
} from "../api/attendance";

const form = reactive({
  title: "",
  start_date: "",
  end_date: "",
  daily_deadline: "",
  location: "",
  checkin_code: ""
});
const props = defineProps({
  mode: {
    type: String,
    default: "create"
  }
});
const rules = ref([]);
const records = ref([]);
const currentRule = ref(null);
const stats = ref({
  start_date: "",
  end_date: "",
  total_records: 0,
  unique_students: 0,
  unsigned_students_count: 0,
  rule_count: 0,
  expected_slot_count: 0,
  completed_expected_count: 0,
  missing_expected_count: 0,
  attendance_rate_percent: null,
  daily_counts: [],
  signed_students: [],
  unsigned_students: []
});
const statsFilters = reactive({
  period: "day",
  date: new Date().toISOString().slice(0, 10)
});
const exportingStats = ref(false);
const showEdit = ref(false);
const editingRuleId = ref(null);
const editForm = reactive({
  title: "",
  start_date: "",
  end_date: "",
  daily_deadline: "",
  location: "",
  checkin_code: ""
});
const statsRateText = computed(() => {
  const p = stats.value.attendance_rate_percent;
  return p !== null && p !== undefined ? `${p}%` : "—（无应签任务）";
});
const showCreate = computed(() => props.mode === "create");
const showList = computed(() => props.mode === "list");
const showStats = computed(() => props.mode === "stats");
const activeCount = computed(() => rules.value.filter((x) => ruleStatus(x) === "active").length);

function ruleStatus(rule) {
  const now = new Date();
  const today = new Date(now.toISOString().slice(0, 10));
  const start = new Date(rule.start_date);
  const end = new Date(rule.end_date);
  if (today < start) return "future";
  if (today > end) return "ended";
  return "active";
}

function randomSixDigitCode() {
  const values = new Uint32Array(1);
  window.crypto?.getRandomValues?.(values);
  const seed = values[0] || Math.floor(Math.random() * 1000000);
  return String(seed % 1000000).padStart(6, "0");
}

function generateCheckinCode(targetForm) {
  targetForm.checkin_code = randomSixDigitCode();
}

async function loadRules() {
  rules.value = (await listAttendanceRulesApi()).data || [];
}
async function exportStats() {
  exportingStats.value = true;
  try {
    const blob = await exportAttendanceStatsApi(statsFilters.period, statsFilters.date);
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `签到统计_${statsFilters.date || "export"}.xlsx`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  } catch (error) {
    window.alert(error?.response?.data?.message || "导出失败");
  } finally {
    exportingStats.value = false;
  }
}

async function loadStats() {
  stats.value = (await attendanceStatsApi(statsFilters.period, statsFilters.date)).data || {
    start_date: "",
    end_date: "",
    total_records: 0,
    unique_students: 0,
    unsigned_students_count: 0,
    rule_count: 0,
    expected_slot_count: 0,
    completed_expected_count: 0,
    missing_expected_count: 0,
    attendance_rate_percent: null,
    daily_counts: [],
    signed_students: [],
    unsigned_students: []
  };
}
async function createRule() {
  try {
    await createAttendanceRuleApi({
      ...form
    });
    form.title = "";
    form.start_date = "";
    form.end_date = "";
    form.daily_deadline = "";
    form.location = "";
    form.checkin_code = "";
    await loadRules();
    window.alert("签到规则发布成功");
  } catch (error) {
    window.alert(error?.response?.data?.message || "发布失败");
  }
}
async function loadRecords(rule) {
  currentRule.value = rule;
  records.value = (await listAttendanceRecordsApi(rule.id)).data || [];
}

function padTimePart(s) {
  const t = String(s || "").trim();
  if (/^\d{1,2}:\d{2}$/.test(t)) return t.length === 4 ? `0${t}` : t;
  const m = /^(\d{1,2}):(\d{2}):(\d{2})$/.exec(t);
  return m ? `${m[1].padStart(2, "0")}:${m[2]}` : t;
}

function openEdit(rule) {
  editingRuleId.value = rule.id;
  editForm.title = rule.title || "";
  editForm.start_date = rule.start_date || "";
  editForm.end_date = rule.end_date || "";
  editForm.daily_deadline = padTimePart(rule.daily_deadline || "");
  editForm.location = rule.location || "";
  editForm.checkin_code = rule.checkin_code || "";
  showEdit.value = true;
}

async function saveEdit() {
  if (!editingRuleId.value) return;
  const savedId = editingRuleId.value;
  try {
    await updateAttendanceRuleApi(savedId, { ...editForm });
    showEdit.value = false;
    editingRuleId.value = null;
    await loadRules();
    window.alert("已保存");
    if (currentRule.value?.id === savedId) {
      const updated = rules.value.find((r) => r.id === savedId);
      if (updated) currentRule.value = updated;
    }
  } catch (error) {
    window.alert(error?.response?.data?.message || "保存失败");
  }
}

async function removeRule(rule) {
  try {
    if (!window.confirm(`确认删除签到规则「${rule.title || ""}」？关联的签到记录将一并清除。`)) return;
    await deleteAttendanceRuleApi(rule.id);
    if (currentRule.value?.id === rule.id) {
      currentRule.value = null;
      records.value = [];
    }
    await loadRules();
    window.alert("已删除");
  } catch (error) {
    window.alert(error?.response?.data?.message || "删除失败");
  }
}

onMounted(async () => {
  await loadRules();
  await loadStats();
});

watch(
  () => props.mode,
  async () => {
    await loadRules();
    await loadStats();
  }
);
</script>

<style scoped>
.page-head h2 { margin: 0; }
.page-head p { margin: 6px 0 0; color: #64748b; }
.stats {
  margin-top: 12px;
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}
.stat-item {
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  padding: 10px 12px;
  background: #f8fafc;
}
.stat-item strong {
  display: block;
  color: #0f172a;
  font-size: 20px;
}
.stat-item span {
  color: #64748b;
  font-size: 12px;
}
.box { margin-top: 12px; padding: 16px; }
.toolbar {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 10px;
}
.stats-inline {
  display: flex;
  gap: 14px;
  flex-wrap: wrap;
  color: #475569;
  margin-bottom: 10px;
  font-size: 13px;
}
.stats-hint {
  margin: 0 0 12px;
  font-size: 13px;
  color: #64748b;
  line-height: 1.5;
}
.name-lists {
  margin-top: 10px;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}
.list-panel {
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  padding: 10px;
  background: #f8fafc;
}
.list-panel h4 {
  margin: 0 0 8px;
  color: #334155;
}
.list-panel ul {
  margin: 0;
  padding-left: 18px;
  max-height: 180px;
  overflow: auto;
}
.grid { display: grid; grid-template-columns: repeat(2, minmax(220px, 1fr)); gap: 10px; }
.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
label {
  font-size: 13px;
  color: #475569;
}
input,
select {
  width: 100%;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  padding: 8px 10px;
  margin: 8px 0;
  color: #0f172a;
  background-color: #fff;
  font-size: 14px;
}
.field input,
.field select {
  margin: 0;
}
.code-row {
  display: flex;
  align-items: center;
  gap: 8px;
}
.code-row input {
  flex: 1;
}
.code-row .op-btn {
  flex: none;
  margin: 0;
  white-space: nowrap;
}
.field-hint {
  margin: 0;
  font-size: 12px;
  color: #64748b;
  line-height: 1.45;
}
.toolbar select,
.toolbar input {
  width: auto;
  min-width: 140px;
  margin: 0;
}
.actions { display: flex; justify-content: flex-end; }
table { width: 100%; border-collapse: collapse; }
th, td { border-bottom: 1px solid #e2e8f0; padding: 10px; text-align: left; }
th { background: #f8fafc; color: #475569; font-weight: 600; }
.op-btn { border: 1px solid #cbd5e1; border-radius: 8px; background: #fff; padding: 6px 10px; margin-right: 6px; }
.op-btn.danger { color: #b91c1c; border-color: #fecaca; }
.btn-primary {
  border: none;
  border-radius: 8px;
  background: #2563eb;
  color: #fff;
  padding: 8px 16px;
  cursor: pointer;
}
.mask { position: fixed; inset: 0; background: rgba(15, 23, 42, 0.35); display: flex; align-items: center; justify-content: center; z-index: 50; }
.modal { width: min(520px, 92vw); padding: 16px; }
.empty { text-align: center; color: #64748b; }
.tag {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 12px;
}
.tag.active { background: #dcfce7; color: #166534; }
.tag.future { background: #e0e7ff; color: #3730a3; }
.tag.ended { background: #fee2e2; color: #991b1b; }
</style>
