<template>
  <section>
    <div class="page-head">
      <h2>{{ pageTitle }}</h2>
      <p>{{ pageDesc }}</p>
    </div>

    <div v-if="isSubmitMode" class="card box">
      <div class="section-head">
        <h3>上传成果</h3>
        <span class="sub-text">{{ isLeader ? "队长上传成果包" : "队员上传个人成果版本" }}</span>
      </div>
      <div class="upload-panel">
        <template v-if="isLeader">
          <p class="hint">请先分别选择四种文件，再点击“上传成果包”。</p>
          <label>文档：<input type="file" accept=".doc,.docx,.txt" @change="pickPackageFile('document', $event)" /></label>
          <label>源码包：<input type="file" accept=".zip" @change="pickPackageFile('source', $event)" /></label>
          <label>演示视频：<input type="file" accept=".mp4" @change="pickPackageFile('video', $event)" /></label>
          <label>PPT：<input type="file" accept=".ppt" @change="pickPackageFile('ppt', $event)" /></label>
          <div class="file-grid">
            <div class="file-chip" :class="{ ready: !!packageFiles.document }">
              文档：{{ packageFiles.document?.name || "未选择" }}
            </div>
            <div class="file-chip" :class="{ ready: !!packageFiles.source }">
              源码包：{{ packageFiles.source?.name || "未选择" }}
            </div>
            <div class="file-chip" :class="{ ready: !!packageFiles.video }">
              演示视频：{{ packageFiles.video?.name || "未选择" }}
            </div>
            <div class="file-chip" :class="{ ready: !!packageFiles.ppt }">
              PPT：{{ packageFiles.ppt?.name || "未选择" }}
            </div>
          </div>
          <button class="btn-primary" :disabled="!canUploadPackage" @click="uploadPackage">上传成果包</button>
        </template>
        <template v-else>
          <input type="file" @change="pickFile" />
          <div class="file-chip" :class="{ ready: !!pickedFile }">当前文件：{{ pickedFile?.name || "未选择" }}</div>
          <button class="btn-primary" :disabled="!pickedFile" @click="uploadNormal">普通上传</button>
        </template>
      </div>
      <div v-if="uploadProgress > 0" class="progress-wrap">
        <div class="progress" :style="{ width: `${uploadProgress}%` }"></div>
      </div>
      <p v-if="uploadProgress > 0" class="hint">上传进度：{{ uploadProgress }}%</p>
      <div class="actions action-bar">
        <button
          v-if="isLeader"
          class="btn-primary"
          :disabled="!achievement || !['leader_received', 'draft', 'rejected'].includes(achievement.status)"
          @click="submitAchievement"
        >
          提交成果给教师
        </button>
        <button
          v-else
          class="btn-primary"
          :disabled="!achievement || myLeaderReviewStatus === 'pending'"
          @click="submitToLeader"
        >
          {{ submitButtonText }}
        </button>
        <button
          class="op-btn danger"
          :disabled="!achievement || !['draft', 'rejected'].includes(achievement.status)"
          @click="removeAchievement"
        >
          删除成果
        </button>
      </div>
    </div>

    <div v-if="isReviewMode && isLeader" class="card box">
      <h3>队员成果审核</h3>
      <table>
        <thead>
          <tr>
            <th>队员</th>
            <th>学号</th>
            <th>版本</th>
            <th>文件名</th>
            <th>提交时间</th>
            <th>状态</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in memberSubmissions" :key="row.id">
            <td>{{ row.uploader_name || "-" }}</td>
            <td>{{ row.uploader_student_no || "-" }}</td>
            <td>v{{ row.version_no }}</td>
            <td>{{ row.original_name }}</td>
            <td>{{ row.uploaded_at }}</td>
            <td>{{ leaderReviewText(row.leader_review_status) }}</td>
            <td class="ops">
              <button class="op-btn" @click="downloadMemberVersion(row)">下载</button>
              <button class="op-btn" @click="previewMemberVersion(row)">预览</button>
              <button
                class="btn-primary"
                :disabled="row.leader_review_status !== 'pending'"
                @click="leaderReceive(row)"
              >
                通过
              </button>
              <button
                class="op-btn danger"
                :disabled="row.leader_review_status !== 'pending'"
                @click="leaderReject(row)"
              >
                驳回
              </button>
            </td>
          </tr>
          <tr v-if="memberSubmissions.length === 0">
            <td colspan="7">暂无队员提交记录</td>
          </tr>
        </tbody>
      </table>
    </div>

    <div v-if="isSubmitMode" class="card box">
      <div class="section-head">
        <h3>当前成果</h3>
      </div>
      <p v-if="!achievement" class="hint">暂无成果</p>
      <div v-else class="meta meta-grid">
        <span>状态：<strong class="status-tag">{{ statusText(achievement.status) }}</strong></span>
        <span>版本：v{{ achievement.current_version_no }}</span>
        <span v-if="!isLeader">
          队长审核：<strong class="status-tag sub">{{ leaderReviewText(myLeaderReviewStatus) }}</strong>
        </span>
        <span>团队评分：{{ achievement.review_score ?? "-" }}</span>
        <span v-if="memberAchievementScore">
          成果个人评分：{{ memberAchievementScore.individual_score ?? "-" }}
        </span>
        <span v-if="memberAchievementScore">
          此次成果分数：{{ memberAchievementScore.final_score ?? "-" }}
        </span>
        <span>{{ achievement.review_completed ? "教师反馈已完成" : "教师反馈未完成" }}</span>
      </div>
      <p v-if="achievement" class="comment">评语：{{ achievement.review_comment || "-" }}</p>
    </div>

    <div v-if="isSubmitMode" class="card box">
      <h3>版本日志</h3>
      <table>
        <thead><tr><th>版本</th><th>文件名</th><th>大小</th><th>时间</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="v in versions" :key="v.id">
            <td>v{{ v.version_no }}</td>
            <td>{{ v.original_name }}</td>
            <td>{{ formatSize(v.file_size) }}</td>
            <td>{{ v.uploaded_at }}</td>
            <td class="ops">
              <button class="op-btn" @click="downloadMyVersion(v)">下载</button>
              <button
                v-if="isLeader && achievement && v.version_no !== achievement.current_version_no && !achievement.review_completed"
                class="op-btn danger"
                @click="deleteVersion(v)"
              >
                删除
              </button>
            </td>
          </tr>
          <tr v-if="versions.length === 0"><td colspan="5">暂无版本记录</td></tr>
        </tbody>
      </table>
    </div>
    <div v-if="isReviewMode && !isLeader" class="card box">
      <p class="hint">仅队长可进行队员成果审核。</p>
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import { useAuthStore } from "../store/auth";
import { myTeamApi } from "../api/team";
import {
  deleteAchievementApi,
  deleteAchievementVersionApi,
  downloadAchievementVersionApi,
  leaderMemberSubmissionsApi,
  leaderRejectMemberSubmissionApi,
  leaderReceiveAchievementApi,
  myAchievementApi,
  previewAchievementVersionApi,
  submitAchievementApi,
  submitAchievementToLeaderApi,
  uploadAchievementPackageApi,
  uploadAchievementApi
} from "../api/achievement";

const pickedFile = ref(null);
const uploadProgress = ref(0);
const achievement = ref(null);
const versions = ref([]);
const memberAchievementScore = ref(null);
const isLeader = ref(false);
const memberSubmissions = ref([]);
const authStore = useAuthStore();
const packageFiles = ref({ document: null, source: null, video: null, ppt: null });
const props = defineProps({
  mode: {
    type: String,
    default: "submit"
  }
});
const isSubmitMode = computed(() => props.mode !== "member-review");
const isReviewMode = computed(() => props.mode === "member-review");
const meId = computed(() => Number(authStore.user?.id || 0));
const myLatestSubmittedVersion = computed(() => {
  const mine = versions.value
    .filter((v) => Number(v.uploaded_by) === meId.value && v.submit_to_leader)
    .sort((a, b) => Number(b.version_no || 0) - Number(a.version_no || 0));
  return mine[0] || null;
});
const myLeaderReviewStatus = computed(
  () => myLatestSubmittedVersion.value?.leader_review_status || "none"
);
const submitButtonText = computed(() => {
  if (!achievement.value) return "提交成果给队长";
  if (myLeaderReviewStatus.value === "pending") return "已提交给队长（待审核）";
  if (myLeaderReviewStatus.value === "approved") return "已通过，可继续提交新版本";
  if (myLeaderReviewStatus.value === "rejected") return "已被驳回，请修改后重新提交";
  return "提交成果给队长";
});
const pageTitle = computed(() => (isReviewMode.value ? "队员成果审核" : "成果提交（学生）"));
const pageDesc = computed(() =>
  isReviewMode.value
    ? "队长可对队员提交的成果进行预览、下载、通过或驳回。"
    : "队长上传成果包（文档/源码包/视频/PPT），队员仅支持普通上传。"
);
const canUploadPackage = computed(
  () =>
    !!packageFiles.value.document &&
    !!packageFiles.value.source &&
    !!packageFiles.value.video &&
    !!packageFiles.value.ppt
);

function toLeaderFlag(value) {
  return value === true || value === 1 || value === "1";
}

function pickFile(e) {
  pickedFile.value = e.target.files?.[0] || null;
}
function pickPackageFile(key, e) {
  packageFiles.value = { ...packageFiles.value, [key]: e.target.files?.[0] || null };
}

async function loadData() {
  try {
    if (isSubmitMode.value) {
      const res = await myAchievementApi();
      achievement.value = res.data?.achievement || null;
      versions.value = res.data?.versions || [];
      memberAchievementScore.value = res.data?.member_achievement_score || null;
    } else {
      achievement.value = null;
      versions.value = [];
      memberAchievementScore.value = null;
    }
    if (isReviewMode.value && isLeader.value) {
      const leaderRes = await leaderMemberSubmissionsApi();
      memberSubmissions.value = leaderRes.data || [];
    } else {
      memberSubmissions.value = [];
    }
  } catch (error) {
    const message = error?.response?.data?.message || "加载成果数据失败";
    window.alert(message);
    achievement.value = null;
    versions.value = [];
    memberAchievementScore.value = null;
    memberSubmissions.value = [];
  }
}
async function loadRoleInfo() {
  try {
    const teamRes = await myTeamApi();
    const team = teamRes.data || null;
    const meId = Number(authStore.user?.id || 0);
    const fromMembers = !!team?.members?.find(
      (m) => Number(m.user_id) === meId && toLeaderFlag(m.is_leader)
    );
    const fromCreator = Number(team?.created_by || 0) === meId;
    isLeader.value = fromMembers || fromCreator;
  } catch (_error) {
    isLeader.value = false;
  }
}

async function uploadNormal() {
  try {
    uploadProgress.value = 0;
    await uploadAchievementApi(pickedFile.value, (evt) => {
      if (!evt.total) return;
      uploadProgress.value = Math.min(100, Math.round((evt.loaded / evt.total) * 100));
    });
    await loadData();
    window.alert("上传成功");
  } catch (error) {
    window.alert(error?.response?.data?.message || "上传失败");
  }
}

async function uploadPackage() {
  try {
    if (!canUploadPackage.value) {
      window.alert("请一次选择完整成果包：文档、源码包、演示视频、PPT");
      return;
    }
    uploadProgress.value = 0;
    await uploadAchievementPackageApi(packageFiles.value, (evt) => {
      if (!evt.total) return;
      uploadProgress.value = Math.min(100, Math.round((evt.loaded / evt.total) * 100));
    });
    await loadData();
    window.alert("成果包上传成功");
  } catch (error) {
    window.alert(error?.response?.data?.message || "成果包上传失败");
  }
}

async function submitAchievement() {
  try {
    await submitAchievementApi();
    await loadData();
    window.alert("成果提交成功");
  } catch (error) {
    window.alert(error?.response?.data?.message || "提交失败");
  }
}
async function submitToLeader() {
  try {
    await submitAchievementToLeaderApi();
    await loadData();
    window.alert("已提交给队长确认");
  } catch (error) {
    window.alert(error?.response?.data?.message || "提交失败");
  }
}
async function leaderReceive(row) {
  try {
    await leaderReceiveAchievementApi(row?.id);
    await loadData();
    window.alert("队长已接收队员成果");
  } catch (error) {
    window.alert(error?.response?.data?.message || "接收失败");
  }
}
async function leaderReject(row) {
  try {
    await leaderRejectMemberSubmissionApi(row?.id);
    await loadData();
    window.alert("已驳回该队员成果");
  } catch (error) {
    window.alert(error?.response?.data?.message || "驳回失败");
  }
}

async function removeAchievement() {
  try {
    if (!achievement.value) return;
    if (!window.confirm("确认删除当前成果吗？")) return;
    await deleteAchievementApi(achievement.value.id);
    await loadData();
  } catch (error) {
    window.alert(error?.response?.data?.message || "删除失败");
  }
}

async function downloadMemberVersion(row) {
  try {
    const blob = await downloadAchievementVersionApi(row.id);
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = row.original_name || `achievement_v${row.version_no}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  } catch (error) {
    window.alert(error?.response?.data?.message || "下载失败");
  }
}
async function previewMemberVersion(row) {
  try {
    const blob = await previewAchievementVersionApi(row.id);
    const url = window.URL.createObjectURL(blob);
    window.open(url, "_blank");
    setTimeout(() => window.URL.revokeObjectURL(url), 10000);
  } catch (error) {
    if (error?.response?.status === 400) {
      window.alert("该文件类型不支持在线预览，已为你下载文件");
      await downloadMemberVersion(row);
      return;
    }
    window.alert(error?.response?.data?.message || "预览失败");
  }
}
async function downloadMyVersion(version) {
  try {
    const blob = await downloadAchievementVersionApi(version.id);
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = version.original_name || `achievement_v${version.version_no}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  } catch (error) {
    window.alert(error?.response?.data?.message || "下载失败");
  }
}
async function deleteVersion(version) {
  try {
    if (!window.confirm(`确认删除历史版本 v${version.version_no} 吗？`)) return;
    await deleteAchievementVersionApi(version.id);
    await loadData();
    window.alert("历史版本已删除");
  } catch (error) {
    window.alert(error?.response?.data?.message || "删除失败");
  }
}

function formatSize(size) {
  if (!size) return "0 B";
  if (size < 1024) return `${size} B`;
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`;
  return `${(size / (1024 * 1024)).toFixed(1)} MB`;
}
function statusText(status) {
  if (status === "member_submitted") return "已提交给队长";
  if (status === "leader_received") return "队长已接收";
  if (status === "submitted") return "已提交给教师";
  if (status === "teacher_received") return "教师已接收";
  if (status === "approved") return "已通过";
  if (status === "rejected") return "已驳回";
  return status || "-";
}
function leaderReviewText(status) {
  if (status === "pending") return "待审核";
  if (status === "approved") return "已通过";
  if (status === "rejected") return "已驳回";
  return "-";
}

onMounted(async () => {
  await loadRoleInfo();
  try {
    await loadData();
  } catch (_error) {
    // loadData 内已提示，mounted 阶段不再抛出未处理异常。
  }
});
</script>

<style scoped>
.page-head p { color: #64748b; }
.box { margin-top: 14px; padding: 18px; border: 1px solid #e2e8f0; }
.section-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }
.section-head h3 { margin: 0; font-size: 16px; }
.sub-text { color: #64748b; font-size: 13px; }
.upload-panel { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; background: #f8fafc; padding: 12px; border-radius: 10px; }
.row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 10px; }
.action-bar { border-top: 1px dashed #e2e8f0; padding-top: 10px; }
.op-btn { border: 1px solid #cbd5e1; border-radius: 8px; background: #fff; padding: 6px 10px; }
.danger { color: #b91c1c; }
.hint { color: #64748b; }
.progress-wrap { margin-top: 8px; height: 8px; background: #e2e8f0; border-radius: 999px; overflow: hidden; }
.progress { height: 100%; background: #2563eb; }
.meta { display: flex; gap: 12px; flex-wrap: wrap; color: #334155; }
.meta-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 8px 12px; }
.comment { color: #334155; margin-top: 8px; }
table { font-size: 14px; }
.status-tag { display: inline-block; padding: 2px 8px; border-radius: 999px; background: #dbeafe; color: #1e40af; font-weight: 600; }
.status-tag.sub { background: #ecfeff; color: #0e7490; }
.file-grid { width: 100%; display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 8px; margin-top: 6px; }
.file-chip { border: 1px dashed #cbd5e1; border-radius: 8px; padding: 6px 10px; color: #64748b; background: #fff; }
.file-chip.ready { border-style: solid; border-color: #93c5fd; color: #1e3a8a; background: #eff6ff; }
table { width: 100%; border-collapse: collapse; }
th, td { border-bottom: 1px solid #e2e8f0; padding: 10px; text-align: left; }
th { background: #f8fafc; }
.ops { display: flex; gap: 6px; flex-wrap: wrap; }
</style>
