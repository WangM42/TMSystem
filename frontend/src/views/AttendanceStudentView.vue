<template>
  <section>
    <div class="page-head">
      <h2>日常管理-在线签到</h2>
      <p>在规定时间内填写老师提供的签到码完成在线签到。</p>
    </div>
    <div class="stats">
      <div class="stat-item">
        <strong>{{ rules.length }}</strong>
        <span>签到任务</span>
      </div>
      <div class="stat-item">
        <strong>{{ checkedInCount }}</strong>
        <span>已签到</span>
      </div>
      <div class="stat-item">
        <strong>{{ activeCount }}</strong>
        <span>进行中</span>
      </div>
    </div>
    <div v-if="showCheckinModal" class="mask" @click.self="closeCheckinModal">
      <div class="card modal" @click.stop>
        <h3>填写签到码</h3>
        <p class="modal-hint">
          请输入老师提供的签到码，签到码正确后即可完成签到。
        </p>
        <label class="sr-only" for="checkin-code-input">签到码</label>
        <input
          id="checkin-code-input"
          v-model="checkinCode"
          type="text"
          autocomplete="off"
          placeholder="请输入签到码"
        />
        <div class="modal-actions">
          <button class="btn-primary" type="button" @click="submitCheckin">确定签到</button>
          <button class="op-btn" type="button" @click="closeCheckinModal">取消</button>
        </div>
      </div>
    </div>

    <div class="card box">
      <table>
        <thead><tr><th>主题</th><th>日期范围</th><th>每日截止</th><th>要求地点</th><th>状态</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="r in rules" :key="r.id">
            <td>{{ r.title }}</td>
            <td>{{ r.start_date }} ~ {{ r.end_date }}</td>
            <td>{{ r.daily_deadline }}</td>
            <td>{{ r.location }}</td>
            <td>
              <span class="tag ok" v-if="r.checked_in">已签到</span>
              <span class="tag active" v-else-if="ruleStatus(r) === 'active'">待签到</span>
              <span class="tag future" v-else-if="ruleStatus(r) === 'future'">未开始</span>
              <span class="tag ended" v-else>已结束</span>
            </td>
            <td>
              <button class="btn-primary" :disabled="r.checked_in || ruleStatus(r) !== 'active'" @click="openCheckin(r)">
                {{ r.checked_in ? "已完成" : ruleStatus(r) === "active" ? "立即签到" : "不可签到" }}
              </button>
            </td>
          </tr>
          <tr v-if="rules.length === 0">
            <td colspan="6" class="empty">暂无签到任务</td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import { checkinAttendanceApi, listAttendanceRulesForStudentApi } from "../api/attendance";

const rules = ref([]);
const showCheckinModal = ref(false);
const checkinCode = ref("");
const checkinRule = ref(null);
const checkedInCount = computed(() => rules.value.filter((x) => x.checked_in).length);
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

async function loadRules() {
  rules.value = (await listAttendanceRulesForStudentApi()).data || [];
}
function openCheckin(rule) {
  checkinRule.value = rule;
  checkinCode.value = "";
  showCheckinModal.value = true;
}

function closeCheckinModal() {
  showCheckinModal.value = false;
  checkinRule.value = null;
  checkinCode.value = "";
}

async function submitCheckin() {
  const rule = checkinRule.value;
  if (!rule) return;
  if (!checkinCode.value.trim()) {
    window.alert("请填写签到码");
    return;
  }
  try {
    await checkinAttendanceApi(rule.id, checkinCode.value);
    closeCheckinModal();
    await loadRules();
    window.alert("签到成功");
  } catch (error) {
    window.alert(error?.response?.data?.message || "签到失败");
  }
}

onMounted(loadRules);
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
table { width: 100%; border-collapse: collapse; }
th, td { border-bottom: 1px solid #e2e8f0; padding: 10px; text-align: left; }
th { background: #f8fafc; color: #475569; font-weight: 600; }
.tag {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 12px;
}
.tag.ok { background: #dcfce7; color: #166534; }
.tag.active { background: #fef3c7; color: #92400e; }
.tag.future { background: #e0e7ff; color: #3730a3; }
.tag.ended { background: #fee2e2; color: #991b1b; }
.empty { text-align: center; color: #64748b; }

.mask {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.35);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 50;
}
.modal {
  width: min(480px, 92vw);
  padding: 18px 20px;
}
.modal h3 {
  margin: 0 0 8px;
  color: #0f172a;
}
.modal-hint {
  margin: 0 0 12px;
  font-size: 13px;
  color: #64748b;
  line-height: 1.5;
}
.modal input {
  width: 100%;
  box-sizing: border-box;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  padding: 10px 12px;
  font-size: 14px;
  color: #0f172a;
  background-color: #fff;
}
.modal input::placeholder {
  color: #94a3b8;
}
.modal-actions {
  margin-top: 16px;
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}
.op-btn {
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  background: #fff;
  padding: 8px 14px;
  cursor: pointer;
  color: #334155;
}
.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}
</style>
