<template>
  <section>
    <div class="head">
      <div>
        <h2>Excel 批量导入学生</h2>
        <p class="sub">仅支持 xlsx，字段建议：student_no, name, phone, class_name</p>
      </div>
    </div>

    <div class="card upload-box">
      <input type="file" accept=".xlsx" @change="onFileChange" />
      <button class="link-btn btn-link" @click="downloadTemplate">下载导入模板</button>
      <button class="btn-primary" :disabled="!file || loading" @click="handlePreview">
        {{ loading ? "解析中..." : "上传并预览" }}
      </button>
      <button
        class="btn-primary"
        :disabled="!preview.token || importing || preview.valid_count === 0"
        @click="handleImport"
      >
        {{ importing ? "导入中..." : "确认导入" }}
      </button>
      <a
        v-if="preview.token && preview.error_count > 0"
        class="link-btn"
        :href="errorExportUrl"
        target="_blank"
      >
        导出错误信息
      </a>
    </div>

    <div v-if="preview.token" class="stats">
      <article class="card stat">
        <span>总行数</span>
        <strong>{{ preview.total }}</strong>
      </article>
      <article class="card stat">
        <span>可导入</span>
        <strong>{{ preview.valid_count }}</strong>
      </article>
      <article class="card stat">
        <span>错误数</span>
        <strong>{{ preview.error_count }}</strong>
      </article>
    </div>

    <div v-if="preview.valid_rows?.length" class="card panel">
      <h3>导入预览（前 50 条）</h3>
      <table>
        <thead>
          <tr>
            <th>学号</th>
            <th>姓名</th>
            <th>手机号</th>
            <th>班级</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in preview.valid_rows" :key="row.student_no">
            <td>{{ row.student_no }}</td>
            <td>{{ row.name }}</td>
            <td>{{ row.phone || "-" }}</td>
            <td>{{ row.class_name || "-" }}</td>
          </tr>
        </tbody>
      </table>
    </div>

    <div v-if="preview.error_rows?.length" class="card panel">
      <h3>错误数据（前 50 条）</h3>
      <table>
        <thead>
          <tr>
            <th>行号</th>
            <th>学号</th>
            <th>姓名</th>
            <th>班级</th>
            <th>错误原因</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(row, i) in preview.error_rows" :key="`${row.row_no}-${i}`">
            <td>{{ row.row_no }}</td>
            <td>{{ row.student_no || "-" }}</td>
            <td>{{ row.name || "-" }}</td>
            <td>{{ row.class_name || "-" }}</td>
            <td class="error">{{ row.error }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<script setup>
import { computed, reactive, ref } from "vue";
import {
  commitImportApi,
  downloadImportTemplateApi,
  getErrorExportUrl,
  previewImportApi
} from "../api/import";

const file = ref(null);
const loading = ref(false);
const importing = ref(false);
const preview = reactive({
  token: "",
  total: 0,
  valid_count: 0,
  error_count: 0,
  valid_rows: [],
  error_rows: []
});

const errorExportUrl = computed(() =>
  preview.token ? getErrorExportUrl(preview.token) : "#"
);

function onFileChange(event) {
  file.value = event.target.files?.[0] || null;
}

async function handlePreview() {
  if (!file.value) return;
  loading.value = true;
  try {
    const res = await previewImportApi(file.value);
    Object.assign(preview, res.data);
  } finally {
    loading.value = false;
  }
}

async function handleImport() {
  importing.value = true;
  try {
    const res = await commitImportApi({ token: preview.token, operator: "admin" });
    window.alert(`导入完成：成功 ${res.data.imported_count} 条`);
  } finally {
    importing.value = false;
  }
}

async function downloadTemplate() {
  const blob = await downloadImportTemplateApi();
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "student_import_template.xlsx";
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.URL.revokeObjectURL(url);
}
</script>

<style scoped>
.sub {
  color: #64748b;
}
.upload-box {
  margin-top: 12px;
  padding: 14px;
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.link-btn {
  color: #1d4ed8;
}
.btn-link {
  border: none;
  background: transparent;
  cursor: pointer;
  padding: 0;
}
.stats {
  margin-top: 12px;
  display: grid;
  grid-template-columns: repeat(3, minmax(120px, 1fr));
  gap: 10px;
}
.stat {
  padding: 12px;
}
.stat span {
  color: #64748b;
}
.stat strong {
  display: block;
  margin-top: 4px;
  font-size: 22px;
}
.panel {
  margin-top: 12px;
  padding: 14px;
  overflow-x: auto;
}
table {
  width: 100%;
  border-collapse: collapse;
}
th,
td {
  border-bottom: 1px solid #e2e8f0;
  text-align: left;
  padding: 8px 10px;
}
.error {
  color: #b91c1c;
}
</style>
