<template>
  <section>
    <div class="page-head">
      <h2>{{ modeTitle }}</h2>
      <p>{{ modeDesc }}</p>
    </div>
    <div v-if="mode === 'review'" class="card box">
      <table>
        <thead>
          <tr><th>团队</th><th>状态</th><th>成果包</th><th>评分</th><th>评语</th><th>操作</th></tr>
        </thead>
        <tbody>
          <tr v-for="row in rows" :key="row.team_id">
            <td>{{ row.team_name }}</td>
            <td>{{ row.achievement?.status || "未提交" }}</td>
            <td>
              <template v-if="row.achievement">
                <div>文档：{{ getPackageFile(row.achievement, "document")?.original_name || "-" }}</div>
                <div>源码包：{{ getPackageFile(row.achievement, "source")?.original_name || "-" }}</div>
                <div>视频：{{ getPackageFile(row.achievement, "video")?.original_name || "-" }}</div>
                <div>PPT：{{ getPackageFile(row.achievement, "ppt")?.original_name || "-" }}</div>
              </template>
              <span v-if="!row.achievement">-</span>
            </td>
            <td class="score-cell">
              <template v-if="row.achievement">
                <div class="team-score-row">
                  <span>团队分</span>
                  <input
                    type="number"
                    class="score-input"
                    placeholder="团队评分 0-100"
                    :value="scoreMap[row.achievement.id] ?? row.achievement.review_score ?? ''"
                    @input="onScoreInput(row.achievement.id, $event)"
                  />
                </div>
              </template>
              <div v-if="row.achievement && (row.members || []).length" class="member-score-box">
                <div class="member-title">队员个人评分</div>
                <div
                  v-for="m in row.members"
                  :key="`${row.achievement.id}-${m.user_id}`"
                  class="member-score-row"
                >
                  <span>{{ m.name || m.username || m.student_no || m.user_id }}</span>
                  <input
                    type="number"
                    min="0"
                    max="100"
                    step="0.1"
                    class="score-input member-input"
                    placeholder="个人分"
                    :value="memberScoreMap[memberScoreKey(row.achievement.id, m.user_id)] ?? row.member_scores?.[String(m.user_id)]?.individual_score ?? ''"
                    @input="onMemberScoreInput(row.achievement.id, m.user_id, $event)"
                  />
                  <em>成果分：{{ previewMemberFinalScore(row, m.user_id) ?? row.member_scores?.[String(m.user_id)]?.final_score ?? "-" }}</em>
                </div>
              </div>
              <span v-else>-</span>
            </td>
            <td>
              <textarea
                v-if="row.achievement"
                rows="2"
                :value="commentMap[row.achievement.id] ?? row.achievement.review_comment"
                @input="onCommentInput(row.achievement.id, $event)"
              />
              <span v-else>-</span>
            </td>
            <td>
              <template v-if="row.achievement">
                <button
                  class="op-btn"
                  v-if="row.achievement.status === 'submitted'"
                  @click="receive(row.achievement)"
                >
                  接收成果
                </button>
                <button class="op-btn" @click="saveReview(row.achievement)">保存审核</button>
                <button class="op-btn danger" @click="reject(row.achievement)">驳回</button>
                <button class="op-btn" @click="archiveItem(row.achievement)">归档入库</button>
                <button class="op-btn" @click="setShowcase(row.achievement, true)">设为优秀</button>
                <button class="op-btn" @click="downloadPackage(row.achievement)">下载成果包</button>
                <button class="op-btn" @click="checkDocument(row.achievement)">查重</button>
                <button class="op-btn" @click="previewPackage(row.achievement, 'video')">预览视频</button>
              </template>
              <span v-else>-</span>
            </td>
          </tr>
        </tbody>
      </table>
      <div class="pager" v-if="reviewTotal > reviewPageSize">
        <button class="op-btn" :disabled="reviewPage <= 1" @click="changeReviewPage(reviewPage - 1)">
          上一页
        </button>
        <span>第 {{ reviewPage }} / {{ reviewPages }} 页，共 {{ reviewTotal }} 条</span>
        <button
          class="op-btn"
          :disabled="reviewPage >= reviewPages"
          @click="changeReviewPage(reviewPage + 1)"
        >
          下一页
        </button>
        <select v-model.number="reviewPageSize" @change="changeReviewPage(1)">
          <option :value="2">2 条/页</option>
          <option :value="5">5 条/页</option>
          <option :value="10">10 条/页</option>
          <option :value="20">20 条/页</option>
        </select>
      </div>
    </div>
    <div v-if="previewState.visible" class="preview-mask" @click.self="closePreview">
      <div class="preview-dialog">
        <div class="preview-head">
          <strong>{{ previewState.title }}</strong>
          <button class="op-btn" @click="closePreview">关闭</button>
        </div>
        <div v-if="previewState.type === 'video'" class="preview-video-wrap">
          <video :src="previewState.url" controls class="preview-video"></video>
        </div>
        <iframe
          v-else-if="previewState.type === 'pdf'"
          :src="previewState.url"
          class="preview-frame"
          title="preview-pdf"
        />
        <div v-else class="preview-empty">当前文件暂不支持在线预览</div>
      </div>
    </div>
    <div v-if="docCheckState.visible" class="preview-mask" @click.self="closeDocCheck">
      <div class="doc-check-dialog">
        <div class="preview-head">
          <strong>成果文档查重结果</strong>
          <button class="op-btn" @click="closeDocCheck">关闭</button>
        </div>
        <div class="doc-check-body">
          <p v-if="docCheckState.loading" class="preview-empty">查重中，请稍候...</p>
          <p v-else-if="docCheckState.error" class="preview-empty">{{ docCheckState.error }}</p>
          <template v-else-if="docCheckState.result">
            <div class="doc-summary">
              <span>待查文档：{{ docCheckState.result.summary.query_original_name }}</span>
              <span>字数：{{ docCheckState.result.summary.query_word_count }}</span>
              <span>命中文档：{{ docCheckState.result.summary.matched_count }} / {{ docCheckState.result.summary.library_total }}</span>
              <span>最高相似度：{{ docCheckState.result.summary.max_similarity_pct }}%</span>
            </div>
            <p v-if="docCheckState.result.summary.short_text_note" class="warn">
              {{ docCheckState.result.summary.short_text_note }}
            </p>
            <table>
              <thead>
                <tr>
                  <th>库文档</th>
                  <th>原文件名</th>
                  <th>相似度</th>
                  <th>覆盖待查文档</th>
                  <th>覆盖库文档</th>
                  <th>命中片段</th>
                </tr>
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
                  <td colspan="6" class="preview-empty">未与库中任意文档有重叠</td>
                </tr>
              </tbody>
            </table>
          </template>
        </div>
      </div>
    </div>

    <div v-if="mode === 'library'" class="card box">
      <table>
        <thead><tr><th>团队</th><th>归档分类</th><th>归档时间</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="row in libraryRows" :key="`lib-${row.team_id}-${row.achievement?.id}`">
            <td>{{ row.team_name }}</td>
            <td>{{ row.achievement?.archive_category || "-" }}</td>
            <td>{{ row.achievement?.archived_at || "-" }}</td>
            <td>
              <button class="op-btn" @click="downloadPackage(row.achievement)">下载成果包</button>
              <button class="op-btn danger" @click="deleteFromLibrary(row.achievement)">删除</button>
            </td>
          </tr>
          <tr v-if="libraryRows.length === 0"><td colspan="4">暂无归档成果</td></tr>
        </tbody>
      </table>
    </div>

    <div v-if="mode === 'showcase'" class="card box">
      <table>
        <thead><tr><th>团队</th><th>展示姓名</th><th>展示方式</th><th>设置时间</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="row in showcaseRows" :key="`show-${row.team_id}-${row.achievement?.id}`">
            <td>{{ row.team_name }}</td>
            <td>{{ row.owner_name || "匿名" }}</td>
            <td>{{ row.achievement?.showcase_realname ? "实名" : "匿名" }}</td>
            <td>{{ row.achievement?.showcase_at || "-" }}</td>
            <td>
              <button class="op-btn" @click="downloadPackage(row.achievement)">下载成果包</button>
              <button
                v-if="!isStudent"
                class="op-btn danger"
                @click="setShowcase(row.achievement, false)"
              >
                取消展示
              </button>
            </td>
          </tr>
          <tr v-if="showcaseRows.length === 0"><td colspan="5">暂无优秀成果展示</td></tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, onUnmounted, reactive, ref, watch } from "vue";
import { useAuthStore } from "../store/auth";
import {
  achievementLibraryApi,
  achievementShowcaseApi,
  archiveAchievementApi,
  checkAchievementDocumentApi,
  deleteAchievementFromLibraryApi,
  downloadAchievementApi,
  previewAchievementApi,
  receiveAchievementApi,
  rejectAchievementApi,
  reviewAchievementApi,
  reviewListAchievementApi,
  setAchievementShowcaseApi
} from "../api/achievement";

const props = defineProps({
  mode: { type: String, default: "review" }
});
const authStore = useAuthStore();
const isStudent = computed(() => authStore.role === "student");
const mode = computed(() => props.mode || "review");
const modeTitle = computed(() => {
  if (mode.value === "library") return "成果管理 - 成果库";
  if (mode.value === "showcase") return isStudent.value ? "优秀成果展示" : "成果管理 - 优秀成果展示";
  return "成果管理 - 成果审核";
});
const modeDesc = computed(() => {
  if (mode.value === "library") return "将合格成果分类归档，构建实训成果库。";
  if (mode.value === "showcase") {
    return isStudent.value
      ? "浏览优秀实训成果，并可下载成果包。"
      : "筛选优秀实训项目并进行公开展示（匿名/实名）。";
  }
  return "先填写成果团队评分，再为每个队员填写个人评分。";
});
const rows = ref([]);
const libraryRows = ref([]);
const showcaseRows = ref([]);
const reviewPage = ref(1);
const reviewPageSize = ref(2);
const reviewTotal = ref(0);
const reviewPages = computed(() => Math.max(1, Math.ceil(reviewTotal.value / reviewPageSize.value)));
const scoreMap = reactive({});
const commentMap = reactive({});
const memberScoreMap = reactive({});
const previewState = reactive({
  visible: false,
  title: "",
  type: "",
  url: ""
});
const docCheckState = reactive({
  visible: false,
  loading: false,
  result: null,
  error: ""
});
let currentBlobUrl = "";

function unwrapList(payload) {
  if (Array.isArray(payload)) return payload;
  return payload?.items || payload?.list || payload?.rows || payload?.data || [];
}

function clearIndScores() {
  Object.keys(memberScoreMap).forEach((k) => {
    delete memberScoreMap[k];
  });
}

async function loadData() {
  if (mode.value === "library") {
    libraryRows.value = (await achievementLibraryApi()).data || [];
    return;
  }
  if (mode.value === "showcase") {
    showcaseRows.value = (await achievementShowcaseApi()).data || [];
    return;
  }
  clearIndScores();
  const res = await reviewListAchievementApi({
    page: reviewPage.value,
    page_size: reviewPageSize.value
  });
  const payload = res.data || {};
  rows.value = unwrapList(payload);
  reviewPage.value = payload.page || reviewPage.value;
  reviewPageSize.value = payload.page_size || reviewPageSize.value;
  reviewTotal.value = payload.total ?? rows.value.length;
  if (!rows.value.length && reviewTotal.value > 0 && reviewPage.value > 1) {
    reviewPage.value = Math.max(1, reviewPages.value);
    await loadData();
    return;
  }
}

function changeReviewPage(nextPage) {
  reviewPage.value = Math.min(Math.max(1, nextPage), reviewPages.value);
  loadData();
}

function onScoreInput(id, event) {
  scoreMap[id] = event.target.value;
}

function onCommentInput(id, event) {
  commentMap[id] = event.target.value;
}

function memberScoreKey(achievementId, userId) {
  return `${achievementId}_${userId}`;
}

function onMemberScoreInput(achievementId, userId, event) {
  memberScoreMap[memberScoreKey(achievementId, userId)] = event.target.value;
}

function currentTeamScore(row) {
  const a = row.achievement;
  if (!a?.id) return null;
  const raw = scoreMap[a.id] ?? a.review_score;
  if (raw === undefined || raw === null || raw === "") return null;
  const val = Number(raw);
  return Number.isFinite(val) ? val : null;
}

function currentMemberScore(row, userId) {
  const a = row.achievement;
  if (!a?.id) return null;
  const key = memberScoreKey(a.id, userId);
  const raw = memberScoreMap[key] ?? row.member_scores?.[String(userId)]?.individual_score;
  if (raw === undefined || raw === null || raw === "") return null;
  const val = Number(raw);
  return Number.isFinite(val) ? val : null;
}

function previewMemberFinalScore(row, userId) {
  const teamScore = currentTeamScore(row);
  const memberScore = currentMemberScore(row, userId);
  if (teamScore === null || memberScore === null) return null;
  return Math.round((teamScore * 0.5 + memberScore * 0.5) * 100) / 100;
}

function buildMemberScores(row) {
  const scores = {};
  for (const m of row.members || []) {
    const key = memberScoreKey(row.achievement.id, m.user_id);
    const raw = memberScoreMap[key] ?? row.member_scores?.[String(m.user_id)]?.individual_score;
    if (raw === undefined || raw === null || String(raw).trim() === "") {
      window.alert("请填写所有队员个人评分（0-100）");
      return null;
    }
    const num = Number(raw);
    if (Number.isNaN(num) || num < 0 || num > 100) {
      window.alert("队员个人评分须在 0-100 之间");
      return null;
    }
    scores[m.user_id] = num;
  }
  return scores;
}

async function saveReview(achievement) {
  try {
    if (achievement.status === "submitted") {
      await receiveAchievementApi(achievement.id);
    } else if (!["teacher_received", "approved"].includes(achievement.status)) {
      window.alert("请先接收队长提交的成果");
      return;
    }
    const row = rows.value.find((r) => r.achievement?.id === achievement.id);
    const payload = {
      review_comment: commentMap[achievement.id] ?? achievement.review_comment,
      review_completed: true
    };
    const rs = scoreMap[achievement.id] ?? achievement.review_score;
    if (rs === undefined || rs === null || String(rs).trim() === "") {
      window.alert("请填写团队评分");
      return;
    }
    const teamScore = Number(rs);
    if (Number.isNaN(teamScore) || teamScore < 0 || teamScore > 100) {
      window.alert("团队评分须在 0-100 之间");
      return;
    }
    payload.review_score = teamScore;
    if ((row?.members || []).length) {
      const memberScores = buildMemberScores(row);
      if (!memberScores) return;
      payload.member_scores = memberScores;
    }
    await reviewAchievementApi(achievement.id, payload);
    await loadData();
    window.alert("审核已保存");
  } catch (error) {
    window.alert(error?.response?.data?.message || "审核失败");
  }
}

async function reject(achievement) {
  try {
    if (achievement.status === "submitted") {
      await receiveAchievementApi(achievement.id);
    } else if (!["teacher_received", "approved"].includes(achievement.status)) {
      window.alert("请先接收队长提交的成果");
      return;
    }
    await rejectAchievementApi(achievement.id, commentMap[achievement.id] || "请按要求修改后重提");
    await loadData();
    window.alert("已驳回");
  } catch (error) {
    window.alert(error?.response?.data?.message || "驳回失败");
  }
}

async function receive(achievement) {
  try {
    await receiveAchievementApi(achievement.id);
    await loadData();
    window.alert("老师已接收成果");
  } catch (error) {
    window.alert(error?.response?.data?.message || "接收失败");
  }
}

function getPackageFile(achievement, fileKey) {
  const files = achievement?.current_package_files || [];
  return files.find((item) => item.file_key === fileKey) || null;
}

async function downloadPackage(achievement) {
  try {
    const blob = await downloadAchievementApi(achievement.id);
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "成果包.zip";
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  } catch (error) {
    window.alert(error?.response?.data?.message || "下载失败");
  }
}

async function previewPackage(achievement, fileKey) {
  try {
    const file = getPackageFile(achievement, fileKey);
    if (!file) {
      window.alert("该成果包文件不存在");
      return;
    }
    const blob = await previewAchievementApi(achievement.id, fileKey);
    await openPreview(blob, file.original_name || "");
  } catch (error) {
    const message = await resolveErrorMessage(error);
    if (error?.response?.status === 400) {
      window.alert(message || "当前文件类型不支持在线预览，已为你下载文件");
      await downloadPackage(achievement, fileKey);
      return;
    }
    window.alert(message || "预览失败");
  }
}

async function checkDocument(achievement) {
  const doc = getPackageFile(achievement, "document");
  if (!doc) {
    window.alert("该成果包文档不存在");
    return;
  }
  docCheckState.visible = true;
  docCheckState.loading = true;
  docCheckState.result = null;
  docCheckState.error = "";
  try {
    const res = await checkAchievementDocumentApi(achievement.id);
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

async function archiveItem(achievement) {
  try {
    const category = window.prompt("请输入归档分类（如：Web开发、算法、数据分析）", "未分类");
    if (category === null) return;
    await archiveAchievementApi(achievement.id, category);
    await loadData();
    window.alert("成果已归档");
  } catch (error) {
    window.alert(error?.response?.data?.message || "归档失败");
  }
}

async function deleteFromLibrary(achievement) {
  if (!achievement?.id) return;
  try {
    if (!window.confirm("确认从成果库删除该成果？将同时删除存档文件且不可恢复。")) return;
    await deleteAchievementFromLibraryApi(achievement.id);
    await loadData();
    window.alert("已从成果库删除");
  } catch (error) {
    window.alert(error?.response?.data?.message || "删除失败");
  }
}

async function setShowcase(achievement, enable) {
  try {
    const payload = enable
      ? {
          is_excellent: true,
          showcase_public: true,
          showcase_realname: window.confirm("是否实名展示？点击“确定”为实名，“取消”为匿名")
        }
      : { is_excellent: false, showcase_public: false, showcase_realname: false };
    await setAchievementShowcaseApi(achievement.id, payload);
    await loadData();
    window.alert(enable ? "已加入优秀成果展示" : "已取消优秀成果展示");
  } catch (error) {
    window.alert(error?.response?.data?.message || "设置失败");
  }
}

async function openPreview(blob, originalName) {
  const lowerName = (originalName || "").toLowerCase();
  if (currentBlobUrl) {
    window.URL.revokeObjectURL(currentBlobUrl);
    currentBlobUrl = "";
  }
  previewState.visible = true;
  previewState.title = originalName || "文件预览";
  previewState.url = "";
  previewState.type = "";
  if (lowerName.endsWith(".mp4")) {
    previewState.type = "video";
    previewState.url = window.URL.createObjectURL(blob);
    currentBlobUrl = previewState.url;
    return;
  }
  if (lowerName.endsWith(".pdf")) {
    previewState.type = "pdf";
    previewState.url = window.URL.createObjectURL(blob);
    currentBlobUrl = previewState.url;
    return;
  }
  previewState.type = "unsupported";
}

function closePreview() {
  previewState.visible = false;
  previewState.title = "";
  previewState.type = "";
  previewState.url = "";
  if (currentBlobUrl) {
    window.URL.revokeObjectURL(currentBlobUrl);
    currentBlobUrl = "";
  }
}

async function resolveErrorMessage(error) {
  const data = error?.response?.data;
  if (typeof data === "string") return data;
  if (data?.message) return data.message;
  if (data instanceof Blob) {
    try {
      const text = await data.text();
      const parsed = JSON.parse(text);
      return parsed?.message || text;
    } catch (_e) {
      return "";
    }
  }
  return "";
}

onMounted(loadData);
// 与成果审核共用同一组件，路由切换仅更新 props.mode，须重新拉取对应列表
watch(mode, () => {
  loadData();
});
onUnmounted(() => {
  if (currentBlobUrl) {
    window.URL.revokeObjectURL(currentBlobUrl);
  }
});
</script>

<style scoped>
.page-head p { color: #64748b; }
.box { margin-top: 12px; padding: 16px; }
table { width: 100%; border-collapse: collapse; }
th, td { border-bottom: 1px solid #e2e8f0; padding: 10px; text-align: left; vertical-align: top; }
th { background: #f8fafc; }
textarea, .score-input { border: 1px solid #cbd5e1; border-radius: 8px; padding: 6px 8px; }
textarea { width: 260px; }
.score-input { width: 100px; }
.score-cell { min-width: 220px; max-width: 320px; }
.team-score-row { display: flex; align-items: center; gap: 8px; }
.team-score-row span { color: #475569; font-size: 13px; }
.member-score-box { margin-top: 10px; padding-top: 8px; border-top: 1px dashed #e2e8f0; }
.member-title { margin-bottom: 6px; font-size: 12px; color: #475569; }
.member-score-row { display: flex; align-items: center; gap: 8px; margin-top: 6px; flex-wrap: wrap; }
.member-score-row span { min-width: 90px; color: #334155; font-size: 12px; }
.member-score-row em { color: #1e40af; font-style: normal; font-size: 12px; }
.member-input { width: 88px; }
.op-btn { border: 1px solid #cbd5e1; border-radius: 8px; background: #fff; padding: 4px 8px; margin-right: 6px; }
.danger { color: #b91c1c; }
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
.preview-mask { position: fixed; inset: 0; background: rgba(15, 23, 42, 0.55); display: flex; align-items: center; justify-content: center; z-index: 1000; }
.preview-dialog { width: min(1100px, 92vw); height: min(780px, 90vh); background: #fff; border-radius: 12px; display: flex; flex-direction: column; overflow: hidden; }
.doc-check-dialog { width: min(1000px, 92vw); max-height: min(760px, 90vh); background: #fff; border-radius: 12px; display: flex; flex-direction: column; overflow: hidden; }
.doc-check-body { padding: 14px; overflow: auto; }
.doc-summary { display: flex; gap: 12px; flex-wrap: wrap; margin-bottom: 10px; color: #334155; }
.doc-summary span { padding: 6px 8px; border-radius: 8px; background: #f8fafc; }
.warn { color: #b45309; }
.preview-head { display: flex; justify-content: space-between; align-items: center; padding: 10px 14px; border-bottom: 1px solid #e2e8f0; }
.preview-frame { width: 100%; height: 100%; border: none; }
.preview-video-wrap { flex: 1; background: #020617; display: flex; align-items: center; justify-content: center; }
.preview-video { max-width: 100%; max-height: 100%; }
.preview-empty { padding: 24px; color: #64748b; }
</style>
