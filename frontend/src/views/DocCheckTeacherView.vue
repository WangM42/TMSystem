<template>
  <section class="doc-check-page">
    <div class="page-head">
      <h2>{{ pageTitle }}</h2>
      <p class="sub">
        {{ pageDescription }}
      </p>
    </div>

    <div v-if="showLibrary" class="card">
      <h3>文档库</h3>
      <div class="upload-row">
        <label class="file-pick">
          <input type="file" accept=".docx,.txt" @change="onLibFileChange" />
          <span class="op-btn">选择文档</span>
        </label>
        <span class="file-name">{{ libFile?.name || "（未选择文件）" }}</span>
        <input
          v-model="libTitle"
          type="text"
          class="title-input"
          placeholder="可选：自定义标题（默认用文件名）"
          maxlength="80"
        />
        <button
          class="btn-primary"
          :disabled="!libFile || uploading"
          @click="handleUploadLibrary"
        >
          {{ uploading ? "上传中…" : "上传到文档库" }}
        </button>
      </div>
      <table class="data-table">
        <thead>
          <tr>
            <th>标题</th>
            <th>原文件名</th>
            <th>字数</th>
            <th>shingle</th>
            <th>上传人</th>
            <th>上传时间</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="d in libraryRows" :key="d.id">
            <td class="title-cell" :title="d.title">{{ d.title }}</td>
            <td :title="d.original_name">{{ d.original_name }}</td>
            <td>{{ d.word_count }}</td>
            <td>{{ d.shingle_count }}</td>
            <td>{{ d.uploader_name || "-" }}</td>
            <td>{{ formatTime(d.created_at) }}</td>
            <td>
              <button class="op-btn danger" @click="handleDeleteLibrary(d)">删除</button>
            </td>
          </tr>
          <tr v-if="!libraryRows.length">
            <td colspan="7" class="empty">文档库为空，请先上传参考文档</td>
          </tr>
        </tbody>
      </table>
      <div class="pagination" v-if="libraryTotal > 0">
        <span>共 {{ libraryTotal }} 篇，第 {{ libraryPage }} / {{ libraryPages || 1 }} 页</span>
        <select v-model.number="libraryPageSize" @change="changePageSize">
          <option :value="5">5 条/页</option>
          <option :value="10">10 条/页</option>
          <option :value="20">20 条/页</option>
          <option :value="50">50 条/页</option>
        </select>
        <button class="op-btn" :disabled="libraryPage <= 1" @click="goLibraryPage(libraryPage - 1)">
          上一页
        </button>
        <button
          class="op-btn"
          :disabled="libraryPage >= libraryPages"
          @click="goLibraryPage(libraryPage + 1)"
        >
          下一页
        </button>
      </div>
    </div>

    <div v-if="showCheck" class="card">
      <h3>文档查重</h3>
      <div class="upload-row">
        <label class="file-pick">
          <input type="file" accept=".docx,.txt" @change="onQueryFileChange" />
          <span class="op-btn">选择待查文档</span>
        </label>
        <span class="file-name">{{ queryFile?.name || "（未选择文件）" }}</span>
        <button
          class="btn-primary"
          :disabled="!queryFile || libraryTotal === 0 || checking"
          @click="handleRunCheck"
        >
          {{ checking ? "查重中…" : "开始查重" }}
        </button>
      </div>
      <p v-if="libraryTotal === 0" class="hint">请先在「文档库」页面添加至少一篇文档。</p>

      <div v-if="result" class="result-box">
        <div class="summary">
          <div class="kv">
            <span>待查文档</span>
            <strong :title="result.summary.query_original_name">{{ result.summary.query_original_name }}</strong>
          </div>
          <div class="kv">
            <span>字数</span>
            <strong>{{ result.summary.query_word_count }}</strong>
          </div>
          <div class="kv">
            <span>shingle</span>
            <strong>{{ result.summary.query_shingle_count }}</strong>
          </div>
          <div class="kv">
            <span>命中库文档</span>
            <strong>{{ result.summary.matched_count }} / {{ result.summary.library_total }}</strong>
          </div>
          <div class="kv max-sim">
            <span>最高相似度</span>
            <strong :class="levelClass(result.summary.max_similarity_pct)">
              {{ result.summary.max_similarity_pct }}%
            </strong>
          </div>
        </div>
        <p v-if="result.summary.short_text_note" class="warn">{{ result.summary.short_text_note }}</p>

        <table class="data-table">
          <thead>
            <tr>
              <th>库文档</th>
              <th>原文件名</th>
              <th>相似度（Jaccard）</th>
              <th>覆盖待查文档</th>
              <th>覆盖库文档</th>
              <th>命中片段</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="m in pagedMatches" :key="m.doc_id">
              <td class="title-cell" :title="m.title">{{ m.title }}</td>
              <td :title="m.original_name">{{ m.original_name }}</td>
              <td>
                <div class="bar-row">
                  <div class="bar-track">
                    <div
                      class="bar-fill"
                      :class="levelClass(m.similarity_pct)"
                      :style="{ width: clampWidth(m.similarity_pct) }"
                    />
                  </div>
                  <span :class="levelClass(m.similarity_pct)">{{ m.similarity_pct }}%</span>
                </div>
              </td>
              <td>{{ m.query_overlap_pct }}%</td>
              <td>{{ m.doc_overlap_pct }}%</td>
              <td>{{ m.common_count }} / {{ m.shingle_count }}</td>
            </tr>
            <tr v-if="!matchTotal">
              <td colspan="6" class="empty">未与库中任意文档有重叠</td>
            </tr>
          </tbody>
        </table>
        <div class="pagination" v-if="matchTotal > 0">
          <span>共 {{ matchTotal }} 条，第 {{ matchPage }} / {{ matchPages || 1 }} 页</span>
          <select v-model.number="matchPageSize" @change="changeMatchPageSize">
            <option :value="5">5 条/页</option>
            <option :value="10">10 条/页</option>
            <option :value="20">20 条/页</option>
            <option :value="50">50 条/页</option>
          </select>
          <button class="op-btn" :disabled="matchPage <= 1" @click="goMatchPage(matchPage - 1)">
            上一页
          </button>
          <button
            class="op-btn"
            :disabled="matchPage >= matchPages"
            @click="goMatchPage(matchPage + 1)"
          >
            下一页
          </button>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import {
  deleteDocCheckLibraryApi,
  listDocCheckLibraryApi,
  runDocCheckApi,
  uploadDocCheckLibraryApi
} from "../api/docCheck";

const props = defineProps({
  mode: {
    type: String,
    default: "all"
  }
});

const showLibrary = computed(() => props.mode !== "check");
const showCheck = computed(() => props.mode !== "library");
const pageTitle = computed(() => (showCheck.value ? "文档查重" : "文档库"));
const pageDescription = computed(() => {
  if (showLibrary.value && !showCheck.value) {
    return "将参考资料/历年成果文档上传至文档库，供文档查重页面比对使用。仅支持 .docx 与 .txt（≤ 20MB）。";
  }
  if (showCheck.value && !showLibrary.value) {
    return "临时上传一份待查文档，系统返回该文档与库中每篇文档的相似度（基于字符级 5-gram + Jaccard）。查重文档不会入库。";
  }
  return "将参考资料/历年成果文档上传至文档库，随后临时上传一份待查文档进行相似度比对。";
});

const libraryRows = ref([]);
const libraryPage = ref(1);
const libraryPageSize = ref(5);
const libraryTotal = ref(0);
const libraryPages = ref(0);
const libFile = ref(null);
const libTitle = ref("");
const uploading = ref(false);

const queryFile = ref(null);
const checking = ref(false);
const result = ref(null);
const matchPage = ref(1);
const matchPageSize = ref(5);

const MAX_BYTES = 20 * 1024 * 1024;

const matchTotal = computed(() => result.value?.matches?.length || 0);
const matchPages = computed(() => Math.ceil(matchTotal.value / matchPageSize.value) || 0);
const pagedMatches = computed(() => {
  const matches = result.value?.matches || [];
  const start = (matchPage.value - 1) * matchPageSize.value;
  return matches.slice(start, start + matchPageSize.value);
});

function formatTime(iso) {
  if (!iso) return "-";
  return String(iso).replace("T", " ").slice(0, 19);
}

function levelClass(pct) {
  const n = Number(pct) || 0;
  if (n >= 60) return "lv-high";
  if (n >= 30) return "lv-mid";
  if (n > 0) return "lv-low";
  return "lv-zero";
}

function clampWidth(pct) {
  const n = Math.max(0, Math.min(100, Number(pct) || 0));
  return `${n}%`;
}

function validateFile(f) {
  if (!f) return "请选择文件";
  const name = (f.name || "").toLowerCase();
  if (!name.endsWith(".docx") && !name.endsWith(".txt")) {
    return "仅支持 .docx 与 .txt";
  }
  if (f.size > MAX_BYTES) return "文件过大，不能超过 20MB";
  return "";
}

function onLibFileChange(event) {
  const f = event.target.files?.[0];
  if (!f) {
    libFile.value = null;
    return;
  }
  const err = validateFile(f);
  if (err) {
    window.alert(err);
    event.target.value = "";
    return;
  }
  libFile.value = f;
}

function onQueryFileChange(event) {
  const f = event.target.files?.[0];
  if (!f) {
    queryFile.value = null;
    return;
  }
  const err = validateFile(f);
  if (err) {
    window.alert(err);
    event.target.value = "";
    return;
  }
  queryFile.value = f;
}

async function loadLibrary() {
  try {
    const res = await listDocCheckLibraryApi({
      page: libraryPage.value,
      page_size: libraryPageSize.value
    });
    const data = res.data || {};
    const rows = Array.isArray(data) ? data : data.items || data.list || data.rows || [];
    libraryRows.value = rows;
    libraryPage.value = data.page || libraryPage.value;
    libraryPageSize.value = data.page_size || libraryPageSize.value;
    libraryTotal.value = data.total ?? rows.length;
    libraryPages.value = data.pages || 0;
  } catch (e) {
    window.alert(e?.response?.data?.message || "获取文档库失败");
  }
}

async function goLibraryPage(page) {
  const maxPage = libraryPages.value || 1;
  libraryPage.value = Math.min(Math.max(Number(page) || 1, 1), maxPage);
  await loadLibrary();
}

async function changePageSize() {
  libraryPage.value = 1;
  await loadLibrary();
}

async function handleUploadLibrary() {
  if (!libFile.value) return;
  uploading.value = true;
  try {
    await uploadDocCheckLibraryApi(libFile.value, libTitle.value.trim());
    libFile.value = null;
    libTitle.value = "";
    libraryPage.value = 1;
    await loadLibrary();
    window.alert("上传成功");
  } catch (e) {
    window.alert(e?.response?.data?.message || "上传失败");
  } finally {
    uploading.value = false;
  }
}

async function handleDeleteLibrary(doc) {
  if (!window.confirm(`确认从文档库删除「${doc.title}」？`)) return;
  try {
    await deleteDocCheckLibraryApi(doc.id);
    if (libraryRows.value.length === 1 && libraryPage.value > 1) {
      libraryPage.value -= 1;
    }
    await loadLibrary();
  } catch (e) {
    window.alert(e?.response?.data?.message || "删除失败");
  }
}

async function handleRunCheck() {
  if (!queryFile.value) return;
  checking.value = true;
  result.value = null;
  matchPage.value = 1;
  try {
    const res = await runDocCheckApi(queryFile.value);
    result.value = res.data || null;
  } catch (e) {
    window.alert(e?.response?.data?.message || "查重失败");
  } finally {
    checking.value = false;
  }
}

function goMatchPage(page) {
  const maxPage = matchPages.value || 1;
  matchPage.value = Math.min(Math.max(Number(page) || 1, 1), maxPage);
}

function changeMatchPageSize() {
  matchPage.value = 1;
}

onMounted(loadLibrary);
</script>

<style scoped>
.doc-check-page { max-width: 1200px; margin: 0 auto; }
.page-head h2 { margin: 0; }
.sub { color: #64748b; margin: 8px 0 12px; line-height: 1.6; }

.card {
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  padding: 16px;
  margin-bottom: 14px;
}
.card h3 { margin: 0 0 12px; font-size: 16px; color: #0f172a; }

.upload-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  margin-bottom: 12px;
}
.file-pick { position: relative; display: inline-block; }
.file-pick input[type="file"] {
  position: absolute; inset: 0; opacity: 0; cursor: pointer; width: 100%; height: 100%;
}
.file-name { color: #64748b; font-size: 13px; max-width: 360px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.title-input {
  flex: 0 1 280px; min-width: 200px;
  border: 1px solid #cbd5e1; border-radius: 8px; padding: 6px 10px; font-size: 14px;
}
.btn-primary {
  border: none; border-radius: 8px; background: #2563eb; color: #fff;
  padding: 8px 16px; cursor: pointer;
}
.btn-primary:disabled { background: #94a3b8; cursor: not-allowed; }
.op-btn {
  display: inline-block;
  border: 1px solid #cbd5e1; border-radius: 8px; background: #fff;
  padding: 6px 10px; cursor: pointer; color: #334155; font-size: 13px;
}
.op-btn.danger { color: #b91c1c; border-color: #fecaca; }

.data-table { width: 100%; border-collapse: collapse; font-size: 13px; }
.data-table th, .data-table td { border-bottom: 1px solid #e2e8f0; padding: 8px 10px; text-align: left; vertical-align: middle; }
.data-table th { background: #f8fafc; color: #475569; font-weight: 600; }
.data-table .empty { text-align: center; color: #94a3b8; padding: 20px; }
.title-cell { max-width: 220px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.pagination {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  gap: 8px;
  margin-top: 10px;
  color: #475569;
  font-size: 13px;
  flex-wrap: wrap;
}
.pagination select {
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  padding: 5px 8px;
  color: #334155;
  background: #fff;
}

.hint { font-size: 13px; color: #64748b; margin: 4px 0 12px; }
.warn { font-size: 13px; color: #b45309; margin: 8px 0; }

.result-box { margin-top: 8px; }
.summary {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
  gap: 10px;
  margin-bottom: 12px;
}
.kv {
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  padding: 10px;
}
.kv span { display: block; color: #64748b; font-size: 12px; margin-bottom: 4px; }
.kv strong { font-size: 18px; color: #0f172a; }
.kv.max-sim strong { font-size: 22px; }

.bar-row { display: flex; align-items: center; gap: 8px; min-width: 220px; }
.bar-track {
  flex: 1;
  height: 8px;
  background: #f1f5f9;
  border-radius: 999px;
  overflow: hidden;
}
.bar-fill {
  height: 100%;
  border-radius: 999px;
  transition: width 0.3s ease;
}
.lv-zero { color: #94a3b8; }
.lv-low { color: #16a34a; }
.lv-mid { color: #b45309; }
.lv-high { color: #b91c1c; }
.bar-fill.lv-zero { background: #cbd5e1; }
.bar-fill.lv-low { background: #16a34a; }
.bar-fill.lv-mid { background: #f59e0b; }
.bar-fill.lv-high { background: #dc2626; }
</style>
