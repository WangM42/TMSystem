<template>
  <section>
    <div class="page-head">
      <h2>我的成绩</h2>
    </div>
    <div class="card box">
      <div v-if="!grade" class="hint">暂无成绩，请等待教师评分。</div>
      <template v-else>
        <div class="grid">
          <div class="item"><span>团队</span><strong>{{ grade.team_name }}</strong></div>
          <div class="item"><span>成果分</span><strong>{{ formatScore(grade.achievement_score) }}</strong></div>
          <div class="item"><span>阶段任务平均分</span><strong>{{ formatScore(grade.process_score) }}</strong></div>
          <div class="item"><span>综合分</span><strong>{{ formatScore(grade.total_score) }}</strong></div>
          <div class="item"><span>等级</span><strong>{{ grade.level || "-" }}</strong></div>
        </div>
        <div class="task-score-box" v-if="grade.achievement_detail">
          <h3>成果个人评分明细</h3>
          <table>
            <thead>
              <tr>
                <th>团队评分</th>
                <th>个人评分</th>
                <th>此次成果分数</th>
                <th>教师评语</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>{{ formatScore(grade.achievement_detail.team_score) }}</td>
                <td>{{ formatScore(grade.achievement_detail.individual_score) }}</td>
                <td>{{ formatScore(grade.achievement_detail.final_score) }}</td>
                <td>{{ grade.achievement_detail.feedback || "-" }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="task-score-box">
          <h3>阶段任务个人评分明细</h3>
          <table>
            <thead>
              <tr>
                <th>任务</th>
                <th>团队评分</th>
                <th>个人评分</th>
                <th>本次任务分</th>
                <th>教师评语</th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="(grade.stage_task_details || []).length === 0">
                <td colspan="5" class="hint">暂无阶段任务评分明细。</td>
              </tr>
              <tr v-for="item in grade.stage_task_details || []" :key="item.task_id">
                <td>{{ item.task_title }}</td>
                <td>{{ formatScore(item.team_score) }}</td>
                <td>{{ formatScore(item.individual_score) }}</td>
                <td>{{ formatScore(item.final_score) }}</td>
                <td>{{ item.feedback || "-" }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </template>
    </div>
  </section>
</template>

<script setup>
import { onMounted, ref } from "vue";
import { myGradeApi } from "../api/grade";

const grade = ref(null);

function formatScore(value) {
  if (value === null || value === undefined || value === "") return "-";
  const n = Number(value);
  if (Number.isNaN(n)) return "-";
  return n.toFixed(2).replace(/\.00$/, "");
}

async function loadData() {
  grade.value = (await myGradeApi()).data || null;
}

onMounted(loadData);
</script>

<style scoped>
.page-head p { color: #64748b; }
.box { margin-top: 12px; padding: 16px; }
.hint { color: #64748b; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(160px, 1fr)); gap: 10px; }
.item { border: 1px solid #e2e8f0; border-radius: 10px; padding: 10px; }
.item span { color: #64748b; font-size: 13px; display: block; }
.item strong { margin-top: 4px; display: inline-block; font-size: 18px; }
.task-score-box { margin-top: 16px; }
.task-score-box h3 { margin: 0 0 10px; }
table { width: 100%; border-collapse: collapse; }
th, td { border-bottom: 1px solid #e2e8f0; padding: 10px; text-align: left; }
th { background: #f8fafc; color: #475569; font-weight: 600; }
@media (max-width: 960px) { .grid { grid-template-columns: 1fr; } }
</style>
